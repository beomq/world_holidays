import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'dart:async';

import 'package:shared_preferences/shared_preferences.dart';
import 'package:shared_preferences_platform_interface/shared_preferences_platform_interface.dart';
import 'package:shared_preferences_platform_interface/types.dart';
import 'package:world_holidays/world_holidays.dart';
import 'package:world_holidays_example/main.dart';

/// Preferences store whose reads stay pending until [gate] completes, so a
/// test can unmount the screen while `getHolidays()` is still in flight.
class _GatedPreferencesStore extends InMemorySharedPreferencesStore {
  _GatedPreferencesStore() : super.empty();

  final Completer<void> gate = Completer<void>();

  @override
  Future<Map<String, Object>> getAll() async {
    await gate.future;
    return super.getAll();
  }

  @override
  Future<Map<String, Object>> getAllWithParameters(
    GetAllParameters parameters,
  ) async {
    await gate.future;
    return super.getAllWithParameters(parameters);
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('HolidayScreen', () {
    testWidgets('should render bundled holidays and controls', (tester) async {
      await tester.pumpWidget(const MyApp());
      expect(find.text('Loading holidays...'), findsOneWidget);

      await tester.pumpAndSettle();

      expect(find.text('🌍 World Holidays'), findsOneWidget);
      expect(find.text('Country: '), findsOneWidget);
      expect(find.text('Year: '), findsOneWidget);
      expect(find.text('🇰🇷 South Korea'), findsOneWidget);
      expect(find.text('All years'), findsOneWidget);
      expect(find.byType(ListView), findsOneWidget);
      expect(find.byType(Card), findsWidgets);
      expect(find.text('Loading holidays...'), findsNothing);
      expect(find.text('No holidays found'), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('should not call setState after unmount during initial load', (
      tester,
    ) async {
      final store = _GatedPreferencesStore();
      SharedPreferencesStorePlatform.instance = store;
      SharedPreferences.resetStatic();

      await tester.pumpWidget(const MyApp());
      await tester.pump();
      expect(find.text('Loading holidays...'), findsOneWidget);

      // Unmount while getHolidays() is still waiting on preferences, then
      // let the load finish against the disposed state.
      await tester.pumpWidget(const SizedBox.shrink());
      expect(find.byType(HolidayScreen), findsNothing);
      store.gate.complete();
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
    });

    testWidgets('should show a successful refresh without re-reading cache', (
      tester,
    ) async {
      final service = _ControlledService();
      addTearDown(service.dispose);
      await _pumpScreen(tester, service);
      await _finishLoad(tester, service, 'KR', 'Cached KR Day');

      await tester.tap(find.byTooltip('Update holidays'));
      await tester.pump();
      expect(service.updateCalls, ['KR']);
      expect(find.text('Loading holidays...'), findsOneWidget);
      expect(
        tester
            .widget<IconButton>(find.widgetWithIcon(IconButton, Icons.refresh))
            .onPressed,
        isNull,
      );

      // The fake never writes a cache, so a screen that reloads from the
      // cache after success would show the cached list again.
      service.update('KR').complete(_remote('KR', 'Fresh KR Day'));
      await tester.pumpAndSettle();

      expect(find.text('Fresh KR Day'), findsOneWidget);
      expect(find.text('Cached KR Day'), findsNothing);
      expect(find.text('Loading holidays...'), findsNothing);
      expect(find.text('✅ Holidays updated successfully!'), findsOneWidget);
      expect(find.textContaining('Refresh failed'), findsNothing);
      expect(find.textContaining('Using bundled data'), findsNothing);
      expect(service.loadCalls, ['KR'], reason: 'no reload after success');
      _expectNextHoliday(service, 'KR');
      expect(tester.takeException(), isNull);
    });

    testWidgets('should keep visible data when the refresh falls back', (
      tester,
    ) async {
      final service = _ControlledService();
      addTearDown(service.dispose);
      await _pumpScreen(tester, service);
      await _finishLoad(tester, service, 'KR', 'Cached KR Day');

      await tester.tap(find.byTooltip('Update holidays'));
      await tester.pump();
      service
          .update('KR')
          .complete(
            CountryUpdateOutcome(
              countryCode: 'KR',
              source: HolidayDataSource.bundled,
              holidays: [_holiday('Bundled KR Day')],
              error: 'offline',
            ),
          );
      await tester.pumpAndSettle();

      expect(find.text('Cached KR Day'), findsOneWidget);
      expect(find.text('Bundled KR Day'), findsNothing);
      expect(find.textContaining('Using bundled data'), findsNothing);
      expect(
        find.text('⚠️ Refresh failed. Keeping current holidays: offline'),
        findsOneWidget,
      );
      expect(find.textContaining('updated successfully'), findsNothing);
      expect(find.text('Loading holidays...'), findsNothing);
      _expectNextHoliday(service, 'KR');
      expect(tester.takeException(), isNull);
    });

    testWidgets('should not call setState after unmount during refresh', (
      tester,
    ) async {
      final service = _ControlledService();
      addTearDown(service.dispose);
      await _pumpScreen(tester, service);
      await _finishLoad(tester, service, 'KR', 'Cached KR Day');

      await tester.tap(find.byTooltip('Update holidays'));
      await tester.pump();
      expect(service.updateCalls, ['KR']);

      // Unmount while the update is pending, then finish it.
      await tester.pumpWidget(const SizedBox.shrink());
      expect(find.byType(HolidayScreen), findsNothing);
      service.update('KR').complete(_remote('KR', 'Fresh KR Day'));
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(service.disposeCalls, 0, reason: 'injected service is not owned');
    });

    testWidgets('should ignore a late refresh after switching KR to US', (
      tester,
    ) async {
      final service = _ControlledService();
      addTearDown(service.dispose);
      await _pumpScreen(tester, service);
      await _finishLoad(tester, service, 'KR', 'Cached KR Day');
      _expectNextHoliday(service, 'KR');

      await tester.tap(find.byTooltip('Update holidays'));
      await tester.pump();

      await tester.tap(find.text('🇰🇷 South Korea'));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.text('🇺🇸 United States').last);
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect(service.loadCalls, ['KR', 'US']);
      _expectNextHoliday(service, 'US');

      // The old KR response lands while the US load is still pending: it
      // must neither show KR data nor end the US loading state.
      service.update('KR').complete(_remote('KR', 'Fresh KR Day'));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('Loading holidays...'), findsOneWidget);
      expect(find.text('Fresh KR Day'), findsNothing);
      expect(find.byType(SnackBar), findsNothing);
      expect(find.textContaining('updated successfully'), findsNothing);
      _expectNextHoliday(service, 'US');

      service.load('US').complete([_holiday('US Day')]);
      await tester.pumpAndSettle();

      expect(find.text('🇺🇸 United States'), findsOneWidget);
      expect(find.text('US Day'), findsOneWidget);
      expect(find.text('Fresh KR Day'), findsNothing);
      expect(find.text('Cached KR Day'), findsNothing);
      expect(find.textContaining('updated successfully'), findsNothing);
      _expectNextHoliday(service, 'US');

      // Refresh now targets the new selection.
      await tester.tap(find.byTooltip('Update holidays'));
      await tester.pump();
      expect(service.updateCalls, ['KR', 'US']);
      service.update('US').complete(_remote('US', 'Fresh US Day'));
      await tester.pumpAndSettle();
      expect(find.text('Fresh US Day'), findsOneWidget);
      expect(find.text('Fresh KR Day'), findsNothing);
      _expectNextHoliday(service, 'US');
      expect(tester.takeException(), isNull);
    });

    testWidgets('should ignore a late refresh after the US load finished', (
      tester,
    ) async {
      final service = _ControlledService();
      addTearDown(service.dispose);
      await _pumpScreen(tester, service);
      await _finishLoad(tester, service, 'KR', 'Cached KR Day');

      await tester.tap(find.byTooltip('Update holidays'));
      await tester.pump();
      await tester.tap(find.text('🇰🇷 South Korea'));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.text('🇺🇸 United States').last);
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      service.load('US').complete([_holiday('US Day')]);
      await tester.pumpAndSettle();
      expect(find.text('US Day'), findsOneWidget);

      service.update('KR').complete(_remote('KR', 'Fresh KR Day'));
      await tester.pumpAndSettle();

      expect(find.text('US Day'), findsOneWidget);
      expect(find.text('Fresh KR Day'), findsNothing);
      expect(find.byType(SnackBar), findsNothing);
      expect(find.textContaining('updated successfully'), findsNothing);
      _expectNextHoliday(service, 'US');
      expect(tester.takeException(), isNull);
    });
  });
}

/// Pumps the screen with an injected service and leaves the first load
/// pending.
Future<void> _pumpScreen(WidgetTester tester, _ControlledService service) {
  return tester.pumpWidget(MaterialApp(home: HolidayScreen(service: service)));
}

Future<void> _finishLoad(
  WidgetTester tester,
  _ControlledService service,
  String countryCode,
  String holidayName,
) async {
  expect(find.text('Loading holidays...'), findsOneWidget);
  service.load(countryCode).complete([_holiday(holidayName)]);
  await tester.pumpAndSettle();
  expect(find.text(holidayName), findsOneWidget);
}

/// The next-holiday card must show the bundled next holiday of
/// [countryCode].
void _expectNextHoliday(_ControlledService service, String countryCode) {
  final expected = service.getNextHoliday(countryCode)!;
  expect(
    find.text('${expected.name}\n${expected.dateString}'),
    findsOneWidget,
    reason: 'next holiday should belong to $countryCode',
  );
}

Holiday _holiday(String name) =>
    Holiday(name: name, date: DateTime(2027, 3, 1), type: HolidayType.national);

CountryUpdateOutcome _remote(String countryCode, String name) =>
    CountryUpdateOutcome(
      countryCode: countryCode,
      source: HolidayDataSource.remote,
      holidays: [_holiday(name)],
    );

/// Service whose loads and updates finish only when the test completes them.
/// It never touches the network or the cache.
class _ControlledService extends WorldHolidays {
  final List<String> loadCalls = [];
  final List<String> updateCalls = [];
  int disposeCalls = 0;
  final Map<String, Completer<List<Holiday>>> _loads = {};
  final Map<String, Completer<CountryUpdateOutcome>> _updates = {};

  Completer<List<Holiday>> load(String countryCode) => _loads[countryCode]!;

  Completer<CountryUpdateOutcome> update(String countryCode) =>
      _updates[countryCode]!;

  @override
  Future<List<Holiday>> getHolidays(String countryCode, {int? year}) {
    loadCalls.add(countryCode);
    return (_loads[countryCode] = Completer<List<Holiday>>()).future;
  }

  @override
  Future<CountryUpdateOutcome> updateCountryHolidays(String countryCode) {
    updateCalls.add(countryCode);
    return (_updates[countryCode] = Completer<CountryUpdateOutcome>()).future;
  }

  @override
  void dispose() {
    disposeCalls++;
    super.dispose();
  }
}
