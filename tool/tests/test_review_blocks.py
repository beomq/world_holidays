"""China and Vietnam: announced holiday blocks, make-up working days, reviews.

Expected dates are typed from the official notices, not read from generated
output: the State Council holiday notices of 2023-10-25, 2024-11-12,
2025-11-04 and 2026-11-05, State Council Decree No. 795 for 2028, and the
Vietnamese labour code with the 2024-2027 government schedules, the 2026
culture resolution and the 2026 labour law amendment (see ``data/reviews``).

The review runs as if CN and VN were curated for 2024-2028 (the candidate
overrides), so the provisional 2028 year must settle every baseline guess
with a named difference entry, and no entry may cover anything else.
"""

from __future__ import annotations

import datetime as dt
import logging
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tool.holiday_sync.models import (
    CountryPayload,
    CountryReview,
    Description,
    HolidayRecord,
    HolidayType,
    Overrides,
    ReviewDifference,
    ReviewStatus,
)
from tool.holiday_sync.providers import PythonHolidaysProvider
from tool.holiday_sync.review import ComparedRecords, ReviewIssue, review_country

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

REPOSITORY = Path(__file__).resolve().parents[2]
LOG = logging.getLogger(__name__)
YEARS = (2024, 2025, 2026, 2027, 2028)
NOT_VERIFIED = "not verified as of 2026-12-20"


def _days(year: int, *specs: str) -> frozenset[dt.date]:
    """Expand ``MM-DD`` and inclusive ``MM-DD~MM-DD`` items of one year."""
    days: set[dt.date] = set()
    for item in " ".join(specs).split():
        first, _, last = item.partition("~")
        start = dt.date.fromisoformat(f"{year}-{first}")
        end = dt.date.fromisoformat(f"{year}-{last or first}")
        days.update(
            start + dt.timedelta(days=offset)
            for offset in range((end - start).days + 1)
        )
    return frozenset(days)


CN_OFFICIAL = {
    2024: _days(
        2024,
        "01-01 02-10~02-17 04-04~04-06 05-01~05-05",
        "06-10 09-15~09-17 10-01~10-07",
    ),
    2025: _days(
        2025, "01-01 01-28~02-04 04-04~04-06 05-01~05-05", "05-31~06-02 10-01~10-08"
    ),
    2026: _days(
        2026,
        "01-01~01-03 02-15~02-23 04-04~04-06 05-01~05-05",
        "06-19~06-21 09-25~09-27 10-01~10-07",
    ),
    2027: _days(
        2027,
        "01-01~01-03 02-05~02-13 04-03~04-05 05-01~05-05",
        "06-09 09-15 10-01~10-07",
    ),
    # Provisional: 国令第795号 Art.2 statutory days; the 2028 notice is not
    # verified as of 2026-12-20.
    2028: _days(2028, "01-01 01-25~01-28 04-04 05-01~05-02 05-28 10-01~10-03"),
}
CN_WORKING_DAYS = {
    2024: _days(2024, "02-04 02-18 04-07 04-28 05-11 09-14 09-29 10-12"),
    2025: _days(2025, "01-26 02-08 04-27 09-28 10-11"),
    2026: _days(2026, "01-04 02-14 02-28 05-09 09-20 10-10"),
    2027: _days(2027, "01-31 02-14 05-08 09-26 10-09"),
    2028: frozenset[dt.date](),
}
CN_DAY_COUNTS = {2024: 28, 2025: 28, 2026: 33, 2027: 29}
CN_NEW_YEAR = {
    2024: dt.date(2024, 2, 10),
    2025: dt.date(2025, 1, 29),
    2026: dt.date(2026, 2, 17),
}

