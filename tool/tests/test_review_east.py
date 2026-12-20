"""Official review of KR, JP and TW holidays for 2024-2028 (plan row 5).

The payloads under ``api/holidays`` are checked against ``data/reviews`` with
``review_country`` and the holidays 0.111 baseline. Rule checks below derive
their expectations from the statutes, not from the review date lists.
"""

from __future__ import annotations

import datetime as dt
from functools import cache
from importlib.metadata import version
from pathlib import Path

import pytest

from tool.holiday_sync import CountryReview, HolidayRecord, HolidayType
from tool.holiday_sync.models import (
    CountryPayload,
    Description,
    Overrides,
    ReviewStatus,
    ReviewYear,
)
from tool.holiday_sync.providers import PythonHolidaysProvider
from tool.holiday_sync.review import ComparedRecords, review_country

REPOSITORY = Path(__file__).resolve().parents[2]
COUNTRIES = ("KR", "JP", "TW")
YEARS = range(2024, 2029)
VERIFIED_YEARS = range(2024, 2028)
SATURDAY, SUNDAY = 5, 6


def _date(value: str) -> dt.date:
    return dt.date.fromisoformat(value)


@cache
def _review(code: str) -> CountryReview:
    path = REPOSITORY / f"data/reviews/{code.lower()}.json"
    return CountryReview.model_validate_json(path.read_text(encoding="utf-8"))


@cache
def _records(code: str) -> tuple[HolidayRecord, ...]:
    path = REPOSITORY / f"api/holidays/{code.lower()}.json"
    payload = CountryPayload.model_validate_json(path.read_text(encoding="utf-8"))
    return tuple(record for record in payload.holidays if record.date.year in YEARS)


@cache
def _baseline(code: str) -> tuple[HolidayRecord, ...]:
    return PythonHolidaysProvider().holidays_for(code, list(YEARS))


@cache
def _overrides() -> Overrides:
    path = REPOSITORY / "data/overrides.json"
    return Overrides.model_validate_json(path.read_text(encoding="utf-8"))


def _year(code: str, year: int) -> ReviewYear:
    review = _review(code).year(year)
    assert review is not None, f"{code} {year} has no review"
    return review


def _issues(code: str, records: tuple[HolidayRecord, ...]) -> list[str]:
    result = review_country(
        code,
        ComparedRecords(existing=records, merged=records, baseline=_baseline(code)),
        overrides=_overrides(),
        review=_review(code),
    )
    return [str(issue) for issue in result.issues]


def _dates(code: str) -> set[dt.date]:
    return {record.date for record in _records(code)}


def _on(code: str, day: str) -> list[HolidayRecord]:
    return [record for record in _records(code) if record.date == _date(day)]


def _added(code: str, day: str, name: str) -> tuple[HolidayRecord, ...]:
    extra = HolidayRecord(
        name=name,
        date=_date(day),
        type=HolidayType.NATIONAL,
        description=Description(en=name, ko="가짜 휴일"),
    )
    return (*_records(code), extra)


def _without(code: str, *days: str) -> tuple[HolidayRecord, ...]:
    removed = {_date(day) for day in days}
    return tuple(record for record in _records(code) if record.date not in removed)


def _is_observed(code: str, day: dt.date) -> bool:
    """Return whether a record on ``day`` is a substitute (대체 휴일) day."""
    return any(
        "대체" in record.description.ko
        for record in _records(code)
        if record.date == day
    )


def _has_hangul(text: str) -> bool:
    return any("\uac00" <= char <= "\ud7a3" for char in text)


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> dt.date:
    first = dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + dt.timedelta(days=offset + 7 * (nth - 1))


# Normal behavior -----------------------------------------------------------


def test_fifteen_country_years_are_reviewed() -> None:
    assert version("holidays") == "0.111"
    for code in COUNTRIES:
        assert sorted(_review(code).years) == [str(year) for year in YEARS]
        for year in VERIFIED_YEARS:
            assert _year(code, year).status is ReviewStatus.VERIFIED, (code, year)
        assert _year(code, 2028).status is ReviewStatus.PROVISIONAL, code
        for year in YEARS:
            assert all(
                source.url.startswith("https://")
                for source in _year(code, year).sources
            )


@pytest.mark.parametrize("code", COUNTRIES)
def test_review_country_has_no_issues(code: str) -> None:
    assert _issues(code, _records(code)) == []


def test_kr_announced_positive_dates() -> None:
    dates = _dates("KR")
    for day in ("2024-10-01", "2025-01-27", "2025-03-03", "2025-06-03"):
        assert _date(day) in dates, day
        assert _date(day) in _year("KR", _date(day).year).official_dates, day
    for day in ("2024-09-19", "2025-01-31"):
        assert _date(day) not in dates, day
        assert _date(day) in _year("KR", _date(day).year).excluded_dates, day


