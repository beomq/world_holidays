# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.2.3] - 2026-12-28

### Fixed

- Treat a cache saved later than the current device time as expired and use
  the bundled data instead. After the clock was set back, such a cache could
  stay in use for more than seven days.
- Lay out the bundled holiday data the way `dart format` does. No date, name or
  description changes.

## [2.2.1] - 2026-12-21

### Fixed

- Use `크리스마스` for Christmas Day in South Korea in 2027 and 2028 and
  `크리스마스 대체 휴일` for the substitute holiday on December 27, 2027.
  Only the Korean descriptions changed. Dates, names and types are unchanged.

### Changed

- Redesigned the web calendar around country selection and monthly holidays,
  with light and dark themes and expandable holiday details.

## [2.2.0] - 2026-12-20

### Changed

- Document offline-first stale-while-revalidate as the recommended usage:
  render local data first, throttle hosted refresh attempts, replace state only
  on success, and keep package-upgrade mode for fully offline apps.
- Use national or federal holidays, including actual dates, official observed
  and temporary days, and full declared holiday blocks. Exclude regional,
  institution-only, optional and half days, make-up workdays and substitutes
  that vary by state or employer. Some `isHoliday` results change.
- Generate calculated dates with python-holidays 0.111 and supply Korean
  descriptions for every record. Review dates by country and year.
- Reuse bundled lists and parsed cache entries, find the next holiday in
  one pass and refresh up to four countries concurrently in
  `updateAllHolidays()`, preserving result order.
- Pin Flutter 3.50.3 for development. The separate example requires Flutter
  3.47 or later. The library's SDK constraints are unchanged. Scheduled
  regeneration runs the same validation as pull requests.
- Let calendar visitors share a country, language and month by URL, see
  verification status and all events on a date, and retry failed loads.

### Fixed

- Send a simple GET for updates on Flutter web, avoiding the preflight
  triggered by the old `Content-Type` header. Reject malformed responses,
  including invalid dates and description maps, before replacing the cache.
- South Korea added the 2024-10-01 temporary holiday, 2025-03-03 substitute
  holiday and 2025-06-03 presidential election.
- China now follows the 2024–2027 State Council blocks. The 2026 Spring
  Festival runs February 15–23, replacing January 9–17. Removed three
  calculated 2028 substitutes because the notice was not verified as of
  2026-12-20.
- The US includes Independence Day on both 2026-07-04 and the observed
  2026-07-03. Removed executive-only closures. Canada now includes federal
  general holidays and omits Easter Monday and employer-specific substitutes.
  Brazil drops optional days, including Carnival and Corpus Christi.
- Japan adds Mountain Day on 2024-08-11 alongside its substitute. Taiwan
  restores named weekend holidays, removes ordinary weekends and excludes
  private-sector Labor Day in 2024 and 2025.
- Vietnam adds official replacement days, November 24 from 2026 and July 27
  from 2027. Civil-service swaps are excluded.
- Malaysia restores federal dates including Deepavali on 2026-11-08 and
  removes state-dependent substitutes. Thailand restores weekend holidays
  and adds the 2026-12-16 special holiday.

### Migration

- The 2.1.2 bundle predates these corrections. Upgrade to 2.2.0 for offline
  use. For hosted updates, check `succeeded` and use
  `outcome.holidays` immediately. A successful download can still fail to
  persist. An older cache can override a new bundle for asynchronous reads
  until replaced, cleared with `clearCache()` or more than seven days old.
- See the [data guide](data/README.md) for review status and the full change
  history. Provisional dates can change.

## [2.1.2] - 2026-08-21

### Changed

- Require official source metadata for reviewed holiday removals.

### Fixed

- Removed South Korea's incorrect 2024-09-19 Chuseok substitute holiday.
- Added South Korea's 2025-01-27 temporary public holiday.
- Removed South Korea's incorrect 2025-01-31 Lunar New Year substitute holiday.

### Migration

- No Dart API migration is required from 2.1.1.
- Upgrade the package to replace the bundled Korean holiday data.
- A successful `updateCountryHolidays('KR')` replaces an existing cached
  Korean payload; use `clearCache()` when bundled data must be used without
  relying on the network.

## [2.1.1] - 2026-08-21

### Added

- Added official source metadata for every reviewed holiday upsert.
- Added a generated curated-year drift report so newly calculated public
  holiday dates trigger review instead of being hidden by authoritative data.
- Added a dedicated holiday-correction issue form.

### Changed

- Run the current holiday synchronization workflow weekly throughout the year.

### Fixed

- Added South Korea's 2026 Labor Day on May 1.
- Added South Korea's 2026 Constitution Day on July 17 following its
  reinstatement as a public holiday.
- Preserved the 2026 local election and the existing 2027 Constitution Day
  substitute holiday.

### Migration

- No API migration is required from 2.1.0.
- For 2.0.1 users, follow the
  [2.0.1 to 2.1.2 migration guide](MIGRATION.md).
- Upgrade the package for corrected synchronous bundled queries.
- Call `updateCountryHolidays('KR')` to replace a cached Korean payload
  immediately after the hosted API is deployed.

## [2.1.0] - 2026-08-21

### Added

- Generated 2027-2028 public holidays, extending bundled coverage to
  2024-2028 with 841 records across 10 countries.
