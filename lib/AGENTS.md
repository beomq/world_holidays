# LIBRARY KNOWLEDGE BASE

## OVERVIEW

Scope: published Dart code under `lib/`.

`world_holidays.dart` is the consumer entry point.
`src/world_holidays.dart` owns the service and embedded holiday records.
`src/models/` defines every exported value type and wire conversion.

The service has two data paths. Remote payloads populate preferences for later
`getHolidays` calls. Synchronous date queries always inspect embedded records.

## WHERE TO LOOK

* Package exports and top level usage docs: `world_holidays.dart`.
* Public methods, cache code, remote fetches: `src/world_holidays.dart`, near the file end.
* Embedded fallback records: `_localHolidays` in `src/world_holidays.dart`.
* Holiday JSON, date helpers, description fallback: `src/models/holiday.dart`.
* Wire values and unknown type fallback: `src/models/holiday_type.dart`.
* Country metadata JSON and identity: `src/models/country_info.dart`.

## CONVENTIONS

* Treat the barrel export list as the package API boundary.
* Add a public model only when consumers need it, then export it explicitly.
* Keep implementation helpers private inside `src/`.
* Normalize country lookup to uppercase and cache keys or URL filenames to lowercase.
* Preserve `getHolidays` precedence: fresh nonempty cache, then embedded data, then year filter.
* Keep cache envelopes shaped as `holidays` plus millisecond `timestamp`.
* Expired or malformed cache entries read as misses. They aren't removed during lookup.
* Cache writes are best effort. A storage failure mustn't discard a successful download.
* A country update returns the fetched list and caches the whole payload.
* An all country update runs through supported embedded country keys in order.
* Network failure returns embedded data for the requested country. With no country, fallback is KR.
* `isHoliday`, `isTodayHoliday`, and `getNextHoliday` don't consult remote or cached data.
* `getNextHoliday` means strictly after the reference instant, not on or after its calendar date.
* Serialize holiday dates as date only, `YYYY-MM-DD`.
* Serialize holiday types through `HolidayType.value`, using uppercase wire tokens.
* Accept legacy string descriptions as English. Keep map descriptions multilingual.
* Preserve description lookup order: requested language, English, first available value.
* Unknown holiday type strings currently decode as `national`; changing that is breaking behavior.
* `Holiday` equality ignores description. `CountryInfo` equality uses only country code.

## ANTI-PATTERNS

* Don't import `src/` from consumer examples or tests that claim public API coverage.
* Don't export a helper accidentally while reorganizing the barrel.
* Don't make a cache refresh alter synchronous date checks without an explicit API redesign.
* Don't replace embedded records with remote only behavior; failure fallback depends on them.
* Don't filter remote records before caching. Year filtering belongs at read time.
* Don't change JSON keys, enum tokens, date shape, or legacy description parsing casually.
* Don't add model fields to equality or hash code without checking collection behavior.
* Don't claim `updateHolidays()` falls back to every country after a partial all country failure.
* Don't return mutable internal map entries through new APIs; embedded lists are shared state.
