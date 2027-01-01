"""US, CA and BR federal/national holiday review (plan row 8).

Expected dates are computed here from the statutes, independently of
``data/reviews`` and of the generated output:

- US: 5 U.S.C. 6103(a) legal public holidays on their actual dates, plus
  the in-lieu day of 6103(b)(1) (Saturday to Friday) and E.O. 11582 s.3(a)
  (Sunday to Monday), each in the calendar year it falls in.
- CA: Canada Labour Code s.166 general holidays. The s.193(2) weekend
  substitute is chosen per employer, so no substitute date is expected.
- BR: Lei 662/1949 (Lei 10.607/2002), Lei 6.802/1980, Lei 14.759/2023 and
  Paixão de Cristo, the days MGI portarias mark "feriado nacional".
  "Ponto facultativo" days are never holidays.

Labels are tied to the same rules: each legal date carries an English name
and Korean label naming its own holiday (established variants allowed), and
an in-lieu row repeats its actual day's labels with "(observed)" / "대체 휴일".
"""

from __future__ import annotations

import datetime as dt
import re
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest

from tool.holiday_sync import (
    CountryReview,
    HolidayRecord,
    HolidayType,
    Overrides,
    check_repository,
    default_check_year,
)
from tool.holiday_sync.models import CountryPayload, Description, ReviewStatus
from tool.holiday_sync.providers import PythonHolidaysProvider
from tool.holiday_sync.review import ComparedRecords, review_country

if TYPE_CHECKING:
    from collections.abc import Callable

REPOSITORY = Path(__file__).resolve().parents[2]
COUNTRIES = ("US", "CA", "BR")
YEARS = tuple(range(2024, 2029))
HANGUL = re.compile(r"[\uac00-\ud7a3]")
MONDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY = 0, 3, 4, 5, 6


