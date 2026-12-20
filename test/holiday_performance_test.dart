// Before/after measurement harness for repeated cached lookups and the
// all-country update. Timings are printed, not asserted, so the suite stays
// deterministic across machines; correctness is asserted against answers
// computed independently from the same input.
//
// The cached KR benchmark reads a fixed, seeded synthetic fixture that is
// only ever written to the cache. It carries cache-only values (a renamed
// 2026-05-05 record and a 2026-05-07 sentinel) that the bundled snapshot does
// not have, so a silent fallback to the bundle fails the test instead of
// looking like a speed-up. The fixture does not depend on the generated
// bundle, so before/after runs measure identical input.
import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:world_holidays/world_holidays.dart';

const int warmupIterations = 100;
const int measuredIterations = 1000;
const int repetitions = 5;
const Duration fixedLatency = Duration(milliseconds: 40);

/// Seed and size of the synthetic KR-shaped cache fixture.
const int fixtureSeed = 20261220;
const int fixtureRandomRecords = 98;

/// Cache-only values that the bundled KR snapshot never contains.
const String cacheOnlyMay5Name = "Children's Day [cache fixture]";
const String cacheOnlySentinelName = 'KR cache-only sentinel';
const String cacheOnlySentinelDate = '2026-05-07';
const String krCacheKey = 'world_holidays_kr';

http.Response jsonResponse(Object body) {
  return http.Response.bytes(
    utf8.encode(jsonEncode(body)),
    200,
    headers: {'content-type': 'application/json; charset=utf-8'},
  );
}

/// Reports median and range of [samples] in microseconds.
String summarize(List<int> samples) {
  final sorted = [...samples]..sort();
  return 'median=${sorted[sorted.length ~/ 2]}us '
      'min=${sorted.first}us max=${sorted.last}us '
      'samples=${samples.join(',')}';
}

/// Reference answer: the earliest holiday strictly after [from], keeping the
/// first entry among equal dates.
Holiday? referenceNext(List<Holiday> holidays, DateTime from) {
  Holiday? best;
  for (final holiday in holidays) {
    if (!holiday.date.isAfter(from)) continue;
    if (best == null || holiday.date.isBefore(best.date)) best = holiday;
  }
  return best;
}

String isoDate(int year, int month, int day) =>
    '${year.toString().padLeft(4, '0')}-${month.toString().padLeft(2, '0')}-'
    '${day.toString().padLeft(2, '0')}';

/// Deterministic, bilingual, KR-shaped cache payload: 98 seeded records over
/// 2024-2028 plus the two cache-only 2026 records. Seeded dates avoid
/// 2026-05-01..2026-05-07 so the next holiday after 2026-05-04 noon is the
/// cache-only 2026-05-05 record and the sentinel stays unique.
List<Map<String, Object>> krCacheFixture() {
  final random = Random(fixtureSeed);
  final types = HolidayType.values;
  final dates = <String>{};
  final records = <Map<String, Object>>[];
  while (records.length < fixtureRandomRecords) {
    final year = 2024 + random.nextInt(5);
    final month = 1 + random.nextInt(12);
    final day = 1 + random.nextInt(28);
    final type = types[random.nextInt(types.length)];
    if (year == 2026 && month == 5 && day <= 7) continue;
    final date = isoDate(year, month, day);
    if (!dates.add(date)) continue;
    final index = records.length.toString().padLeft(2, '0');
    records.add({
      'name': 'KR fixture holiday $index',
      'date': date,
      'type': type.value,
      'description': {
        'en': 'KR fixture holiday $index',
        'ko': '테스트 공휴일 $index',
      },
    });
  }
  records
    ..add({
      'name': cacheOnlyMay5Name,
      'date': '2026-05-05',
      'type': HolidayType.national.value,
      'description': {
        'en': cacheOnlyMay5Name,
        'ko': '어린이날 [캐시 전용]',
      },
    })
    ..add({
      'name': cacheOnlySentinelName,
      'date': cacheOnlySentinelDate,
      'type': HolidayType.observance.value,
      'description': {
        'en': cacheOnlySentinelName,
        'ko': '캐시 전용 확인용 날짜',
      },
    })
    ..sort((a, b) => (a['date'] as String).compareTo(b['date'] as String));
  return records;
}