VN_OFFICIAL = {
    2024: _days(2024, "01-01 02-08~02-14 04-18 04-30~05-01 09-02~09-03"),
    2025: _days(2025, "01-01 01-27~01-31 04-07 04-30~05-01 09-01~09-02"),
    2026: _days(2026, "01-01 02-16~02-20 04-26~04-27 04-30~05-01 09-01~09-02 11-24"),
    2027: _days(2027, "01-01 02-04~02-10 04-16 04-30~05-03 07-27 09-02~09-03 11-24"),
    # Provisional: statutory days, Art.111 nghỉ bù and Tet days common to
    # every employer option; 27/7 and 24/11 from the 2027 amendment. 01-03
    # and 09-04 are nghỉ bù under the Saturday-Sunday weekly rest of the
    # government schedules (09-04 under either adjacent-day choice).
    2028: _days(
        2028, "01-01 01-03 01-25~01-27 04-04 04-30~05-02 07-27 09-02 09-04 11-24"
    ),
}
# Baseline guesses for 2028 that only the unverified notices can settle:
# each needs a named baselineOnly difference, never ``dates`` or ``excluded``.
BASELINE_ONLY_2028 = {
    "CN": {
        dt.date(2028, 1, 3): "New Year's Day (observed)",
        dt.date(2028, 5, 29): "Dragon Boat Festival (observed)",
        dt.date(2028, 10, 4): "National Day (observed)",
    },
    "VN": {
        dt.date(2028, 1, 24): "29 of Lunar New Year",
        dt.date(2028, 1, 28): "Third Day of Lunar New Year",
        dt.date(2028, 1, 29): "Fourth Day of Lunar New Year",
        dt.date(2028, 9, 1): "National Day",
    },
}
# Korean wording that names the wrong event or reads as a literal gloss.
WRONG_KOREAN = {
    "중국 신정": "solar 1 January, not the lunar Spring Festival",
    "황금주간": "literal 'Golden Week' gloss; use 연휴",
    "국제 신정": "use 신정",
}

# Day names fixed by the Hong Kong Observatory Gregorian-lunar tables
# (hko.gov.hk/tc/gts/time/calendar/text/files/T{2024..2028}c.txt): 清明 is
# 2024-04-04, 2025-04-04, 2026-04-05, 2027-04-05 and 2028-04-04; 正月初一 is
# 2025-01-29, 2027-02-06 and 2028-01-26, so 2025-01-28 (廿九) is 除夕 and
# 2027-02-04 is 廿八, a plain Tet holiday rather than the 29th.
LUNAR_DAY_NAMES = {
    "CN": {
        dt.date(2024, 4, 4): "Qing Ming Jie",
        dt.date(2025, 4, 4): "Qing Ming Jie",
        dt.date(2026, 4, 5): "Qing Ming Jie",
        dt.date(2027, 4, 5): "Tomb-Sweeping Day",
        dt.date(2028, 4, 4): "Tomb-Sweeping Day",
        dt.date(2025, 1, 28): "Spring Festival Eve",
    },
    "VN": {
        dt.date(2027, 2, 4): "Tet Holiday",
        dt.date(2027, 2, 6): "Lunar New Year",
        dt.date(2027, 2, 7): "Second Day of Lunar New Year",
        dt.date(2028, 1, 26): "Lunar New Year",
        dt.date(2028, 1, 27): "Second Day of Lunar New Year",
        # 除夕, the last day of the lunar year (the day before 正月初一
        # 2024-02-10, 2025-01-29, 2026-02-17, 2027-02-06 and 2028-01-26),
        # in the reviewed vocabulary of each year.
        dt.date(2024, 2, 9): "Vietnamese New Year's Eve",
        dt.date(2025, 1, 28): "Vietnamese New Year's Eve",
        dt.date(2026, 2, 16): "Vietnamese New Year's Eve",
        dt.date(2027, 2, 5): "Lunar New Year's Eve",
        dt.date(2028, 1, 25): "Lunar New Year's Eve",
    },
}
# Names that mean the 清明 solar term itself; the block days around it are
# "Qing Ming Jie holiday", so each year carries exactly one of these dates.
QING_MING_TERM_NAMES = frozenset({"Qing Ming Jie", "Tomb-Sweeping Day"})
VN_NOT_HOLIDAYS = {
    dt.date(2024, 4, 29): "state-sector swap",
    dt.date(2024, 5, 4): "make-up working day",
    dt.date(2024, 8, 31): "adjacent weekend",
    dt.date(2025, 2, 1): "adjacent weekend",
    dt.date(2025, 4, 26): "make-up working day (Working Day for May 2)",
    dt.date(2025, 5, 2): "state-sector swap",
    dt.date(2025, 11, 24): "Culture Day before 2026-07-01",
    dt.date(2026, 1, 2): "state-sector swap",
    dt.date(2026, 1, 10): "make-up working day",
    dt.date(2026, 2, 21): "adjacent weekend",
    dt.date(2026, 7, 27): "27/7 before 2027-03-01",
    dt.date(2026, 8, 22): "make-up working day",
    dt.date(2026, 8, 31): "state-sector swap",
}


