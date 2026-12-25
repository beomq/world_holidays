import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:world_holidays/src/holiday_cache.dart';
import 'package:world_holidays/world_holidays.dart';

const _day = 24 * 60 * 60 * 1000;

Map<String, Object?> _record(String name, String date) => {
      'name': name,
      'date': date,
      'type': 'NATIONAL',
      'description': {'en': name, 'ko': name},
    };

Map<String, Object?> _described(Object? description) => {
      'name': 'X',
      'date': '2028-12-31',
      'type': 'NATIONAL',
      'description': description,
    };

String _cacheText(List<Map<String, Object?>> holidays, int timestamp) =>
    jsonEncode({'holidays': holidays, 'timestamp': timestamp});

int _now() => DateTime.now().millisecondsSinceEpoch;

/// Fails the test if any network request is made.
final _noNetwork = MockClient((request) async {
  fail('Unexpected request: ${request.url}');
});

void _seed(Map<String, Object> values) =>
    SharedPreferences.setMockInitialValues(values);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() => _seed({}));

  group('cache expiry', () {
    test('exactly seven days is fresh and one millisecond more is expired', () {
      const savedAt = 1700000000000;
      expect(isHolidayCacheFresh(savedAt, savedAt), isTrue);
      expect(isHolidayCacheFresh(savedAt, savedAt + 7 * _day), isTrue);
      expect(isHolidayCacheFresh(savedAt, savedAt + 7 * _day + 1), isFalse);
    });

    test('a save time later than now is expired', () {
      const now = 1700000000000;
      expect(isHolidayCacheFresh(now + 1, now), isFalse);
      expect(isHolidayCacheFresh(now + 30 * _day, now), isFalse);
    });

    test('expired cache falls back to the bundle without a request', () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText(
          [_record('Fresh sentinel', '2028-12-31')],
          _now() - 7 * _day + 60000,
        ),
      });
      expect(
        (await service.getHolidays('KR')).single.name,
        'Fresh sentinel',
      );

      _seed({
        'world_holidays_kr': _cacheText(
          [_record('Expired sentinel', '2028-12-31')],
          _now() - 7 * _day - 60000,
        ),
      });
      final holidays = await service.getHolidays('KR');
      expect(holidays.any((h) => h.name == 'Expired sentinel'), isFalse);
      expect(holidays.first.name, '신정');
    });

    test('cache saved in the future falls back to the bundle', () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText(
          [_record('Future sentinel', '2028-12-31')],
          _now() + 30 * _day,
        ),
      });
      final holidays = await service.getHolidays('KR');
      expect(holidays.any((h) => h.name == 'Future sentinel'), isFalse);
      expect(holidays.first.name, '신정');
    });
  });

  group('parsed cache reuse', () {
    test('1000 identical reads decode once; a content change decodes once more',
        () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      final timestamp = _now();
      _seed({
        'world_holidays_kr': _cacheText(
          [_record('First', '2028-12-30')],
          timestamp,
        ),
      });

      // A fresh decode builds a new list; reuse returns the same object.
      final first = await service.getHolidays('KR');
      expect(first.single.name, 'First');
      for (var i = 0; i < 1000; i++) {
        expect(identical(await service.getHolidays('KR'), first), isTrue);
      }

      // Same timestamp, different content: must be re-read exactly once.
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(
        'world_holidays_kr',
        _cacheText([_record('Second', '2028-12-30')], timestamp),
      );
      final second = await service.getHolidays('KR');
      expect(second.single.name, 'Second');
      expect(identical(second, first), isFalse);
      for (var i = 0; i < 1000; i++) {
        expect(identical(await service.getHolidays('KR'), second), isTrue);
      }
    });

    test('a test reset or external removal never returns a stale list',
        () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText([_record('Old', '2028-12-30')], _now()),
      });
      expect((await service.getHolidays('KR')).single.name, 'Old');

      _seed({});
      expect((await service.getHolidays('KR')).first.name, '신정');

      _seed({
        'world_holidays_kr': _cacheText([_record('Old', '2028-12-30')], _now()),
      });
      expect((await service.getHolidays('KR')).single.name, 'Old');
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove('world_holidays_kr');
      expect((await service.getHolidays('KR')).first.name, '신정');
    });

    test('instances share updates and clearCache', () async {
      final writer = WorldHolidays(
        httpClient: MockClient(
          (_) async => http.Response.bytes(
            utf8.encode(
              jsonEncode({
                'holidays': [_record('Remote', '2028-12-31')],
              }),
            ),
            200,
          ),
        ),
      );
      final reader = WorldHolidays(httpClient: _noNetwork);
      expect((await reader.getHolidays('KR')).first.name, '신정');

      final outcome = await writer.updateCountryHolidays('KR');
      expect(outcome.succeeded, isTrue);
      final read = await reader.getHolidays('KR');
      expect(read.single.name, 'Remote');
      // The writer's parsed records are reused without decoding its own text.
      expect(identical(read.single, outcome.holidays.single), isTrue);

      await writer.clearCache();
      expect((await reader.getHolidays('KR')).first.name, '신정');
    });

    test('returned lists cannot be mutated', () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText(
          [_record('A', '2027-01-01'), _record('B', '2028-01-01')],
          _now(),
        ),
      });
      final all = await service.getHolidays('KR');
      final year = await service.getHolidays('KR', year: 2028);
      expect(() => all.clear(), throwsUnsupportedError);
      expect(() => year.clear(), throwsUnsupportedError);
      expect(() => all.first.description!['en'] = 'x', throwsUnsupportedError);
      expect(await service.getHolidays('KR'), hasLength(2));
    });

    test('year filter applies to the cache and does not fall back', () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText(
          [_record('B', '2028-05-01'), _record('A', '2028-01-01')],
          _now(),
        ),
      });
      expect(
        (await service.getHolidays('KR', year: 2028)).map((h) => h.name),
        ['B', 'A'],
      );
      expect(await service.getHolidays('KR', year: 2024), isEmpty);
    });
  });

  group('corrupt cache records', () {
    final corrupt = <String, String>{
      'invalid JSON': '{not json',
      'not an object': '[]',
      'missing timestamp': jsonEncode({
        'holidays': [_record('X', '2028-12-31')],
      }),
      'string timestamp': jsonEncode({
        'holidays': [_record('X', '2028-12-31')],
        'timestamp': 'now',
      }),
      'empty list': _cacheText([], 0),
      'holidays not a list': jsonEncode({'holidays': 'x', 'timestamp': 0}),
      'unknown type': _cacheText([
        {'name': 'X', 'date': '2028-12-31', 'type': 'INVALID'},
      ], 0),
      'impossible date': _cacheText([_record('X', '2028-02-30')], 0),
      'record not an object': jsonEncode({
        'holidays': [1],
        'timestamp': 0,
      }),
      'empty description map': _cacheText([
        _described({}),
      ], 0),
      'number description': _cacheText([
        _described(123),
      ], 0),
      'boolean description': _cacheText([
        _described(true),
      ], 0),
      'list description': _cacheText([
        _described(<Object?>[]),
      ], 0),
    };

    for (final entry in corrupt.entries) {
      test('${entry.key} falls back to the bundle and is kept', () async {
        // Rebuild records with a fresh timestamp where one is present.
        final text =
            entry.value.replaceAll('"timestamp":0', '"timestamp":${_now()}');
        _seed({'world_holidays_kr': text});
        final service = WorldHolidays(httpClient: _noNetwork);
        // Every decode of a broken record logs once; count those messages.
        final messages = <String>[];
        final originalDebugPrint = debugPrint;
        debugPrint = (String? message, {int? wrapWidth}) {
          if (message != null) messages.add(message);
        };
        try {
          for (var i = 0; i < 3; i++) {
            expect((await service.getHolidays('KR')).first.name, '신정');
          }
        } finally {
          debugPrint = originalDebugPrint;
        }
        expect(
          messages.where((m) => m.startsWith('Failed to read cached holidays')),
          hasLength(1),
        );
        final prefs = await SharedPreferences.getInstance();
        expect(prefs.getString('world_holidays_kr'), text);
      });
    }

    test('a record written by the previous release is still read', () async {
      // The old writer stored only holidays and timestamp, with no country or
      // totalHolidays, and older records may carry a plain-string or null
      // description.
      _seed({
        'world_holidays_kr': jsonEncode({
          'holidays': [
            {
              'name': 'Old string description',
              'date': '2028-12-30',
              'type': 'NATIONAL',
              'description': 'Legacy text',
            },
            {
              'name': 'No description',
              'date': '2028-12-31',
              'type': 'OBSERVANCE',
              'description': null,
            },
          ],
          'timestamp': _now(),
        }),
      });
      final service = WorldHolidays(httpClient: _noNetwork);
      final holidays = await service.getHolidays('KR');
      expect(holidays.map((h) => h.name), [
        'Old string description',
        'No description',
      ]);
      expect(holidays.first.descriptionEn, 'Legacy text');
      expect(holidays.last.description, isNull);
    });

    test('a stored empty description map is served as the bundle', () async {
      final text = _cacheText([_described({})], _now());
      _seed({'world_holidays_kr': text});
      final service = WorldHolidays(httpClient: _noNetwork);
      final holidays = await service.getHolidays('KR');
      expect(holidays.first.name, '신정');
      expect(() => holidays.first.descriptionKo, returnsNormally);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getString('world_holidays_kr'), text);
    });

    test('valid description shapes are read directly', () {
      final holidays = parseHolidayPayload({
        'holidays': [
          {'name': 'Absent', 'date': '2028-12-25', 'type': 'NATIONAL'},
          _described(null),
          _described('Legacy text'),
          _described(''),
          _described({'en': 'E', 'ko': 'K'}),
          _described({'fr': 'F'}),
        ],
      });
      expect(holidays.map((h) => h.description), [
        null,
        null,
        {'en': 'Legacy text'},
        {'en': ''},
        {'en': 'E', 'ko': 'K'},
        {'fr': 'F'},
      ]);
      expect(holidays.map((h) => h.descriptionKo), [
        null,
        null,
        'Legacy text',
        '',
        'K',
        'F',
      ]);
    });

    test('malformed descriptions are rejected directly', () {
      for (final description in <Object?>[
        <String, Object?>{},
        123,
        true,
        <Object?>[],
        {'en': 1},
        {'en': null},
      ]) {
        expect(
          () => parseHolidayPayload({
            'holidays': [_described(description)],
          }),
          throwsFormatException,
          reason: '$description',
        );
      }
    });

    test('an empty description map reads as no description', () {
      final constructed = Holiday(
        name: 'X',
        date: DateTime(2028, 12, 31),
        type: HolidayType.national,
        description: const {},
      );
      final decoded = Holiday.fromJson(_described({}));
      for (final holiday in [constructed, decoded]) {
        expect(holiday.getDescription('ko'), isNull);
        expect(holiday.descriptionKo, isNull);
        expect(holiday.descriptionEn, isNull);
      }
    });

    test('a cache value of the wrong stored type falls back', () async {
      _seed({'world_holidays_kr': 42});
      final service = WorldHolidays(httpClient: _noNetwork);
      expect((await service.getHolidays('KR')).first.name, '신정');
    });
  });

  group('next holiday', () {
    test('unsorted records pick the earliest strictly later date', () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText([
          _record('Late', '2028-12-31'),
          _record('Early', '2028-03-01'),
          _record('Middle', '2028-06-01'),
          _record('Past', '2027-01-01'),
        ], _now()),
      });
      final next = await service.getNextHolidayAsync(
        'KR',
        from: DateTime(2028, 1, 1),
      );
      expect(next?.name, 'Early');
    });

    test('same date keeps the first record', () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      _seed({
        'world_holidays_kr': _cacheText([
          _record('Later', '2028-12-31'),
          _record('First of pair', '2028-06-01'),
          _record('Second of pair', '2028-06-01'),
        ], _now()),
      });
      expect(
        (await service.getNextHolidayAsync('KR', from: DateTime(2028)))?.name,
        'First of pair',
      );
    });

    test('reference equal to the holiday instant is excluded (UTC and local)',
        () {
      final holidays = [
        Holiday(
          name: 'Day',
          date: DateTime(2028, 6, 1),
          type: HolidayType.national,
        ),
        Holiday(
          name: 'Next',
          date: DateTime(2028, 6, 2),
          type: HolidayType.national,
        ),
      ];
      final localMidnight = DateTime(2028, 6, 1);
      expect(earliestHolidayAfter(holidays, localMidnight)?.name, 'Next');
      expect(
        earliestHolidayAfter(holidays, localMidnight.toUtc())?.name,
        'Next',
      );
      expect(
        earliestHolidayAfter(
          holidays,
          localMidnight.subtract(const Duration(milliseconds: 1)).toUtc(),
        )?.name,
        'Day',
      );
      expect(
        earliestHolidayAfter(holidays, DateTime(2028, 6, 1, 12))?.name,
        'Next',
      );
      expect(earliestHolidayAfter(holidays, DateTime(2028, 6, 2)), isNull);
      expect(earliestHolidayAfter(holidays, DateTime(2028, 12, 31)), isNull);
    });

    test('bundled lookup matches the previous filter-and-sort result',
        () async {
      final service = WorldHolidays(httpClient: _noNetwork);
      final references = <DateTime>[
        DateTime(2023, 12, 31, 23, 59),
        DateTime(2024, 1, 1),
        DateTime(2024, 1, 1).toUtc(),
        DateTime(2025, 6, 15, 12),
        DateTime.utc(2026, 2, 16),
        DateTime(2027, 12, 31),
        DateTime(2028, 12, 31),
        DateTime(2029, 1, 1),
      ];
      for (final code in service.getSupportedCountries()) {
        for (final reference in references) {
          final all = await service.getHolidays(code);
          final sorted = all.where((h) => h.date.isAfter(reference)).toList()
            ..sort((a, b) => a.date.compareTo(b.date));
          final next = service.getNextHoliday(code, from: reference);
          if (sorted.isEmpty) {
            expect(next, isNull, reason: '$code $reference');
            continue;
          }
          // Same date as before; among ties, the first record in data order.
          expect(next?.date, sorted.first.date, reason: '$code $reference');
          expect(
            next,
            same(all.firstWhere((h) => h.date == sorted.first.date)),
          );
        }
      }
    });
  });

  test('unsupported country returns an empty immutable list', () async {
    _seed({
      'world_holidays_xx': _cacheText([_record('X', '2028-12-31')], _now()),
    });
    final service = WorldHolidays(httpClient: _noNetwork);
    final holidays = await service.getHolidays('xx');
    expect(holidays, isEmpty);
    expect(() => holidays.clear(), throwsUnsupportedError);
    expect(await service.getNextHolidayAsync('XX'), isNull);
    expect(service.isHoliday('XX', DateTime(2028, 12, 31)), isFalse);
    final outcome = await service.updateCountryHolidays('xx');
    expect(outcome.succeeded, isFalse);
    expect(outcome.error, contains('Unsupported country code: XX'));
  });

  test('range is inclusive by calendar day and rejects reversed bounds',
      () async {
    final service = WorldHolidays(httpClient: _noNetwork);
    _seed({
      'world_holidays_kr': _cacheText([
        _record('A', '2028-12-30'),
        _record('B', '2028-12-31'),
      ], _now()),
    });
    expect(
      await service.getHolidaysInRange(
        'KR',
        DateTime(2028, 12, 30, 23),
        DateTime(2028, 12, 31, 1),
      ),
      hasLength(2),
    );
    expect(
      () => service.getHolidaysInRange(
        'KR',
        DateTime(2028, 12, 31),
        DateTime(2028, 12, 30),
      ),
      throwsArgumentError,
    );
    expect(
        await service.isHolidayAsync('KR', DateTime(2028, 12, 31, 18)), isTrue);
  });

  test('every hosted payload passes remote validation', () {
    final service = WorldHolidays(httpClient: _noNetwork);
    for (final code in service.getSupportedCountries()) {
      final text = File(
        'api/holidays/${code.toLowerCase()}.json',
      ).readAsStringSync();
      final holidays = parseHolidayPayload(
        jsonDecode(text),
        expectedCountry: code,
      );
      expect(holidays, isNotEmpty, reason: code);
    }
  });
}