/// Fills the KR cache with [fixture] through the public update path, so every
/// run reads the identical cache entry.
Future<WorldHolidays> primedKoreanCache(
  List<Map<String, Object>> fixture,
) async {
  SharedPreferences.setMockInitialValues({});
  final worldHolidays = WorldHolidays(
    httpClient: MockClient((_) async => jsonResponse({'holidays': fixture})),
  );
  final outcome = await worldHolidays.updateCountryHolidays('KR');
  expect(outcome.succeeded, isTrue);
  expect(outcome.holidays, hasLength(fixture.length));
  final prefs = await SharedPreferences.getInstance();
  expect(prefs.getString(krCacheKey), contains(cacheOnlySentinelName));
  return worldHolidays;
}

/// Asserts that both async APIs answer from the cache-only fixture.
Future<void> expectCacheAnswers(
  WorldHolidays worldHolidays,
  List<Holiday> expected2026,
  Holiday expectedNext,
  DateTime reference,
) async {
  final year2026 = await worldHolidays.getHolidays('KR', year: 2026);
  expect(year2026, expected2026);
  expect(
    year2026.where((h) => h.dateString == cacheOnlySentinelDate).map(
          (h) => h.name,
        ),
    [cacheOnlySentinelName],
  );
  expect(
    year2026.where((h) => h.dateString == '2026-05-05').map((h) => h.name),
    [cacheOnlyMay5Name],
  );
  final next = await worldHolidays.getNextHolidayAsync('KR', from: reference);
  expect(next, expectedNext);
  expect(next?.dateString, '2026-05-05');
  expect(next?.name, cacheOnlyMay5Name);
  expect(next?.descriptionKo, '어린이날 [캐시 전용]');
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('repeated cached KR lookups return stable answers', () async {
    final reference = DateTime(2026, 5, 4, 12);
    final fixture = krCacheFixture();
    final fixtureHolidays = [
      for (final record in fixture) Holiday.fromJson(record),
    ];
    final expected2026 = fixtureHolidays.where((h) => h.year == 2026).toList();
    final expectedNext = referenceNext(fixtureHolidays, reference)!;

    // The fixture is deterministic and differs from the bundle exactly where
    // the cache-only checks look.
    expect(fixture, hasLength(fixtureRandomRecords + 2));
    expect(fixture.map((r) => r['date']).toSet(), hasLength(fixture.length));
    expect(expected2026, isNotEmpty);
    expect(expected2026.every((h) => h.year == 2026), isTrue);
    expect(expectedNext.dateString, '2026-05-05');
    expect(expectedNext.name, cacheOnlyMay5Name);
    expect(jsonEncode(krCacheFixture()), jsonEncode(fixture));

    // Independent fixed facts of the bundled snapshot that later data
    // corrections must keep, and proof the cache-only values are not there.
    SharedPreferences.setMockInitialValues({});
    final bundled = WorldHolidays(
      httpClient: MockClient((_) async {
        fail('bundled snapshot must not use the network');
      }),
    );
    expect(
      bundled.getNextHoliday('KR', from: reference)?.dateString,
      '2026-05-05',
    );
    expect(
      (await bundled.getNextHolidayAsync('KR', from: reference))?.dateString,
      '2026-05-05',
    );
    final bundled2026 = await bundled.getHolidays('KR', year: 2026);
    expect(bundled2026, isNot(expected2026));
    expect(
      bundled2026.where(
        (h) =>
            h.dateString == cacheOnlySentinelDate ||
            h.name == cacheOnlySentinelName ||
            h.name == cacheOnlyMay5Name,
      ),
      isEmpty,
    );
    expect(bundled.isHoliday('KR', DateTime(2026, 5, 7)), isFalse);
    bundled.dispose();

    final worldHolidays = await primedKoreanCache(fixture);
    await expectCacheAnswers(
      worldHolidays,
      expected2026,
      expectedNext,
      reference,
    );

    final lookupSamples = <int>[];
    final nextSamples = <int>[];
    for (var run = 0; run < repetitions; run++) {
      for (var i = 0; i < warmupIterations; i++) {
        await worldHolidays.getHolidays('KR', year: 2026);
        await worldHolidays.getNextHolidayAsync('KR', from: reference);
      }

      final lookupResults = List<List<Holiday>?>.filled(
        measuredIterations,
        null,
      );
      final lookupWatch = Stopwatch()..start();
      for (var i = 0; i < measuredIterations; i++) {
        final result = await worldHolidays.getHolidays('KR', year: 2026);
        if (result.length != expected2026.length) {
          fail('lookup $i returned ${result.length} holidays');
        }
        lookupResults[i] = result;
      }
      lookupWatch.stop();
      lookupSamples.add(lookupWatch.elapsedMicroseconds);
      for (var i = 0; i < measuredIterations; i++) {
        if (!listEquals(lookupResults[i], expected2026)) {
          fail('lookup $i did not return the cached 2026 fixture');
        }
      }

      final nextWatch = Stopwatch()..start();
      for (var i = 0; i < measuredIterations; i++) {
        final next = await worldHolidays.getNextHolidayAsync(
          'KR',
          from: reference,
        );
        if (next != expectedNext) fail('next lookup $i returned $next');
      }
      nextWatch.stop();
      nextSamples.add(nextWatch.elapsedMicroseconds);
    }

    await expectCacheAnswers(
      worldHolidays,
      expected2026,
      expectedNext,
      reference,
    );
    debugPrint(
      'PERF kr_cached_lookup x$measuredIterations ${summarize(lookupSamples)}',
    );
    debugPrint(
        'PERF kr_cached_next x$measuredIterations ${summarize(nextSamples)}');
    worldHolidays.dispose();
  });

  test('all-country update records start, finish and concurrency', () async {
    final probe = WorldHolidays(
      httpClient: MockClient((_) async {
        fail('probe must not use the network');
      }),
    );
    final countries = probe.getSupportedCountries();
    probe.dispose();
    expect(countries, hasLength(10));

    final totalSamples = <int>[];
    final concurrencySamples = <int>[];
    for (var run = 0; run < repetitions; run++) {
      SharedPreferences.setMockInitialValues({});
      final clock = Stopwatch()..start();
      final starts = <String, int>{};
      final finishes = <String, int>{};
      var inFlight = 0;
      var maxInFlight = 0;

      final client = MockClient((request) async {
        final code =
            request.url.pathSegments.last.split('.').first.toUpperCase();
        starts[code] = clock.elapsedMicroseconds;
        inFlight++;
        if (inFlight > maxInFlight) maxInFlight = inFlight;
        await Future<void>.delayed(fixedLatency);
        inFlight--;
        finishes[code] = clock.elapsedMicroseconds;
        return jsonResponse({
          'holidays': [
            {
              'name': '$code sentinel',
              'date': '2028-12-31',
              'type': 'NATIONAL',
              'description': {'en': '$code sentinel', 'ko': '$code sentinel'},
            },
          ],
        });
      });
      final worldHolidays = WorldHolidays(httpClient: client);

      final outcome = await worldHolidays.updateAllHolidays();
      clock.stop();

      expect(outcome.allSucceeded, isTrue);
      expect(
        outcome.results.map((result) => result.countryCode).toList(),
        countries,
      );
      expect(starts.keys.toSet(), countries.toSet());
      expect(finishes.keys.toSet(), countries.toSet());
      expect(maxInFlight, inInclusiveRange(1, countries.length));
      for (final code in countries) {
        expect(
          await worldHolidays.isHolidayAsync(code, DateTime(2028, 12, 31)),
          isTrue,
        );
      }

      totalSamples.add(clock.elapsedMicroseconds);
      concurrencySamples.add(maxInFlight);
      if (run == 0) {
        final timeline = [
          for (final code in countries)
            '$code:${starts[code]}-${finishes[code]}',
        ].join(' ');
        debugPrint('PERF update_all_timeline_us $timeline');
      }
      worldHolidays.dispose();
    }

    debugPrint(
      'PERF update_all latency=${fixedLatency.inMilliseconds}ms '
      '${summarize(totalSamples)} maxConcurrent=$concurrencySamples',
    );
  });
}