def _payload(code: str) -> tuple[HolidayRecord, ...]:
    path = REPOSITORY / f"api/holidays/{code.lower()}.json"
    return CountryPayload.model_validate_json(path.read_text(encoding="utf-8")).holidays


def _review(code: str) -> CountryReview:
    path = REPOSITORY / f"data/reviews/{code.lower()}.json"
    return CountryReview.model_validate_json(path.read_text(encoding="utf-8"))


def candidate_overrides(code: str) -> Overrides:
    """Return the live overrides with ``code`` curated for every test year."""
    live = Overrides.model_validate_json(
        (REPOSITORY / "data/overrides.json").read_text(encoding="utf-8")
    )
    curated = {**live.curated_years, code: YEARS}
    return live.model_copy(update={"curated_years": curated})


@cache
def _baseline(code: str) -> tuple[HolidayRecord, ...]:
    return PythonHolidaysProvider().holidays_for(code, YEARS)


def _record(day: dt.date, name: str) -> HolidayRecord:
    return HolidayRecord(
        name=name,
        date=day,
        type=HolidayType.NATIONAL,
        description=Description(en=name, ko="휴일"),
    )


def _set_problems(
    expected: Mapping[int, frozenset[dt.date]],
    records: Iterable[HolidayRecord],
) -> list[str]:
    dates = {record.date for record in records}
    problems: list[str] = []
    for year, official in sorted(expected.items()):
        actual = {day for day in dates if day.year == year}
        missing = sorted(str(day) for day in official - actual)
        extra = sorted(str(day) for day in actual - official)
        if missing or extra:
            problems.append(f"{year} missing={missing} extra={extra}")
    return problems


def cn_problems(records: tuple[HolidayRecord, ...]) -> list[str]:
    """Return every way the China records differ from the notices."""
    problems = _set_problems(CN_OFFICIAL, records)
    working = frozenset[dt.date]().union(*CN_WORKING_DAYS.values())
    problems.extend(
        f"{record.date} make-up working day listed as {record.name!r}"
        for record in records
        if record.date in working
    )
    for year, new_year in CN_NEW_YEAR.items():
        labelled = sorted(
            record.date
            for record in records
            if record.date.year == year and record.name == "Chinese New Year"
        )
        if labelled != [new_year]:
            problems.append(f"{year} 'Chinese New Year' on {labelled}, not {new_year}")
    return problems


def vn_problems(records: tuple[HolidayRecord, ...]) -> list[str]:
    """Return every way the Vietnam records differ from the official sets."""
    problems = _set_problems(VN_OFFICIAL, records)
    problems.extend(
        f"{record.date} {VN_NOT_HOLIDAYS[record.date]}: {record.name!r}"
        for record in records
        if record.date in VN_NOT_HOLIDAYS
    )
    problems.extend(
        f"{record.date} working day or observance: {record.name!r}"
        for record in records
        if record.type is not HolidayType.NATIONAL
        or "working day" in record.name.lower()
    )
    return problems


def _issues(
    code: str,
    merged: tuple[HolidayRecord, ...],
    review: CountryReview | None,
) -> tuple[ReviewIssue, ...]:
    result = review_country(
        code,
        ComparedRecords(
            existing=_payload(code), merged=merged, baseline=_baseline(code)
        ),
        overrides=candidate_overrides(code),
        review=_review(code) if review is None else review,
    )
    for issue in result.issues:
        LOG.info("review: %s", issue)
    return result.issues


def review_issues(
    code: str,
    merged: tuple[HolidayRecord, ...],
    review: CountryReview | None = None,
) -> set[str]:
    """Run the generator review on ``merged`` and return each issue line."""
    return {str(issue) for issue in _issues(code, merged, review)}


