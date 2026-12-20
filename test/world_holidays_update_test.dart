import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:shared_preferences_platform_interface/shared_preferences_platform_interface.dart';
import 'package:world_holidays/world_holidays.dart';

http.Response jsonResponse(Map<String, dynamic> body, int statusCode) {
  return http.Response.bytes(
    utf8.encode(jsonEncode(body)),
    statusCode,
    headers: {'content-type': 'application/json; charset=utf-8'},
  );
}

Map<String, Object?> sentinel(String name, [String date = '2028-12-31']) => {
      'name': name,
      'date': date,
      'type': 'NATIONAL',
      'description': {'en': name, 'ko': name},
    };

String codeOf(http.BaseRequest request) =>
    request.url.pathSegments.last.split('.').first.toUpperCase();

/// A caller-owned client that records whether it was closed.
class TrackingClient extends http.BaseClient {
  TrackingClient(this._inner);

  final http.Client _inner;
  bool closed = false;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) =>
      _inner.send(request);

  @override
  void close() => closed = true;
}

/// A store whose writes throw.
class FailingWriteStore extends InMemorySharedPreferencesStore {
  FailingWriteStore() : super.empty();

  @override
  Future<bool> setValue(String valueType, String key, Object value) =>
      Future.error(StateError('disk full'));
}

/// A store whose writes report `false` without throwing.
class RejectingWriteStore extends InMemorySharedPreferencesStore {
  RejectingWriteStore() : super.empty();

  @override
  Future<bool> setValue(String valueType, String key, Object value) =>
      Future.value(false);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  test('country update is visible through every async query', () async {
    final client = MockClient((request) async {
      expect(request.url.path, endsWith('/api/holidays/kr.json'));
      return jsonResponse({
        'holidays': [
          {
            'name': 'Remote sentinel',
            'date': '2028-12-31',
            'type': 'NATIONAL',
            'description': {'en': 'Remote sentinel', 'ko': '원격 확인'},
          },
        ],
      }, 200);
    });
    final worldHolidays = WorldHolidays(httpClient: client);

    final outcome = await worldHolidays.updateCountryHolidays('kr');

    expect(outcome.countryCode, 'KR');
    expect(outcome.source, HolidayDataSource.remote);
    expect(outcome.succeeded, isTrue);
    expect(() => outcome.holidays.clear(), throwsUnsupportedError);
    expect(
      await worldHolidays.isHolidayAsync('KR', DateTime(2028, 12, 31)),
      isTrue,
    );
    expect(
      (await worldHolidays.getNextHolidayAsync(
        'KR',
        from: DateTime(2028, 12, 30),
      ))
          ?.name,
      'Remote sentinel',
    );
    expect(
      await worldHolidays.getHolidaysInRange(
        'KR',
        DateTime(2028, 12, 31, 12),
        DateTime(2028, 12, 31, 23),
      ),
      hasLength(1),
    );
    expect(worldHolidays.isHoliday('KR', DateTime(2028, 12, 31)), isFalse);
  });

  test('bulk update continues after an individual failure', () async {
    final requestedCountries = <String>[];
    final client = MockClient((request) async {
      final code = request.url.pathSegments.last.split('.').first.toUpperCase();
      requestedCountries.add(code);
      if (code == 'CN') {
        return http.Response('Unavailable', 503);
      }
      return jsonResponse({
        'holidays': [
          {
            'name': '$code sentinel',
            'date': '2028-12-31',
            'type': 'NATIONAL',
            'description': {'en': '$code sentinel', 'ko': '$code sentinel'},
          },
        ],
      }, 200);
    });
    final worldHolidays = WorldHolidays(httpClient: client);

    final outcome = await worldHolidays.updateAllHolidays();

    expect(requestedCountries, worldHolidays.getSupportedCountries());
    expect(outcome.results, hasLength(10));
    expect(outcome.successfulCountries, hasLength(9));
    expect(outcome.failedCountries, ['CN']);
    expect(outcome.allSucceeded, isFalse);
    expect(
      outcome.results
          .singleWhere((result) => result.countryCode == 'CN')
          .source,
      HolidayDataSource.bundled,
    );
    expect(() => outcome.holidays.clear(), throwsUnsupportedError);
  });

