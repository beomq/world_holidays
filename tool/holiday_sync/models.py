"""Typed holiday synchronization models."""

from __future__ import annotations

import datetime as dt
import unicodedata
from enum import StrEnum
from typing import Annotated, ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

MIN_YEAR = 1900
MAX_YEAR = 2200
CountryCode = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
Year = Annotated[int, Field(ge=MIN_YEAR, le=MAX_YEAR)]


class HolidayType(StrEnum):
    """Holiday wire types supported by the Dart package."""

    NATIONAL = "NATIONAL"
    RELIGIOUS = "RELIGIOUS"
    OBSERVANCE = "OBSERVANCE"
    REGIONAL = "REGIONAL"


class Description(BaseModel):
    """Multilingual holiday description."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    en: str = Field(min_length=1)
    ko: str = Field(min_length=1)


class HolidayRecord(BaseModel):
    """Canonical holiday record."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    name: str = Field(min_length=1)
    date: dt.date
    type: HolidayType
    description: Description

    @property
    def identity(self) -> tuple[dt.date, str]:
        """Return the stable key used by reviewed overrides."""
        return (self.date, self.name)


class SourceReference(BaseModel):
    """Official evidence for a reviewed holiday correction."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    url: str = Field(pattern=r"^https://", min_length=9)
    verified_on: dt.date = Field(alias="verifiedOn")


class Removal(BaseModel):
    """Holiday identity removed from the merged dataset."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    country: CountryCode
    date: dt.date
    name: str = Field(min_length=1)
    source: SourceReference


class Upsert(BaseModel):
    """Reviewed country-specific holiday replacement."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    country: CountryCode
    holiday: HolidayRecord
    source: SourceReference


class CuratedYearGap(BaseModel):
    """Unresolved curated-year difference against the calculated baseline."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    country: CountryCode
    holiday: HolidayRecord


class CuratedDriftReport(BaseModel):
    """Generated review queue for unresolved curated-year differences.

    ``gaps`` holds calculated records missing from curated output and
    ``extras`` holds curated records the calculated baseline does not have.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    version: int = Field(default=1, ge=1)
    gaps: tuple[CuratedYearGap, ...]
    extras: tuple[CuratedYearGap, ...] = ()


class ReviewStatus(StrEnum):
    """How completely an official source covers a country year."""

    VERIFIED = "verified"
    PROVISIONAL = "provisional"


class DifferenceDirection(StrEnum):
    """Side of a curated-versus-baseline difference."""

    BASELINE_ONLY = "baselineOnly"
    CURATED_ONLY = "curatedOnly"


class ReviewSource(BaseModel):
    """Official document read while reviewing a country year."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    url: str = Field(pattern=r"^https://\S+$", min_length=9)
    verified_on: dt.date = Field(alias="verifiedOn")
    scope: str = Field(min_length=1)


class DateRange(BaseModel):
    """Inclusive official holiday block."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    start: dt.date
    end: dt.date

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end < self.start:
            msg = f"range end {self.end} precedes start {self.start}"
            raise ValueError(msg)
        return self

    def expand(self) -> tuple[dt.date, ...]:
        """Return every date in the inclusive range."""
        days = (self.end - self.start).days
        return tuple(self.start + dt.timedelta(days=day) for day in range(days + 1))


class ExcludedDate(BaseModel):
    """Date an official source confirms is not a holiday."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    date: dt.date
    reason: str = Field(min_length=1)


class ReviewDifference(BaseModel):
    """Explicitly reviewed curated-versus-baseline record difference."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    direction: DifferenceDirection
    date: dt.date
    name: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    source_index: int = Field(alias="sourceIndex", ge=0)


class ReviewYear(BaseModel):
    """Independent official facts for one country year."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    status: ReviewStatus
    sources: tuple[ReviewSource, ...] = Field(min_length=1)
    dates: tuple[dt.date | DateRange, ...] = ()
    excluded: tuple[ExcludedDate, ...] = ()
    differences: tuple[ReviewDifference, ...] = ()

    @property
    def official_dates(self) -> frozenset[dt.date]:
        """Return the expanded official holiday dates."""
        return frozenset(expand_dates(self.dates))

    @property
    def excluded_dates(self) -> frozenset[dt.date]:
        """Return the officially excluded dates."""
        return frozenset(entry.date for entry in self.excluded)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.status is ReviewStatus.VERIFIED and not self.dates:
            msg = "verified year requires the complete official date set"
            raise ValueError(msg)
        expanded = expand_dates(self.dates)
        if len(expanded) != len(set(expanded)):
            msg = "official dates overlap or repeat"
            raise ValueError(msg)
        excluded = [entry.date for entry in self.excluded]
        if len(excluded) != len(set(excluded)):
            msg = "excluded dates repeat"
            raise ValueError(msg)
        if conflict := sorted(set(expanded) & set(excluded)):
            msg = f"dates both official and excluded: {conflict}"
            raise ValueError(msg)
        keys: set[tuple[dt.date, str]] = set()
        for difference in self.differences:
            if difference.source_index >= len(self.sources):
                msg = f"difference {difference.date} cites missing source"
                raise ValueError(msg)
            key = (difference.date, normalize_name(difference.name))
            if key in keys:
                msg = f"duplicate or opposite difference {difference.date}"
                raise ValueError(msg)
            keys.add(key)
        return self