def review_issue_kinds(
    code: str,
    merged: tuple[HolidayRecord, ...],
    review: CountryReview | None = None,
) -> set[str]:
    """Run the generator review on ``merged`` and return the issue kinds."""
    return {issue.kind for issue in _issues(code, merged, review)}


def korean_problems(records: Iterable[HolidayRecord]) -> list[str]:
    """Return records whose Korean description uses known wrong wording."""
    return [
        f"{record.date} {record.description.ko!r}: {why}"
        for record in records
        for wrong, why in WRONG_KOREAN.items()
        if wrong in record.description.ko
    ]


def lunar_name_problems(code: str, records: Iterable[HolidayRecord]) -> list[str]:
    """Return HKO solar-term and lunar days that carry a different name."""
    by_date: dict[dt.date, set[str]] = {}
    for record in records:
        by_date.setdefault(record.date, set()).add(record.name)
    return [
        f"{day} {sorted(by_date.get(day, set()))}, not {name!r}"
        for day, name in sorted(LUNAR_DAY_NAMES[code].items())
        if by_date.get(day) != {name}
    ]


def solar_term_problems(records: Iterable[HolidayRecord]) -> list[str]:
    """Return CN years whose 清明 solar-term name is not on exactly its HKO day."""
    expected: dict[int, set[dt.date]] = {}
    for day, name in LUNAR_DAY_NAMES["CN"].items():
        if name in QING_MING_TERM_NAMES:
            expected.setdefault(day.year, set()).add(day)
    found: dict[int, set[dt.date]] = {year: set() for year in expected}
    for record in records:
        if record.name in QING_MING_TERM_NAMES and record.date.year in found:
            found[record.date.year].add(record.date)

    def listed(days: set[dt.date]) -> str:
        return ", ".join(str(day) for day in sorted(days))

    return [
        f"{year} {sorted(str(day) for day in found[year])}, not [{listed(days)}]"
        for year, days in sorted(expected.items())
        if found[year] != days
    ]


def _review_with_2028_differences(
    code: str,
    edit: Callable[[tuple[ReviewDifference, ...]], tuple[ReviewDifference, ...]],
) -> CountryReview:
    review = _review(code)
    year = review.year(2028)
    assert year is not None
    changed = year.model_copy(update={"differences": edit(year.differences)})
    return review.model_copy(update={"years": {**review.years, "2028": changed}})


def _with(
    records: tuple[HolidayRecord, ...],
    *,
    add: Iterable[HolidayRecord] = (),
    drop: Iterable[dt.date] = (),
) -> tuple[HolidayRecord, ...]:
    removed = set(drop)
    kept = [record for record in records if record.date not in removed]
    return tuple(sorted((*kept, *add), key=lambda item: (item.date, item.name)))


@pytest.mark.parametrize("year", YEARS)
def test_cn_announced_blocks_match_payload(year: int) -> None:
    records = tuple(day for day in _payload("CN") if day.date.year == year)
    problems = _set_problems({year: CN_OFFICIAL[year]}, records)
    LOG.info("CN %s: %s official dates, %s", year, len(CN_OFFICIAL[year]), problems)
    assert problems == []


def test_cn_block_day_counts_and_labels() -> None:
    counts = {year: len(CN_OFFICIAL[year]) for year in CN_DAY_COUNTS}
    assert counts == CN_DAY_COUNTS
    assert cn_problems(_payload("CN")) == []


def test_cn_mid_autumn_inside_national_day_keeps_both_events() -> None:
    by_date: dict[dt.date, set[str]] = {}
    for record in _payload("CN"):
        by_date.setdefault(record.date, set()).add(record.name)
    assert by_date[dt.date(2025, 10, 6)] == {
        "National Day Golden Week Holiday",
        "Mid-Autumn Festival",
    }
    assert "Mid-Autumn Festival" in by_date[dt.date(2024, 9, 17)]
    assert not any("Mid-Autumn" in name for name in by_date[dt.date(2024, 10, 6)])
    assert "Mid-Autumn Festival; National Day" in by_date[dt.date(2028, 10, 3)]


@pytest.mark.parametrize("year", YEARS)
def test_vn_official_dates_match_payload(year: int) -> None:
    records = tuple(day for day in _payload("VN") if day.date.year == year)
    problems = _set_problems({year: VN_OFFICIAL[year]}, records)
    LOG.info("VN %s: %s official dates, %s", year, len(VN_OFFICIAL[year]), problems)
    assert problems == []


