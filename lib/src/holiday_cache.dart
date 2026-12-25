// Internal helpers for WorldHolidays. Not exported by the package library.
import 'dart:convert';

import 'package:flutter/foundation.dart';

import 'models/holiday.dart';

/// Cache duration: seven days.
const int holidayCacheExpiryMs = 7 * 24 * 60 * 60 * 1000;

/// Whether a cache saved at [savedAtMs] is still usable at [nowMs].
///
/// Exactly seven days old is still fresh; one millisecond more is expired.
/// A save time later than [nowMs] (the clock was set back) is also expired.
bool isHolidayCacheFresh(int savedAtMs, int nowMs) =>
    savedAtMs <= nowMs && nowMs - savedAtMs <= holidayCacheExpiryMs;

/// Parses a holiday payload (hosted API response or cache record).
///
/// Throws [FormatException] unless every record is a valid holiday with a real
/// calendar date. Metadata is optional, as in legacy payloads; when present,
/// `country` must equal [expectedCountry] and `totalHolidays` must equal the
/// number of records.
List<Holiday> parseHolidayPayload(Object? decoded, {String? expectedCountry}) {
  if (decoded is! Map<String, dynamic>) {
    throw const FormatException('Holiday payload is not a JSON object');
  }
  final country = decoded['country'];
  if (expectedCountry != null &&
      country != null &&
      country.toString().toUpperCase() != expectedCountry) {
    throw FormatException(
      'Country mismatch: expected $expectedCountry, got $country',
    );
  }
  final records = decoded['holidays'];
  if (records is! List || records.isEmpty) {
    throw const FormatException('Holiday payload has no holiday list');
  }
  final total = decoded['totalHolidays'];
  if (total != null && total != records.length) {
    throw FormatException(
      'totalHolidays $total does not match ${records.length} records',
    );
  }
  final holidays = <Holiday>[];
  for (final record in records) {
    if (record is! Map<String, dynamic>) {
      throw const FormatException('Holiday record is not a JSON object');
    }
    final date = record['date'];
    if (date is! String) {
      throw FormatException('Invalid holiday date: $date');
    }
    _checkDescription(record['description']);
    final holiday = Holiday.fromJson(record);
    // Only plain YYYY-MM-DD dates round-trip. This rejects times, other
    // formats and dates DateTime.parse rolls over (2028-02-30 -> March 1).
    if (holiday.dateString != date) {
      throw FormatException('Invalid holiday date: $date');
    }
    holidays.add(holiday);
  }
  return List.unmodifiable(holidays);
}

/// Accepts an absent or null description, a legacy string (empty included)
/// or a nonempty map of strings. Anything else would be dropped or cached as
/// a description that cannot be read, so it is rejected.
void _checkDescription(Object? description) {
  if (description == null || description is String) return;
  if (description is Map &&
      description.isNotEmpty &&
      description.values.every((value) => value is String)) {
    return;
  }
  throw FormatException('Invalid holiday description: $description');
}

/// One parsed cache record, reused while the stored text is unchanged.
class HolidayCacheEntry {
  /// The exact stored text this entry was parsed from.
  final String raw;

  /// Save time in milliseconds since epoch, or null for unusable records.
  final int? savedAtMs;

  /// Immutable holidays, empty for unusable records.
  final List<Holiday> holidays;

  HolidayCacheEntry._(this.raw, this.savedAtMs, this.holidays);

  /// Creates an entry for text this process just wrote.
  HolidayCacheEntry.written(this.raw, int this.savedAtMs, this.holidays);

  /// Decodes [raw]. Corrupt records become an unusable entry, so the same
  /// broken text is not decoded again.
  factory HolidayCacheEntry.decode(String raw) {
    try {
      final decoded = json.decode(raw);
      final savedAt = (decoded as Map<String, dynamic>)['timestamp'] as int;
      return HolidayCacheEntry._(raw, savedAt, parseHolidayPayload(decoded));
    } catch (error) {
      debugPrint('Failed to read cached holidays: $error');
      return HolidayCacheEntry._(raw, null, const []);
    }
  }

  /// Holidays usable at [nowMs], or an empty list when unusable or expired.
  List<Holiday> holidaysAt(int nowMs) {
    final savedAt = savedAtMs;
    if (savedAt == null || !isHolidayCacheFresh(savedAt, nowMs)) {
      return const [];
    }
    return holidays;
  }
}

/// Picks the earliest holiday strictly after [reference] in one pass.
///
/// Input order is not assumed; among equal times the first record wins.
Holiday? earliestHolidayAfter(List<Holiday> holidays, DateTime reference) {
  Holiday? next;
  for (final holiday in holidays) {
    if (holiday.date.isAfter(reference) &&
        (next == null || holiday.date.isBefore(next.date))) {
      next = holiday;
    }
  }
  return next;
}