def easter(year: int) -> dt.date:
    """Return Gregorian Easter Sunday (anonymous computus)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    weekday_offset = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * weekday_offset) // 451
    month, day = divmod(h + weekday_offset - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def nth_weekday(year: int, month: int, weekday: int, nth: int) -> dt.date:
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))


def last_weekday(year: int, month: int, weekday: int) -> dt.date:
    after = dt.date(year + month // 12, month % 12 + 1, 1)
    last = after - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def us_actual(year: int) -> tuple[dt.date, ...]:
    return (
        dt.date(year, 1, 1),
        nth_weekday(year, 1, MONDAY, 3),
        nth_weekday(year, 2, MONDAY, 3),
        last_weekday(year, 5, MONDAY),
        dt.date(year, 6, 19),
        dt.date(year, 7, 4),
        nth_weekday(year, 9, MONDAY, 1),
        nth_weekday(year, 10, MONDAY, 2),
        dt.date(year, 11, 11),
        nth_weekday(year, 11, THURSDAY, 4),
        dt.date(year, 12, 25),
    )


def in_lieu(day: dt.date) -> dt.date | None:
    if day.weekday() == SATURDAY:
        return day - dt.timedelta(days=1)
    if day.weekday() == SUNDAY:
        return day + dt.timedelta(days=1)
    return None


def us_expected(year: int) -> frozenset[dt.date]:
    days: set[dt.date] = set()
    for source_year in (year - 1, year, year + 1):
        for actual in us_actual(source_year):
            days.add(actual)
            if (observed := in_lieu(actual)) is not None:
                days.add(observed)
    return frozenset(day for day in days if day.year == year)


def ca_expected(year: int) -> frozenset[dt.date]:
    canada_day = dt.date(year, 7, 1)
    if canada_day.weekday() == SUNDAY:
        canada_day = dt.date(year, 7, 2)
    victoria = dt.date(year, 5, 24) - dt.timedelta(days=dt.date(year, 5, 24).weekday())
    return frozenset(
        (
            dt.date(year, 1, 1),
            easter(year) - dt.timedelta(days=2),
            victoria,
            canada_day,
            nth_weekday(year, 9, MONDAY, 1),
            dt.date(year, 9, 30),
            nth_weekday(year, 10, MONDAY, 2),
            dt.date(year, 11, 11),
            dt.date(year, 12, 25),
            dt.date(year, 12, 26),
        )
    )


def br_expected(year: int) -> frozenset[dt.date]:
    fixed = ((1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20))
    return frozenset(
        (
            *(dt.date(year, month, day) for month, day in fixed),
            easter(year) - dt.timedelta(days=2),
            dt.date(year, 12, 25),
        )
    )


EXPECTED: dict[str, Callable[[int], frozenset[dt.date]]] = {
    "US": us_expected,
    "CA": ca_expected,
    "BR": br_expected,
}


class Label(NamedTuple):
    """Patterns (matched at the start, case-insensitive) for one holiday."""

    name: str
    ko: str


US_LABELS = (  # same order as us_actual
    Label(r"new year's day", "신정"),
    Label(r"martin luther king", "마틴 루터 킹"),
    Label(r"washington's birthday|presidents'? day", r"(워싱턴|대통령)"),
    Label(r"memorial day", "현충일"),
    Label(r"juneteenth", "준틴스"),
    Label(r"independence day", "독립기념일"),
    Label(r"labor day", "노동절"),
    Label(r"columbus day", "콜럼버스"),
    Label(r"veterans day", "재향군인"),
    Label(r"thanksgiving", "추수감사절"),
    Label(r"christmas day", "크리스마스"),
)


def ca_labels(year: int) -> dict[dt.date, Label]:
    days = sorted(ca_expected(year))  # s.166 order is also calendar order
    names = (
        Label(r"new year's day", "신정"),
        Label(r"good friday", "성금요일"),
        Label(r"victoria day", "빅토리아"),
        Label(r"canada day", "캐나다"),
        Label(r"labou?r day", "노동절"),
        Label(r"national day for truth and reconciliation", "진실과 화해"),
        Label(r"thanksgiving", "추수감사절"),
        Label(r"remembrance day", "현충일"),
        Label(r"christmas day", "크리스마스"),
        Label(r"boxing day", "박싱"),
    )
    assert len(days) == len(names)
    return dict(zip(days, names, strict=True))


def br_labels(year: int) -> dict[dt.date, Label]:
    return {
        dt.date(year, 1, 1): Label(
            r"new year's day|universal fraternization", r".*신정"
        ),
        easter(year) - dt.timedelta(days=2): Label(r"good friday|paix", "성금요일"),
        dt.date(year, 4, 21): Label(r"tiradentes", "티라덴테스"),
        dt.date(year, 5, 1): Label(r"labou?r day|worker", "노동절"),
        dt.date(year, 9, 7): Label(r"independence day", "독립기념일"),
        dt.date(year, 10, 12): Label(r"our lady of aparecida", "아파레시다"),
        dt.date(year, 11, 2): Label(r"all souls|finados", "모든 영혼"),
        dt.date(year, 11, 15): Label(r"republic proclamation", "공화국 선포"),
        dt.date(year, 11, 20): Label(
            r"(national day of zumbi|black awareness)", r"(줌비|흑인)"
        ),
        dt.date(year, 12, 25): Label(r"christmas day", "크리스마스"),
    }


def actual_labels(code: str, year: int) -> dict[dt.date, Label]:
    if code == "US":
        return dict(zip(us_actual(year), US_LABELS, strict=True))
    return ca_labels(year) if code == "CA" else br_labels(year)


def actual_label_problems(
    code: str, row: HolidayRecord, label: Label, others: set[Label]
) -> list[str]:
    texts, ko = (row.name, row.description.en), row.description.ko
    found: list[str] = []
    if any("observed" in text.casefold() for text in texts) or "대체" in ko:
        found.append(f"{code} {row.date} actual day labelled observed")
    if not all(re.match(label.name, text, re.IGNORECASE) for text in texts):
        found.append(f"{code} {row.date} {texts} is not {label.name!r}")
    if not re.match(label.ko, ko):
        found.append(f"{code} {row.date} ko {ko!r} is not {label.ko!r}")
    if any(re.match(other.ko, ko) for other in others):
        found.append(f"{code} {row.date} ko {ko!r} names another holiday")
    return found


def observed_label_problems(
    code: str, row: HolidayRecord, base: HolidayRecord | None
) -> list[str]:
    if base is None:
        return [f"{code} {row.date} observes no legal holiday row"]
    texts = (row.name, row.description.en)
    wanted = (f"{base.name} (observed)", f"{base.description.en} (observed)")
    found: list[str] = []
    if [text.casefold() for text in texts] != [text.casefold() for text in wanted]:
        found.append(f"{code} {row.date} observed {texts} != {wanted}")
    if row.description.ko != f"{base.description.ko} 대체 휴일":
        found.append(f"{code} {row.date} observed ko {row.description.ko!r}")
    return found


def label_problems(code: str, records: tuple[HolidayRecord, ...]) -> list[str]:
    """Check each row's name, en and ko against the rule of its own date."""
    labels: dict[dt.date, Label] = {}
    for year in (YEARS[0] - 1, *YEARS, YEARS[-1] + 1):
        labels.update(actual_labels(code, year))
    observed = {in_lieu(day): day for day in labels} if code == "US" else {}
    rows = {row.date: row for row in records}
    found: list[str] = []
    for row in records:
        if (label := labels.get(row.date)) is not None:
            others = set(labels.values()) - {label}
            found.extend(actual_label_problems(code, row, label, others))
        else:
            source = observed.get(row.date)
            base = rows.get(source) if source is not None else None
            found.extend(observed_label_problems(code, row, base))
    return found