  test('invalid remote holiday type falls back without caching', () async {
    final client = MockClient(
      (_) async => jsonResponse({
        'holidays': [
          {
            'name': 'Invalid sentinel',
            'date': '2028-12-31',
            'type': 'INVALID',
            'description': {'en': 'Invalid sentinel', 'ko': '잘못된 확인'},
          },
        ],
      }, 200),
    );
    final worldHolidays = WorldHolidays(httpClient: client);

    final outcome = await worldHolidays.updateCountryHolidays('KR');
    final cached = await worldHolidays.getHolidays('KR');

    expect(outcome.source, HolidayDataSource.bundled);
    expect(outcome.error, contains('Unknown holiday type'));
    expect(
      cached.any((holiday) => holiday.name == 'Invalid sentinel'),
      isFalse,
    );
  });

  group('concurrent bulk update', () {
    test('at most four requests run; the fifth starts after one finishes',
        () async {
      final started = <String>[];
      final pending = <String, Completer<http.Response>>{};
      var inFlight = 0;
      var maxInFlight = 0;
      final client = MockClient((request) {
        final code = codeOf(request);
        started.add(code);
        inFlight++;
        if (inFlight > maxInFlight) maxInFlight = inFlight;
        final completer = Completer<http.Response>();
        pending[code] = completer;
        return completer.future.whenComplete(() => inFlight--);
      });
      final service = WorldHolidays(httpClient: client);
      final countries = service.getSupportedCountries();

      final future = service.updateAllHolidays();
      await pumpEventQueue();
      expect(started, countries.take(4));

      // Finish the fourth first: exactly one new request starts.
      pending[countries[3]]!.complete(
        jsonResponse({
          'holidays': [sentinel('${countries[3]} sentinel')],
        }, 200),
      );
      await pumpEventQueue();
      expect(started, countries.take(5));

      // Complete the rest in reverse start order as they appear.
      while (started.length < countries.length ||
          pending.values.any((c) => !c.isCompleted)) {
        for (final code in started.reversed) {
          final completer = pending[code]!;
          if (!completer.isCompleted) {
            completer.complete(
              jsonResponse({
                'holidays': [sentinel('$code sentinel')],
              }, 200),
            );
          }
        }
        await pumpEventQueue();
      }

      final outcome = await future;
      expect(started, countries);
      expect(maxInFlight, 4);
      expect(outcome.results.map((r) => r.countryCode), countries);
      expect(outcome.allSucceeded, isTrue);
      expect(
        outcome.holidays.map((h) => h.name),
        countries.map((code) => '$code sentinel'),
      );
      for (final code in countries) {
        expect(
          (await service.getHolidays(code)).single.name,
          '$code sentinel',
        );
      }
    });

    test('equal delays run in waves of 4, 4 and 2', () async {
      final waves = <List<String>>[];
      var current = <String>[];
      var pending = <Completer<http.Response>>[];
      final client = MockClient((request) {
        current.add(codeOf(request));
        final completer = Completer<http.Response>();
        pending.add(completer);
        return completer.future;
      });
      final service = WorldHolidays(httpClient: client);
      final future = service.updateAllHolidays();

      await pumpEventQueue();
      while (pending.isNotEmpty) {
        waves.add(current);
        final batch = pending;
        current = [];
        pending = [];
        for (final completer in batch) {
          completer.complete(
            jsonResponse({
              'holidays': [sentinel('x')],
            }, 200),
          );
        }
        await pumpEventQueue();
      }
      await future;

      expect(waves.map((w) => w.length), [4, 4, 2]);
      expect(waves.expand((w) => w), service.getSupportedCountries());
    });

    test('requests are simple GETs and a caller client stays open', () async {
      final headers = <Map<String, String>>[];
      final tracking = TrackingClient(
        MockClient((request) async {
          expect(request.method, 'GET');
          headers.add(request.headers);
          return jsonResponse({
            'holidays': [sentinel('x')],
          }, 200);
        }),
      );
      final service = WorldHolidays(httpClient: tracking);

      await service.updateAllHolidays();
      service.dispose();

      expect(headers, hasLength(10));
      for (final h in headers) {
        final names = h.keys.map((k) => k.toLowerCase()).toSet();
        expect(names, isNot(contains('content-type')));
        expect(names, isNot(contains('if-none-match')));
        expect(names, isNot(contains('if-modified-since')));
        expect(names.difference({'accept'}), isEmpty);
      }
      expect(tracking.closed, isFalse);
    });
  });

