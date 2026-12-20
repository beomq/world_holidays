"""Malaysia and Thailand: federal/nationwide scope against official notices.

Expected dates below are typed from the official documents cited in
``data/reviews/{my,th}.json`` (federal holiday tables of the Prime Minister's
Department of Malaysia, Thai Cabinet circulars and Royal Gazette notices).
They are not read from the payloads or from python-holidays.
"""

from __future__ import annotations

import datetime as dt
from functools import cache
from pathlib import Path

import pytest
from pydantic import ValidationError

from tool.holiday_sync.generator import merge_records
from tool.holiday_sync.labels import has_hangul
from tool.holiday_sync.models import (
    CountryPayload,
    CountryReview,
    Description,
    HolidayRecord,
    HolidayType,
    Overrides,
    ReviewStatus,
)
from tool.holiday_sync.providers import PythonHolidaysProvider
from tool.holiday_sync.review import (
    ComparedRecords,
    CountryReviewResult,
    review_country,
)

REPOSITORY = Path(__file__).resolve().parents[2]
YEARS = (2024, 2025, 2026, 2027, 2028)
COUNTRIES = ("MY", "TH")
PROVISIONAL_YEARS = frozenset({2027, 2028})


def _days(*values: str) -> frozenset[dt.date]:
    return frozenset(dt.date.fromisoformat(value) for value in values)


def _span(start: str, end: str) -> frozenset[dt.date]:
    first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    return frozenset(
        first + dt.timedelta(days=offset) for offset in range((last - first).days + 1)
    )


# Federal (P) rows of each Jadual Hari Kelepasan Am Persekutuan, plus the
# additional federal holidays (15 Sep 2025, 20 Mar 2026). CNY day 2 and
# Deepavali are federal rows even though Kelantan/Terengganu or Sarawak
# do not observe them.
MY_OFFICIAL = {
    2024: _days(
        "2024-02-10",
        "2024-02-11",
        "2024-04-10",
        "2024-04-11",
        "2024-05-01",
        "2024-05-22",
        "2024-06-03",
        "2024-06-17",
        "2024-07-07",
        "2024-08-31",
        "2024-09-16",
        "2024-10-31",
        "2024-12-25",
    ),
    2025: _days(
        "2025-01-29",
        "2025-01-30",
        "2025-03-31",
        "2025-04-01",
        "2025-05-01",
        "2025-05-12",
        "2025-06-02",
        "2025-06-07",
        "2025-06-27",
        "2025-08-31",
        "2025-09-05",
        "2025-09-15",
        "2025-09-16",
        "2025-10-20",
        "2025-12-25",
    ),
    2026: _days(
        "2026-02-17",
        "2026-02-18",
        "2026-03-20",
        "2026-03-21",
        "2026-03-22",
        "2026-05-01",
        "2026-05-27",
        "2026-05-31",
        "2026-06-01",
        "2026-06-17",
        "2026-08-25",
        "2026-08-31",
        "2026-09-16",
        "2026-11-08",
        "2026-12-25",
    ),
}
# HKA 2027 federal rows; '*' rows are subject to change.
MY_2027_TABLE = _days(
    "2027-02-06",
    "2027-02-07",
    "2027-03-10",
    "2027-03-11",
    "2027-05-01",
    "2027-05-17",
    "2027-05-20",
    "2027-06-06",
    "2027-06-07",
    "2027-08-15",
    "2027-08-31",
    "2027-09-16",
    "2027-10-28",
    "2027-12-25",
)
MY_2027_SUBJECT_TO_CHANGE = _days(
    "2027-03-10", "2027-03-11", "2027-05-17", "2027-10-28"
)
MY_STATE_ONLY = _days(
    "2024-06-18", "2025-04-02", "2025-06-08", "2026-05-28", "2027-05-18"
)
MY_SUNDAY_REPLACEMENTS = _days(
    "2024-02-12",
    "2025-09-01",
    "2026-03-23",
    "2026-06-02",
    "2026-11-09",
    "2027-02-08",
    "2027-08-16",
    "2028-02-29",
)

