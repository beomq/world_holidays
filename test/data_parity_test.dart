import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:world_holidays/world_holidays.dart';

final _hangul = RegExp(r'[\uAC00-\uD7A3]');

DateTime _day(String value) => DateTime.parse(value);

/// Every date from [start] to [end], inclusive, as `YYYY-MM-DD`.
List<String> _days(String start, String end) {
  final last = _day(end);
  return [
    for (var day = _day(start);
        !day.isAfter(last);
        day = DateTime(day.year, day.month, day.day + 1))
      Holiday(name: '', date: day, type: HolidayType.national).dateString,
  ];
}

void _expectHolidays(
  WorldHolidays worldHolidays,
  String code,
  Iterable<String> dates, {
  required bool isHoliday,
}) {
  for (final date in dates) {
    expect(
      worldHolidays.isHoliday(code, _day(date)),
      isHoliday,
      reason: '$code $date',
    );
  }
}

String _normalized(String name) => name
    .toLowerCase()
    .replaceAll(RegExp(r"['\u2019]"), '')
    .replaceAll(
      RegExp(r'[^a-z0-9\uAC00-\uD7A3]+'),
      ' ',
    )
    .trim();

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  test('hosted metadata counts match every country payload', () {
    final index = jsonDecode(File('api/countries.json').readAsStringSync())
        as Map<String, dynamic>;
    final countries = index['countries'] as List<dynamic>;
    var aggregateCount = 0;

    for (final value in countries) {
      final country = value as Map<String, dynamic>;
      final code = country['code'] as String;
      final payload = jsonDecode(
        File('api/holidays/${code.toLowerCase()}.json').readAsStringSync(),
      ) as Map<String, dynamic>;
      final holidays = payload['holidays'] as List<dynamic>;

      expect(payload['totalHolidays'], holidays.length, reason: code);
      expect(country['totalHolidays'], holidays.length, reason: code);
      aggregateCount += holidays.length;
    }

    expect(index['totalHolidays'], aggregateCount);
  });

  test('bundled records exactly match hosted payloads', () async {
    final worldHolidays = WorldHolidays();

    for (final code in worldHolidays.getSupportedCountries()) {
      final payload = jsonDecode(
        File('api/holidays/${code.toLowerCase()}.json').readAsStringSync(),
      ) as Map<String, dynamic>;
      final hosted = (payload['holidays'] as List<dynamic>)
          .map(
            (value) => Holiday.fromJson(value as Map<String, dynamic>).toJson(),
          )
          .toList(growable: false);
      final bundled = (await worldHolidays.getHolidays(code))
          .map((holiday) => holiday.toJson())
          .toList(growable: false);

      expect(bundled, hosted, reason: code);
    }
  });

  test('South Korea includes official 2026 public holiday changes', () async {
    final worldHolidays = WorldHolidays();
    final holidays = await worldHolidays.getHolidays('KR', year: 2026);
    final namesByDate = {
      for (final holiday in holidays) holiday.dateString: holiday.name,
    };

    expect(namesByDate['2026-05-01'], 'Labor Day');
    expect(namesByDate['2026-06-03'], '지방선거');
    expect(namesByDate['2026-07-17'], 'Constitution Day');
    expect(worldHolidays.isHoliday('KR', DateTime(2026, 7, 17)), isTrue);
  });

  test('South Korea corrects 2024 and 2025 substitute holidays', () async {
    final worldHolidays = WorldHolidays();
    final holidays = await worldHolidays.getHolidays('KR');
    final namesByDate = {
      for (final holiday in holidays) holiday.dateString: holiday.name,
    };

    expect(namesByDate['2024-09-19'], isNull);
    expect(namesByDate['2025-01-27'], '임시공휴일');
    expect(namesByDate['2025-01-31'], isNull);
    expect(worldHolidays.isHoliday('KR', DateTime(2024, 9, 19)), isFalse);
    expect(worldHolidays.isHoliday('KR', DateTime(2025, 1, 27)), isTrue);
    expect(worldHolidays.isHoliday('KR', DateTime(2025, 1, 31)), isFalse);
  });

  test('South Korea lists confirmed temporary, substitute and election days',
      () async {
    final worldHolidays = WorldHolidays();
    final holidays = await worldHolidays.getHolidays('KR');
    final dates = {for (final holiday in holidays) holiday.dateString};

    expect(
      dates,
      containsAll(['2024-10-01', '2025-01-27', '2025-03-03', '2025-06-03']),
    );
    _expectHolidays(
      worldHolidays,
      'KR',
      ['2024-10-01', '2025-01-27', '2025-03-03', '2025-06-03'],
      isHoliday: true,
    );
    // Private paid leave, regional-only days and undesignated dates.
    _expectHolidays(
      worldHolidays,
      'KR',
      [
        '2024-05-01',
        '2024-09-19',
        '2025-01-31',
        '2025-05-01',
        '2026-04-03',
        '2026-05-18',
        '2026-10-01',
      ],
      isHoliday: false,
    );
  });

  test('South Korea keeps both named events on 2028-10-03', () async {
    final worldHolidays = WorldHolidays();
    final sameDay = (await worldHolidays.getHolidays('KR', year: 2028))
        .where((holiday) => holiday.dateString == '2028-10-03')
        .toList(growable: false);
    final english = sameDay
        .map((holiday) => '${holiday.name} ${holiday.description?['en']}')
        .join(' ');
    final korean =
        sameDay.map((holiday) => holiday.description?['ko'] ?? '').join(' ');

    expect(sameDay, isNotEmpty);
    expect(
        english, allOf(contains('Chuseok'), contains('National Foundation')));
    expect(korean, allOf(contains('추석'), contains('개천절')));
    expect(
      sameDay.map((holiday) => _normalized(holiday.name)).toSet(),
      hasLength(sameDay.length),
      reason: 'one official event must not repeat under another spelling',
    );
    expect(worldHolidays.isHoliday('KR', DateTime(2028, 10, 3)), isTrue);
  });

  test('China follows the State Council Spring Festival blocks', () {
    final worldHolidays = WorldHolidays();

    _expectHolidays(
      worldHolidays,
      'CN',
      [
        ..._days('2024-02-10', '2024-02-17'),
        ..._days('2026-02-15', '2026-02-23')
      ],
      isHoliday: true,
    );
    // Calculated January blocks and compensatory working days.
    _expectHolidays(
      worldHolidays,
      'CN',
      [
        ..._days('2024-01-28', '2024-02-04'),
        ..._days('2026-01-09', '2026-01-17'),
        '2024-02-18',
        '2026-02-14',
        '2026-02-28',
      ],
      isHoliday: false,
    );
  });

  test('United States keeps both the actual and the observed federal day',
      () async {
    final worldHolidays = WorldHolidays();
    final holidays = await worldHolidays.getHolidays('US', year: 2026);
    final namesByDate = {
      for (final holiday in holidays) holiday.dateString: holiday.name,
    };

    expect(namesByDate['2026-07-04'], contains('Independence Day'));
    expect(namesByDate['2026-07-03'], contains('Independence Day'));
    _expectHolidays(
      worldHolidays,
      'US',
      ['2026-07-03', '2026-07-04'],
      isHoliday: true,
    );
    // Executive-order closures and mourning days are not 5 U.S.C. 6103 days.
    _expectHolidays(
      worldHolidays,
      'US',
      ['2024-12-24', '2025-01-09', '2025-12-24', '2025-12-26', '2026-12-24'],
      isHoliday: false,
    );
  });

  test('Brazil lists national feriados and excludes optional days', () {
    final worldHolidays = WorldHolidays();

    _expectHolidays(
      worldHolidays,
      'BR',
      ['2024-11-20', '2026-04-03', '2026-04-21', '2026-11-20'],
      isHoliday: true,
    );
    // Ponto facultativo: Carnival, Ash Wednesday, Corpus Christi, civil
    // servants' day and the eves of Christmas and New Year.
    _expectHolidays(
      worldHolidays,
      'BR',
      [
        ..._days('2024-02-12', '2024-02-14'),
        '2024-05-30',
        '2024-10-28',
        '2024-12-24',
        '2024-12-31',
        ..._days('2026-02-16', '2026-02-18'),
        '2026-06-04',
        '2026-10-28',
        '2026-12-24',
        '2026-12-31',
      ],
      isHoliday: false,
    );
  });

  test('Korean descriptions are real Korean labels', () async {
    final worldHolidays = WorldHolidays();

    for (final code in ['KR', 'CN', 'US', 'BR']) {
      for (final holiday in await worldHolidays.getHolidays(code)) {
        final description = holiday.description;
        final reason = '$code ${holiday.dateString} ${holiday.name}';
        expect(description, isNotNull, reason: reason);
        final ko = description!['ko'];
        final en = description['en'];
        expect(en, isNotNull, reason: reason);
        expect(ko, isNotNull, reason: reason);
        expect(ko, matches(_hangul), reason: reason);
        expect(ko, isNot(en), reason: reason);
      }
    }
  });

  test('bundled nested descriptions cannot be modified', () async {
    final worldHolidays = WorldHolidays();
    final holidays = await worldHolidays.getHolidays('KR');
    final first = holidays.first;
    final description = first.description!;
    final before = Map<String, String>.of(description);

    expect(() => holidays.clear(), throwsUnsupportedError);
    expect(() => description['en'] = 'tampered', throwsUnsupportedError);
    expect(() => description.remove('ko'), throwsUnsupportedError);
    expect(() => description.clear(), throwsUnsupportedError);

    final again = (await WorldHolidays().getHolidays('KR')).first;
    expect(again.description, before);
    expect(again.toJson(), first.toJson());
  });
}
