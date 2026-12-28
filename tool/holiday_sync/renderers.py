"""Deterministic JSON and Dart renderers."""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import TYPE_CHECKING

from .models import ReviewStatus

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from pydantic import BaseModel

    from .models import CountryPayload, CountryReview, HolidayRecord

COVERAGE_OPEN_TAG = '<script type="application/json" id="holiday-coverage">'
_COVERAGE_TAG = re.compile(
    r"<script\b[^>]*\bid\s*=\s*[\"']?holiday-coverage(?![\w-])[^>]*>",
    re.IGNORECASE,
)
_SCRIPT_CLOSE = re.compile(r"</script\s*>", re.IGNORECASE)
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
_DART_LINE_LENGTH = 80
_HTML_JSON_ESCAPES = {
    "<": "\\u003c",
    ">": "\\u003e",
    "&": "\\u0026",
    "\u2028": "\\u2028",
    "\u2029": "\\u2029",
}


def render_json(model: BaseModel) -> str:
    """Render stable, human-readable JSON."""
    payload = model.model_dump(mode="json", by_alias=True)
    return f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n"


def write_json(path: Path, model: BaseModel) -> None:
    """Write stable, human-readable JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(render_json(model), encoding="utf-8")


def _dart_string(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("$", "\\$")
        .replace("\n", "\\n")
    )


def _dart_entry(indent: str, key: str, value: str) -> str:
    """Write one string entry the way ``dart format`` lays it out."""
    text = f"'{_dart_string(value)}',"
    line = f"{indent}{key}: {text}"
    if len(line) <= _DART_LINE_LENGTH:
        return line
    return f"{indent}{key}:\n{indent}    {text}"


def render_dart(
    records: Mapping[str, tuple[HolidayRecord, ...]],
    years: tuple[int, ...],
    source_version: str,
) -> str:
    """Render the immutable bundled holiday map."""
    lines = [
        "// GENERATED CODE - DO NOT MODIFY BY HAND.",
        f"// Source: python-holidays {source_version} plus data/overrides.json.",
        "",
        "import '../models/holiday.dart';",
        "import '../models/holiday_type.dart';",
        "",
        f"const bundledSupportedYears = <int>{list(years)};",
        "",
        "final bundledHolidayData = <String, List<Holiday>>{",
    ]
    for country_code, holidays in records.items():
        lines.append(f"  '{country_code}': <Holiday>[")
        for holiday in holidays:
            lines.extend(
                [
                    "    Holiday(",
                    _dart_entry("      ", "name", holiday.name),
                    (
                        "      date: DateTime("
                        f"{holiday.date.year}, {holiday.date.month}, "
                        f"{holiday.date.day}),"
                    ),
                    f"      type: HolidayType.{holiday.type.value.lower()},",
                    "      description: const <String, String>{",
                    _dart_entry("        ", "'en'", holiday.description.en),
                    _dart_entry("        ", "'ko'", holiday.description.ko),
                    "      },",
                    "    ),",
                ]
            )
        lines.append("  ],")
    lines.extend(["};", ""])
    return "\n".join(lines)


def _coverage_timestamp(code: str, value: str) -> str:
    if not _TIMESTAMP.fullmatch(value):
        msg = f"{code} lastUpdated {value!r} is not an ISO UTC timestamp"
        raise ValueError(msg)
    try:
        _ = dt.datetime.fromisoformat(value)
    except ValueError as error:
        msg = f"{code} lastUpdated {value!r} is not a valid timestamp"
        raise ValueError(msg) from error
    return value


def _verified_years(
    code: str,
    supported: tuple[int, ...],
    review: CountryReview | None,
) -> list[int]:
    if review is None:
        return []
    if review.country != code:
        msg = f"review keyed {code} describes {review.country}"
        raise ValueError(msg)
    verified: list[int] = []
    for key, year_review in review.years.items():
        status = ReviewStatus(year_review.status)
        if status is ReviewStatus.VERIFIED and int(key) in supported:
            verified.append(int(key))
    return sorted(verified)


def _coverage_json(
    payloads: Sequence[CountryPayload],
    reviews: Mapping[str, CountryReview],
) -> str:
    if not payloads:
        msg = "coverage needs at least one country payload"
        raise ValueError(msg)
    codes = [payload.country for payload in payloads]
    if duplicates := sorted({code for code in codes if codes.count(code) > 1}):
        msg = f"duplicate coverage payloads: {duplicates}"
        raise ValueError(msg)
    if unknown := sorted(set(reviews) - set(codes)):
        msg = f"reviews for countries without payloads: {unknown}"
        raise ValueError(msg)
    coverage = {
        payload.country: {
            "lastUpdated": _coverage_timestamp(payload.country, payload.last_updated),
            "verifiedYears": _verified_years(
                payload.country,
                payload.supported_years,
                reviews.get(payload.country),
            ),
            "supportedYears": list(payload.supported_years),
        }
        for payload in payloads
    }
    text = json.dumps(coverage, ensure_ascii=False, separators=(",", ":"))
    for raw, escaped in _HTML_JSON_ESCAPES.items():
        text = text.replace(raw, escaped)
    return text


def render_coverage(
    html: str,
    payloads: Sequence[CountryPayload],
    reviews: Mapping[str, CountryReview],
) -> str:
    """Return ``html`` with its single holiday-coverage JSON block replaced.

    Each country maps to its payload ``lastUpdated``, the supported years
    and the supported years whose review status is ``verified``. Countries
    without a review, provisional years and review years outside the payload
    are never listed as verified. The JSON is compact and escapes ``<``,
    ``>`` and ``&`` so it cannot close or alter the surrounding element.
    """
    tags = list(_COVERAGE_TAG.finditer(html))
    if len(tags) != 1:
        msg = f"expected exactly one holiday-coverage block, found {len(tags)}"
        raise ValueError(msg)
    tag = tags[0]
    if tag.group(0) != COVERAGE_OPEN_TAG:
        msg = f"holiday-coverage tag must be {COVERAGE_OPEN_TAG!r}"
        raise ValueError(msg)
    close = _SCRIPT_CLOSE.search(html, tag.end())
    if close is None:
        msg = "holiday-coverage block has no closing </script>"
        raise ValueError(msg)
    content = _coverage_json(payloads, reviews)
    return f"{html[: tag.end()]}{content}{html[close.start() :]}"