# Thai government holiday lists: นร 0505/ว 435 + ว 81 + Royal Gazette 141/16 ข
# (2024), ว 497 (2025), the 2569 Cabinet Secretariat calendar + ว 1204 (2026).
TH_OFFICIAL = {
    2024: _days(
        "2024-01-01",
        "2024-02-24",
        "2024-02-26",
        "2024-04-06",
        "2024-04-08",
        "2024-05-04",
        "2024-05-06",
        "2024-05-10",
        "2024-05-22",
        "2024-06-03",
        "2024-08-12",
        "2024-10-23",
        "2024-12-05",
        "2024-12-10",
    )
    | _span("2024-04-12", "2024-04-16")
    | _span("2024-07-20", "2024-07-22")
    | _span("2024-07-28", "2024-07-29")
    | _span("2024-10-13", "2024-10-14")
    | _span("2024-12-30", "2024-12-31"),
    2025: _days(
        "2025-01-01",
        "2025-02-12",
        "2025-05-09",
        "2025-07-28",
        "2025-10-13",
        "2025-10-23",
        "2025-12-05",
        "2025-12-10",
        "2025-12-31",
    )
    | _span("2025-04-06", "2025-04-07")
    | _span("2025-04-13", "2025-04-16")
    | _span("2025-05-04", "2025-05-05")
    | _span("2025-05-11", "2025-05-12")
    | _span("2025-06-02", "2025-06-03")
    | _span("2025-07-10", "2025-07-11")
    | _span("2025-08-11", "2025-08-12"),
    2026: _days(
        "2026-01-01",
        "2026-01-02",
        "2026-03-03",
        "2026-04-06",
        "2026-05-04",
        "2026-05-13",
        "2026-05-31",
        "2026-06-01",
        "2026-06-03",
        "2026-08-12",
        "2026-10-13",
        "2026-10-23",
        "2026-12-05",
        "2026-12-07",
        "2026-12-10",
        "2026-12-16",
        "2026-12-31",
    )
    | _span("2026-04-13", "2026-04-15")
    | _span("2026-07-28", "2026-07-30"),
}
# 2027 events dated by the Bank of Thailand 2570 notice that are on the
# standing government list (originals only, no substitutes).
TH_2027_CONFIRMED = _days(
    "2027-01-01",
    "2027-02-21",
    "2027-04-06",
    "2027-04-13",
    "2027-04-14",
    "2027-04-15",
    "2027-05-04",
    "2027-05-20",
    "2027-06-03",
    "2027-07-18",
    "2027-07-28",
    "2027-08-12",
    "2027-10-13",
    "2027-10-23",
    "2027-12-05",
    "2027-12-10",
    "2027-12-31",
)
TH_BANK_ONLY = _days(
    "2024-05-01",
    "2025-05-01",
    "2026-05-01",
    "2027-05-01",
    "2027-05-03",
    "2028-05-01",
)
TH_OBSERVANCES = _days(
    "2024-01-13", "2025-01-11", "2026-01-10", "2027-01-09", "2028-01-08"
)
TH_REGIONAL = _days("2026-10-16")
TH_UNCONFIRMED_SUBSTITUTE = dt.date(2027, 7, 20)

OFFICIAL = {"MY": MY_OFFICIAL, "TH": TH_OFFICIAL}


@cache
def load_review(code: str) -> CountryReview:
    path = REPOSITORY / f"data/reviews/{code.lower()}.json"
    return CountryReview.model_validate_json(path.read_text(encoding="utf-8"))


@cache
def payload_records(code: str) -> tuple[HolidayRecord, ...]:
    path = REPOSITORY / f"api/holidays/{code.lower()}.json"
    payload = CountryPayload.model_validate_json(path.read_text(encoding="utf-8"))
    return tuple(day for day in payload.holidays if day.date.year in YEARS)


