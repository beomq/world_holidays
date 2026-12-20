"""Korean labels for calculated holiday names.

``data/holiday-names.json`` maps each country's python-holidays ``en_US`` name
to the Korean wording this project already uses. A calculated name is resolved
in this order, so literal names such as ``Liberation Day/Reunification Day`` or
``Taiwan Restoration and Guningtou Victory Memorial Day`` are never split:

1. the same-date names python-holidays joins with ``"; "`` are labelled one
   by one and joined again with ``"; "``;
2. a country rule that needs the calendar (``dayBeforeRepeat`` for Taiwan's
   two eve days, ``sundaySubstitute`` for Japan's 振替休日);
3. the exact name;
4. a library suffix (``(observed)``, ``(in lieu)``, ``(estimated)``,
   ``(observed, estimated)``) around a name resolved by steps 3 and 4;
5. ``Day off (substituted from MM/DD/YYYY)``, which names the make-up
   working day.

A name that matches none of these raises :class:`UnmappedHolidayNameError`
with the country, date and name. No label is guessed or copied from English.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    from collections.abc import Mapping

NAME_DELIMITER = "; "
DEFAULT_NAMES_PATH = Path(__file__).resolve().parents[2] / "data/holiday-names.json"
NAMES_RELATIVE_PATH = Path("data/holiday-names.json")
SATURDAY = 5
SUNDAY = 6
_ONE_DAY = dt.timedelta(days=1)
_WINDOW = 10

_SUFFIX = re.compile(
    r"^(?P<base>.+) \((?P<flag>observed|in lieu|estimated|observed, estimated)\)$"
)
_SUBSTITUTED = re.compile(
    r"^Day off \(substituted from (?P<month>\d{2})/(?P<day>\d{2})/(?P<year>\d{4})\)$"
)
_HANGUL = re.compile(r"[\uac00-\ud7a3]")

CountryKey = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
ProviderName = Annotated[str, Field(min_length=1, pattern=r"^\S(?:.*\S)?$")]


def _named(calendar: Mapping[dt.date, str], day: dt.date, name: str) -> bool:
    return name in calendar.get(day, "").split(NAME_DELIMITER)


def has_hangul(value: str) -> bool:
    """Return whether the text holds at least one Hangul syllable."""
    return _HANGUL.search(value) is not None


def _require_korean(value: str, where: str) -> None:
    if not has_hangul(value):
        msg = f"{where}: Korean label {value!r} has no Hangul"
        raise ValueError(msg)


class UnmappedHolidayNameError(ValueError):
    """A calculated holiday name has no Korean label."""

    def __init__(self, country: str, day: dt.date, name: str, detail: str) -> None:
        """Describe the missing label and where to add it."""
        self.country: str = country
        self.day: dt.date = day
        self.name: str = name
        where = f"countries.{country}.names in {NAMES_RELATIVE_PATH}"
        super().__init__(
            f"{country} {day.isoformat()} {name!r}: {detail}; add it under {where}"
        )


class Templates(BaseModel):
    """Korean wording for names python-holidays derives from another name."""

    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, extra="forbid", populate_by_name=True
    )

    observed: str
    estimated: str
    observed_estimated: str = Field(alias="observedEstimated")
    substituted_day_off: str = Field(alias="substitutedDayOff")

    @model_validator(mode="after")
    def _check(self) -> Self:
        for field, value, placeholder in (
            ("observed", self.observed, "{name}"),
            ("estimated", self.estimated, "{name}"),
            ("observedEstimated", self.observed_estimated, "{name}"),
            ("substitutedDayOff", self.substituted_day_off, "{date}"),
        ):
            if value.count(placeholder) != 1:
                msg = f"templates.{field} needs exactly one {placeholder}"
                raise ValueError(msg)
            _require_korean(value, f"templates.{field}")
        return self

    def suffix(self, flag: str, korean: str) -> str:
        """Apply a python-holidays suffix to a resolved Korean name."""
        template = {
            "observed": self.observed,
            "in lieu": self.observed,
            "estimated": self.estimated,
            "observed, estimated": self.observed_estimated,
        }[flag]
        return template.replace("{name}", korean)


class CountryNames(BaseModel):
    """Korean vocabulary and calendar rules for one country."""

    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, extra="forbid", populate_by_name=True
    )

    names: dict[ProviderName, str] = Field(min_length=1)
    sunday_substitute: ProviderName | None = Field(
        default=None, alias="sundaySubstitute"
    )
    day_before_repeat: dict[ProviderName, str] = Field(
        default_factory=dict[str, str], alias="dayBeforeRepeat"
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        for name, korean in (*self.names.items(), *self.day_before_repeat.items()):
            if NAME_DELIMITER in name:
                msg = f"{name!r}: list each same-date name separately"
                raise ValueError(msg)
            _require_korean(korean, name)
            if korean.strip() != korean or korean.casefold() == name.casefold():
                msg = f"{name}: Korean label {korean!r} is not a translation"
                raise ValueError(msg)
        if self.sunday_substitute in self.names:
            msg = f"{self.sunday_substitute} must not also have a fixed label"
            raise ValueError(msg)
        if missing := sorted(set(self.day_before_repeat) - set(self.names)):
            msg = f"dayBeforeRepeat names need a plain label too: {missing}"
            raise ValueError(msg)
        return self


class HolidayNames(BaseModel):
    """The ``data/holiday-names.json`` document."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    version: Literal[1]
    templates: Templates
    countries: dict[CountryKey, CountryNames]

    def korean(
        self,
        country: str,
        day: dt.date,
        calendar: Mapping[dt.date, str],
    ) -> str:
        """Return the Korean label for ``calendar[day]``.

        ``calendar`` is the country's full calculated calendar (English names
        by date, after scope filtering). Japan and Taiwan rules read the
        neighbouring dates from it.
        """
        english = calendar[day]
        vocabulary = self.countries.get(country)
        if vocabulary is None:
            raise UnmappedHolidayNameError(
                country, day, english, "country has no Korean vocabulary"
            )
        return NAME_DELIMITER.join(
            self._part(country, vocabulary, day, part, calendar)
            for part in english.split(NAME_DELIMITER)
        )

    def _part(
        self,
        country: str,
        vocabulary: CountryNames,
        day: dt.date,
        part: str,
        calendar: Mapping[dt.date, str],
    ) -> str:
        if (
            repeat := self._day_before_repeat(vocabulary, day, part, calendar)
        ) is not None:
            return repeat
        if part == vocabulary.sunday_substitute:
            return self._sunday_substitute(country, vocabulary, day, part, calendar)
        return self._static(country, vocabulary, day, part)

    def _static(
        self, country: str, vocabulary: CountryNames, day: dt.date, part: str
    ) -> str:
        if (korean := vocabulary.names.get(part)) is not None:
            return korean
        if suffixed := _SUFFIX.fullmatch(part):
            base = self._static(country, vocabulary, day, suffixed["base"])
            return self.templates.suffix(suffixed["flag"], base)
        if substituted := _SUBSTITUTED.fullmatch(part):
            try:
                worked = dt.date(
                    int(substituted["year"]),
                    int(substituted["month"]),
                    int(substituted["day"]),
                )
            except ValueError as error:
                raise UnmappedHolidayNameError(
                    country, day, part, f"invalid substituted date: {error}"
                ) from error
            return self.templates.substituted_day_off.replace(
                "{date}", worked.isoformat()
            )
        raise UnmappedHolidayNameError(country, day, part, "no Korean label")

    def _day_before_repeat(
        self,
        vocabulary: CountryNames,
        day: dt.date,
        part: str,
        calendar: Mapping[dt.date, str],
    ) -> str | None:
        """Label the first of two consecutive same-named days.

        Taiwan names both 小年夜 and 除夕 ``Chinese New Year's Eve``. The first
        of the pair gets its own label. A substitute day is matched in order
        with the weekend originals before it to find which of the two it
        replaces.
        """
        if (label := vocabulary.day_before_repeat.get(part)) is not None:
            return label if _named(calendar, day + _ONE_DAY, part) else None
        suffixed = _SUFFIX.fullmatch(part)
        if suffixed is None or suffixed["base"] not in vocabulary.day_before_repeat:
            return None
        base = suffixed["base"]
        window = [day - dt.timedelta(days=offset) for offset in range(_WINDOW, 0, -1)]
        originals = [
            earlier
            for earlier in window
            if earlier.weekday() >= SATURDAY and _named(calendar, earlier, base)
        ]
        substitutes = [earlier for earlier in window if _named(calendar, earlier, part)]
        index = len(substitutes)
        if index >= len(originals):
            return None
        original = originals[index]
        if not _named(calendar, original + _ONE_DAY, base):
            return None
        return self.templates.suffix(
            suffixed["flag"], vocabulary.day_before_repeat[base]
        )

    def _sunday_substitute(
        self,
        country: str,
        vocabulary: CountryNames,
        day: dt.date,
        part: str,
        calendar: Mapping[dt.date, str],
    ) -> str:
        """Name the Sunday holiday a substitute day replaces.

        The substitute is the first non-holiday after a holiday on Sunday, so
        the Sunday is found by walking back over consecutive holidays.
        """
        previous = day - dt.timedelta(days=1)
        while (names := calendar.get(previous)) is not None:
            if previous.weekday() == SUNDAY:
                bases = [
                    self._static(country, vocabulary, previous, name)
                    for name in names.split(NAME_DELIMITER)
                ]
                return self.templates.suffix("observed", " / ".join(bases))
            previous -= dt.timedelta(days=1)
        raise UnmappedHolidayNameError(
            country, day, part, "no Sunday holiday precedes this substitute day"
        )


def load_holiday_names(path: Path = DEFAULT_NAMES_PATH) -> HolidayNames:
    """Read and validate a holiday name table."""
    return HolidayNames.model_validate_json(path.read_text(encoding="utf-8"))
