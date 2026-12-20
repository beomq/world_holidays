"""Two-way review of merged holiday data against independent official facts.

Every function here is pure: inputs are records and reviews, outputs are
unresolved differences and issues. Nothing reads or writes the repository.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from .models import (
    CountryReview,
    DifferenceDirection,
    HolidayRecord,
    Overrides,
    ReviewDifference,
    ReviewStatus,
    ReviewYear,
    normalize_name,
)

if TYPE_CHECKING:
    from collections.abc import Iterable


@dataclass(frozen=True)
class ReviewIssue:
    """Problem that keeps a country's data from passing review."""

    country: str
    kind: str
    date: dt.date
    detail: str

    @override
    def __str__(self) -> str:
        """Return the line printed by the CLI."""
        return f"{self.country} {self.date} {self.kind}: {self.detail}"


@dataclass(frozen=True)
class Difference:
    """One record present on only one side of a curated-year comparison."""

    direction: DifferenceDirection
    holiday: HolidayRecord
    date_level: bool
    """True when the other side has no record on that date at all."""


@dataclass(frozen=True)
class ComparedRecords:
    """The three record sets compared for one country."""

    existing: tuple[HolidayRecord, ...]
    """Records read from the checked-in payload before the merge."""
    merged: tuple[HolidayRecord, ...]
    """Final output records after the merge."""
    baseline: tuple[HolidayRecord, ...]
    """Calculated records for generated and curated years."""


@dataclass(frozen=True)
class CountryReviewResult:
    """Unresolved differences and issues for one country."""

    gaps: tuple[HolidayRecord, ...]
    extras: tuple[HolidayRecord, ...]
    issues: tuple[ReviewIssue, ...]


def _by_date(records: Iterable[HolidayRecord]) -> dict[dt.date, list[HolidayRecord]]:
    grouped: dict[dt.date, list[HolidayRecord]] = defaultdict(list)
    for record in records:
        grouped[record.date].append(record)
    return grouped


def _unmatched(
    rows: list[HolidayRecord],
    others: list[HolidayRecord],
) -> list[HolidayRecord]:
    """Return rows beyond the other side's count, preferring unmatched names.

    A side with as many rows as the other, or fewer, has nothing extra.
    """
    surplus = len(rows) - len(others)
    if surplus <= 0:
        return []
    other_names = {normalize_name(row.name) for row in others}
    unmatched = [row for row in rows if normalize_name(row.name) not in other_names]
    matched = [row for row in rows if normalize_name(row.name) in other_names]
    return (unmatched + matched)[:surplus]


def curated_differences(
    country_code: str,
    existing: Iterable[HolidayRecord],
    merged: Iterable[HolidayRecord],
    baseline: Iterable[HolidayRecord],
    overrides: Overrides,
) -> tuple[Difference, ...]:
    """Split curated-year output and baseline differences in both directions.

    Baseline-only dates keep the legacy ``find_curated_year_gaps`` contract:
    a date present in the curated input or touched by a sourced removal or
    upsert is acknowledged. Curated-only records are compared after the
    merge; an exact sourced upsert acknowledges its own record. Dates on
    both sides with a different number of rows yield row-level differences.
    """
    curated_years = set(overrides.curated_years.get(country_code, ()))
    existing_dates = {
        record.date for record in existing if record.date.year in curated_years
    }
    removal_dates = {
        removal.date
        for removal in overrides.removals
        if removal.country == country_code
    }
    upserts = [
        upsert.holiday for upsert in overrides.upserts if upsert.country == country_code
    ]
    acknowledged = (
        existing_dates | removal_dates | {holiday.date for holiday in upserts}
    )
    upsert_identities = {holiday.identity for holiday in upserts}

    final = _by_date(record for record in merged if record.date.year in curated_years)
    calculated = _by_date(
        record for record in baseline if record.date.year in curated_years
    )
    differences: list[Difference] = []
    for day, rows in calculated.items():
        if day not in final:
            if day not in acknowledged:
                differences.extend(
                    Difference(DifferenceDirection.BASELINE_ONLY, row, date_level=True)
                    for row in rows
                )
        else:
            differences.extend(
                Difference(DifferenceDirection.BASELINE_ONLY, row, date_level=False)
                for row in _unmatched(rows, final[day])
            )
    for day, rows in final.items():
        others = calculated.get(day, [])
        extra = rows if not others else _unmatched(rows, others)
        differences.extend(
            Difference(DifferenceDirection.CURATED_ONLY, row, date_level=not others)
            for row in extra
            if row.identity not in upsert_identities
        )
    return tuple(
        sorted(
            differences,
            key=lambda item: (item.holiday.date, item.direction, item.holiday.name),
        )
    )


def _resolved_by_official_facts(item: Difference, review: ReviewYear | None) -> bool:
    if review is None or not item.date_level:
        return False
    if review.status is ReviewStatus.VERIFIED:
        return True
    if item.direction is DifferenceDirection.BASELINE_ONLY:
        return item.holiday.date in review.excluded_dates
    return item.holiday.date in review.official_dates


def _difference_key(
    direction: DifferenceDirection,
    date: dt.date,
    name: str,
) -> tuple[DifferenceDirection, dt.date, str]:
    return (direction, date, normalize_name(name))