@cache
def baseline(code: str) -> tuple[HolidayRecord, ...]:
    return PythonHolidaysProvider(REPOSITORY).holidays_for(code, YEARS)


@cache
def curated_overrides(code: str) -> Overrides:
    """Repository overrides with every reviewed year of ``code`` curated."""
    overrides = Overrides.model_validate_json(
        (REPOSITORY / "data/overrides.json").read_text(encoding="utf-8")
    )
    years = tuple(sorted(int(key) for key in load_review(code).years))
    return overrides.model_copy(
        update={"curated_years": {**overrides.curated_years, code: years}}
    )


def simulate(
    code: str,
    records: tuple[HolidayRecord, ...],
    review: CountryReview,
) -> CountryReviewResult:
    """Review ``records`` as if every reviewed year were curated."""
    overrides = curated_overrides(code)
    merged = merge_records(code, records, (), overrides)
    return review_country(
        code,
        ComparedRecords(existing=records, merged=merged, baseline=baseline(code)),
        overrides=overrides,
        review=review,
    )


def issue_kinds(result: CountryReviewResult) -> set[tuple[str, dt.date]]:
    return {(issue.kind, issue.date) for issue in result.issues}


def dates_in(records: tuple[HolidayRecord, ...], year: int) -> frozenset[dt.date]:
    return frozenset(day.date for day in records if day.date.year == year)


def names_on(code: str, value: str) -> set[str]:
    day = dt.date.fromisoformat(value)
    return {record.name for record in payload_records(code) if record.date == day}


def holiday(name: str, value: dt.date) -> HolidayRecord:
    return HolidayRecord(
        name=name,
        date=value,
        type=HolidayType.NATIONAL,
        description=Description(en=name, ko="검토용 휴일"),
    )


def status_policy_violations(code: str, review: CountryReview) -> list[str]:
    """Return status and estimate rules that a review breaks."""
    violations: list[str] = []
    for key, year in review.years.items():
        expected = (
            ReviewStatus.PROVISIONAL
            if int(key) in PROVISIONAL_YEARS
            else ReviewStatus.VERIFIED
        )
        if year.status is not expected:
            violations.append(f"{code} {key} is {year.status}, expected {expected}")
        if code == "MY" and (
            promoted := year.official_dates & MY_2027_SUBJECT_TO_CHANGE
        ):
            violations.append(
                f"{code} {key} asserts subject-to-change {sorted(promoted)}"
            )
        if int(key) == 2028 and year.official_dates:
            violations.append(f"{code} 2028 asserts unpublished dates")
    return violations


@pytest.mark.parametrize("code", COUNTRIES)
def test_reviews_validate_with_expected_status(code: str) -> None:
    review = load_review(code)
    assert review.country == code
    assert sorted(int(key) for key in review.years) == list(YEARS)
    assert status_policy_violations(code, review) == []


@pytest.mark.parametrize("code", COUNTRIES)
def test_verified_years_match_official_sets_exactly(code: str) -> None:
    review = load_review(code)
    records = payload_records(code)
    for year, official in OFFICIAL[code].items():
        reviewed = review.year(year)
        assert reviewed is not None
        assert reviewed.official_dates == official, year
        assert dates_in(records, year) == official, year


@pytest.mark.parametrize("code", COUNTRIES)
def test_review_country_settles_all_years_as_curated(code: str) -> None:
    result = simulate(code, payload_records(code), load_review(code))
    assert result.issues == ()
    assert result.gaps == ()
    assert result.extras == ()


