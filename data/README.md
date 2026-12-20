# Holiday data maintenance

This guide is for maintainers who review holiday dates, correct them and
regenerate the published files. Package users should read the
[top-level README](../README.md).

`tool/sync_holidays.py` writes every generated file. Never edit
`api/countries.json`, `data/curated-drift.json`,
`lib/src/generated/holiday_data.g.dart` or the `holiday-coverage` block in
`index.html` by hand.

## Which days count

Every country follows the same rule: days off that apply nationwide, or
federally in the United States, Canada, Brazil and Malaysia. A federal day
counts even where some states also follow their own calendars.

Included:

- The statutory holiday on its actual date.
- Observed, substitute and temporary days off that a law or an official
  announcement designates. When the actual date and the day off differ, both
  are kept as separate records (US 2026-07-03 observed and 2026-07-04).
- Every day of an officially declared holiday block, including weekend days
  inside the block (China's Spring Festival block).

Excluded:

- Holidays of a single state, province, territory or city.
- Bank-only or institution-only closures, including one-off executive
  closures that are not statutory holidays.
- Optional days and half days, such as Brazil's *ponto facultativo*.
- Make-up working days, and weekends next to a block that the announcement
  does not include.

Use a single national or federal calendar for each country. Individual work
schedules can differ.

- Malaysia's [Holidays Act 1951, sections 1–3](https://www.kabinet.gov.my/storage/2024/11/1951_12_31_akta369.pdf)
  ties replacements to the weekly rest day, which varies by state. Keep the
  federal date and omit state-dependent substitutes.
- Canada includes federal general holidays. Omit employer-dependent
  substitutes and keep prescribed dates such as the Sunday Canada Day move
  to July 2.
- For Vietnam, follow the announced national schedule. In [2026](reviews/vn.json),
  count February 16–20 and September 1–2. Private employers can choose
  September 3 instead of September 1. Exclude the civil-service exchange of
  August 31 for August 22. Tết 2027 includes five holidays and two
  replacement days (February 4–10).
- For the United States, keep both the federal holiday and its official
  observed date. State and private calendars can differ.

Do not filter in `isHoliday`. Fix the data so it matches this rule.

## Inputs and who owns a year

| File | Role |
| --- | --- |
| `api/holidays/<cc>.json` | Country payload. For a curated year it is also the input. |
| `data/overrides.json` | `curatedYears`, `textReplacements`, and sourced `removals` and `upserts`. |
| `data/reviews/<cc>.json` | Sources, status and reviewed dates, one lowercase file per country. |
| `data/holiday-names.json` | Korean labels for calculated names. |

A country year is in one of two states:

- **Curated** (listed in `overrides.json` `curatedYears`): the records already
  in `api/holidays/<cc>.json` are kept and never replaced by calculated data.
  Every curated year needs an entry in `data/reviews/<cc>.json`. Without one,
  both modes report `missing-review`.
- **Calculated**: records come from the MIT-licensed
  [python-holidays](https://github.com/vacanza/holidays), narrowed to the
  scope above by `SCOPES` in `tool/holiday_sync/providers.py`. Generation
  covers the previous year through two years ahead. To keep a full year
  after it leaves that window, add it to `curatedYears` before regenerating
  and review new differences. A review entry for a year missing from the
  output triggers `year-out-of-range`.

`removals` (country, date, name) and `upserts` (a complete record) apply to
both states after the merge, and each needs a `source` with an `https` URL and
`verifiedOn`. A record's identity is its date and name. To rename a holiday,
remove the old `(date, name)` and upsert the new record.

## Review files: verified and provisional

Each year in `data/reviews/<cc>.json` has a `status`, its `sources`
(`url`, `verifiedOn`, `scope`), `dates`, `excluded` and `differences`. This
shortened example is a provisional year, so its partial `dates` are valid:

```json
{
  "country": "CN",
  "years": {
    "2028": {
      "status": "provisional",
      "sources": [
        {
          "url": "https://www.gov.cn/zhengce/content/202411/content_6986380.htm",
          "verifiedOn": "2026-12-20",
          "scope": "State Council Decree 795 Art.2 statutory days only; the 2028 notice is not verified as of 2026-12-20"
        }
      ],
      "dates": ["2028-01-01", {"start": "2028-01-25", "end": "2028-01-28"}],
      "excluded": [
        {"date": "2028-03-08", "reason": "International Women's Day: partial-citizen day, no nationwide day off"}
      ],
      "differences": []
    }
  }
}
```

See the [complete entry](reviews/cn.json) for the other sources, dates,
exclusions and differences. Marking this abbreviated list `verified` would
fail the comparison with the full country payload.

- `verified`: the official documents cover the whole year. `dates` is the
  complete set, and the output must match it exactly in both directions.
- `provisional`: the full year has yet to be verified. The output must include
  every confirmed date and omit every excluded date. There may be no
  confirmed dates yet. For example, Malaysia’s 2028-10-17 Deepavali entry
  is an estimate in a manually maintained year.
- `dates` takes ISO dates or inclusive `{"start", "end"}` ranges. A date may
  not repeat or appear in both `dates` and `excluded`, and every date must fall
  in the year it is filed under.
- `excluded` records dates confirmed as not holidays (make-up working days,
  state-only days, optional days), each with a reason.

Read `dates` from the official documents themselves. Never copy them from
`api/holidays`, python-holidays, another calendar, a news summary or last
year's notice: agreement between two generated files proves nothing. When a
document cannot be found, record the year as provisional instead of assuming
nothing was announced.

### Primary sources

| Country | Sources |
| --- | --- |
| [KR](reviews/kr.json) | [Regulation on public holidays](https://www.law.go.kr/%EB%B2%95%EB%A0%B9/%EA%B4%80%EA%B3%B5%EC%84%9C%EC%9D%98%EA%B3%B5%ED%9C%B4%EC%9D%BC%EC%97%90%EA%B4%80%ED%95%9C%EA%B7%9C%EC%A0%95), annual calendar notices in the [Official Gazette](https://gwanbo.go.kr), [Ministry of Personnel Management](https://www.mpm.go.kr) press releases for temporary holidays |
| [JP](reviews/jp.json) | [Cabinet Office holiday list](https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html), [Public Holiday Act](https://elaws.e-gov.go.jp/document?lawid=323AC1000000178), [NAOJ](https://www.nao.ac.jp) calendar notices for the equinoxes |
| [TW](reviews/tw.json) | [DGPA](https://www.dgpa.gov.tw) annual office calendars, the [holiday statute](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=D0020095) on law.moj.gov.tw |
| [CN](reviews/cn.json) | State Council holiday notices on [gov.cn](https://www.gov.cn), [national holiday regulation (State Council Decree 795)](https://www.gov.cn/zhengce/content/202411/content_6986380.htm) |
| [VN](reviews/vn.json) | Government announcements on [chinhphu.vn](https://xaydungchinhsach.chinhphu.vn), Ministry of Home Affairs notices |
| [MY](reviews/my.json) | Federal holiday tables of the [Cabinet Office](https://www.kabinet.gov.my/hari-kelepasan-am/), Holidays Act 1951 (Act 369) |
| [TH](reviews/th.json) | Cabinet resolutions and holiday announcements on [soc.go.th](https://www.soc.go.th), the [Royal Gazette](https://ratchakitcha.soc.go.th) |
| [US](reviews/us.json) | [5 U.S.C. 6103](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partIII-subpartE-chap61-subchapI-sec6103.htm), [OPM federal holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/) |
| [CA](reviews/ca.json) | [Canada Labour Code s.166](https://laws-lois.justice.gc.ca/eng/acts/L-2/section-166.html), [federal holidays](https://www.canada.ca/en/services/jobs/workplace/federal-labour-standards/vacations-holidays.html) |
| [BR](reviews/br.json) | Federal laws on [planalto.gov.br](https://www.planalto.gov.br) (e.g. [Law 14.759/2023](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14759.htm)), annual MGI ordinances on *feriados* and *ponto facultativo* in the [Diário Oficial](https://www.in.gov.br) |

A bank calendar or a single city's notice is not enough to add a nationwide
date, though it can support an exclusion.

### Same-date records

Preserve distinct events on the same day. China has two records for
2025-10-06 (Mid-Autumn Festival and the National Day break). Its provisional
2028-10-03 record already combines both names. Keep that label intact. Rows
whose names differ only in case, punctuation or apostrophes are reported as
`duplicate-event`. Do not add a translated or respelled copy of an event
either; keep one row.

## Approving a difference

The check compares curated years with the calculated baseline in both
directions. It reports missing calculated dates as `baselineOnly` and extra
curated records as `curatedOnly`. It also compares record counts on shared
dates. Equal counts alone cannot detect a wrong name, so review labels too.

When a calculated date is absent from the output, the check first looks
for that date in the curated input, sourced removals and upserts. A match
acknowledges the date. A sourced upsert also covers its own extra record.
For remaining dates found on only one side, a verified year's official set
settles the difference. In a provisional year, only a listed date
(`curatedOnly`) or exclusion (`baselineOnly`) settles it. Document each
unresolved record in `differences`, including surplus rows on shared dates.
For example, [China's 2028 review](reviews/cn.json) records this decision.

```json
{
  "direction": "baselineOnly",
  "date": "2028-01-03",
  "name": "New Year's Day (observed)",
  "reason": "Weekday replacement is fixed by the annual State Council notice, not verified as of 2026-12-20",
  "sourceIndex": 0
}
```

- One entry approves one record: direction, date and name (compared after
  normalizing case, punctuation and apostrophes) must all match. There are no
  wildcards for a date or a year.
- `sourceIndex` must point at a source of the same year (zero-based index).
- An entry that no longer matches a difference fails as `stale-difference`.
  Delete it once the difference is gone, for example after python-holidays
  starts producing the official date.
- Approvals never excuse `official-missing`, `unofficial-output` or
  `excluded-present`. Fix the data instead.

## Correcting a date

1. Read the official document and update `data/reviews/<cc>.json` first:
   sources, `dates`, `excluded`, and `status` only as far as the documents
   cover the year.
2. Express the correction in `data/overrides.json` as a sourced removal or
   upsert. Listing a year in `curatedYears` means it is maintained by hand
   from then on; that can include a partially confirmed year, such as CN 2028.
   Curation does not change the review status: set `verified` only when the
   documents give the complete official set, and never promote a provisional
   year automatically, for example because it is curated or the check passes.
3. Add a calculated name's Korean label to `data/holiday-names.json` if the
   generator asks for one.
4. Add tests under `tool/tests/`: the official dates are present, excluded
   dates are absent, same-date rows survive, and a tampered copy is rejected
   (a date moved with the count unchanged, a fake substitute day, a make-up
   working day added back).
5. Regenerate and check as described below. Compare added and removed dates,
   including changes to names, types and descriptions. Record each change,
   reason and source in [the change history](changes.md).

Do not fix curated-year records by editing `api/holidays/<cc>.json`. The
generator compares its result with the payload as read before writing, and
stamps `lastUpdated` (per country and in `api/countries.json`) with the UTC
generation date only when records changed. A hand edit becomes the new input,
so the change is published without a new `lastUpdated`, and the check
reports only the files derived from it (such as the bundled Dart data) as
outdated, not the edited payload. Make the same change through an
override and the payload gets a new `lastUpdated`.

## Korean names

- Calculated KR records use the English name and python-holidays’ Korean
  locale for `description.ko`. Existing curated descriptions are kept.
- Other countries look up python-holidays' `en_US` name in
  `countries.<CC>.names` of `data/holiday-names.json`. `templates` adds the
  library's suffixes (`(observed)`, `(in lieu)`, `(estimated)`) and the
  substituted-day text. `sundaySubstitute` and `dayBeforeRepeat` handle
  Japan's substitute holiday and Taiwan's eve days.
- Every Korean label must contain Hangul. Never copy English or guess.
- An unmapped name stops generation and check with exit code 2 before any file
  is written, for example
  `invalid input: US 2024-09-02 'Labor Day': no Korean label; add it under countries.US.names in data/holiday-names.json`.

## Tooling

The generator's dependencies are pinned exactly in the PEP 723 block at the
top of `tool/sync_holidays.py`. It is the only place they are pinned. CI
installs them from it, and `uv run` reads it directly. The linters' and test
runner's versions are the ones in `.github/actions/validate/action.yml`.

Create a tooling environment outside the checkout. Run the following from the
repository root, in bash or zsh. Set `UV` if `uv` is not on `PATH`, and add
FVM to `PATH` with `export PATH="$HOME/.pub-cache/bin:$PATH"` if needed:

```bash
UV="${UV:-uv}"
VENV="$HOME/.cache/world-holidays-tooling"
"$UV" venv --python 3.12 "$VENV"
P="$VENV/bin/python"
PYTHON="$P" bash .github/actions/validate/check.sh --print-generator-deps \
  >"$VENV/generator-requirements.txt"
"$UV" pip install --python "$P" -r "$VENV/generator-requirements.txt" \
  basedpyright==1.40.2 pytest==9.2.0 ruff==0.17.8
```

Keep `P` absolute: `check.sh` changes to the repository root before using it,
refuses to run when `PYTHON` is unset or not executable, and puts its
directory first on `PATH` so `ruff`, `basedpyright` and `pytest` come from the
same environment.

### Updating a pin

1. Edit the version in the PEP 723 block and reinstall the generator
   requirements into `$VENV`. The full check fails with
   `Generator venv matches PEP 723 pins` while the environment and the block
   disagree.
2. Regenerate with an explicit year. When the python-holidays pin
   changes, check its version in the generated Dart header.
3. Review every changed date in `git diff api/holidays`, every
   `pending review` line and `data/curated-drift.json`. Add any new Korean
   labels.
4. A day added in `SCOPES` (for example Vietnam's 27 July) stops generation
   once python-holidays starts returning it. Remove the addition after
   checking the library's date and name.

## Generate and check

```bash
YEAR="$(date -u +%Y)"
"$P" tool/sync_holidays.py --current-year "$YEAR"
"$P" tool/sync_holidays.py --current-year "$YEAR" --check
```

The first command writes the files; the second verifies them without writing.

- **Write mode** reads and validates every input, renders all outputs, then
  writes them. It exits 0 even while review issues remain: each one is printed
  as `pending review: …` and counted in the summary line. A clean generation
  does not mean the data is approved.
- **`--check`** regenerates a temporary copy and never writes to the
  repository. It fails closed with exit code 1 on any `outdated:` file or
  `unresolved:` review issue, even when every file is identical. Exit code 2
  means invalid input (a bad review file, a missing `index.html` coverage
  block, an unmapped name). Nothing is written in that case.
- **Year.** Without `--current-year`, write mode uses the current UTC year and
  `--check` uses the year that produced the checked-in data: the last year in
  `api/countries.json` `supportedYears` minus two. A plain `--check` therefore
  keeps passing after New Year, while a plain write moves the range. Pass the
  same explicit year to both commands when the date matters, as automation
  does. Treat new calculated years without reviews as provisional. A
  successful generation never promotes a review to `verified`.

The check runs with two interpreters, and both must pass: the tooling
environment, and `uv` resolving only the PEP 723 pins:

```bash
"$P" tool/sync_holidays.py --check
"${UV:-uv}" run --no-project tool/sync_holidays.py --check
```

Full validation, the same script CI runs (generator checks in both ways, ruff,
basedpyright, pytest, Flutter analyze and tests for the package and the
example, `pub publish --dry-run` on a clean copy). It also fails if validation
changed the working tree or the index:

```bash
PYTHON="$P" bash .github/actions/validate/check.sh
PYTHON="$P" bash .github/actions/validate/check.sh --current-year "$YEAR"
```

`check.sh` needs `node`, `git`, `tar`, `fvm` (or `FVM=…`) and `uv` (or
`UV=…`).

## Scheduled synchronization

`.github/workflows/holiday-data.yml` runs the shared action
`.github/actions/validate` in two ways:

- Pull requests and pushes to `main` validate the checked-out tree without a
  year.
- The scheduled or manual job picks the UTC year once, runs write mode with
  that year, and then runs `check.sh --current-year` with the same year on that
  same tree. The update pull request step runs only after validation passes.
  Pending review issues therefore stop the job before a pull request is opened.

To reproduce the job locally, run the two commands under
[Generate and check](#generate-and-check) followed by
`PYTHON="$P" bash .github/actions/validate/check.sh --current-year "$YEAR"`.

The site’s `holiday-coverage` block includes a year in `verifiedYears` only
when its review says `verified` and that country and year have no open issue.

## Releasing corrections

Review [the country-by-country changes](changes.md) and the generated JSON
and Dart files together. Publish the corrected GitHub Pages data before or
alongside the package release. Compare the served index and affected country
files with the reviewed outputs. Otherwise a successful refresh can cache
older data that takes precedence over the new bundle for asynchronous reads
until the cache expires, is replaced or is cleared.
