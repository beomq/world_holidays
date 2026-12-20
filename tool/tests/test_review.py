"""Two-way official review, structural validation, and check-mode tests."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, cast, override

import pytest
from pydantic import ValidationError
from sync_holidays import app
from typer.testing import CliRunner

from tool.holiday_sync import (
    CountryReview,
    HolidayRecord,
    HolidayType,
    build_repository,
    check_repository,
    default_check_year,
    generate_repository,
)
from tool.holiday_sync.models import (
    CountryIndex,
    CountryPayload,
    CuratedDriftReport,
    Description,
    DifferenceDirection,
    Overrides,
)
from tool.holiday_sync.providers import PythonHolidaysProvider
from tool.holiday_sync.renderers import COVERAGE_OPEN_TAG, write_json
from tool.holiday_sync.review import (
    ComparedRecords,
    curated_differences,
    review_country,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

REPOSITORY = Path(__file__).resolve().parents[2]
SOURCE = {
    "url": "https://www.example.go.kr/notice/2024",
    "verifiedOn": "2026-12-20",
    "scope": "national public holidays 2024, final notice",
}


def holiday(name: str, value: date) -> HolidayRecord:
    return HolidayRecord(
        name=name,
        date=value,
        type=HolidayType.NATIONAL,
        description=Description(en=name, ko=name),
    )


class StaticProvider:
    """Baseline that returns fixed records and records requested years."""

    def __init__(self, records: Sequence[HolidayRecord]) -> None:
        """Serve ``records`` filtered by the requested years."""
        self.records: tuple[HolidayRecord, ...] = tuple(records)
        self.requested: list[tuple[int, ...]] = []

    @property
    def version(self) -> str:
        return "test-2"

    def holidays_for(
        self,
        country_code: str,
        years: Sequence[int],
    ) -> tuple[HolidayRecord, ...]:
        assert country_code == "KR"
        self.requested.append(tuple(years))
        return tuple(record for record in self.records if record.date.year in years)


def calculated(*years: int) -> list[HolidayRecord]:
    return [
        record
        for year in years
        for record in (
            holiday("New Year", date(year, 1, 1)),
            holiday("Liberation Day", date(year, 8, 15)),
        )
    ]


def config(curated: Sequence[int] = (2024, 2025, 2026)) -> Overrides:
    return Overrides.model_validate(
        {
            "version": 1,
            "curatedYears": {"KR": list(curated)},
            "textReplacements": {},
            "removals": [],
            "upserts": [],
        }
    )


def review(years: dict[str, object]) -> CountryReview:
    return CountryReview.model_validate({"country": "KR", "years": years})


def write_repository(
    root: Path,
    existing: Sequence[HolidayRecord],
    reviews: Mapping[str, object] | None = None,
) -> None:
    (root / "api/holidays").mkdir(parents=True)
    (root / "data").mkdir()
    _ = (root / "data/overrides.json").write_text(
        config().model_dump_json(by_alias=True)
    )
    _ = (root / "api/countries.json").write_text(
        json.dumps(
            {
                "lastUpdated": "2026-01-01T00:00:00.000Z",
                "totalCountries": 1,
                "supportedCountries": ["KR"],
                "supportedYears": [2024],
                "totalHolidays": 0,
                "supportedLanguages": ["en", "ko"],
                "defaultLanguage": "en",
                "countries": [
                    {
                        "code": "KR",
                        "name": "South Korea",
                        "flag": "KR",
                        "totalHolidays": 0,
                        "dataUrl": "https://example.test/kr.json",
                        "names": {"en": "South Korea", "ko": "대한민국"},
                    }
                ],
            }
        )
    )
    _ = (root / "api/holidays/kr.json").write_text(
        json.dumps(
            {
                "country": "KR",
                "countryName": "South Korea",
                "lastUpdated": "2026-01-01T00:00:00.000Z",
                "supportedYears": [2024],
                "totalHolidays": len(existing),
                "holidays": [record.model_dump(mode="json") for record in existing],
            }
        )
    )
    if reviews is not None:
        (root / "data/reviews").mkdir()
        _ = (root / "data/reviews/kr.json").write_text(
            json.dumps({"country": "KR", "years": reviews})
        )


def write_site(root: Path) -> None:
    """Add the landing page and name table the CLI requires under --root."""
    _ = (root / "index.html").write_text(
        f"<!doctype html><main>{COVERAGE_OPEN_TAG}{{}}</script></main>\n"
    )
    _ = shutil.copy2(
        REPOSITORY / "data/holiday-names.json", root / "data/holiday-names.json"
    )


def verified(*days: str | dict[str, str], **extra: object) -> dict[str, object]:
    return {"status": "verified", "sources": [SOURCE], "dates": list(days)} | extra


ALL_VERIFIED = {
    str(year): verified(f"{year}-01-01", f"{year}-08-15") for year in (2024, 2025, 2026)
}


# Normal behavior -----------------------------------------------------------


def test_comparison_years_include_curated_history_without_new_output(
    tmp_path: Path,
) -> None:
    existing = [holiday("New Year", date(2024, 1, 1)), *calculated(2025, 2026)]
    provider = StaticProvider(calculated(2024, 2025, 2026, 2027, 2028))
    write_repository(tmp_path, existing)

    build = build_repository(tmp_path, 2026, provider)
    drift = CuratedDriftReport.model_validate_json(
        (tmp_path / "data/curated-drift.json").read_text()
    )

    assert provider.requested == [(2024, 2025, 2026, 2027, 2028)]
    assert [gap.holiday.date for gap in drift.gaps] == [date(2024, 8, 15)]
    assert drift.extras == ()
    assert [str(issue) for issue in build.issues] == [
        "KR 2024-08-15 baselineOnly: unresolved 'Liberation Day'"
    ]
    payload = CountryPayload.model_validate_json(
        (tmp_path / "api/holidays/kr.json").read_text()
    )
    assert payload.supported_years == (2024, 2025, 2026, 2027, 2028)
    assert [day.date for day in payload.holidays][:2] == [
        date(2024, 1, 1),
        date(2025, 1, 1),
    ]


def test_verified_official_set_resolves_differences_without_approvals() -> None:
    existing = [
        holiday("New Year", date(2024, 1, 1)),
        holiday("Temporary Holiday", date(2024, 10, 1)),
    ]
    baseline = [*existing[:1], holiday("Liberation Day", date(2024, 8, 15))]
    facts = review({"2024": verified("2024-01-01", "2024-10-01")})

    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(existing),
            merged=tuple(existing),
            baseline=tuple(baseline),
        ),
        overrides=config((2024,)),
        review=facts,
    )

    assert result.gaps == ()
    assert result.extras == ()
    assert result.issues == ()


def test_provisional_year_asserts_only_confirmed_dates() -> None:
    merged = (
        holiday("New Year", date(2027, 1, 1)),
        holiday("Forecast Lunar New Year", date(2027, 2, 7)),
    )
    facts = review(
        {
            "2027": {
                "status": "provisional",
                "sources": [SOURCE | {"url": "https://www.example.go.kr/2027"}],
                "dates": ["2027-01-01"],
                "excluded": [{"date": "2027-05-01", "reason": "workers only"}],
            }
        }
    )

    result = review_country(
        "KR",
        ComparedRecords(
            existing=(),
            merged=tuple(merged),
            baseline=tuple(merged),
        ),
        overrides=config(()),
        review=facts,
    )

    assert result.issues == ()


def test_provisional_curated_year_settles_only_confirmed_dates() -> None:
    existing = [holiday("Election Day", date(2024, 4, 10))]
    baseline = [
        holiday("Workers Day", date(2024, 5, 1)),
        holiday("Liberation Day", date(2024, 8, 15)),
    ]
    facts = review(
        {
            "2024": {
                "status": "provisional",
                "sources": [SOURCE],
                "dates": ["2024-04-10"],
                "excluded": [{"date": "2024-05-01", "reason": "not national"}],
            }
        }
    )

    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(existing),
            merged=tuple(existing),
            baseline=tuple(baseline),
        ),
        overrides=config((2024,)),
        review=facts,
    )

    assert result.extras == ()
    assert result.gaps == (baseline[1],)


def test_same_date_distinct_events_are_preserved_and_counted() -> None:
    day = date(2028, 10, 3)
    baseline = (holiday("National Foundation Day", day), holiday("Chuseok", day))
    curated = (holiday("National Foundation Day", day),)
    overrides = Overrides.model_validate(
        config((2028,)).model_dump(by_alias=True) | {"curatedYears": {"KR": [2028]}}
    )

    differences = curated_differences("KR", curated, curated, baseline, overrides)

    assert [
        (item.direction, item.holiday.name, item.date_level) for item in differences
    ] == [(DifferenceDirection.BASELINE_ONLY, "Chuseok", False)]
    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(baseline),
            merged=tuple(baseline),
            baseline=tuple(baseline),
        ),
        overrides=overrides,
        review=None,
    )
    assert result.issues == ()


def test_row_difference_needs_named_approval_even_in_verified_year() -> None:
    day = date(2028, 10, 3)
    baseline = (holiday("National Foundation Day", day), holiday("Chuseok", day))
    curated = (holiday("National Foundation Day", day),)
    difference = {
        "direction": "baselineOnly",
        "date": "2028-10-03",
        "name": "chuseok",
        "reason": "official notice lists one holiday on this date",
        "sourceIndex": 0,
    }
    facts = review({"2028": verified("2028-10-03", differences=[difference])})

    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(curated),
            merged=tuple(curated),
            baseline=tuple(baseline),
        ),
        overrides=config((2028,)),
        review=facts,
    )

    assert result.issues == ()


def test_legacy_sourced_upsert_acknowledges_its_own_extra() -> None:
    added = holiday("Temporary Holiday", date(2024, 10, 1))
    overrides = Overrides.model_validate(
        config((2024,)).model_dump(by_alias=True)
        | {
            "upserts": [
                {
                    "country": "KR",
                    "holiday": added.model_dump(mode="json"),
                    "source": {"url": SOURCE["url"], "verifiedOn": "2026-12-20"},
                }
            ]
        }
    )

    differences = curated_differences("KR", (), (added,), (), overrides)

    assert differences == ()


def test_year_rollover_check_is_fixed_until_explicit_regeneration(
    tmp_path: Path,
) -> None:
    existing = [
        record for record in calculated(2024, 2025, 2026) if record.date.year < 2027
    ]
    provider = StaticProvider(calculated(*range(2024, 2030)))
    write_repository(tmp_path, existing, ALL_VERIFIED)
    _ = generate_repository(tmp_path, 2026, provider, date(2026, 12, 31))
    snapshot = {path: path.read_bytes() for path in tmp_path.rglob("*.json")}

    assert default_check_year(tmp_path) == 2026
    assert check_repository(tmp_path, default_check_year(tmp_path), provider).ok
    rolled = check_repository(tmp_path, 2027, provider)
    assert not rolled.ok
    assert tmp_path / "api/holidays/kr.json" in rolled.mismatches
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.json")} == snapshot

    written = generate_repository(tmp_path, 2027, provider, date(2027, 1, 1))
    first = {path: path.read_bytes() for path in written}
    again = generate_repository(tmp_path, 2027, provider, date(2027, 1, 2))

    assert {path: path.read_bytes() for path in again} == first
    assert default_check_year(tmp_path) == 2027
    assert check_repository(tmp_path, default_check_year(tmp_path), provider).ok


# Rejections ----------------------------------------------------------------


def replace_holidays(path: Path, records: Sequence[HolidayRecord]) -> None:
    payload = CountryPayload.model_validate_json(path.read_text())
    ordered = tuple(sorted(records, key=lambda item: (item.date, item.name)))
    write_json(
        path,
        payload.model_copy(
            update={"holidays": ordered, "total_holidays": len(ordered)}
        ),
    )


def checked(root: Path, existing: Sequence[HolidayRecord]) -> list[str]:
    provider = StaticProvider(calculated(*range(2024, 2029)))
    _ = generate_repository(root, 2026, provider)
    replace_holidays(root / "api/holidays/kr.json", existing)
    _ = generate_repository(root, 2026, provider)
    result = check_repository(root, 2026, provider)
    assert result.mismatches == ()
    return [str(issue) for issue in result.issues]


def test_unreviewed_deleted_record_fails_even_when_output_is_current(
    tmp_path: Path,
) -> None:
    write_repository(tmp_path, calculated(2024, 2025, 2026), ALL_VERIFIED)
    remaining = [
        record
        for record in calculated(2024, 2025, 2026)
        if record.date != date(2025, 8, 15)
    ]

    issues = checked(tmp_path, remaining)

    assert issues == [
        "KR 2025-08-15 official-missing: verified official date absent from output"
    ]


def test_unreviewed_equal_count_date_shift_is_detected(tmp_path: Path) -> None:
    write_repository(tmp_path, calculated(2024, 2025, 2026), ALL_VERIFIED)
    shifted = [
        holiday(record.name, date(2025, 8, 16))
        if record.date == date(2025, 8, 15)
        else record
        for record in calculated(2024, 2025, 2026)
    ]

    issues = checked(tmp_path, shifted)

    assert len(shifted) == len(calculated(2024, 2025, 2026))
    assert issues == [
        "KR 2025-08-15 official-missing: verified official date absent from output",
        "KR 2025-08-16 unofficial-output: output date not in verified official set",
    ]


def test_stale_wrong_approval_does_not_hide_gap() -> None:
    baseline = calculated(2024)
    existing = baseline[:1]
    wrong = {
        "direction": "baselineOnly",
        "date": "2024-08-15",
        "name": "Children's Day",
        "reason": "wrong record",
        "sourceIndex": 0,
    }
    facts = review(
        {
            "2024": {
                "status": "provisional",
                "sources": [SOURCE],
                "dates": ["2024-01-01"],
                "differences": [wrong],
            }
        }
    )

    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(existing),
            merged=tuple(existing),
            baseline=tuple(baseline),
        ),
        overrides=config((2024,)),
        review=facts,
    )

    stale = 'baselineOnly "Children\'s Day" matches no unresolved difference'
    assert [str(issue) for issue in result.issues] == [
        "KR 2024-08-15 baselineOnly: unresolved 'Liberation Day'",
        f"KR 2024-08-15 stale-difference: {stale}",
    ]


def test_stale_redundant_approval_in_verified_year_is_rejected() -> None:
    baseline = calculated(2024)
    redundant = {
        "direction": "baselineOnly",
        "date": "2024-08-15",
        "name": "Liberation Day",
        "reason": "already settled by the official set",
        "sourceIndex": 0,
    }
    facts = review({"2024": verified("2024-01-01", differences=[redundant])})

    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(baseline[:1]),
            merged=tuple(baseline[:1]),
            baseline=tuple(baseline),
        ),
        overrides=config((2024,)),
        review=facts,
    )

    assert [issue.kind for issue in result.issues] == ["stale-difference"]


def test_swapped_direction_approval_is_rejected() -> None:
    baseline = calculated(2024)
    swapped = {
        "direction": "curatedOnly",
        "date": "2024-08-15",
        "name": "Liberation Day",
        "reason": "direction reversed",
        "sourceIndex": 0,
    }
    facts = review(
        {
            "2024": {
                "status": "provisional",
                "sources": [SOURCE],
                "differences": [swapped],
            }
        }
    )

    result = review_country(
        "KR",
        ComparedRecords(
            existing=tuple(baseline[:1]),
            merged=tuple(baseline[:1]),
            baseline=tuple(baseline),
        ),
        overrides=config((2024,)),
        review=facts,
    )

    assert sorted(issue.kind for issue in result.issues) == [
        "baselineOnly",
        "stale-difference",
    ]


def test_unreviewed_spelling_duplicate_on_same_date_is_rejected() -> None:
    merged = (
        holiday("Children's Day", date(2027, 5, 5)),
        holiday("Childrens Day", date(2027, 5, 5)),
    )

    result = review_country(
        "KR",
        ComparedRecords(
            existing=(),
            merged=tuple(merged),
            baseline=tuple(merged),
        ),
        overrides=config(()),
        review=None,
    )

    assert [issue.kind for issue in result.issues] == ["duplicate-event"]


@pytest.mark.parametrize(
    ("year", "message"),
    [
        ({"status": "verified", "sources": [], "dates": ["2024-01-01"]}, "at least 1"),
        ({"status": "verified", "sources": [SOURCE]}, "complete official date set"),
        (
            {
                "status": "verified",
                "sources": [{"url": SOURCE["url"], "verifiedOn": "2026-12-20"}],
                "dates": ["2024-01-01"],
            },
            "scope",
        ),
        (
            verified("2024-01-01") | {"sources": [SOURCE | {"url": "http://x.kr"}]},
            "url",
        ),
        (verified({"start": "2024-02-12", "end": "2024-02-09"}), "precedes"),
        (
            verified("2024-01-01", {"start": "2024-01-01", "end": "2024-01-02"}),
            "repeat",
        ),
        (
            verified("2024-01-01", excluded=[{"date": "2024-01-01", "reason": "x"}]),
            "both",
        ),
        (verified("2025-01-01"), "outside the year"),
        (verified("2024-01-01", note="unexpected"), "Extra inputs"),
        (
            verified(
                "2024-01-01",
                differences=[
                    {
                        "direction": "baselineOnly",
                        "date": "2024-08-15",
                        "name": "Liberation Day",
                        "reason": "x",
                        "sourceIndex": 1,
                    }
                ],
            ),
            "missing source",
        ),
        (
            verified(
                "2024-01-01",
                differences=[
                    {
                        "direction": direction,
                        "date": "2024-08-15",
                        "name": "Liberation Day",
                        "reason": "x",
                        "sourceIndex": 0,
                    }
                    for direction in ("baselineOnly", "curatedOnly")
                ],
            ),
            "duplicate or opposite",
        ),
        (
            verified(
                "2024-01-01",
                differences=[
                    {
                        "direction": "baselineOnly",
                        "date": "2024-08-15",
                        "reason": "date wildcard without a record name",
                        "sourceIndex": 0,
                    }
                ],
            ),
            "name",
        ),
    ],
)
def test_invalid_review_input_is_rejected(
    year: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValidationError, match=message):
        _ = review({"2024": year})


def test_invalid_review_year_key_is_rejected() -> None:
    with pytest.raises(ValidationError, match="invalid review year"):
        _ = review({"24": verified("2024-01-01")})


def mutate_repository(root: Path, mutation: str) -> None:
    review_path = root / "data/reviews/kr.json"
    match mutation:
        case "uppercase-file":
            _ = review_path.rename(root / "data/reviews/KR.json")
        case "country-mismatch":
            _ = review_path.write_text(json.dumps({"country": "US", "years": {}}))
        case "malformed-json":
            _ = review_path.write_text("{")
        case _:
            (root / "api/holidays/kr.json").unlink()


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("uppercase-file", "lowercase"),
        ("country-mismatch", "country US != KR"),
        ("malformed-json", "data/reviews/kr.json"),
        ("missing-payload", "missing payload"),
    ],
)
def test_invalid_repository_structure_is_rejected(
    tmp_path: Path,
    mutation: str,
    message: str,
) -> None:
    write_repository(tmp_path, calculated(2024), {})
    mutate_repository(tmp_path, mutation)

    with pytest.raises(ValueError, match=message):
        _ = build_repository(tmp_path, 2026, StaticProvider(calculated(2024)))


def test_invalid_index_duplicate_and_mismatched_countries(tmp_path: Path) -> None:
    write_repository(tmp_path, calculated(2024))
    index_path = tmp_path / "api/countries.json"
    index = CountryIndex.model_validate_json(index_path.read_text())
    write_json(
        index_path,
        index.model_copy(update={"countries": index.countries * 2}),
    )
    with pytest.raises(ValueError, match="duplicate countries"):
        _ = default_check_year(tmp_path)

    write_json(
        index_path,
        index.model_copy(update={"supported_countries": ("KR", "US")}),
    )
    with pytest.raises(ValueError, match="disagree"):
        _ = default_check_year(tmp_path)

    write_json(index_path, index)
    payload_path = tmp_path / "api/holidays/kr.json"
    _ = payload_path.write_text(payload_path.read_text().replace('"KR"', '"JP"', 1))
    with pytest.raises(ValueError, match="holds JP, expected KR"):
        _ = build_repository(tmp_path, 2026, StaticProvider(calculated(2024)))


def test_invalid_empty_calculated_year_is_rejected(tmp_path: Path) -> None:
    write_repository(tmp_path, calculated(2024))

    with pytest.raises(ValueError, match=r"calculated years \[2028\]"):
        _ = build_repository(
            tmp_path, 2026, StaticProvider(calculated(2024, 2025, 2026, 2027))
        )


def test_invalid_review_for_year_that_is_not_generated() -> None:
    facts = review({"2020": verified("2020-01-01")})

    result = review_country(
        "KR",
        ComparedRecords(
            existing=(),
            merged=(holiday("New Year", date(2024, 1, 1)),),
            baseline=(holiday("New Year", date(2024, 1, 1)),),
        ),
        overrides=config(()),
        review=facts,
    )

    assert [issue.kind for issue in result.issues] == ["year-out-of-range"]


def test_unreviewed_tamper_of_report_and_output_fails_real_cli(tmp_path: Path) -> None:
    """Corrupt output and drift report consistently; official facts still fail."""
    root = tmp_path / "repo"
    root.mkdir()
    for name in ("api", "data", "lib"):
        _ = shutil.copytree(
            REPOSITORY / name,
            root / name,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    reviews = root / "data/reviews"
    reviews.mkdir(exist_ok=True)
    _ = (reviews / "kr.json").write_text(
        json.dumps(
            {
                "country": "KR",
                "years": {
                    "2026": {
                        "status": "provisional",
                        "sources": [SOURCE | {"scope": "fixture"}],
                        "excluded": [{"date": "2026-03-17", "reason": "fixture"}],
                    }
                },
            }
        )
    )
    write_site(root)
    command = ["--root", str(root)]
    generated = CliRunner().invoke(app, command)
    assert generated.exit_code == 0, generated.stderr
    payload_path = root / "api/holidays/kr.json"
    payload = CountryPayload.model_validate_json(payload_path.read_text())
    injected = holiday("Injected <script>'$x'", date(2026, 3, 17))
    replace_holidays(payload_path, (*payload.holidays, injected))
    generated = CliRunner().invoke(app, command)
    assert generated.exit_code == 0, generated.stderr
    drift = CuratedDriftReport.model_validate_json(
        (root / "data/curated-drift.json").read_text()
    )
    assert any(entry.holiday == injected for entry in drift.extras)

    result = CliRunner().invoke(app, [*command, "--check"])

    assert result.exit_code == 1
    assert "KR 2026-03-17 excluded-present" in result.stderr
    assert "unresolved: KR 2026-03-17 curatedOnly" in result.stderr
    assert "outdated: api/holidays/kr.json" not in result.stderr
    assert "outdated: data/curated-drift.json" not in result.stderr
    dart = (root / "lib/src/generated/holiday_data.g.dart").read_text()
    assert "name: 'Injected <script>\\'\\$x\\''," in dart


# Regressions -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("merged_names", "baseline_names", "expected"),
    [
        (("A", "B"), ("A", "B", "C"), [(DifferenceDirection.BASELINE_ONLY, "C")]),
        (("A", "B", "C"), ("A", "B"), [(DifferenceDirection.CURATED_ONLY, "C")]),
        (("A", "B"), ("A", "C"), []),
    ],
)
def test_same_day_row_counts_report_only_the_larger_side(
    merged_names: tuple[str, ...],
    baseline_names: tuple[str, ...],
    expected: list[tuple[DifferenceDirection, str]],
) -> None:
    day = date(2028, 10, 3)
    merged = tuple(holiday(name, day) for name in merged_names)
    baseline = tuple(holiday(name, day) for name in baseline_names)

    differences = curated_differences("KR", merged, merged, baseline, config((2028,)))

    assert [(item.direction, item.holiday.name) for item in differences] == expected
    assert all(not item.date_level for item in differences)


class StrayYearProvider(StaticProvider):
    """Baseline that also returns a year nobody asked for."""

    @override
    def holidays_for(
        self,
        country_code: str,
        years: Sequence[int],
    ) -> tuple[HolidayRecord, ...]:
        stray = holiday("Stray", date(1999, 1, 1))
        return (*super().holidays_for(country_code, years), stray)


def test_invalid_baseline_with_unrequested_year_is_rejected(tmp_path: Path) -> None:
    write_repository(tmp_path, calculated(2024, 2025, 2026))
    before = snapshot(tmp_path)

    with pytest.raises(ValueError, match=r"unrequested years \[1999\]"):
        _ = build_repository(
            tmp_path, 2026, StrayYearProvider(calculated(*range(2024, 2029)))
        )
    assert snapshot(tmp_path) == before


def snapshot(root: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


def test_deleted_review_file_or_directory_fails_closed(tmp_path: Path) -> None:
    provider = StaticProvider(calculated(*range(2024, 2029)))
    write_repository(tmp_path, calculated(2024, 2025, 2026), ALL_VERIFIED)
    _ = generate_repository(tmp_path, 2026, provider)
    assert check_repository(tmp_path, 2026, provider).ok

    (tmp_path / "data/reviews/kr.json").unlink()
    entry = "has no data/reviews/kr.json entry"
    missing = [
        f"KR {year}-01-01 missing-review: curated year {year} {entry}"
        for year in (2024, 2025, 2026)
    ]
    deleted_file = check_repository(tmp_path, 2026, provider)
    assert [str(issue) for issue in deleted_file.issues] == missing

    (tmp_path / "data/reviews").rmdir()
    assert check_repository(tmp_path, 2026, provider).ok
    required = check_repository(tmp_path, 2026, provider, require_reviews=True)
    assert [str(issue) for issue in required.issues] == missing


def test_generated_years_outside_curated_scope_need_no_review(tmp_path: Path) -> None:
    provider = StaticProvider(calculated(*range(2024, 2029)))
    write_repository(tmp_path, calculated(2024, 2025, 2026), ALL_VERIFIED)
    _ = generate_repository(tmp_path, 2026, provider)

    result = check_repository(tmp_path, 2026, provider, require_reviews=True)

    payload = CountryPayload.model_validate_json(
        (tmp_path / "api/holidays/kr.json").read_text()
    )
    assert payload.supported_years == (2024, 2025, 2026, 2027, 2028)
    assert sorted(ALL_VERIFIED) == ["2024", "2025", "2026"]
    assert result.ok


def add_mislabeled_country(root: Path) -> None:
    """List a second country whose payload holds the wrong country code."""
    index_path = root / "api/countries.json"
    index = CountryIndex.model_validate_json(index_path.read_text())
    entry = index.countries[0].model_copy(update={"code": "US"})
    write_json(
        index_path,
        index.model_copy(
            update={
                "countries": (*index.countries, entry),
                "supported_countries": ("KR", "US"),
            }
        ),
    )
    _ = shutil.copy2(root / "api/holidays/kr.json", root / "api/holidays/us.json")


def test_invalid_last_payload_leaves_no_partial_output(tmp_path: Path) -> None:
    provider = StaticProvider(calculated(*range(2024, 2029)))
    write_repository(tmp_path, calculated(2024))
    add_mislabeled_country(tmp_path)
    before = snapshot(tmp_path)

    with pytest.raises(ValueError, match="holds KR, expected US"):
        _ = build_repository(tmp_path, 2026, provider, date(2026, 12, 20))
    with pytest.raises(ValueError, match="holds KR, expected US"):
        _ = check_repository(tmp_path, 2026, provider)

    assert snapshot(tmp_path) == before


def real_kr_repository(root: Path) -> None:
    """KR-only root whose curated 2024 equals the real calculated baseline."""
    actual = PythonHolidaysProvider().holidays_for("KR", [2024])
    write_repository(
        root,
        actual,
        {"2024": {"status": "provisional", "sources": [SOURCE]}},
    )
    _ = (root / "data/overrides.json").write_text(
        config((2024,)).model_dump_json(by_alias=True)
    )
    write_site(root)


def test_cli_check_fails_closed_without_reviews(tmp_path: Path) -> None:
    real_kr_repository(tmp_path)
    command = ["--root", str(tmp_path), "--current-year", "2026"]
    runner = CliRunner()
    assert runner.invoke(app, command).exit_code == 0
    passed = runner.invoke(app, [*command, "--check"])
    assert passed.exit_code == 0, passed.stderr
    reason = "curated year 2024 has no data/reviews/kr.json entry"
    missing = f"unresolved: KR 2024-01-01 missing-review: {reason}"

    (tmp_path / "data/reviews/kr.json").unlink()
    deleted_file = runner.invoke(app, [*command, "--check"])
    (tmp_path / "data/reviews").rmdir()
    before = snapshot(tmp_path)
    deleted_directory = runner.invoke(app, [*command, "--check"])

    assert deleted_file.exit_code == 1
    assert deleted_file.stderr.splitlines() == [missing]
    assert deleted_directory.exit_code == 1
    assert deleted_directory.stderr.splitlines() == [missing]
    assert snapshot(tmp_path) == before


def test_cli_invalid_last_payload_writes_nothing_in_either_mode(
    tmp_path: Path,
) -> None:
    real_kr_repository(tmp_path)
    add_mislabeled_country(tmp_path)
    before = snapshot(tmp_path)
    command = ["--root", str(tmp_path), "--current-year", "2026"]

    write = CliRunner().invoke(app, command)
    check = CliRunner().invoke(app, [*command, "--check"])

    expected = ["invalid input: api/holidays/us.json holds KR, expected US"]
    assert (write.exit_code, write.stderr.splitlines()) == (2, expected)
    assert (check.exit_code, check.stderr.splitlines()) == (2, expected)
    assert snapshot(tmp_path) == before


# Site coverage and --root inputs (task 11 wiring) ---------------------------


def coverage(root: Path) -> dict[str, dict[str, object]]:
    html = (root / "index.html").read_text()
    start = html.index(COVERAGE_OPEN_TAG) + len(COVERAGE_OPEN_TAG)
    return cast(
        "dict[str, dict[str, object]]",
        json.loads(html[start : html.index("</script>", start)]),
    )


def site_repository(root: Path, reviews: Mapping[str, object]) -> StaticProvider:
    write_repository(root, calculated(2024, 2025, 2026), reviews)
    write_site(root)
    return StaticProvider(calculated(*range(2024, 2030)))


def test_coverage_is_generated_with_payloads_and_stale_html_is_outdated(
    tmp_path: Path,
) -> None:
    provider = site_repository(tmp_path, ALL_VERIFIED)
    written = generate_repository(tmp_path, 2026, provider, date(2026, 12, 20))
    payload = CountryPayload.model_validate_json(
        (tmp_path / "api/holidays/kr.json").read_text()
    )

    assert tmp_path / "index.html" in written
    assert coverage(tmp_path) == {
        "KR": {
            "lastUpdated": payload.last_updated,
            "verifiedYears": [2024, 2025, 2026],
            "supportedYears": [2024, 2025, 2026, 2027, 2028],
        }
    }
    assert check_repository(tmp_path, 2026, provider).ok

    page = tmp_path / "index.html"
    _ = page.write_text(page.read_text().replace("[2024,2025,2026]", "[2024]"))
    before = snapshot(tmp_path)
    stale = check_repository(tmp_path, 2026, provider)

    assert stale.mismatches == (page,)
    assert stale.issues == ()
    assert snapshot(tmp_path) == before
    _ = generate_repository(tmp_path, 2026, provider)
    assert coverage(tmp_path)["KR"]["verifiedYears"] == [2024, 2025, 2026]


@pytest.mark.parametrize(
    ("page", "message"),
    [
        ("<main></main>", "found 0"),
        (
            f"{COVERAGE_OPEN_TAG}{{}}</script>{COVERAGE_OPEN_TAG}{{}}</script>",
            "found 2",
        ),
        (
            '<script id="holiday-coverage" type="application/json">{}</script>',
            "must be",
        ),
        (f"{COVERAGE_OPEN_TAG}{{}}", "no closing"),
    ],
)
def test_coverage_marker_errors_reject_without_partial_output(
    tmp_path: Path,
    page: str,
    message: str,
) -> None:
    provider = site_repository(tmp_path, ALL_VERIFIED)
    _ = (tmp_path / "index.html").write_text(page)
    before = snapshot(tmp_path)

    with pytest.raises(ValueError, match=message):
        _ = build_repository(tmp_path, 2026, provider, date(2026, 12, 20))
    with pytest.raises(ValueError, match=message):
        _ = check_repository(tmp_path, 2026, provider)
    assert snapshot(tmp_path) == before


def test_coverage_withholds_verified_badge_when_review_differs_from_payload(
    tmp_path: Path,
) -> None:
    wrong = ALL_VERIFIED | {"2025": verified("2025-01-01", "2025-08-14")}
    provider = site_repository(tmp_path, wrong)

    build = build_repository(tmp_path, 2026, provider, date(2026, 12, 20))

    assert {(issue.date.year, issue.kind) for issue in build.issues} == {
        (2025, "official-missing"),
        (2025, "unofficial-output"),
    }
    assert coverage(tmp_path)["KR"]["verifiedYears"] == [2024, 2026]
    assert not check_repository(tmp_path, 2026, provider).ok


def test_tamper_of_review_and_data_together_leaves_coverage_outdated(
    tmp_path: Path,
) -> None:
    """A consistent edit of payload and review still needs regeneration."""
    reviews = ALL_VERIFIED | {"2024": {"status": "provisional", "sources": [SOURCE]}}
    provider = site_repository(tmp_path, reviews)
    _ = generate_repository(tmp_path, 2026, provider, date(2026, 12, 20))
    assert coverage(tmp_path)["KR"]["verifiedYears"] == [2025, 2026]
    assert check_repository(tmp_path, 2026, provider).ok

    payload_path = tmp_path / "api/holidays/kr.json"
    payload = CountryPayload.model_validate_json(payload_path.read_text())
    added = holiday("Temporary Holiday", date(2024, 10, 1))
    replace_holidays(payload_path, (*payload.holidays, added))
    _ = (tmp_path / "data/reviews/kr.json").write_text(
        json.dumps(
            {
                "country": "KR",
                "years": ALL_VERIFIED
                | {"2024": verified("2024-01-01", "2024-08-15", "2024-10-01")},
            }
        )
    )
    before = snapshot(tmp_path)
    result = check_repository(tmp_path, 2026, provider)

    assert result.issues == ()
    assert tmp_path / "index.html" in result.mismatches
    assert tmp_path / "api/countries.json" in result.mismatches
    assert snapshot(tmp_path) == before


def test_coverage_rollover_keeps_check_year_until_regeneration(
    tmp_path: Path,
) -> None:
    provider = site_repository(tmp_path, ALL_VERIFIED)
    _ = generate_repository(tmp_path, 2026, provider, date(2026, 12, 31))
    before = snapshot(tmp_path)

    assert check_repository(tmp_path, default_check_year(tmp_path), provider).ok
    rolled = check_repository(tmp_path, 2027, provider)
    assert tmp_path / "index.html" in rolled.mismatches
    assert snapshot(tmp_path) == before

    _ = generate_repository(tmp_path, 2027, provider, date(2027, 1, 1))
    assert coverage(tmp_path)["KR"]["supportedYears"] == [
        2024,
        2025,
        2026,
        2027,
        2028,
        2029,
    ]
    assert check_repository(tmp_path, default_check_year(tmp_path), provider).ok


@pytest.mark.parametrize("key", ["02024", "\u0662\u0660\u0662\u0664", "+2024", " 2024"])
def test_invalid_noncanonical_review_year_key_is_rejected(key: str) -> None:
    with pytest.raises(ValidationError, match="invalid review year"):
        _ = review({key: verified("2024-01-01")})


def break_input(root: Path, mutation: str) -> None:
    match mutation:
        case "no-site":
            (root / "index.html").unlink()
        case "site-directory":
            (root / "index.html").unlink()
            (root / "index.html").mkdir()
        case "no-names":
            (root / "data/holiday-names.json").unlink()
        case "names-directory":
            (root / "data/holiday-names.json").unlink()
            (root / "data/holiday-names.json").mkdir()
        case "malformed-names":
            _ = (root / "data/holiday-names.json").write_text("{")
        case "review-directory":
            (root / "data/reviews/kr.json").unlink()
            (root / "data/reviews/kr.json").mkdir()
        case "no-overrides":
            (root / "data/overrides.json").unlink()
        case "no-index":
            (root / "api/countries.json").unlink()
        case _:
            (root / "api/holidays/kr.json").unlink()
            (root / "api/holidays/kr.json").mkdir()


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("no-site", "invalid input: index.html is missing"),
        ("site-directory", "invalid input: index.html is not a file"),
        ("no-names", "invalid input: data/holiday-names.json is missing"),
        ("names-directory", "invalid input: data/holiday-names.json is not a file"),
        ("malformed-names", "invalid input: 1 validation error for HolidayNames"),
        ("review-directory", "invalid input: data/reviews/kr.json is not a file"),
        ("no-overrides", "invalid input: data/overrides.json is missing"),
        ("no-index", "invalid input: api/countries.json is missing"),
        ("payload-directory", "invalid input: not a file payload for KR"),
    ],
)
def test_cli_invalid_root_input_exits_2_and_writes_nothing(
    tmp_path: Path,
    mutation: str,
    message: str,
) -> None:
    """Every bad --root input is invalid input (exit 2), never a traceback."""
    real_kr_repository(tmp_path)
    break_input(tmp_path, mutation)
    before = snapshot(tmp_path)
    command = ["--root", str(tmp_path), "--current-year", "2026"]

    write = CliRunner().invoke(app, command)
    check = CliRunner().invoke(app, [*command, "--check"])

    for result in (write, check):
        assert result.exit_code == 2, result.output
        assert result.exception is None or isinstance(result.exception, SystemExit)
        assert result.stderr.splitlines()[0].startswith(message)
    assert snapshot(tmp_path) == before


def test_cli_root_reads_its_own_name_table(tmp_path: Path) -> None:
    """--root uses its data/holiday-names.json, not this checkout's table."""
    real_kr_repository(tmp_path)
    names_path = tmp_path / "data/holiday-names.json"
    names = cast("dict[str, dict[str, object]]", json.loads(names_path.read_text()))
    names["templates"]["observed"] = "{name} 대체 휴일 표기"
    _ = names_path.write_text(json.dumps(names, ensure_ascii=False))
    provider = PythonHolidaysProvider(root=tmp_path)

    observed = [
        record
        for record in provider.holidays_for("US", [2027])
        if record.name.endswith("(observed)")
    ]
    assert observed
    assert all(r.description.ko.endswith(" 대체 휴일 표기") for r in observed)

    names["templates"]["observed"] = "no hangul {name}"
    _ = names_path.write_text(json.dumps(names, ensure_ascii=False))
    command = ["--root", str(tmp_path), "--current-year", "2026"]
    result = CliRunner().invoke(app, [*command, "--check"])
    assert result.exit_code == 2
    assert "templates.observed: Korean label" in result.stderr


def test_cli_generates_and_checks_site_coverage(tmp_path: Path) -> None:
    real_kr_repository(tmp_path)
    command = ["--root", str(tmp_path), "--current-year", "2026"]
    assert CliRunner().invoke(app, command).exit_code == 0
    assert coverage(tmp_path)["KR"]["verifiedYears"] == []
    assert CliRunner().invoke(app, [*command, "--check"]).exit_code == 0

    page = tmp_path / "index.html"
    _ = page.write_text(
        page.read_text().replace('"verifiedYears":[]', '"verifiedYears":[2024]')
    )
    result = CliRunner().invoke(app, [*command, "--check"])

    assert result.exit_code == 1
    assert result.stderr.splitlines() == ["outdated: index.html"]