def test_my_federal_rows_kept_and_state_scope_removed() -> None:
    records = payload_records("MY")
    output = {record.date for record in records}
    assert output.isdisjoint(MY_STATE_ONLY)
    assert output.isdisjoint(MY_SUNDAY_REPLACEMENTS)
    assert dates_in(records, 2027) == MY_2027_TABLE
    excluded = frozenset[dt.date]().union(
        *(year.excluded_dates for year in load_review("MY").years.values())
    )
    assert excluded >= MY_SUNDAY_REPLACEMENTS
    assert excluded >= MY_STATE_ONLY
    assert names_on("MY", "2024-09-16") == {
        "Malaysia Day",
        "The Prophet Muhammad's Birthday",
    }
    assert names_on("MY", "2026-03-20") == {"Hari Raya Puasa Additional Holiday"}
    assert names_on("MY", "2026-03-21") == {"Hari Raya Puasa"}
    assert names_on("MY", "2026-08-25") == {"The Prophet Muhammad's Birthday"}
    assert names_on("MY", "2026-08-26") == set()
    assert names_on("MY", "2025-09-15") == {"Malaysia Day Holiday"}
    deepavali = [record for record in records if "Deepavali" in record.name]
    assert [record.date.year for record in deepavali] == list(YEARS)
    assert all("Sarawak" in record.description.en for record in deepavali)
    assert all("사라왁 제외" in record.description.ko for record in deepavali)
    second_day = [
        record
        for record in records
        if "Second Day" in record.name and "Chinese New Year" in record.name
    ]
    assert len(second_day) == len(YEARS)
    assert all("클란탄·트렝가누 제외" in record.description.ko for record in second_day)


def test_th_government_list_corrections() -> None:
    records = payload_records("TH")
    output = {record.date for record in records}
    assert output.isdisjoint(TH_BANK_ONLY | TH_OBSERVANCES | TH_REGIONAL)
    assert TH_UNCONFIRMED_SUBSTITUTE not in output
    assert dates_in(records, 2027) >= TH_2027_CONFIRMED
    assert names_on("TH", "2024-04-12") == {"Bridge Public Holiday"}
    assert names_on("TH", "2024-07-22") == {"Buddhist Lent Day (Observed)"}
    assert names_on("TH", "2024-05-10") == {"Royal Ploughing Ceremony Day"}
    assert names_on("TH", "2026-12-16") == {"Royal Cremation Ceremony Holiday"}
    for year in (2024, 2025, 2026):
        assert names_on("TH", f"{year}-08-12") == {"The Queen Mother's Birthday"}
    assert names_on("TH", "2027-02-22") == {"Makha Bucha (in lieu)"}
    ploughing = {record.date.year for record in records if "Ploughing" in record.name}
    assert ploughing == {2024, 2025, 2026}


# Songkran is the Thai traditional new year; 신정 means 1 January.
TH_SONGKRAN_KO = {
    "2024-04-13": "송크란 (태국 전통 설)",
    "2025-04-13": "송크란 (태국 전통 설)",
    "2026-04-13": "송크란 (태국 전통 설)",
    "2027-04-13": "송크란 (태국 전통 설)",
    "2027-04-14": "송크란 (태국 전통 설)",
    "2027-04-15": "송크란 (태국 전통 설)",
    "2028-04-13": "송크란 (태국 전통 설)",
    "2028-04-14": "송크란 (태국 전통 설)",
    "2028-04-15": "송크란 (태국 전통 설)",
    "2028-04-17": "송크란 (태국 전통 설) 대체 휴일",
}

TH_SONGKRAN_NAMES = frozenset(
    {"Songkran", "Songkran Festival", "Songkran Festival (in lieu)"}
)


def test_th_songkran_korean_labels_are_traditional_new_year() -> None:
    songkran = {
        record.date.isoformat(): record.description.ko
        for record in payload_records("TH")
        if record.name in TH_SONGKRAN_NAMES
    }
    assert songkran == TH_SONGKRAN_KO
    assert all(
        "신정" not in record.description.ko
        for record in payload_records("TH")
        if "Songkran" in record.name
    )


@pytest.mark.parametrize("code", COUNTRIES)
def test_every_korean_label_is_korean(code: str) -> None:
    for record in payload_records(code):
        assert has_hangul(record.description.ko), record
        assert record.description.ko != record.description.en, record
    assert all(
        "중국 신정" not in record.description.ko for record in payload_records(code)
    )