  group('invalid remote responses keep the previous cache', () {
    final invalid = <String, http.Response Function()>{
      'HTTP 503': () => http.Response('Unavailable', 503),
      'malformed JSON': () => http.Response('{"holidays": [', 200),
      'JSON array body': () => http.Response('[]', 200),
      'holidays not a list': () => jsonResponse({'holidays': 'nope'}, 200),
      'empty holiday list': () => jsonResponse({'holidays': []}, 200),
      'country mismatch': () => jsonResponse({
            'country': 'US',
            'holidays': [sentinel('Bad')],
          }, 200),
      'miscounted list': () => jsonResponse({
            'totalHolidays': 2,
            'holidays': [sentinel('Bad')],
          }, 200),
      'impossible date': () => jsonResponse({
            'holidays': [sentinel('Bad', '2028-02-30')],
          }, 200),
      'non-ISO date': () => jsonResponse({
            'holidays': [sentinel('Bad', '2028-12-31T10:00:00Z')],
          }, 200),
      'missing name': () => jsonResponse({
            'holidays': [
              {'date': '2028-12-31', 'type': 'NATIONAL'},
            ],
          }, 200),
      'record not an object': () => jsonResponse({
            'holidays': [1],
          }, 200),
      'bad description value': () => jsonResponse({
            'holidays': [
              {
                'name': 'Bad',
                'date': '2028-12-31',
                'type': 'NATIONAL',
                'description': {'en': 5},
              },
            ],
          }, 200),
    };

    for (final entry in invalid.entries) {
      test(entry.key, () async {
        var respondBad = false;
        final client = MockClient(
          (_) async => respondBad
              ? entry.value()
              : jsonResponse({
                  'country': 'KR',
                  'totalHolidays': 1,
                  'holidays': [sentinel('Good')],
                }, 200),
        );
        final service = WorldHolidays(httpClient: client);
        expect((await service.updateCountryHolidays('KR')).succeeded, isTrue);
        final prefs = await SharedPreferences.getInstance();
        final goodText = prefs.getString('world_holidays_kr');

        respondBad = true;
        final outcome = await service.updateCountryHolidays('KR');

        expect(outcome.source, HolidayDataSource.bundled);
        expect(outcome.error, isNotNull);
        expect(outcome.holidays.first.name, '신정');
        expect(prefs.getString('world_holidays_kr'), goodText);
        expect((await service.getHolidays('KR')).single.name, 'Good');
      });
    }

    test('metadata matching the request is accepted', () async {
      final service = WorldHolidays(
        httpClient: MockClient(
          (_) async => jsonResponse({
            'country': 'kr',
            'totalHolidays': 2,
            'holidays': [
              sentinel('B', '2028-12-31'),
              sentinel('A', '2028-01-01')
            ],
          }, 200),
        ),
      );
      final outcome = await service.updateCountryHolidays('KR');
      expect(outcome.succeeded, isTrue);
      expect(outcome.holidays.map((h) => h.name), ['B', 'A']);
    });
  });