class CountryReview(BaseModel):
    """Reviewed official facts stored in data/reviews/<cc>.json."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    country: CountryCode
    years: dict[str, ReviewYear]

    @model_validator(mode="after")
    def _years_match_dates(self) -> Self:
        for key, review in self.years.items():
            # Canonical ASCII only: "02024" or non-ASCII digits would parse
            # to a year but never match the str(year) lookup in ``year()``.
            canonical = key.isascii() and key.isdigit() and key == str(int(key))
            if not canonical or not MIN_YEAR <= int(key) <= MAX_YEAR:
                msg = f"invalid review year {key!r}"
                raise ValueError(msg)
            year = int(key)
            outside = sorted(
                str(day)
                for day in (
                    *review.official_dates,
                    *review.excluded_dates,
                    *(difference.date for difference in review.differences),
                )
                if day.year != year
            )
            if outside:
                msg = f"{key} review contains dates outside the year: {outside}"
                raise ValueError(msg)
        return self

    def year(self, year: int) -> ReviewYear | None:
        """Return the review for a year when present."""
        return self.years.get(str(year))


def expand_dates(entries: tuple[dt.date | DateRange, ...]) -> tuple[dt.date, ...]:
    """Expand official dates and inclusive ranges in their listed order."""
    return tuple(
        day
        for entry in entries
        for day in (entry.expand() if isinstance(entry, DateRange) else (entry,))
    )


def normalize_name(name: str) -> str:
    """Normalize holiday names so spelling variants compare equal."""
    folded = unicodedata.normalize("NFKC", name).casefold()
    for apostrophe in "'\u2019\u02bc`":
        folded = folded.replace(apostrophe, "")
    return " ".join("".join(c if c.isalnum() else " " for c in folded).split())


class Overrides(BaseModel):
    """Reviewed controls applied after baseline generation."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    version: int = Field(ge=1)
    curated_years: dict[CountryCode, tuple[Year, ...]] = Field(alias="curatedYears")
    text_replacements: dict[str, str] = Field(alias="textReplacements")
    removals: tuple[Removal, ...]
    upserts: tuple[Upsert, ...]


class CountryNames(BaseModel):
    """Localized country names retained by the hosted index."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    en: str = Field(min_length=1)
    ko: str = Field(min_length=1)


class CountryEntry(BaseModel):
    """Country metadata in the hosted index."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    code: CountryCode
    name: str = Field(min_length=1)
    flag: str = Field(min_length=1)
    total_holidays: int = Field(alias="totalHolidays", ge=0)
    data_url: str = Field(alias="dataUrl", min_length=1)
    names: CountryNames


class CountryIndex(BaseModel):
    """Hosted country index."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    last_updated: str = Field(alias="lastUpdated", min_length=1)
    total_countries: int = Field(alias="totalCountries", ge=0)
    supported_countries: tuple[CountryCode, ...] = Field(alias="supportedCountries")
    supported_years: tuple[Year, ...] = Field(alias="supportedYears")
    total_holidays: int = Field(alias="totalHolidays", ge=0)
    supported_languages: tuple[str, ...] = Field(alias="supportedLanguages")
    default_language: str = Field(alias="defaultLanguage", min_length=1)
    countries: tuple[CountryEntry, ...]


class CountryPayload(BaseModel):
    """Hosted country holiday payload."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    country: CountryCode
    country_name: str = Field(alias="countryName", min_length=1)
    last_updated: str = Field(alias="lastUpdated", min_length=1)
    supported_years: tuple[Year, ...] = Field(alias="supportedYears")
    total_holidays: int = Field(alias="totalHolidays", ge=0)
    holidays: tuple[HolidayRecord, ...]