def br_facultativo(year: int) -> frozenset[dt.date]:
    """Carnaval, Ash Wednesday, Corpus Christi, servant day and eves."""
    sunday = easter(year)
    return frozenset(
        (
            sunday - dt.timedelta(days=48),
            sunday - dt.timedelta(days=47),
            sunday - dt.timedelta(days=46),
            sunday + dt.timedelta(days=60),
            dt.date(year, 10, 28),
            dt.date(year, 12, 24),
            dt.date(year, 12, 31),
        )
    )


@cache
def load_review(code: str) -> CountryReview:
    path = REPOSITORY / f"data/reviews/{code.lower()}.json"
    return CountryReview.model_validate_json(path.read_text(encoding="utf-8"))


@cache
def load_records(code: str) -> tuple[HolidayRecord, ...]:
    path = REPOSITORY / f"api/holidays/{code.lower()}.json"
    payload = CountryPayload.model_validate_json(path.read_text(encoding="utf-8"))
    return tuple(row for row in payload.holidays if row.date.year in YEARS)


@cache
def load_overrides() -> Overrides:
    path = REPOSITORY / "data/overrides.json"
    return Overrides.model_validate_json(path.read_text(encoding="utf-8"))


@cache
def baseline(code: str) -> tuple[HolidayRecord, ...]:
    return PythonHolidaysProvider().holidays_for(code, YEARS)


def record(name: str, day: dt.date, kind: HolidayType) -> HolidayRecord:
    return HolidayRecord(
        name=name,
        date=day,
        type=kind,
        description=Description(en=name, ko="임시 항목"),
    )


def problems(code: str, records: tuple[HolidayRecord, ...]) -> list[str]:
    """Return every row-8 rule violation, including the shared review check."""
    found = [
        str(issue)
        for issue in review_country(
            code,
            ComparedRecords(existing=records, merged=records, baseline=baseline(code)),
            overrides=load_overrides(),
            review=load_review(code),
        ).issues
        if issue.kind not in {"curatedOnly", "baselineOnly"}
    ]
    for year in YEARS:
        actual = {row.date for row in records if row.date.year == year}
        expected = EXPECTED[code](year)
        found.extend(f"{code} {day} missing" for day in sorted(expected - actual))
        found.extend(f"{code} {day} unexpected" for day in sorted(actual - expected))
    found.extend(
        f"{code} {row.date} type {row.type}"
        for row in records
        if row.type is not HolidayType.NATIONAL
    )
    found.extend(
        f"{code} {row.date} non-federal name {row.name!r}"
        for row in records
        if "Inauguration" in row.name or "Easter Monday" in row.name
    )
    found.extend(label_problems(code, records))
    return found