  group('malformed description', () {
    Map<String, Object?> described(Object? description) => {
          'name': 'Bad',
          'date': '2028-12-31',
          'type': 'NATIONAL',
          'description': description,
        };

    final malformed = <String, Object?>{
      'empty map': <String, Object?>{},
      'number': 123,
      'boolean': true,
      'list': ['x'],
      'empty list': <Object?>[],
      'null value in map': {'en': null},
    };

    for (final entry in malformed.entries) {
      test('${entry.key} is rejected and keeps the previous cache', () async {
        var respondBad = false;
        final service = WorldHolidays(
          httpClient: MockClient(
            (_) async => jsonResponse({
              'holidays': [
                respondBad ? described(entry.value) : sentinel('Good'),
              ],
            }, 200),
          ),
        );
        expect((await service.updateCountryHolidays('KR')).succeeded, isTrue);
        final prefs = await SharedPreferences.getInstance();
        final goodText = prefs.getString('world_holidays_kr');

        respondBad = true;
        final outcome = await service.updateCountryHolidays('KR');

        expect(outcome.succeeded, isFalse);
        expect(outcome.source, HolidayDataSource.bundled);
        expect(outcome.error, contains('FormatException'));
        expect(prefs.getString('world_holidays_kr'), goodText);

        // A new instance reading the stored text still gets the good record.
        final reader = WorldHolidays(
          httpClient: MockClient((request) async {
            fail('Unexpected request: ${request.url}');
          }),
        );
        final cached = (await reader.getHolidays('KR')).single;
        expect(cached.name, 'Good');
        expect(cached.descriptionKo, 'Good');
        expect(cached.descriptionEn, 'Good');
      });
    }

    final accepted = <String, (Object?, String?, String?)>{
      'null': (null, null, null),
      'legacy string': ('Legacy text', 'Legacy text', 'Legacy text'),
      'legacy empty string': ('', '', ''),
      'English and Korean': ({'en': 'E', 'ko': 'K'}, 'K', 'E'),
      'one other language': ({'fr': 'F'}, 'F', 'F'),
    };

    for (final entry in accepted.entries) {
      test('${entry.key} is accepted and cached', () async {
        final (description, ko, en) = entry.value;
        final service = WorldHolidays(
          httpClient: MockClient(
            (_) async => jsonResponse({
              'holidays': [described(description)],
            }, 200),
          ),
        );

        final outcome = await service.updateCountryHolidays('KR');

        expect(outcome.succeeded, isTrue);
        expect(outcome.holidays.single.descriptionKo, ko);
        expect(outcome.holidays.single.descriptionEn, en);
        final cached = (await service.getHolidays('KR')).single;
        expect(cached.name, 'Bad');
        expect(cached.descriptionKo, ko);
      });
    }

    test('an absent description is accepted', () async {
      final service = WorldHolidays(
        httpClient: MockClient(
          (_) async => jsonResponse({
            'holidays': [
              {'name': 'Plain', 'date': '2028-12-31', 'type': 'NATIONAL'},
            ],
          }, 200),
        ),
      );
      final outcome = await service.updateCountryHolidays('KR');
      expect(outcome.succeeded, isTrue);
      expect(outcome.holidays.single.description, isNull);
      expect(outcome.holidays.single.descriptionKo, isNull);
    });
  });

  test('bulk failure falls back only for the failing country', () async {
    final client = MockClient((request) async {
      final code = codeOf(request);
      if (code == 'JP') return http.Response('{', 200);
      return jsonResponse({
        'holidays': [sentinel('$code sentinel')],
      }, 200);
    });
    final service = WorldHolidays(httpClient: client);
    final outcome = await service.updateAllHolidays();

    expect(outcome.failedCountries, ['JP']);
    final jp = outcome.results.singleWhere((r) => r.countryCode == 'JP');
    expect(jp.holidays.first.name, "New Year's Day");
    expect(jp.error, contains('FormatException'));
    expect((await service.getHolidays('US')).single.name, 'US sentinel');
  });

