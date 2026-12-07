# PROJECT KNOWLEDGE BASE

**Generated:** 2026-08-21
**Commit:** 9d287be
**Branch:** main

## OVERVIEW

Flutter package for 2024-2026 holiday lookup across 10 countries, with embedded
offline data, GitHub Pages JSON updates, SharedPreferences caching, a Flutter
example, and a standalone static web calendar.

## STRUCTURE

```text
world_holidays/
├── lib/                    # Published Dart API; see lib/AGENTS.md
├── api/
│   ├── countries.json      # GitHub Pages metadata/index
│   └── holidays/*.json     # One remote payload per country
├── example/main.dart       # Flutter consumer/demo application
├── test/                   # Package behavior and model tests
├── index.html              # Independent HTML/CSS/JS calendar
└── pubspec.yaml            # Package metadata and dependencies
```

`api/` and `index.html` support GitHub Pages; they are not Flutter assets and
are excluded from the pub.dev package by `.pubignore`.

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Public Dart API | `lib/world_holidays.dart` | Package barrel; exported compatibility surface |
| Holiday lookup/update/cache | `lib/src/world_holidays.dart` | Main service plus embedded fallback records |
| JSON/domain conversion | `lib/src/models/` | `Holiday`, `HolidayType`, `CountryInfo` |
| Hosted API metadata | `api/countries.json` | Country list, years, URLs, aggregate counts |
| Hosted country data | `api/holidays/<code>.json` | Uppercase code in payload; lowercase filename |
| Package behavior tests | `test/world_holidays_test.dart` | Imports only the public barrel |
| Flutter usage example | `example/main.dart` | Stateful demo consumer, not package internals |
| Static website | `index.html` | Self-contained `HolidayCalendar`; fetches hosted JSON |

## CODE MAP

LSP covers Dart; ast-grep confirms one embedded `<style>` block and one
embedded `<script>` block in `index.html`. Dart is unsupported by the installed
ast-grep language set, so Dart structure comes from LSP.

| Symbol | Type | Location | Refs | Role |
|--------|------|----------|------|------|
| `WorldHolidays` | class | `lib/src/world_holidays.dart:13` | 5 | Public service and data owner |
| `getHolidays` | method | `lib/src/world_holidays.dart:3632` | 8 | Cache-first lookup, local fallback |
| `Holiday` | class | `lib/src/models/holiday.dart:4` | 547 | Record, JSON conversion, date helpers |
| `HolidayType` | enum | `lib/src/models/holiday_type.dart:2` | 553 | API type serialization |
| `CountryInfo` | class | `lib/src/models/country_info.dart:2` | 5 | Exported metadata model; otherwise unused |
| `HolidayCalendar` | JS class | `index.html:608` | unmeasured | Hosted calendar and API client |

## CONVENTIONS

- Run Flutter through FVM; this checkout resolves Flutter 3.29.2.
- Consumer code imports `package:world_holidays/world_holidays.dart`; do not
  expose new internals except through the barrel intentionally.
- API holiday records use `YYYY-MM-DD`, uppercase enum values, and multilingual
  `description` objects with `en` and `ko`.
- Country codes are uppercase in Dart/JSON and lowercase in API filenames/URLs.
- Tests use `flutter_test`, type-oriented `group` blocks, `setUp`, and
  `should ...` names.
- There is no project-local analyzer configuration, CI workflow, Makefile, or
  deployment script.

## DATA UPDATE INVARIANTS

- Country support spans several maintained surfaces: hosted JSON, embedded
  fallback data, metadata counts, docs, examples, and tests.
- Recompute each payload's `totalHolidays` and the aggregate metadata after
  data edits; do not copy existing totals without checking the array length.
- Preserve both online and offline behavior: `updateHolidays` reads hosted
  JSON, while date checks and fallback paths read embedded records.
- Keep the static site independent from Flutter package code; it consumes the
  deployed API over `fetch`.

## ANTI-PATTERNS (THIS PROJECT)

- Do not assume the duplicated data and docs are synchronized. Current metadata
  declares 508 holidays while country JSON arrays total 524.
- Do not trust the current country-count test as an authority: it expects four
  countries including unsupported `DE`, while package/API data enumerate 10.
- Do not update only `api/holidays/*.json` or only `_localHolidays` when a
  package release must behave identically online and offline.

## COMMANDS

```bash
fvm flutter pub get
fvm flutter analyze
fvm flutter test
fvm flutter pub publish --dry-run
```

## NOTES

- `.gitignore` lists `api/` and `index.html`, but their existing tracked files
  remain versioned. `.pubignore` keeps both out of the published package.
- Package-level documentation in `lib/world_holidays.dart` currently names
  only KR, US, and JP despite the 10-country implementation.