def by_date(code: str) -> dict[dt.date, list[HolidayRecord]]:
    grouped: dict[dt.date, list[HolidayRecord]] = {}
    for row in load_records(code):
        grouped.setdefault(row.date, []).append(row)
    return grouped


@pytest.mark.parametrize("code", COUNTRIES)
def test_review_years_cover_window_through_latest_calendar(code: str) -> None:
    review = load_review(code)
    verified_through = {"US": 2028, "CA": 2026, "BR": 2027}
    assert review.country == code
    assert sorted(review.years) == [str(year) for year in YEARS]
    for key, year in review.years.items():
        assert all(source.url.startswith("https://") for source in year.sources)
        if int(key) > verified_through[code]:
            assert year.status is ReviewStatus.PROVISIONAL, key
        else:
            assert year.status is ReviewStatus.VERIFIED, key


@pytest.mark.parametrize("code", COUNTRIES)
def test_review_dates_match_statute(code: str) -> None:
    review = load_review(code)
    for year in YEARS:
        entry = review.years[str(year)]
        assert entry.official_dates == EXPECTED[code](year), year
        assert not entry.official_dates & entry.excluded_dates


@pytest.mark.parametrize("code", COUNTRIES)
def test_federal_output_has_no_problems(code: str) -> None:
    assert problems(code, load_records(code)) == []


@pytest.mark.parametrize("code", COUNTRIES)
def test_labels_are_bilingual_and_unique(code: str) -> None:
    records = load_records(code)
    assert len({row.identity for row in records}) == len(records)
    for row in records:
        assert HANGUL.search(row.description.ko), (row.date, row.description.ko)
        assert row.description.ko != row.description.en
        assert "지역" not in row.description.ko
        assert "region" not in row.description.en.casefold()


def test_us_original_and_observed_days_kept_in_their_calendar_year() -> None:
    rows = by_date("US")
    for actual, observed in (
        (dt.date(2026, 7, 4), dt.date(2026, 7, 3)),
        (dt.date(2027, 6, 19), dt.date(2027, 6, 18)),
        (dt.date(2027, 7, 4), dt.date(2027, 7, 5)),
        (dt.date(2027, 12, 25), dt.date(2027, 12, 24)),
        (dt.date(2028, 1, 1), dt.date(2027, 12, 31)),
        (dt.date(2028, 11, 11), dt.date(2028, 11, 10)),
    ):
        assert actual in rows
        assert observed in rows
        assert all("observed" in row.name.casefold() for row in rows[observed])
        assert all("observed" not in row.name.casefold() for row in rows[actual])


def test_us_mlk_without_regional_or_executive_only_days() -> None:
    rows = by_date("US")
    assert [row.name for row in rows[dt.date(2025, 1, 20)]] == [
        "Martin Luther King Jr. Day"
    ]
    for closure in ("2024-12-24", "2025-01-09", "2025-12-24", "2025-12-26"):
        assert dt.date.fromisoformat(closure) not in rows
    assert dt.date(2026, 12, 24) not in rows


def test_ca_labour_code_days_without_easter_monday_or_fixed_substitutes() -> None:
    rows = by_date("CA")
    for year in YEARS:
        assert easter(year) + dt.timedelta(days=1) not in rows
        assert dt.date(year, 9, 30) in rows
        assert sum(day.year == year for day in rows) == len(ca_expected(year))
    assert dt.date(2027, 12, 27) not in rows
    assert dt.date(2028, 1, 3) not in rows