def test_vn_new_days_apply_from_their_effective_year() -> None:
    dates = {record.date for record in _payload("VN")}
    for year in (2026, 2027, 2028):
        assert dt.date(year, 11, 24) in dates
    for year in (2027, 2028):
        assert dt.date(year, 7, 27) in dates
    assert dt.date(2025, 11, 24) not in dates
    assert dt.date(2026, 7, 27) not in dates
    assert vn_problems(_payload("VN")) == []


@pytest.mark.parametrize("code", ["CN", "VN"])
def test_korean_descriptions_are_korean(code: str) -> None:
    wrong = [
        f"{record.date} {record.name!r}"
        for record in _payload(code)
        if record.description.ko == record.description.en
        or not any("\uac00" <= char <= "\ud7a3" for char in record.description.ko)
    ]
    assert wrong == []


@pytest.mark.parametrize(
    ("code", "official"), [("CN", CN_OFFICIAL), ("VN", VN_OFFICIAL)]
)
def test_review_file_matches_notices_and_passes_review(
    code: str, official: Mapping[int, frozenset[dt.date]]
) -> None:
    assert PythonHolidaysProvider().version == "0.111"
    review = _review(code)
    assert sorted(review.years) == [str(year) for year in YEARS]
    for year in YEARS:
        entry = review.year(year)
        assert entry is not None
        expected = ReviewStatus.PROVISIONAL if year == 2028 else ReviewStatus.VERIFIED
        assert entry.status is expected
        assert entry.official_dates == official[year]
        assert all(source.url.startswith("https://") for source in entry.sources)
    assert review_issue_kinds(code, _payload(code)) == set()


def test_equal_count_block_shift_is_rejected() -> None:
    clean = _payload("CN")
    assert cn_problems(clean) == []
    shifted = _with(
        clean,
        drop=[dt.date(2025, 2, 4)],
        add=[_record(dt.date(2025, 1, 27), "Spring Festival Golden Week holiday")],
    )
    assert len(shifted) == len(clean)
    problems = cn_problems(shifted)
    assert problems == ["2025 missing=['2025-02-04'] extra=['2025-01-27']"]
    kinds = review_issue_kinds("CN", shifted)
    assert {"official-missing", "unofficial-output"} <= kinds


@pytest.mark.parametrize("day", [dt.date(2026, 2, 14), dt.date(2026, 2, 28)])
def test_working_day_cn_make_up_day_is_rejected(day: dt.date) -> None:
    clean = _payload("CN")
    assert cn_problems(clean) == []
    polluted = _with(clean, add=[_record(day, "Spring Festival Golden Week holiday")])
    assert f"{day} make-up working day listed as" in " ".join(cn_problems(polluted))
    assert "excluded-present" in review_issue_kinds("CN", polluted)


@pytest.mark.parametrize(
    ("day", "name", "kind"),
    [
        (dt.date(2026, 1, 10), "Working Day for January 2", HolidayType.OBSERVANCE),
        (dt.date(2025, 4, 26), "Working Day for May 2", HolidayType.OBSERVANCE),
        (dt.date(2025, 5, 2), "International Labor Day Holiday", HolidayType.NATIONAL),
    ],
)
def test_working_day_vn_contamination_is_rejected(
    day: dt.date, name: str, kind: HolidayType
) -> None:
    clean = _payload("VN")
    assert vn_problems(clean) == []
    polluted = _with(clean, add=[_record(day, name).model_copy(update={"type": kind})])
    assert any(str(day) in problem for problem in vn_problems(polluted))
    assert "excluded-present" in review_issue_kinds("VN", polluted)


def test_wrong_month_spring_festival_is_rejected() -> None:
    clean = _payload("CN")
    assert cn_problems(clean) == []
    january = [dt.date(2026, 1, day) for day in range(9, 18)]
    february = [dt.date(2026, 2, day) for day in range(15, 24)]
    moved = _with(
        clean,
        drop=february,
        add=[_record(day, "Spring Festival Golden Week holiday") for day in january],
    )
    assert len(moved) == len(clean)
    assert any(
        "missing=['2026-02-15'" in problem and "extra=['2026-01-09'" in problem
        for problem in cn_problems(moved)
    )
    assert {"official-missing", "unofficial-output"} <= review_issue_kinds("CN", moved)


