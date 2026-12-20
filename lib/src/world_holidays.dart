import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'generated/holiday_data.g.dart';
import 'holiday_cache.dart';
import 'models/holiday.dart';
import 'models/update_outcome.dart';

/// Accesses bundled, cached, and hosted world holiday data.
class WorldHolidays {
  /// GitHub Pages API base URL.
  static const String _baseUrl = 'https://beomq.github.io/world_holidays/api';

  /// Cache key prefix for SharedPreferences.
  static const String _cachePrefix = 'world_holidays_';

  /// Maximum concurrent requests in one [updateAllHolidays] call.
  static const int _maxConcurrentUpdates = 4;

  /// Parsed cache records per country, shared by every instance in this
  /// isolate. Each entry is reused only while SharedPreferences still holds
  /// the exact text it was parsed from.
  static final Map<String, HolidayCacheEntry> _parsedCache = {};

  /// Immutable views of the bundled data.
  static final Map<String, List<Holiday>> _bundledViews = {};

  final http.Client _httpClient;
  final bool _ownsHttpClient;

  /// Creates a service with an optional HTTP client for deterministic testing.
  WorldHolidays({http.Client? httpClient})
      : _httpClient = httpClient ?? http.Client(),
        _ownsHttpClient = httpClient == null;

  /// Releases the HTTP client owned by this service instance.
  void dispose() {
    if (_ownsHttpClient) {
      _httpClient.close();
    }
  }

  /// Get holidays for a specific country
  ///
  /// [countryCode] - Country code ('KR', 'US', 'JP', 'CN', 'VN', 'MY', 'TH', 'CA', 'BR', 'TW')
  /// [year] - Optional year filter (2024-2028)
  ///
  /// Returns cached data if available, otherwise returns local fallback data
  Future<List<Holiday>> getHolidays(String countryCode, {int? year}) async {
    final code = countryCode.toUpperCase();
    if (!bundledHolidayData.containsKey(code)) return const [];

    // Try to get cached data first
    final cachedHolidays = await _getCachedHolidays(code);
    if (cachedHolidays.isNotEmpty) {
      return _filterByYear(cachedHolidays, year);
    }

    // Fallback to local data, built only on a cache miss
    return _filterByYear(_getLocalHolidays(code), year);
  }

  /// Update holiday data from online source
  ///
  /// [countryCode] - Optional specific country to update
  ///
  /// Downloads latest holiday data and caches it locally.
  /// Falls back to local data if network request fails.
  Future<List<Holiday>> updateHolidays({String? countryCode}) async {
    if (countryCode != null) {
      return (await updateCountryHolidays(countryCode)).holidays;
    }
    return (await updateAllHolidays()).holidays;
  }

  /// Updates one country and reports its actual source.
  Future<CountryUpdateOutcome> updateCountryHolidays(String countryCode) async {
    final normalizedCode = countryCode.toUpperCase();

    if (!bundledHolidayData.containsKey(normalizedCode)) {
      return CountryUpdateOutcome(
        countryCode: normalizedCode,
        source: HolidayDataSource.bundled,
        holidays: const [],
        error: 'Unsupported country code: $normalizedCode',
      );
    }

    try {
      final holidays = await _updateSingleCountry(normalizedCode);
      return CountryUpdateOutcome(
        countryCode: normalizedCode,
        source: HolidayDataSource.remote,
        holidays: holidays,
      );
    } catch (error) {
      debugPrint('Update failed for $normalizedCode: $error');
      return CountryUpdateOutcome(
        countryCode: normalizedCode,
        source: HolidayDataSource.bundled,
        holidays: _getLocalHolidays(normalizedCode),
        error: error.toString(),
      );
    }
  }

  /// Attempts every supported country and reports partial failures.
  ///
  /// Up to four requests run at once. Requests start in supported-country
  /// order and results keep that order regardless of completion order.
  Future<BulkUpdateOutcome> updateAllHolidays() async {
    final countries = getSupportedCountries();
    final results = List<CountryUpdateOutcome?>.filled(countries.length, null);
    var nextIndex = 0;

    Future<void> worker() async {
      while (nextIndex < countries.length) {
        final index = nextIndex++;
        results[index] = await updateCountryHolidays(countries[index]);
      }
    }

    final workerCount = countries.length < _maxConcurrentUpdates
        ? countries.length
        : _maxConcurrentUpdates;
    await Future.wait([for (var i = 0; i < workerCount; i++) worker()]);
    return BulkUpdateOutcome(results.cast<CountryUpdateOutcome>());
  }

  /// Cache-aware asynchronous holiday check.
  Future<bool> isHolidayAsync(String countryCode, DateTime date) async {
    final holidays = await getHolidays(countryCode);
    return holidays.any((holiday) => holiday.isOnDate(date));
  }

  /// Cache-aware asynchronous current-day check.
  Future<bool> isTodayHolidayAsync(String countryCode) {
    return isHolidayAsync(countryCode, DateTime.now());
  }

  /// Cache-aware asynchronous next-holiday lookup.
  Future<Holiday?> getNextHolidayAsync(
    String countryCode, {
    DateTime? from,
  }) async {
    final referenceDate = from ?? DateTime.now();
    return earliestHolidayAfter(await getHolidays(countryCode), referenceDate);
  }