def test_br_feriado_nacional_without_ponto_facultativo() -> None:
    rows = by_date("BR")
    for year in YEARS:
        assert not br_facultativo(year) & set(rows)
        assert easter(year) - dt.timedelta(days=2) in rows
        assert dt.date(year, 11, 20) in rows

    # MGI 10.334/2026: bridge day and the moved civil servants' observance.
    excluded = load_review("BR").years["2027"].excluded_dates
    assert {dt.date(2027, 5, 28), dt.date(2027, 11, 1)} <= excluded
    assert excluded.isdisjoint(rows)


def test_production_check_has_no_federal_issue() -> None:
    result = check_repository(
        REPOSITORY, default_check_year(REPOSITORY), PythonHolidaysProvider()
    )
    assert [str(issue) for issue in result.issues if issue.country in COUNTRIES] == []
    payloads = {REPOSITORY / f"api/holidays/{code.lower()}.json" for code in COUNTRIES}
    assert payloads.isdisjoint(result.mismatches)


@pytest.mark.parametrize("code", COUNTRIES)
def test_label_rules_cover_every_legal_date(code: str) -> None:
    for year in YEARS:
        legal = set(actual_labels(code, year))
        if code == "US":
            assert legal == set(us_actual(year))
            assert legal <= EXPECTED[code](year)
        else:
            assert legal == EXPECTED[code](year)


@pytest.mark.parametrize("code", COUNTRIES)
def test_labels_name_the_holiday_of_their_legal_date(code: str) -> None:
    assert label_problems(code, load_records(code)) == []


def relabel(code: str, day: str, **fields: str) -> tuple[HolidayRecord, ...]:
    """Change name/en/ko of the single row on ``day``; dates stay unchanged."""
    hits = [row for row in load_records(code) if str(row.date) == day]
    assert len(hits) == 1, (code, day)
    old = hits[0]
    new = old.model_copy(
        update={
            "name": fields.get("name", old.name),
            "description": Description(
                en=fields.get("en", old.description.en),
                ko=fields.get("ko", old.description.ko),
            ),
        }
    )
    assert new != old
    return tuple(new if row is old else row for row in load_records(code))


def flagged(code: str, day: str, records: tuple[HolidayRecord, ...]) -> bool:
    return any(f"{code} {day} " in issue for issue in label_problems(code, records))


@pytest.mark.parametrize(
    ("code", "day", "fields"),
    [
        ("US", "2027-11-25", {"name": "Labor Day", "en": "Labor Day", "ko": "노동절"}),
        ("CA", "2026-12-26", {"ko": "크리스마스"}),
        ("CA", "2028-09-30", {"name": "Remembrance Day", "en": "Remembrance Day"}),
        ("BR", "2027-04-21", {"ko": "독립기념일"}),
        ("BR", "2026-11-15", {"en": "Black Awareness Day"}),
        ("BR", "2028-01-01", {"ko": "크리스마스(신정)"}),
        ("US", "2027-02-15", {"ko": "현충일"}),
    ],
)
def test_wrong_holiday_label_on_correct_date_rejected(
    code: str, day: str, fields: dict[str, str]
) -> None:
    rows = relabel(code, day, **fields)
    assert flagged(code, day, rows)
    assert problems(code, rows)


@pytest.mark.parametrize(
    ("day", "fields"),
    [
        ("2027-12-24", {"ko": "크리스마스"}),  # observed row with the actual label
        ("2027-07-04", {"name": "Independence Day (observed)"}),  # actual as observed
        ("2027-07-04", {"ko": "독립기념일 대체 휴일"}),
        ("2028-11-10", {"name": "Veterans Day", "en": "Veterans Day"}),
        (
            "2028-11-10",
            {
                "name": "Labor Day (observed)",
                "en": "Labor Day (observed)",
                "ko": "노동절 대체 휴일",
            },
        ),
        ("2027-12-31", {"ko": "크리스마스 대체 휴일"}),  # wrong base across the year
    ],
)
def test_observed_and_actual_label_confusion_rejected(
    day: str, fields: dict[str, str]
) -> None:
    rows = relabel("US", day, **fields)
    assert flagged("US", day, rows)
    assert problems("US", rows)