def test_kr_2026_labor_and_constitution_keep_names() -> None:
    for day, name, korean in (
        ("2026-05-01", "Labor Day", "노동절"),
        ("2026-07-17", "Constitution Day", "제헌절"),
    ):
        [record] = _on("KR", day)
        assert (record.name, record.description.ko) == (name, korean)
        assert record.type is HolidayType.NATIONAL


def test_kr_2028_october_third_is_one_combined_record() -> None:
    [record] = _on("KR", "2028-10-03")
    assert record.name == "Chuseok; National Foundation Day"
    assert {"개천절", "추석"} <= set(record.description.ko.split("; "))
    assert _date("2028-10-03") in _year("KR", 2028).official_dates


def test_kr_substitutes_follow_the_regulation() -> None:
    """관공서의 공휴일에 관한 규정 제3조 for fixed-date holidays.

    Eligible days on a weekend move to the first later weekday that is not
    already a holiday. 현충일 and 1월 1일 are not eligible.
    """
    for year in VERIFIED_YEARS:
        official = _year("KR", year).official_dates
        eligible = ["03-01", "05-05", "08-15", "10-03", "10-09", "12-25"]
        if year >= 2026:
            eligible += ["05-01", "07-17"]
        for month_day in eligible:
            original = _date(f"{year}-{month_day}")
            assert original in official, original
            if original.weekday() < SATURDAY:
                continue
            substitute = original + dt.timedelta(days=1)
            while substitute.weekday() >= SATURDAY or (
                substitute in official and not _is_observed("KR", substitute)
            ):
                substitute += dt.timedelta(days=1)
            assert substitute in official, (original, substitute)
            assert _is_observed("KR", substitute), substitute
        memorial = dt.date(year, 6, 6)
        if memorial.weekday() >= SATURDAY:
            following = memorial + dt.timedelta(days=7 - memorial.weekday())
            assert following not in official, following


def test_jp_citizens_holiday_and_substitute_holiday() -> None:
    for day in ("2026-09-22", "2027-03-22", "2024-08-11", "2024-08-12"):
        assert _date(day) in _dates("JP"), day
        assert _date(day) in _year("JP", _date(day).year).official_dates, day
    assert _date("2027-03-21").weekday() == SUNDAY
    assert _date("2026-09-21") in _dates("JP")
    assert _date("2026-09-23") in _dates("JP")


def test_tw_statute_days_and_observed_days() -> None:
    """紀念日及節日實施條例 (2025-05-28) §4, §6 and §8 補假.

    A memorial day on Saturday is observed the Friday before, on Sunday the
    next working day. Labor Day became a day off for everyone with the
    statute, so 2024 and 2025 May 1 stay out.
    """
    dates = _dates("TW")
    for day in ("2025-09-28", "2025-10-25", "2025-12-25", "2026-05-01"):
        assert _date(day) in dates, day
    for day in ("2024-05-01", "2025-05-01"):
        assert _date(day) not in dates, day
        assert _date(day) in _year("TW", _date(day).year).excluded_dates, day
    memorial = ("01-01", "02-28", "04-04", "05-01", "09-28", "10-10", "10-25", "12-25")
    for year in (2026, 2027):
        official = (
            _year("TW", year).official_dates | _year("TW", year + 1).official_dates
        )
        for month_day in memorial:
            original = _date(f"{year}-{month_day}")
            assert original in official, original
            if original.weekday() == SATURDAY:
                observed = original - dt.timedelta(days=1)
            elif original.weekday() == SUNDAY:
                observed = original + dt.timedelta(days=1)
                while observed in official and not _is_observed("TW", observed):
                    observed += dt.timedelta(days=1)
            else:
                continue
            assert observed in official, (original, observed)
            assert _is_observed("TW", observed), (original, observed)
    assert _date("2027-12-31") in dates