@pytest.mark.parametrize(
    ("code", "day", "missing"),
    [
        ("CN", dt.date(2027, 5, 5), True),
        ("CN", dt.date(2027, 5, 8), False),
        ("VN", dt.date(2027, 7, 27), True),
        ("VN", dt.date(2028, 11, 24), True),
        ("VN", dt.date(2025, 11, 24), False),
    ],
)
def test_missing_or_extra_official_date_is_rejected(
    code: str, day: dt.date, *, missing: bool
) -> None:
    clean = _payload(code)
    check = cn_problems if code == "CN" else vn_problems
    assert check(clean) == []
    changed = (
        _with(clean, drop=[day]) if missing else _with(clean, add=[_record(day, "X")])
    )
    assert any(str(day) in problem for problem in check(changed))
    expected = "official-missing" if missing else "unofficial-output"
    if not missing and code == "VN":
        expected = "excluded-present"
    assert expected in review_issue_kinds(code, changed)


@pytest.mark.parametrize("code", ["CN", "VN"])
def test_2028_guesses_are_named_differences_not_a_waiver(code: str) -> None:
    year = _review(code).year(2028)
    assert year is not None
    assert year.status is ReviewStatus.PROVISIONAL
    named = {entry.date: entry.name for entry in year.differences}
    assert named == BASELINE_ONLY_2028[code]
    for entry in year.differences:
        assert str(entry.direction) == "baselineOnly"
        assert NOT_VERIFIED in entry.reason
        assert entry.date not in year.official_dates | year.excluded_dates
    baseline = {
        record.date: record.name
        for record in _baseline(code)
        if record.date in BASELINE_ONLY_2028[code]
    }
    assert baseline == BASELINE_ONLY_2028[code]
    others = [
        entry
        for key, entry_year in _review(code).years.items()
        if key != "2028"
        for entry in entry_year.differences
    ]
    expected_others: set[tuple[dt.date, str]] = (
        {(dt.date(2025, 10, 6), "National Day Golden Week Holiday")}
        if code == "CN"
        else set()
    )
    assert {(entry.date, entry.name) for entry in others} == expected_others


@pytest.mark.parametrize("code", ["CN", "VN"])
def test_removed_2028_difference_is_unresolved(code: str) -> None:
    day, name = next(iter(BASELINE_ONLY_2028[code].items()))
    tampered = _review_with_2028_differences(
        code, lambda entries: tuple(entry for entry in entries if entry.date != day)
    )
    issues = review_issues(code, _payload(code), tampered)
    assert issues == {f"{code} {day} baselineOnly: unresolved {name!r}"}


@pytest.mark.parametrize("code", ["CN", "VN"])
def test_misnamed_2028_difference_is_stale_and_unresolved(code: str) -> None:
    day, name = next(iter(BASELINE_ONLY_2028[code].items()))

    renamed = f"{name} renamed"

    def rename(
        entries: tuple[ReviewDifference, ...],
    ) -> tuple[ReviewDifference, ...]:
        return tuple(
            entry.model_copy(update={"name": renamed}) if entry.date == day else entry
            for entry in entries
        )

    issues = review_issues(
        code, _payload(code), _review_with_2028_differences(code, rename)
    )
    stale = f"{code} {day} stale-difference: baselineOnly {renamed!r} matches no"
    assert issues == {
        f"{code} {day} baselineOnly: unresolved {name!r}",
        f"{stale} unresolved difference",
    }


def test_confirmed_2028_guess_makes_its_difference_stale() -> None:
    day = dt.date(2028, 1, 3)
    confirmed = _with(_payload("CN"), add=[_record(day, "New Year's Day (observed)")])
    assert review_issue_kinds("CN", confirmed) == {"stale-difference"}