def test_my_provisional_estimates_are_named_and_not_asserted() -> None:
    review = load_review("MY")
    year_2028 = review.year(2028)
    assert year_2028 is not None
    assert year_2028.official_dates == frozenset()
    estimates = [
        record
        for record in payload_records("MY")
        if record.date.year == 2028 and record.name.endswith("(estimated)")
    ]
    assert {record.date for record in estimates} == _days(
        "2028-01-26",
        "2028-01-27",
        "2028-02-27",
        "2028-02-28",
        "2028-05-05",
        "2028-05-09",
        "2028-05-26",
        "2028-08-04",
        "2028-10-17",
    )
    assert all("(추정)" in record.description.ko for record in estimates)
    # No 2028 table yet; 17 Oct follows the 2009 precedent (chaturdashi at
    # sunrise on 17 Oct), not the generic library fallback of 15 Nov.
    deepavali = [
        (record.date, record.description.en, record.description.ko)
        for record in payload_records("MY")
        if record.date.year == 2028 and record.name == "Diwali/Deepavali (estimated)"
    ]
    assert deepavali == [
        (
            dt.date(2028, 10, 17),
            "Diwali/Deepavali (estimated; not in Sarawak)",
            "디왈리/디파발리 (사라왁 제외) (추정)",
        )
    ]
    assert names_on("MY", "2028-11-15") == set()


def test_state_only_day_rejected() -> None:
    added = (
        *payload_records("MY"),
        holiday("Hari Raya Haji (Day 2)", dt.date(2026, 5, 28)),
    )
    kinds = issue_kinds(simulate("MY", added, load_review("MY")))
    assert ("excluded-present", dt.date(2026, 5, 28)) in kinds
    assert ("unofficial-output", dt.date(2026, 5, 28)) in kinds


def test_state_only_sunday_replacement_rejected_in_provisional_year() -> None:
    added = (*payload_records("MY"), holiday("CNY (observed)", dt.date(2027, 2, 8)))
    kinds = issue_kinds(simulate("MY", added, load_review("MY")))
    assert ("excluded-present", dt.date(2027, 2, 8)) in kinds


def test_state_only_regional_flood_day_rejected() -> None:
    added = (*payload_records("TH"), holiday("Flood Holiday", dt.date(2026, 10, 16)))
    kinds = issue_kinds(simulate("TH", added, load_review("TH")))
    assert ("excluded-present", dt.date(2026, 10, 16)) in kinds


@pytest.mark.parametrize("value", ["2026-05-01", "2027-05-03"])
def test_bank_only_day_rejected(value: str) -> None:
    day = dt.date.fromisoformat(value)
    added = (*payload_records("TH"), holiday("National Labor Day", day))
    kinds = issue_kinds(simulate("TH", added, load_review("TH")))
    assert ("excluded-present", day) in kinds


def test_provisional_year_promoted_to_verified_rejected() -> None:
    review = load_review("TH")
    data = review.model_dump(mode="json", by_alias=True)
    data["years"]["2027"]["status"] = "verified"
    promoted = CountryReview.model_validate(data)
    assert status_policy_violations("TH", promoted)
    kinds = issue_kinds(simulate("TH", payload_records("TH"), promoted))
    assert ("unofficial-output", dt.date(2027, 2, 22)) in kinds
    data = load_review("MY").model_dump(mode="json", by_alias=True)
    data["years"]["2028"]["status"] = "verified"
    with pytest.raises(ValidationError, match="complete official date set"):
        _ = CountryReview.model_validate(data)


def test_provisional_subject_to_change_date_asserted_rejected() -> None:
    review = load_review("MY")
    year = review.year(2027)
    assert year is not None
    edited = year.model_copy(
        update={"dates": (*year.dates, dt.date(2027, 10, 28)), "differences": ()}
    )
    promoted = CountryReview.model_validate(
        review.model_copy(
            update={"years": {**review.years, "2027": edited}}
        ).model_dump(mode="json", by_alias=True)
    )
    violations = status_policy_violations("MY", promoted)
    assert len(violations) == 1
    assert "subject-to-change" in violations[0]
    assert status_policy_violations("MY", load_review("MY")) == []