  /// Cache-aware inclusive date-range query.
  Future<List<Holiday>> getHolidaysInRange(
    String countryCode,
    DateTime start,
    DateTime end,
  ) async {
    final startDate = DateTime(start.year, start.month, start.day);
    final endDate = DateTime(end.year, end.month, end.day);
    if (endDate.isBefore(startDate)) {
      throw ArgumentError.value(end, 'end', 'Must be on or after start');
    }
    final holidays = await getHolidays(countryCode);
    return List.unmodifiable(
      holidays.where(
        (holiday) =>
            !holiday.date.isBefore(startDate) && !holiday.date.isAfter(endDate),
      ),
    );
  }

  /// Check if a specific date is a holiday
  ///
  /// [countryCode] - Country code to check
  /// [date] - Date to check
  bool isHoliday(String countryCode, DateTime date) {
    final holidays = _getLocalHolidays(countryCode);
    return holidays.any((holiday) => holiday.isOnDate(date));
  }

  /// Check if today is a holiday in the specified country
  bool isTodayHoliday(String countryCode) {
    return isHoliday(countryCode, DateTime.now());
  }

  /// Get the next upcoming holiday
  ///
  /// [countryCode] - Country code
  /// [from] - Optional reference date (defaults to now)
  Holiday? getNextHoliday(String countryCode, {DateTime? from}) {
    final referenceDate = from ?? DateTime.now();
    return earliestHolidayAfter(_getLocalHolidays(countryCode), referenceDate);
  }

  /// Get list of supported country codes
  List<String> getSupportedCountries() {
    return List.unmodifiable(bundledHolidayData.keys);
  }

  /// Get supported years
  List<int> getSupportedYears() {
    return List.unmodifiable(bundledSupportedYears);
  }

  /// Update a single country's holiday data
  Future<List<Holiday>> _updateSingleCountry(String countryCode) async {
    final url = '$_baseUrl/holidays/${countryCode.toLowerCase()}.json';

    // A plain GET: no Content-Type, so browsers send no CORS preflight.
    final response = await _httpClient.get(Uri.parse(url), headers: const {
      'Accept': 'application/json',
    }).timeout(const Duration(seconds: 10));

    if (response.statusCode != 200) {
      throw Exception(
        'Failed to update holidays for $countryCode: ${response.statusCode}',
      );
    }

    // Validate everything before touching the cache.
    final holidays = parseHolidayPayload(
      json.decode(utf8.decode(response.bodyBytes)),
      expectedCountry: countryCode,
    );
    await _cacheHolidays(countryCode, holidays);
    return holidays;
  }

  /// Immutable bundled holidays, or an empty list for unsupported codes.
  List<Holiday> _getLocalHolidays(String countryCode) {
    final code = countryCode.toUpperCase();
    final bundled = bundledHolidayData[code];
    if (bundled == null) return const [];
    return _bundledViews.putIfAbsent(code, () => List.unmodifiable(bundled));
  }

  /// Filter already immutable holidays by year
  List<Holiday> _filterByYear(List<Holiday> holidays, int? year) {
    if (year == null) return holidays;
    return List.unmodifiable(holidays.where((holiday) => holiday.year == year));
  }

  static String _cacheKey(String countryCode) =>
      '$_cachePrefix${countryCode.toLowerCase()}';

  /// Cache holidays to local storage
  Future<void> _cacheHolidays(
    String countryCode,
    List<Holiday> holidays,
  ) async {
    final cacheKey = _cacheKey(countryCode);
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedAt = DateTime.now().millisecondsSinceEpoch;
      final raw = json.encode({
        'holidays': holidays.map((h) => h.toJson()).toList(),
        'timestamp': savedAt,
      });

      if (await prefs.setString(cacheKey, raw)) {
        _parsedCache[cacheKey] =
            HolidayCacheEntry.written(raw, savedAt, holidays);
      } else {
        // Not persisted: later reads decode whatever SharedPreferences holds.
        _parsedCache.remove(cacheKey);
        debugPrint('Failed to cache holidays: write for $cacheKey not saved');
      }
    } catch (e) {
      _parsedCache.remove(cacheKey);
      debugPrint('Failed to cache holidays: $e');
    }
  }

  /// Get cached holidays from local storage, decoding only changed records.
  Future<List<Holiday>> _getCachedHolidays(String countryCode) async {
    final cacheKey = _cacheKey(countryCode);
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString(cacheKey);
      if (raw == null) {
        _parsedCache.remove(cacheKey);
        return const [];
      }

      var entry = _parsedCache[cacheKey];
      if (entry == null || entry.raw != raw) {
        entry = HolidayCacheEntry.decode(raw);
        _parsedCache[cacheKey] = entry;
      }
      return entry.holidaysAt(DateTime.now().millisecondsSinceEpoch);
    } catch (e) {
      debugPrint('Failed to get cached holidays: $e');
      return const [];
    }
  }

  /// Clear all cached data
  Future<void> clearCache() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final keys = prefs.getKeys().where((key) => key.startsWith(_cachePrefix));

      for (final key in keys.toList()) {
        _parsedCache.remove(key);
        await prefs.remove(key);
      }
    } catch (e) {
      debugPrint('Failed to clear cache: $e');
    }
  }
}
