"""Pure holiday merge and rendering operations."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Protocol

from pydantic import ValidationError

from .models import (
    CountryEntry,
    CountryIndex,
    CountryPayload,
    CountryReview,
    CuratedDriftReport,
    CuratedYearGap,
    Description,
    HolidayRecord,
    Overrides,
)
from .renderers import render_coverage, render_dart, render_json
from .review import (
    ComparedRecords,
    ReviewIssue,
    missing_reviews,
    review_country,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from datetime import date


class BaselineProvider(Protocol):
    """Calculated public-holiday source."""

    @property
    def version(self) -> str:
        """Return the source library version."""
        ...

    def holidays_for(
        self,
        country_code: str,
        years: Sequence[int],
    ) -> tuple[HolidayRecord, ...]:
        """Calculate holidays for a country and year set."""
        ...


def _replace_text(value: str, replacements: dict[str, str]) -> str:
    for source, target in replacements.items():
        value = value.replace(source, target)
    return value


def _normalize_text(
    holiday: HolidayRecord,
    replacements: dict[str, str],
) -> HolidayRecord:
    return holiday.model_copy(
        update={
            "name": _replace_text(holiday.name, replacements),
            "description": Description(
                en=_replace_text(holiday.description.en, replacements),
                ko=_replace_text(holiday.description.ko, replacements),
            ),
        }
    )


def find_curated_year_gaps(
    country_code: str,
    existing: Iterable[HolidayRecord],
    baseline: Iterable[HolidayRecord],
    overrides: Overrides,
) -> tuple[HolidayRecord, ...]:
    """Find calculated dates not acknowledged by authoritative curated data."""
    curated_years = set(overrides.curated_years.get(country_code, ()))
    acknowledged_dates = {
        holiday.date for holiday in existing if holiday.date.year in curated_years
    }
    acknowledged_dates.update(
        removal.date
        for removal in overrides.removals
        if removal.country == country_code
    )
    acknowledged_dates.update(
        upsert.holiday.date
        for upsert in overrides.upserts
        if upsert.country == country_code
    )
    return tuple(
        holiday
        for holiday in baseline
        if holiday.date.year in curated_years and holiday.date not in acknowledged_dates
    )


def merge_records(
    country_code: str,
    existing: Iterable[HolidayRecord],
    baseline: Iterable[HolidayRecord],
    overrides: Overrides,
) -> tuple[HolidayRecord, ...]:
    """Merge curated records, calculated years, and reviewed corrections."""
    curated_years = set(overrides.curated_years.get(country_code, ()))
    selected = [holiday for holiday in existing if holiday.date.year in curated_years]
    selected.extend(
        holiday for holiday in baseline if holiday.date.year not in curated_years
    )

    normalized = [
        _normalize_text(holiday, overrides.text_replacements) for holiday in selected
    ]
    removals = {
        (removal.date, removal.name)
        for removal in overrides.removals
        if removal.country == country_code
    }
    by_identity: dict[tuple[date, str], HolidayRecord] = {}
    for holiday in normalized:
        if holiday.identity in by_identity:
            msg = (
                "Duplicate holiday identity: "
                f"{country_code} {holiday.date} {holiday.name}"
            )
            raise ValueError(msg)
        if holiday.identity not in removals:
            by_identity[holiday.identity] = holiday

    for upsert in overrides.upserts:
        if upsert.country == country_code:
            holiday = _normalize_text(
                upsert.holiday,
                overrides.text_replacements,
            )
            by_identity[holiday.identity] = holiday

    return tuple(sorted(by_identity.values(), key=lambda item: (item.date, item.name)))


@dataclass(frozen=True)
class RepositoryBuild:
    """Files written by one generation run and the review issues it found."""

    written: tuple[Path, ...]
    issues: tuple[ReviewIssue, ...]


@dataclass(frozen=True)
class RepositoryCheck:
    """Outcome of regenerating a copy of the repository."""

    mismatches: tuple[Path, ...]
    issues: tuple[ReviewIssue, ...]

    @property
    def ok(self) -> bool:
        """Return whether output is current and every difference is resolved."""
        return not self.mismatches and not self.issues


CHECK_INPUTS = ("api", "data", "index.html", "sitemap.xml")
"""Repository paths copied for --check; generators may read or rewrite them."""

SITE_PAGE = "index.html"
"""Landing page whose single holiday-coverage block the generator owns."""


def read_input(root: Path, relative: str) -> str:
    """Read a required input file, reporting a missing or non-file path.

    Raises ``ValueError`` (not ``OSError``) so callers report every bad
    input the same way, before anything is written.
    """
    path = root / relative
    if not path.is_file():
        state = "is not a file" if path.exists() else "is missing"
        msg = f"{relative} {state}"
        raise ValueError(msg)
    return path.read_text(encoding="utf-8")


def _load_index(root: Path) -> CountryIndex:
    index = CountryIndex.model_validate_json(read_input(root, "api/countries.json"))
    codes = [country.code for country in index.countries]
    if duplicates := sorted({code for code in codes if codes.count(code) > 1}):
        msg = f"api/countries.json lists duplicate countries: {duplicates}"
        raise ValueError(msg)
    if missing := sorted(set(index.supported_countries) ^ set(codes)):
        msg = f"api/countries.json supportedCountries and countries disagree: {missing}"
        raise ValueError(msg)
    return index


REVIEWS_DIRECTORY = "data/reviews"
"""Official review files; its presence makes curated-year reviews mandatory."""


def load_reviews(root: Path, countries: Iterable[str]) -> dict[str, CountryReview]:
    """Load data/reviews/<cc>.json, rejecting unknown or mismatched files.

    A country without a file has no review. Whether that is acceptable is
    decided by ``build_repository`` (``missing-review`` issues).
    """
    directory = root / REVIEWS_DIRECTORY
    known = set(countries)
    reviews: dict[str, CountryReview] = {}
    if not directory.is_dir():
        return reviews
    for path in sorted(directory.glob("*.json")):
        code = path.stem.upper()
        if path.stem != code.lower() or code not in known:
            msg = f"{path.relative_to(root)}: not a supported lowercase country file"
            raise ValueError(msg)
        text = read_input(root, path.relative_to(root).as_posix())
        try:
            review = CountryReview.model_validate_json(text)
        except ValidationError as error:
            msg = f"{path.relative_to(root)}: {error}"
            raise ValueError(msg) from error
        if review.country != code:
            msg = f"{path.relative_to(root)}: country {review.country} != {code}"
            raise ValueError(msg)
        reviews[code] = review
    return reviews


def default_check_year(root: Path) -> int:
    """Return the year whose generation produced the checked-in index.

    Generation covers the previous year through two years ahead, so the
    last supported year minus two reproduces the checked-in output after a
    UTC year rollover instead of reporting the new year as drift.
    """
    return max(_load_index(root).supported_years) - 2


def _load_payload(root: Path, code: str) -> tuple[Path, CountryPayload]:
    path = root / f"api/holidays/{code.lower()}.json"
    if not path.is_file():
        state = "not a file" if path.exists() else "missing"
        msg = f"{state} payload for {code}: {path.relative_to(root)}"
        raise ValueError(msg)
    payload = CountryPayload.model_validate_json(path.read_text(encoding="utf-8"))
    if payload.country != code:
        msg = f"{path.relative_to(root)} holds {payload.country}, expected {code}"
        raise ValueError(msg)
    return path, payload


def _calculate(
    provider: BaselineProvider,
    code: str,
    curated_years: Sequence[int],
    target_years: Sequence[int],
) -> tuple[HolidayRecord, ...]:
    """Calculate target and curated years; curated ones are for comparison.

    Records for a year that was not requested are rejected: they would be
    compared or published without belonging to either year set.
    """
    years = sorted(set(target_years) | set(curated_years))
    calculated = provider.holidays_for(code, years)
    computed = {holiday.date.year for holiday in calculated}
    if unrelated := sorted(computed - set(years)):
        msg = f"{code} baseline returned unrequested years {unrelated}"
        raise ValueError(msg)
    curated = set(curated_years)
    if empty := [
        year for year in target_years if year not in curated and year not in computed
    ]:
        msg = f"{code} baseline has no holidays for calculated years {empty}"
        raise ValueError(msg)
    return calculated


@dataclass(frozen=True)
class _BuildInputs:
    """Validated inputs shared by every country in one generation run."""

    overrides: Overrides
    reviews: dict[str, CountryReview]
    provider: BaselineProvider
    target_years: tuple[int, ...]
    require_reviews: bool
    site: str | None
    """Landing page text when present; its coverage block is regenerated."""


@dataclass(frozen=True)
class _CountryBuild:
    """Generated payload and review result for one country, not yet written."""

    path: Path
    payload: CountryPayload
    changed: bool
    gaps: tuple[CuratedYearGap, ...]
    extras: tuple[CuratedYearGap, ...]
    issues: tuple[ReviewIssue, ...]


def _build_country(
    root: Path,
    code: str,
    inputs: _BuildInputs,
    generated_on: date | None,
) -> _CountryBuild:
    payload_path, payload = _load_payload(root, code)
    curated_years = inputs.overrides.curated_years.get(code, ())
    comparison = _calculate(inputs.provider, code, curated_years, inputs.target_years)
    baseline = tuple(
        holiday for holiday in comparison if holiday.date.year in inputs.target_years
    )
    holidays = merge_records(code, payload.holidays, baseline, inputs.overrides)
    review = inputs.reviews.get(code)
    result = review_country(
        code,
        ComparedRecords(
            existing=payload.holidays, merged=holidays, baseline=comparison
        ),
        overrides=inputs.overrides,
        review=review,
    )
    issues = list(result.issues)
    if inputs.require_reviews:
        issues.extend(missing_reviews(code, curated_years, review))
    changed = holidays != payload.holidays
    updated = payload.model_copy(
        update={
            "last_updated": (
                f"{generated_on.isoformat()}T00:00:00.000Z"
                if changed and generated_on is not None
                else payload.last_updated
            ),
            "supported_years": tuple(sorted({day.date.year for day in holidays})),
            "total_holidays": len(holidays),
            "holidays": holidays,
        }
    )
    return _CountryBuild(
        path=payload_path,
        payload=updated,
        changed=changed,
        gaps=tuple(CuratedYearGap(country=code, holiday=day) for day in result.gaps),
        extras=tuple(
            CuratedYearGap(country=code, holiday=day) for day in result.extras
        ),
        issues=tuple(issues),
    )


def _load_inputs(
    root: Path,
    current_year: int,
    provider: BaselineProvider,
    *,
    require_reviews: bool,
) -> tuple[CountryIndex, _BuildInputs]:
    overrides = Overrides.model_validate_json(read_input(root, "data/overrides.json"))
    index = _load_index(root)
    country_codes = tuple(country.code for country in index.countries)
    if unknown := sorted(set(overrides.curated_years) - set(country_codes)):
        msg = f"data/overrides.json curates unsupported countries: {unknown}"
        raise ValueError(msg)
    reviews_present = (root / REVIEWS_DIRECTORY).is_dir()
    return index, _BuildInputs(
        overrides=overrides,
        reviews=load_reviews(root, country_codes),
        provider=provider,
        target_years=tuple(range(current_year - 1, current_year + 3)),
        require_reviews=require_reviews or reviews_present,
        site=read_input(root, SITE_PAGE) if (root / SITE_PAGE).exists() else None,
    )


def _coverage_reviews(
    countries: Sequence[_CountryBuild],
    reviews: dict[str, CountryReview],
) -> dict[str, CountryReview]:
    """Return reviews without the years that still have an open issue.

    A year is published as verified only when its review says so and the
    generated payload passed every check for that year. Write mode goes on
    with pending issues, so without this a review that disagrees with the
    payload would still show a verified badge on the site.
    """
    open_years = {
        (issue.country, issue.date.year)
        for country in countries
        for issue in country.issues
    }
    return {
        code: review.model_copy(
            update={
                "years": {
                    key: year
                    for key, year in review.years.items()
                    if (code, int(key)) not in open_years
                }
            }
        )
        for code, review in reviews.items()
    }


def build_repository(
    root: Path,
    current_year: int,
    provider: BaselineProvider,
    generated_on: date | None = None,
    *,
    require_reviews: bool = False,
) -> RepositoryBuild:
    """Generate hosted metadata, bundled Dart and site coverage; review them.

    Every input is read, validated and reviewed, and every output rendered,
    before the first file is written, so invalid input (including a missing
    or duplicated holiday-coverage block) never leaves partial output.

    Curated years need an official review once ``data/reviews`` exists, or
    always with ``require_reviews``. The CLI sets it so deleting a review
    file, or the whole directory, fails closed. ``index.html`` is updated
    whenever the path exists (a directory there is invalid input); the CLI
    requires the page, so a real site never skips its coverage block.
    """
    index, inputs = _load_inputs(
        root, current_year, provider, require_reviews=require_reviews
    )
    countries = [
        _build_country(root, country.code, inputs, generated_on)
        for country in index.countries
    ]
    payloads = [country.payload for country in countries]
    supported_years = tuple(
        sorted({year for payload in payloads for year in payload.supported_years})
    )
    counts = {payload.country: payload.total_holidays for payload in payloads}
    entries = tuple(
        CountryEntry.model_validate(
            country.model_dump(mode="json", by_alias=True)
            | {"totalHolidays": counts[country.code]}
        )
        for country in index.countries
    )
    updated_index = index.model_copy(
        update={
            "last_updated": (
                f"{generated_on.isoformat()}T00:00:00.000Z"
                if any(country.changed for country in countries)
                and generated_on is not None
                else index.last_updated
            ),
            "total_countries": len(entries),
            "supported_countries": tuple(entry.code for entry in entries),
            "supported_years": supported_years,
            "total_holidays": sum(counts.values()),
            "countries": entries,
        }
    )
    drift = CuratedDriftReport(
        gaps=tuple(gap for country in countries for gap in country.gaps),
        extras=tuple(extra for country in countries for extra in country.extras),
    )
    outputs: list[tuple[Path, str]] = [
        (country.path, render_json(country.payload)) for country in countries
    ]
    outputs.extend(
        (
            (root / "data/curated-drift.json", render_json(drift)),
            (root / "api/countries.json", render_json(updated_index)),
            (
                root / "lib/src/generated/holiday_data.g.dart",
                render_dart(
                    {
                        country.payload.country: country.payload.holidays
                        for country in countries
                    },
                    supported_years,
                    provider.version,
                ),
            ),
        )
    )
    if inputs.site is not None:
        outputs.append(
            (
                root / SITE_PAGE,
                render_coverage(
                    inputs.site,
                    payloads,
                    _coverage_reviews(countries, inputs.reviews),
                ),
            )
        )
    for path, content in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_text(content, encoding="utf-8")
    return RepositoryBuild(
        written=tuple(path for path, _content in outputs),
        issues=tuple(issue for country in countries for issue in country.issues),
    )


def generate_repository(
    root: Path,
    current_year: int,
    provider: BaselineProvider,
    generated_on: date | None = None,
) -> tuple[Path, ...]:
    """Generate hosted metadata and bundled Dart from reviewed inputs."""
    return build_repository(root, current_year, provider, generated_on).written


def check_repository(
    root: Path,
    current_year: int,
    provider: BaselineProvider,
    *,
    require_reviews: bool = False,
) -> RepositoryCheck:
    """Regenerate a temporary copy and compare it with the repository.

    The repository itself is never written. Review issues fail the check
    even when every generated file is byte-identical.
    """
    with TemporaryDirectory(prefix="world-holidays-") as directory:
        temporary_root = Path(directory)
        for name in CHECK_INPUTS:
            source = root / name
            if source.is_dir():
                _ = shutil.copytree(source, temporary_root / name)
            elif source.is_file():
                _ = shutil.copy2(source, temporary_root / name)
        build = build_repository(
            temporary_root,
            current_year,
            provider,
            require_reviews=require_reviews,
        )
        mismatches: list[Path] = []
        for temporary_path in build.written:
            repository_path = root / temporary_path.relative_to(temporary_root)
            if (
                not repository_path.is_file()
                or repository_path.read_bytes() != temporary_path.read_bytes()
            ):
                mismatches.append(repository_path)
        return RepositoryCheck(mismatches=tuple(mismatches), issues=build.issues)