def test_provisional_2028_lists_only_statutory_dates() -> None:
    fixed = {
        "KR": {
            *(
                _date(f"2028-{day}")
                for day in (
                    "01-01",
                    "03-01",
                    "05-01",
                    "05-05",
                    "06-06",
                    "07-17",
                    "08-15",
                    "10-03",
                    "10-09",
                    "12-25",
                )
            ),
            _date("2028-04-12"),
        },
        "JP": {
            *(
                _date(f"2028-{day}")
                for day in (
                    "01-01",
                    "02-11",
                    "02-23",
                    "04-29",
                    "05-03",
                    "05-04",
                    "05-05",
                    "08-11",
                    "11-03",
                    "11-23",
                )
            ),
            _nth_weekday(2028, 1, 0, 2),
            _nth_weekday(2028, 7, 0, 3),
            _nth_weekday(2028, 9, 0, 3),
            _nth_weekday(2028, 10, 0, 2),
        },
        "TW": {
            _date(f"2028-{day}")
            for day in (
                "01-01",
                "02-28",
                "04-04",
                "05-01",
                "09-28",
                "10-10",
                "10-25",
                "12-25",
            )
        },
    }
    projected = {
        "KR": ("2028-01-27", "2028-05-02", "2028-10-05"),
        "JP": ("2028-03-20", "2028-09-22"),
        "TW": ("2028-01-26", "2028-05-28", "2028-10-03"),
    }
    for code in COUNTRIES:
        assert _year(code, 2028).official_dates == fixed[code], code
        assert fixed[code] <= _dates(code), code
        for day in projected[code]:
            assert _date(day) in _dates(code), day
            assert _date(day) not in _year(code, 2028).official_dates, day


# Provisional 2028 lunar dates, written out from the sources and not read
# from data/reviews, so a wrong day fails even while 2028 is not curated.
# KR: KASI calendarData 2028 (pre-publication, not the 월력요항). The KST new
# moon puts 설날 on 01-27 (block 01-26..28), one day after CN/TW; 추석
# 10-03 coincides with 개천절, so 규정 제3조 adds 10-05.
# TW: 紀念日及節日實施條例 §6 (小年夜 to 初三 = 01-24..28, 端午 05-28,
# 中秋 10-03) and §8 補假 for 端午 on a Sunday (05-29).
LUNAR_2028: dict[str, dict[str, str]] = {
    "KR": {
        "2028-01-26": "Korean New Year",
        "2028-01-27": "Korean New Year",
        "2028-01-28": "Korean New Year",
        "2028-05-02": "Buddha's Birthday",
        "2028-10-02": "Chuseok",
        "2028-10-03": "Chuseok",
        "2028-10-04": "Chuseok",
        "2028-10-05": "Chuseok",
    },
    "TW": {
        "2028-01-24": "Chinese New Year",
        "2028-01-25": "Chinese New Year",
        "2028-01-26": "Chinese New Year",
        "2028-01-27": "Chinese New Year",
        "2028-01-28": "Chinese New Year",
        "2028-05-28": "Dragon Boat Festival",
        "2028-05-29": "Dragon Boat Festival",
        "2028-10-03": "Mid-Autumn Festival",
    },
}
LUNAR_2028_OBSERVED = {"KR": {"2028-10-05"}, "TW": {"2028-05-29"}}
LUNAR_2028_ABSENT = {
    "KR": ("2028-01-25", "2028-01-29", "2028-10-01", "2028-10-06"),
    "TW": ("2028-01-23", "2028-01-29", "2028-01-30", "2028-05-27", "2028-10-04"),
}
# Solar statutory days that share a date with a lunar one.
LUNAR_2028_STATUTORY = {"KR": {"2028-10-03"}, "TW": set[str]()}


def _lunar_problems(code: str, records: tuple[HolidayRecord, ...]) -> list[str]:
    """List the departures of ``records`` from the 2028 lunar facts."""
    problems: list[str] = []
    for day, name in LUNAR_2028[code].items():
        rows = [record for record in records if record.date == _date(day)]
        if not any(name in record.name for record in rows):
            problems.append(f"{code} {day} missing {name}")
        observed = any("대체" in record.description.ko for record in rows)
        if observed != (day in LUNAR_2028_OBSERVED[code]):
            problems.append(f"{code} {day} observed={observed}")
    problems.extend(
        f"{code} {day} unexpected"
        for day in LUNAR_2028_ABSENT[code]
        if any(record.date == _date(day) for record in records)
    )
    return problems


@pytest.mark.parametrize("code", ["KR", "TW"])
def test_provisional_2028_lunar_dates_match_sources(code: str) -> None:
    review = _year(code, 2028)
    assert review.status is ReviewStatus.PROVISIONAL
    assert _lunar_problems(code, _records(code)) == []
    for day in LUNAR_2028[code]:
        claimed = _date(day) in review.official_dates
        assert claimed == (day in LUNAR_2028_STATUTORY[code]), day


def test_kr_2028_cn_lunar_shift_is_rejected() -> None:
    """설날 moved to the CN/TW block (01-25..27) must fail without curation."""
    [moved] = _on("KR", "2028-01-28")
    shifted = (
        *_without("KR", "2028-01-28"),
        moved.model_copy(update={"date": _date("2028-01-25")}),
    )
    assert _lunar_problems("KR", shifted) == [
        "KR 2028-01-28 missing Korean New Year",
        "KR 2028-01-25 unexpected",
    ]


