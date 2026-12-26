<img src="https://raw.githubusercontent.com/beomq/world_holidays/main/logo.png" alt="World Holidays logo" width="96">

# World Holidays

**English** · [한국어](README.ko.md)

Public holiday data for Flutter apps. Lookups work offline from data bundled
in the package, and your app decides if and when to download newer data from a
static JSON API.

[pub.dev](https://pub.dev/packages/world_holidays) ·
[Live calendar](https://beomq.github.io/world_holidays/) ·
[JSON API](https://beomq.github.io/world_holidays/api/countries.json) ·
[Changelog](https://pub.dev/packages/world_holidays/changelog) ·
[Report a wrong date](https://github.com/beomq/world_holidays/issues/new?template=holiday-correction.yml)

- **10 countries** (2024–2028 in 2.1.2 and 2.2.0) — South Korea, United States, Japan, China,
  Vietnam, Malaysia, Thailand, Canada, Brazil and Taiwan.
- **Offline first:** every supported date ships inside the package. No API key,
  account or backend.
- **Updates on your terms:** the package never downloads in the background.
  Nothing is fetched until you call an update method.
- **English and Korean descriptions:** the 2.2.0 bundle includes a Korean
  description for every record, including holidays outside Korea.

## Install

```bash
flutter pub add world_holidays
```

| You are | Flutter | Notes |
| --- | --- | --- |
| Using the package in an app | Any SDK allowed by the package's `environment` constraint on [pub.dev](https://pub.dev/packages/world_holidays) | No FVM, Python or data tooling needed. |
| Running the [example app](example/lib/main.dart) | 3.47 or later | The example uses Dart ^3.13.0 and the standalone `material_ui` package. |
| Contributing to this repository | 3.50.3, pinned in `.fvmrc` | See [Contributing](#contributing). |

## Quick start

```dart
import 'package:flutter/foundation.dart';
import 'package:world_holidays/world_holidays.dart';

void main() {
  final holidays = WorldHolidays();
  try {
    // Temporary public holiday in South Korea.
    debugPrint('${holidays.isHoliday('KR', DateTime(2025, 1, 27))}');
    // An ordinary Friday.
    debugPrint('${holidays.isHoliday('KR', DateTime(2025, 1, 31))}');
    // First holiday after September 30, 2025.
    final next = holidays.getNextHoliday('KR', from: DateTime(2025, 9, 30));
    debugPrint(next?.dateString);
  } finally {
    holidays.dispose();
  }
}
```

Output with the data bundled in 2.2.0:

```text
true
false
2025-10-03
```

Synchronous lookups read only the data bundled in the version you installed,
so they give the same answer online, offline and after any download.

## Choose an API

| You need to | Call | Reads | Network |
| --- | --- | --- | --- |
| Check a date synchronously, for example in `build()` or a form validator | `isHoliday`, `isTodayHoliday`, `getNextHoliday` | Bundled data only | Never |
| Show a list or calendar | `await getHolidays(code, year: y)` | A stored download up to seven days old, otherwise the bundle | Never |
| Answer one question, taking a recent download into account | `isHolidayAsync`, `isTodayHolidayAsync`, `getNextHolidayAsync`, `getHolidaysInRange` | Same as `getHolidays` | Never |
| Download newer data for one or all countries | `updateCountryHolidays(code)`, `updateAllHolidays()` | The hosted JSON | One GET per country, 10-second timeout |

After a successful refresh, pass `outcome.holidays` to every screen that needs
the downloaded list. Synchronous methods always use the bundle. Asynchronous
methods can still read an older list if the cache write failed.

## Refresh hosted data

`updateCountryHolidays` returns a `CountryUpdateOutcome` instead of throwing
when the request fails, times out or returns something it cannot parse.
`succeeded` means the hosted response was downloaded and parsed, and
`holidays` holds that response. Otherwise `error` says why and `holidays` holds
the bundled data, or an empty list for an unsupported country code. Keep what
the user already sees on failure: an earlier download can be newer than the
bundle.

```dart
import 'package:flutter/foundation.dart';
import 'package:world_holidays/world_holidays.dart';

/// Returns the hosted list on success, otherwise [current] unchanged.
Future<List<Holiday>> refreshHolidays(
  WorldHolidays worldHolidays,
  String countryCode,
  List<Holiday> current,
) async {
  final outcome = await worldHolidays.updateCountryHolidays(countryCode);
  if (outcome.succeeded) return outcome.holidays;
  debugPrint('Holiday refresh failed: ${outcome.error}');
  return current;
}
```

For a complete screen that shows local data first, refreshes on request,
ignores results that arrive after the selection changed and disposes the
service, see [`example/lib/main.dart`](example/lib/main.dart).

The hosted files are static JSON. Consider refreshing at cold
start or on resume at most once a day. Store the last attempt in your app
settings and offer manual refresh if needed. Avoid requests per date or
calendar cell.

### Installed, repository and served data

Three copies of the data can differ at any moment:

- **Installed release:** the data bundled in the package version your app
  depends on. Synchronous lookups always use it.
- **Repository:** the data files on GitHub, which can hold corrections that
  are not in any release yet.
- **Served response:** whatever the hosted JSON returns when your app calls
  `updateCountryHolidays`. The hosted JSON is deployed separately from the
  package, so it may match the installed release, the repository or neither.
  Check the update outcome for the dates actually applied.

An older app can receive a correction once the hosted response includes it.
For fully offline use, upgrade to a package release that bundles the correction.

### Cache behavior

- After a successful download the package tries to save the list in
  SharedPreferences under `world_holidays_<lowercase code>`. The write is best
  effort. Even if it fails, `succeeded` stays `true`. Use `outcome.holidays`
  immediately. After a restart, for example, the previous list may still be
  on disk.
- `getHolidays` and the asynchronous helpers prefer a readable cache for up to
  seven days, even if an older server response predates a newer bundle.
  They use the bundle after expiry or if the cache is unreadable. A cache
  saved later than the current device time counts as expired. Expiry
  never triggers a download.
- To use a new bundle right after upgrading, await `clearCache()`. It tries
  to remove all countries. If removal fails, the old cache can still take
  priority until it expires or is replaced.
- On Flutter web, the `Content-Type` header in 2.1.2 can trigger a CORS
  preflight. Version 2.2.0 sets only `Accept` on the GET. Check
  `succeeded` before using the response in either version.

## Calendars, ranges and languages

More than one holiday can fall on the same date. Group by date instead of
building a one-value map, which silently keeps only the last record:

```dart
import 'package:world_holidays/world_holidays.dart';

/// Holidays between [start] and [end], both inclusive, grouped by date.
Future<Map<String, List<Holiday>>> holidaysByDate(
  WorldHolidays worldHolidays,
  String countryCode,
  DateTime start,
  DateTime end,
) async {
  final holidays =
      await worldHolidays.getHolidaysInRange(countryCode, start, end);
  final byDate = <String, List<Holiday>>{};
  for (final holiday in holidays) {
    (byDate[holiday.dateString] ??= []).add(holiday);
  }
  return byDate;
}
```

With no cached download, versions 2.1.2 and 2.2.0 give these keys
for `KR` from 2025-10-01 to 2025-10-10 —
`2025-10-03`, `2025-10-05`, `2025-10-06`, `2025-10-07`,
`2025-10-08` and `2025-10-09`. Build the map once per loaded list and look up
calendar cells from it. `getHolidaysInRange` throws `ArgumentError` when `end`
is before `start`.

Use `holiday.getDescription(languageCode) ?? holiday.name` for display.
`getDescription` tries the requested language, then English, then the first
available translation. It returns `null` if the description is absent.
Even for Korea, some records have an English `name`. Names can change with
corrections, so avoid using them as identifiers.

## Things to know

- **Dispose the service.** `WorldHolidays` creates and owns an HTTP client.
  Call `dispose()` when its owner goes away. A client you pass to
  `WorldHolidays(httpClient: ...)` remains yours to close.
- **Treat results as read-only.** Copy a returned list before changing it:
  `[...holidays]`.
- **Strict parsing.** `Holiday.fromJson` throws `FormatException` for an
  unknown `type`. Hosted and stored reads fall back as described above; handle
  it if you decode JSON yourself.
- **Unsupported country codes.** Lookups return an empty list, `false` or
  `null`. `updateCountryHolidays` sends no request and returns an outcome with
  `succeeded == false`, an empty `holidays` list and an `error` naming the
  code. Check `getSupportedCountries()` and `getSupportedYears()` first.

## Coverage and accuracy

Country codes: `KR`, `US`, `JP`, `CN`, `VN`, `MY`, `TH`, `CA`, `BR`, `TW`.
For the repository's current years and counts, see
[`api/countries.json`](api/countries.json). Each country file lists its own
`supportedYears`. The [hosted index](https://beomq.github.io/world_holidays/api/countries.json)
describes the separately deployed data.

### Which days count

The 2.2.0 bundle follows one definition for every country: days off that
apply nationwide, or federally in the United States, Canada, Brazil and
Malaysia. That covers:

- The holiday on its actual date.
- Officially designated observed, substitute and temporary days off.
- Every day of an officially declared holiday block, such as Lunar New Year,
  including weekend days inside the block.

It leaves out:

- Holidays of a single state, province or city.
- Closures for banks or other institutions only.
- Optional days, such as Brazil's federal Carnival *ponto facultativo*, and
  half days.
- Make-up working days, where a weekend day becomes a working day in
  exchange for a day off.
- Weekends next to a block that the announcement does not include.
- Substitute days that depend on the state or the employer, such as
  Malaysia's Sunday replacements and Canada's weekend substitutes.

The data in 2.1.2 predates this definition and does not follow it everywhere.
It includes some records of type `REGIONAL` or `OBSERVANCE`, and `isHoliday`
returns `true` for them. Filtering on `holiday.type == HolidayType.national`
removes those records, but the result is not a verified list of every
nationwide day off. In the 2.2.0 bundle every record is type `NATIONAL`.

### Date corrections in 2.2.0

These examples compare the data bundled with the two releases.
The hosted JSON is deployed separately. Check the dates in the update result.

| Country | Date | 2.1.2 bundle | 2.2.0 bundle |
| --- | --- | --- | --- |
| KR | 2024-10-01 | Not a holiday | Armed Forces Day, temporary holiday |
| KR | 2025-03-03 | Not a holiday | Independence Movement Day substitute holiday |
| KR | 2025-06-03 | Not a holiday | Presidential election day |
| US | 2026-07-04 | Only July 3 (observed) is listed | Independence Day, in addition to July 3 (observed) |
| BR | 2026-02-16 to 2026-02-18 | Carnival Monday, Tuesday and End, type `NATIONAL` | Not holidays (optional *ponto facultativo*) |
| CN | 2026-02-15 to 2026-02-23 | Spring Festival block incorrectly listed on January 9–17 | Spring Festival block |

### Verified and provisional years

Review files record sources and status by year for each country (for
example, [South Korea](data/reviews/kr.json)). A `verified` year matches the
complete set of official dates in both directions. A `provisional` year can include calculations from
[python-holidays](https://github.com/vacanza/holidays) and individual
corrections. Dates may change as new notices are reviewed. Treat years
without a review as provisional too.

Version 2.2.0 covers 2024–2028. Call `getSupportedYears()` for the
installed bundle. Regeneration moves the calculation window and retains
manually maintained years. The [data maintenance guide](data/README.md)
links to the full list of date, name, type and description changes by country.

Found a wrong, missing or extra date? Open a
[holiday correction](https://github.com/beomq/world_holidays/issues/new?template=holiday-correction.yml)
with a link to the official government source.

## JSON API

The data is also served as static JSON from GitHub Pages, which powers the
[live calendar](https://beomq.github.io/world_holidays/).

```bash
curl -s https://beomq.github.io/world_holidays/api/countries.json \
  | jq '.supportedCountries'

curl -s https://beomq.github.io/world_holidays/api/holidays/kr.json \
  | jq '.holidays[] | select(.date == "2025-01-27")'
```

With data matching the 2.2.0 bundle, the second command prints
this record. The hosted JSON is deployed separately from the package, so your
output may differ.

```json
{
  "name": "임시공휴일",
  "date": "2025-01-27",
  "type": "NATIONAL",
  "description": {
    "en": "Temporary Public Holiday",
    "ko": "임시공휴일"
  }
}
```

Country files live at `api/holidays/<lowercase code>.json`, and each entry in
`countries.json` gives its `dataUrl`. Cache responses on your side rather than
requesting them per lookup.

## Upgrading

- From 2.0.x: follow the [migration guide](MIGRATION.md). The main signatures
  are unchanged; review strict type parsing, update outcomes and `dispose()`.
- `updateHolidays()` remains as a compatibility wrapper returning
  `List<Holiday>`. New code should use `updateCountryHolidays()` or
  `updateAllHolidays()`, which report success, source and error.
- After upgrading, call `clearCache()` if the new bundle should take priority
  over a download stored by the previous version.
- Release notes: [changelog](https://pub.dev/packages/world_holidays/changelog).

## Contributing

Repository development uses Flutter 3.50.3, pinned in `.fvmrc` and run through
[FVM](https://fvm.app):

```bash
fvm flutter pub get
fvm flutter analyze
fvm flutter test
```

The example app is a separate package with its own tests:

```bash
cd example
fvm flutter pub get
fvm flutter analyze
fvm flutter test
cd ..
```

To check that the package still works on an older SDK such as Flutter 3.29.2,
use a separate checkout, because resolving there rewrites `pubspec.lock`. The
example is skipped since it needs Flutter 3.47 or later:

```bash
fvm spawn 3.29.2 pub get --no-example
fvm spawn 3.29.2 test --no-pub
```

Holiday data is generated from reviewed overrides and python-holidays; never
edit `lib/src/generated/` by hand. The review, correction and regeneration
workflow is described in [`data/README.md`](data/README.md).

## License

MIT. See [LICENSE](LICENSE). Calculated baseline dates come from the
MIT-licensed python-holidays project; reviewed corrections are maintained in
this repository.