@pytest.mark.parametrize(
    ("code", "day", "fields"),
    [
        ("US", "2027-02-15", {"name": "Presidents' Day", "en": "Presidents' Day"}),
        ("US", "2026-07-03", {"name": "Independence Day (observed)"}),
        ("CA", "2027-09-06", {"name": "Labour Day"}),
        ("BR", "2027-04-21", {"name": "Tiradentes Day", "en": "Tiradentes Day"}),
        ("BR", "2026-01-01", {"name": "Universal Fraternization Day"}),
    ],
)
def test_established_name_variants_on_correct_date_accepted(
    code: str, day: str, fields: dict[str, str]
) -> None:
    assert not flagged(code, day, relabel(code, day, **fields))


def mutate(
    code: str,
    *,
    drop: tuple[str, ...] = (),
    add: tuple[HolidayRecord, ...] = (),
    rename: dict[str, str] | None = None,
) -> tuple[HolidayRecord, ...]:
    renamed = rename or {}
    rows = [
        row.model_copy(update={"name": renamed.get(str(row.date), row.name)})
        for row in load_records(code)
        if str(row.date) not in drop
    ]
    return tuple(sorted((*rows, *add), key=lambda row: (row.date, row.name)))


def test_observed_only_independence_day_rejected() -> None:
    assert problems("US", mutate("US", drop=("2026-07-04",)))


def test_observed_only_year_end_rejected() -> None:
    assert problems("US", mutate("US", drop=("2028-01-01",)))
    moved = record(
        "New Year's Day (observed)", dt.date(2028, 1, 1), HolidayType.NATIONAL
    )
    assert problems("US", mutate("US", drop=("2027-12-31",), add=(moved,)))


def test_regional_inauguration_name_rejected() -> None:
    renamed = {"2025-01-20": "Martin Luther King Jr. Day / Inauguration Day"}
    assert problems("US", mutate("US", rename=renamed))


def test_regional_easter_monday_rejected() -> None:
    for kind in (HolidayType.REGIONAL, HolidayType.NATIONAL):
        extra = record("Easter Monday", dt.date(2026, 4, 6), kind)
        assert problems("CA", mutate("CA", add=(extra,)))


def test_regional_employer_substitute_rejected() -> None:
    extra = record(
        "Christmas Day (observed)", dt.date(2027, 12, 27), HolidayType.NATIONAL
    )
    assert problems("CA", mutate("CA", add=(extra,)))


def test_facultativo_carnival_retyped_rejected() -> None:
    extra = record("Carnival Tuesday", dt.date(2026, 2, 17), HolidayType.OBSERVANCE)
    assert problems("BR", mutate("BR", add=(extra,)))


def test_facultativo_half_day_eve_rejected() -> None:
    for day in (dt.date(2026, 12, 24), dt.date(2026, 12, 31)):
        extra = record("Christmas Eve", day, HolidayType.OBSERVANCE)
        assert problems("BR", mutate("BR", add=(extra,)))


def test_swapped_equal_count_date_rejected() -> None:
    moved = record("Black Awareness Day", dt.date(2026, 11, 21), HolidayType.NATIONAL)
    rows = mutate("BR", drop=("2026-11-20",), add=(moved,))
    assert len(rows) == len(load_records("BR"))
    assert problems("BR", rows)


def test_missing_official_date_rejected() -> None:
    for code, day in (("US", "2027-06-18"), ("CA", "2028-10-09"), ("BR", "2027-03-26")):
        assert problems(code, mutate(code, drop=(day,))), (code, day)


def test_extra_official_date_rejected() -> None:
    extra = record("Civic Holiday", dt.date(2027, 8, 2), HolidayType.NATIONAL)
    assert problems("CA", mutate("CA", add=(extra,)))
    extra = record("Corpus Christi", dt.date(2028, 6, 15), HolidayType.NATIONAL)
    assert problems("BR", mutate("BR", add=(extra,)))