- Added the local `python-holidays` synchronization pipeline, reviewed
  overrides, deterministic tests, and synchronized hosted/Dart outputs.
- Added `updateCountryHolidays()` and `updateAllHolidays()` with structured
  source, success, fallback, and error results.
- Added cache-aware `isHolidayAsync()`, `isTodayHolidayAsync()`, and
  `getNextHolidayAsync()` methods.
- Added the inclusive `getHolidaysInRange()` query.

### Changed

- Unknown holiday type values now throw `FormatException` instead of silently
  decoding as `NATIONAL`.
- Package-produced lists and decoded description maps are immutable.
- `updateHolidays()` now delegates to structured update methods and preserves
  successful countries when another country fails.
- Documentation now distinguishes bundled synchronous queries from
  cache-aware asynchronous queries and explicit networking.

### Fixed

- Recomputed all hosted payload, country, and aggregate holiday counts.
- Made hosted JSON and bundled Dart data deterministic generated outputs.
- Updated GitHub Pages metadata, examples, and year labels for 2024-2028.
- Updated stale country tests, multilingual description tests, and the Flutter
  example to compile against the 2.x description model.

### Migration

- Use `descriptionEn`, `descriptionKo`, or `getDescription()` instead of
  treating `Holiday.description` as a string.
- Catch `FormatException` when decoding untrusted type values.
- Prefer structured update methods when callers need partial-failure details.

## [2.0.1] - 2025-12-05

### Fixed

- 🇰🇷 **Updated KR Holidays**: Added missing 2026 holidays (삼일절 대체휴일, 대체휴일, 지방선거, 광복절 대체휴일, 개천절 대체휴일)
- 📅 **Data Sync**: Synchronized KR holidays data with kr.json API

## [2.0.0] - 2025-09-12

### Added

- 🌍 **6 New Countries**: China (CN), Vietnam (VN), Malaysia (MY), Thailand (TH), Canada (CA), Brazil (BR), Taiwan (TW)
- 🌐 **Multilingual Support**: English and Korean descriptions for all holidays
- 📊 **Expanded Coverage**: 508 total holidays across 10 countries
- 🔄 **Enhanced Data Structure**: Multilingual description objects with `en` and `ko` fields
- 🛠️ **Auto-Generation**: Python script for automatic Dart code generation from JSON data

### Changed

- 📈 **Increased Scale**: From 4 countries to 10 countries
- 📅 **More Holidays**: From 178 to 508 total holidays
- 🔧 **Improved API**: Enhanced Holiday model with multilingual description support
- 📖 **Updated Documentation**: All examples and documentation reflect new countries and features

### Technical Improvements

- 🐍 **Python Automation**: JSON to Dart code generation script
- 🔄 **Data Consistency**: Unified data structure across all countries
- 🌐 **Web Interface**: Updated HTML interface with new countries and multilingual support
- 📊 **Better Statistics**: Real-time country and holiday counts

### Data Coverage

- 🇨🇳 China: 72 holidays (includes Lunar holidays and Golden Week)
- 🇻🇳 Vietnam: 44 holidays (includes Lunar holidays and national observances)
- 🇲🇾 Malaysia: 44 holidays (includes multi-cultural and religious holidays)
- 🇹🇭 Thailand: 61 holidays (includes Buddhist and royal holidays)
- 🇨🇦 Canada: 33 holidays (includes federal and provincial holidays)
- 🇧🇷 Brazil: 51 holidays (includes Carnival and national observances)
- 🇹🇼 Taiwan: 57 holidays (includes Lunar holidays and national observances)

## [1.0.0] - 2025-09-09

### Added

- 🎉 Initial release of World Holidays package
- 🏳️ Support for 4 countries: South Korea (KR), United States (US), Japan (JP), Germany (DE)
- 📅 Complete holiday data for 2024-2026 (178 holidays total)
- 🆓 Offline-first approach with local fallback data
- 🔄 Optional online updates from GitHub Pages API
- ⚡ Efficient caching with SharedPreferences (7-day expiry)
- 🔍 Holiday lookup and filtering capabilities
- 📊 Comprehensive test coverage
- 📖 Detailed documentation and examples

### Features

- `getHolidays()` - Get holidays for specific country/year
- `updateHolidays()` - Update data from online source
- `isHoliday()` - Check if specific date is holiday
- `isTodayHoliday()` - Check if today is holiday
- `getNextHoliday()` - Find next upcoming holiday
- `getSupportedCountries()` - List supported countries
- `getSupportedYears()` - List supported years (2024-2026)
- `clearCache()` - Clear cached data

### Data Coverage

- 🇰🇷 South Korea: 48 holidays (includes Lunar holidays and substitutes)
- 🇺🇸 United States: 31 holidays (Federal holidays)
- 🇯🇵 Japan: 54 holidays (National holidays with substitutes)
- 🇩🇪 Germany: 45 holidays (National and regional holidays)

### Technical Details

- Minimum Flutter version: 3.0.0
- Minimum Dart SDK: 3.0.0
- Dependencies: http, shared_preferences
- API endpoint: https://beomq.github.io/world_holidays/api
- Cache duration: 7 days
- Network timeout: 10 seconds