  testWidgets('a request that never answers times out after 10 seconds',
      (tester) async {
    final service = WorldHolidays(
      httpClient: MockClient((_) => Completer<http.Response>().future),
    );
    CountryUpdateOutcome? outcome;
    unawaited(
      service.updateCountryHolidays('KR').then((value) => outcome = value),
    );

    await tester.pump(const Duration(seconds: 9));
    expect(outcome, isNull);
    await tester.pump(const Duration(seconds: 2));
    expect(outcome?.source, HolidayDataSource.bundled);
    expect(outcome?.error, contains('TimeoutException'));
  });

  testWidgets('hanging requests time out in waves of 4, 4 and 2',
      (tester) async {
    final started = <String>[];
    final service = WorldHolidays(
      httpClient: MockClient((request) {
        started.add(codeOf(request));
        return Completer<http.Response>().future;
      }),
    );
    final countries = service.getSupportedCountries();
    BulkUpdateOutcome? outcome;
    unawaited(service.updateAllHolidays().then((value) => outcome = value));

    await tester.pump();
    expect(started, countries.take(4));
    await tester.pump(const Duration(milliseconds: 9999));
    expect(started, countries.take(4));

    await tester.pump(const Duration(milliseconds: 1));
    expect(started, countries.take(8));
    await tester.pump(const Duration(milliseconds: 9999));
    expect(started, countries.take(8));

    await tester.pump(const Duration(milliseconds: 1));
    expect(started, countries);
    await tester.pump(const Duration(milliseconds: 9999));
    expect(outcome, isNull);

    await tester.pump(const Duration(milliseconds: 1));
    expect(outcome, isNotNull);
    expect(outcome!.results.map((r) => r.countryCode), countries);
    expect(outcome!.failedCountries, countries);
    for (final result in outcome!.results) {
      expect(result.source, HolidayDataSource.bundled);
      expect(result.error, contains('TimeoutException'));
      expect(result.holidays, isNotEmpty);
    }
  });

  group('a failed cache write', () {
    late SharedPreferencesStorePlatform originalStore;

    setUp(() => originalStore = SharedPreferencesStorePlatform.instance);

    tearDown(() {
      SharedPreferencesStorePlatform.instance = originalStore;
      SharedPreferences.resetStatic();
    });

    final stores = <String, InMemorySharedPreferencesStore Function()>{
      'that returns false': RejectingWriteStore.new,
      'that throws': FailingWriteStore.new,
    };

    for (final entry in stores.entries) {
      test('${entry.key} still reports the remote result', () async {
        SharedPreferencesStorePlatform.instance = entry.value();
        SharedPreferences.resetStatic();
        final writer = WorldHolidays(
          httpClient: MockClient(
            (_) async => jsonResponse({
              'holidays': [sentinel('Remote')],
            }, 200),
          ),
        );

        final outcome = await writer.updateCountryHolidays('KR');

        expect(outcome.source, HolidayDataSource.remote);
        expect(outcome.holidays.single.name, 'Remote');

        // Reads follow what SharedPreferences actually holds, never a
        // parsed copy recorded as if the write had been saved.
        final prefs = await SharedPreferences.getInstance();
        final observed = prefs.getString('world_holidays_kr');
        final read = await WorldHolidays(
          httpClient: MockClient((request) async {
            fail('Unexpected request: ${request.url}');
          }),
        ).getHolidays('KR');
        if (observed == null) {
          expect(read.first.name, '신정');
        } else {
          final decoded = jsonDecode(observed) as Map<String, dynamic>;
          final names = [
            for (final record in decoded['holidays'] as List<dynamic>)
              (record as Map<String, dynamic>)['name'],
          ];
          expect(read.map((h) => h.name), names);
        }
        expect(identical(read.first, outcome.holidays.single), isFalse);
      });
    }

    test('a saved write is reused without decoding again', () async {
      final writer = WorldHolidays(
        httpClient: MockClient(
          (_) async => jsonResponse({
            'holidays': [sentinel('Remote')],
          }, 200),
        ),
      );
      final outcome = await writer.updateCountryHolidays('KR');
      final read = await writer.getHolidays('KR');
      expect(identical(read.single, outcome.holidays.single), isTrue);
    });
  });
}