def test_provisional_unconfirmed_substitute_reintroduced_rejected() -> None:
    added = (
        *payload_records("TH"),
        holiday("Asarnha Bucha (in lieu)", TH_UNCONFIRMED_SUBSTITUTE),
    )
    kinds = issue_kinds(simulate("TH", added, load_review("TH")))
    assert ("stale-difference", TH_UNCONFIRMED_SUBSTITUTE) in kinds


VERIFIED_CASES = [(code, year) for code in COUNTRIES for year in sorted(OFFICIAL[code])]


def _next_free(records: tuple[HolidayRecord, ...], day: dt.date) -> dt.date:
    taken = {record.date for record in records}
    candidate = day + dt.timedelta(days=1)
    while candidate in taken:
        candidate += dt.timedelta(days=1)
    return candidate


@pytest.mark.parametrize(("code", "year"), VERIFIED_CASES)
def test_mutation_equal_count_swap_detected(code: str, year: int) -> None:
    records = payload_records(code)
    review = load_review(code)
    assert simulate(code, records, review).issues == ()
    target = min(OFFICIAL[code][year])
    moved = _next_free(records, target)
    swapped = tuple(
        record.model_copy(update={"date": moved}) if record.date == target else record
        for record in records
    )
    assert len(swapped) == len(records)
    kinds = issue_kinds(simulate(code, swapped, review))
    assert ("official-missing", target) in kinds
    assert ("unofficial-output", moved) in kinds


@pytest.mark.parametrize(("code", "year"), VERIFIED_CASES)
def test_mutation_missing_official_date_detected(code: str, year: int) -> None:
    records = payload_records(code)
    review = load_review(code)
    assert simulate(code, records, review).issues == ()
    target = max(OFFICIAL[code][year])
    kept = tuple(record for record in records if record.date != target)
    assert ("official-missing", target) in issue_kinds(simulate(code, kept, review))


@pytest.mark.parametrize(("code", "year"), VERIFIED_CASES)
def test_mutation_extra_official_date_detected(code: str, year: int) -> None:
    records = payload_records(code)
    review = load_review(code)
    assert simulate(code, records, review).issues == ()
    extra = _next_free(records, min(OFFICIAL[code][year]))
    added = (*records, holiday("Unofficial Day", extra))
    assert ("unofficial-output", extra) in issue_kinds(simulate(code, added, review))


@pytest.mark.parametrize(
    ("code", "old", "new"),
    [
        ("MY", "2026-08-25", "2026-08-26"),
        ("MY", "2026-11-08", "2026-11-09"),
        ("TH", "2025-05-11", "2025-05-10"),
    ],
)
def test_mutation_known_wrong_dates_detected(code: str, old: str, new: str) -> None:
    before, after = dt.date.fromisoformat(old), dt.date.fromisoformat(new)
    swapped = tuple(
        record.model_copy(update={"date": after}) if record.date == before else record
        for record in payload_records(code)
    )
    kinds = issue_kinds(simulate(code, swapped, load_review(code)))
    assert ("official-missing", before) in kinds


def test_mutation_old_2028_deepavali_estimate_detected() -> None:
    estimate, old = dt.date(2028, 10, 17), dt.date(2028, 11, 15)
    assert names_on("MY", estimate.isoformat()) == {"Diwali/Deepavali (estimated)"}
    moved = tuple(
        record.model_copy(update={"date": old}) if record.date == estimate else record
        for record in payload_records("MY")
    )
    assert len(moved) == len(payload_records("MY"))
    kinds = issue_kinds(simulate("MY", moved, load_review("MY")))
    assert ("stale-difference", estimate) in kinds