def resolve_differences(
    country_code: str,
    differences: Iterable[Difference],
    review: CountryReview | None,
) -> tuple[tuple[Difference, ...], tuple[ReviewIssue, ...]]:
    """Return unresolved differences and stale approvals.

    A date-level difference in a verified year is settled by the official
    date set, which ``compare_official_dates`` enforces separately. In a
    provisional year only confirmed official or excluded dates settle it.
    Anything else needs an explicit sourced difference matching direction,
    date and normalized name. A difference entry that settles nothing is
    reported as stale so approvals cannot outlive the gap they explain.
    """
    pending: dict[tuple[DifferenceDirection, dt.date, str], ReviewDifference] = {}
    if review is not None:
        for year in review.years.values():
            for entry in year.differences:
                pending[_difference_key(entry.direction, entry.date, entry.name)] = (
                    entry
                )
    unresolved: list[Difference] = []
    for item in differences:
        year = review.year(item.holiday.date.year) if review else None
        if _resolved_by_official_facts(item, year):
            continue
        key = _difference_key(item.direction, item.holiday.date, item.holiday.name)
        if pending.pop(key, None) is None:
            unresolved.append(item)
    stale = tuple(
        ReviewIssue(
            country_code,
            "stale-difference",
            entry.date,
            f"{entry.direction} {entry.name!r} matches no unresolved difference",
        )
        for entry in pending.values()
    )
    return tuple(unresolved), stale


def compare_official_dates(
    country_code: str,
    merged: Iterable[HolidayRecord],
    review: CountryReview,
    output_years: Iterable[int],
) -> tuple[ReviewIssue, ...]:
    """Compare final output dates with independent official facts.

    Verified years must match the official set exactly in both directions.
    Provisional years must contain every confirmed date and no excluded
    date. Recorded differences never excuse these mismatches.
    """
    final_dates = {record.date for record in merged}
    generated_years = set(output_years)
    issues: list[ReviewIssue] = []
    for key, year_review in sorted(review.years.items()):
        year = int(key)
        if year not in generated_years:
            issues.append(
                ReviewIssue(
                    country_code,
                    "year-out-of-range",
                    dt.date(year, 1, 1),
                    f"review year {year} is not generated",
                )
            )
            continue
        output = {day for day in final_dates if day.year == year}
        official = year_review.official_dates
        issues.extend(
            ReviewIssue(
                country_code,
                "official-missing",
                day,
                f"{year_review.status} official date absent from output",
            )
            for day in sorted(official - output)
        )
        if year_review.status is ReviewStatus.VERIFIED:
            issues.extend(
                ReviewIssue(
                    country_code,
                    "unofficial-output",
                    day,
                    "output date not in verified official set",
                )
                for day in sorted(output - official)
            )
        issues.extend(
            ReviewIssue(
                country_code,
                "excluded-present",
                entry.date,
                f"excluded date present in output ({entry.reason})",
            )
            for entry in year_review.excluded
            if entry.date in output
        )
    return tuple(issues)


def duplicate_events(
    country_code: str,
    merged: Iterable[HolidayRecord],
) -> tuple[ReviewIssue, ...]:
    """Report same-date rows whose names only differ in spelling."""
    issues: list[ReviewIssue] = []
    for day, rows in sorted(_by_date(merged).items()):
        seen: dict[str, str] = {}
        for row in rows:
            normalized = normalize_name(row.name)
            if normalized in seen:
                issues.append(
                    ReviewIssue(
                        country_code,
                        "duplicate-event",
                        day,
                        f"{seen[normalized]!r} and {row.name!r} name one event",
                    )
                )
            else:
                seen[normalized] = row.name
    return tuple(issues)


def _review_path(country_code: str) -> str:
    return f"data/reviews/{country_code.lower()}.json"


def missing_reviews(
    country_code: str,
    curated_years: Iterable[int],
    review: CountryReview | None,
) -> tuple[ReviewIssue, ...]:
    """Report curated years that have no official review.

    Curated years are the reviewed scope: hand-maintained data there must
    be backed by sources. Generated future years are not required.
    """
    return tuple(
        ReviewIssue(
            country_code,
            "missing-review",
            dt.date(year, 1, 1),
            f"curated year {year} has no {_review_path(country_code)} entry",
        )
        for year in sorted(set(curated_years))
        if review is None or review.year(year) is None
    )


def review_country(
    country_code: str,
    records: ComparedRecords,
    *,
    overrides: Overrides,
    review: CountryReview | None,
) -> CountryReviewResult:
    """Run every review check for one country."""
    merged = records.merged
    differences = curated_differences(
        country_code, records.existing, merged, records.baseline, overrides
    )
    unresolved, stale = resolve_differences(country_code, differences, review)
    issues = list(stale)
    issues.extend(duplicate_events(country_code, merged))
    if review is not None:
        issues.extend(
            compare_official_dates(
                country_code,
                merged,
                review,
                {record.date.year for record in merged},
            )
        )
    issues.extend(
        ReviewIssue(
            country_code,
            str(item.direction),
            item.holiday.date,
            f"unresolved {item.holiday.name!r}",
        )
        for item in unresolved
    )
    return CountryReviewResult(
        gaps=tuple(
            item.holiday
            for item in unresolved
            if item.direction is DifferenceDirection.BASELINE_ONLY
        ),
        extras=tuple(
            item.holiday
            for item in unresolved
            if item.direction is DifferenceDirection.CURATED_ONLY
        ),
        issues=tuple(sorted(issues, key=lambda issue: (issue.date, issue.kind))),
    )