@pytest.mark.parametrize("code", COUNTRIES)
def test_korean_labels_are_korean(code: str) -> None:
    for record in _records(code):
        assert record.type is HolidayType.NATIONAL, record
        assert _has_hangul(record.description.ko), record
        assert not _has_hangul(record.description.en), record
        assert record.description.ko != record.description.en, record


# Failure cases ---------------------------------------------------------------


def test_false_substitute_is_rejected() -> None:
    assert _issues("KR", _records("KR")) == []
    for day in ("2026-06-08", "2027-06-07"):
        issues = _issues("KR", _added("KR", day, "현충일 대체 휴일"))
        assert f"KR {day} unofficial-output" in " ".join(issues), issues
        assert f"KR {day} excluded-present" in " ".join(issues), issues


def _expected_missing(code: str, day: str) -> list[str]:
    """Return the exact issues for one official date dropped from the output.

    ``official-missing`` is always reported. A ``baselineOnly`` line is
    expected only for a curated year whose review is not verified and
    does not exclude the date, for each baseline row on that date.
    """
    review = _year(code, _date(day).year)
    detail = f"{review.status} official date absent from output"
    expected = [f"{code} {day} official-missing: {detail}"]
    curated = _date(day).year in _overrides().curated_years.get(code, ())
    if (
        curated
        and review.status is not ReviewStatus.VERIFIED
        and _date(day) not in review.excluded_dates
    ):
        expected.extend(
            f"{code} {day} baselineOnly: unresolved {row.name!r}"
            for row in _baseline(code)
            if row.date == _date(day)
        )
    return sorted(expected)


def test_missing_election_is_rejected() -> None:
    assert _issues("KR", _records("KR")) == []
    names_2028 = [row.name for row in _baseline("KR") if row.date.year == 2028]
    assert "National Assembly Election Day" in names_2028
    for day in ("2025-06-03", "2028-04-12", "2024-04-10"):
        expected = _expected_missing("KR", day)
        assert sorted(_issues("KR", _without("KR", day))) == expected, day
        baseline_only = [line for line in expected if "baselineOnly" in line]
        if _year("KR", _date(day).year).status is ReviewStatus.VERIFIED:
            assert baseline_only == [], day
    curated = 2028 in _overrides().curated_years.get("KR", ())
    assert [
        line for line in _expected_missing("KR", "2028-04-12") if "baselineOnly" in line
    ] == (
        ["KR 2028-04-12 baselineOnly: unresolved 'National Assembly Election Day'"]
        if curated
        else []
    )


@pytest.mark.parametrize(
    "day", ["2024-04-06", "2025-02-01", "2026-02-14", "2026-02-21", "2026-02-22"]
)
def test_ordinary_weekend_is_rejected(day: str) -> None:
    assert _issues("TW", _records("TW")) == []
    assert _date(day).weekday() >= SATURDAY
    issues = _issues("TW", _added("TW", day, "Lunar New Year Holiday"))
    assert f"TW {day} excluded-present" in " ".join(issues), issues
    assert f"TW {day} unofficial-output" in " ".join(issues), issues


@pytest.mark.parametrize(
    ("code", "moved", "target"),
    [
        ("KR", "2026-03-02", "2026-03-03"),
        ("JP", "2027-03-22", "2027-03-23"),
        ("TW", "2026-02-20", "2026-02-21"),
    ],
)
def test_equal_count_swap_is_rejected(code: str, moved: str, target: str) -> None:
    assert _issues(code, _records(code)) == []
    [record] = _on(code, moved)
    swapped = (
        *_without(code, moved),
        record.model_copy(update={"date": _date(target)}),
    )
    assert len(swapped) == len(_records(code))
    issues = " ".join(_issues(code, swapped))
    assert f"{code} {moved} official-missing" in issues
    assert f"{code} {target} unofficial-output" in issues


@pytest.mark.parametrize("code", COUNTRIES)
@pytest.mark.parametrize("year", list(VERIFIED_YEARS))
def test_missing_or_extra_official_date_is_rejected(code: str, year: int) -> None:
    assert _issues(code, _records(code)) == []
    official = sorted(_year(code, year).official_dates)
    for day in official:
        assert _issues(code, _without(code, day.isoformat())), day
    extra = dt.date(year, 11, 2)
    while extra in official or extra.weekday() >= SATURDAY:
        extra += dt.timedelta(days=1)
    issues = _issues(code, _added(code, extra.isoformat(), "Extra"))
    assert f"{code} {extra} unofficial-output" in " ".join(issues), issues