def test_vn_2028_national_day_observed_monday() -> None:
    day = dt.date(2028, 9, 4)
    assert day.weekday() == 0
    assert dt.date(2028, 9, 2).weekday() == 5
    records = [record for record in _payload("VN") if record.date == day]
    assert [
        (record.name, record.description.en, record.description.ko)
        for record in records
    ] == [
        (
            "National Day (observed)",
            "National Day (observed)",
            "베트남 국경일 대체 휴일",
        )
    ]
    vn_2028 = _review("VN").year(2028)
    assert vn_2028 is not None
    assert {dt.date(2028, 1, 3), day} <= vn_2028.official_dates
    assert dt.date(2028, 9, 1) not in vn_2028.official_dates
    assert dt.date(2028, 9, 3) not in vn_2028.official_dates
    dropped = _with(_payload("VN"), drop=[day])
    assert vn_problems(dropped) == ["2028 missing=['2028-09-04'] extra=[]"]
    assert review_issue_kinds("VN", dropped) == {"official-missing"}


@pytest.mark.parametrize("code", ["CN", "VN"])
def test_korean_labels_name_the_right_event(code: str) -> None:
    records = _payload(code)
    assert korean_problems(records) == []
    if code == "CN":
        spring = {
            record.description.ko
            for record in records
            if record.name in {"Chinese New Year", "Chinese New Year (Spring Festival)"}
        }
        assert spring == {"춘절 (중국 설날)"}
        blocks = {
            record.name: record.description.ko
            for record in records
            if "Golden Week" in record.name
        }
        assert blocks == {
            "Spring Festival Golden Week holiday": "춘절 연휴",
            "National Day Golden Week Holiday": "국경절 연휴",
        }
    new_year = {
        record.description.ko
        for record in records
        if record.name in {"New Year's Day", "International New Year's Day"}
    }
    assert new_year == {"신정"}


def test_wrong_solar_spring_festival_label_is_rejected() -> None:
    clean = _payload("CN")
    first = next(record for record in clean if record.name == "Chinese New Year")
    wrong = first.model_copy(
        update={
            "description": Description(en=first.description.en, ko="춘절 (중국 신정)")
        }
    )
    relabelled = _with(clean, drop=[first.date], add=[wrong])
    assert korean_problems(relabelled) == [
        f"{first.date} '춘절 (중국 신정)': {WRONG_KOREAN['중국 신정']}"
    ]


@pytest.mark.parametrize("code", ["CN", "VN"])
def test_lunar_and_solar_term_days_carry_their_hko_names(code: str) -> None:
    assert lunar_name_problems(code, _payload(code)) == []


def test_swapped_tet_day_names_are_rejected() -> None:
    clean = _payload("VN")
    assert lunar_name_problems("VN", clean) == []
    first, second = dt.date(2027, 2, 6), dt.date(2027, 2, 7)
    swapped = _with(
        clean,
        drop=[first, second],
        add=[
            _record(first, "Second Day of Lunar New Year"),
            _record(second, "Lunar New Year"),
        ],
    )
    assert lunar_name_problems("VN", swapped) == [
        "2027-02-06 ['Second Day of Lunar New Year'], not 'Lunar New Year'",
        "2027-02-07 ['Lunar New Year'], not 'Second Day of Lunar New Year'",
    ]


def test_qing_ming_solar_term_is_named_on_one_day_per_year() -> None:
    assert solar_term_problems(_payload("CN")) == []


def test_adjacent_qing_ming_block_day_renamed_as_the_term_is_rejected() -> None:
    clean = _payload("CN")
    assert solar_term_problems(clean) == []
    neighbour = dt.date(2024, 4, 5)
    assert {r.name for r in clean if r.date == neighbour} == {"Qing Ming Jie holiday"}
    renamed = _with(clean, drop=[neighbour], add=[_record(neighbour, "Qing Ming Jie")])
    assert lunar_name_problems("CN", renamed) == []
    assert solar_term_problems(renamed) == [
        "2024 ['2024-04-04', '2024-04-05'], not [2024-04-04]"
    ]


def test_vn_new_years_eve_renamed_as_a_tet_holiday_is_rejected() -> None:
    clean = _payload("VN")
    eve = dt.date(2027, 2, 5)
    renamed = _with(clean, drop=[eve], add=[_record(eve, "Tet Holiday")])
    assert lunar_name_problems("VN", renamed) == [
        "2027-02-05 ['Tet Holiday'], not \"Lunar New Year's Eve\""
    ]
