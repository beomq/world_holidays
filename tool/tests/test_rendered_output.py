"""Rendered output contracts: coverage JSON in HTML and the bundled Dart map."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from tool.holiday_sync.models import (
    CountryIndex,
    CountryPayload,
    CountryReview,
    Description,
    HolidayRecord,
    HolidayType,
    ReviewYear,
)
from tool.holiday_sync.renderers import (
    COVERAGE_OPEN_TAG,
    render_coverage,
    render_dart,
)

ROOT = Path(__file__).resolve().parents[2]
STAMP = "2026-12-20T00:00:00.000Z"
YEARS = (2024, 2025, 2026, 2027, 2028)
SOURCE = {
    "url": "https://example.gov/notice",
    "verifiedOn": "2026-12-20",
    "scope": "fixture notice",
}
PAGE = f"""<!doctype html>
<html lang="ko">
  <body>
    <p>coverage below</p>
    {COVERAGE_OPEN_TAG}{{"KR":{{"lastUpdated":"2020-01-01T00:00:00.000Z","verifiedYears":[2020],"supportedYears":[2020]}}}}</script>
    <script>
      const node = document.getElementById("holiday-coverage");
    </script>
  </body>
</html>
"""


def payload(
    code: str,
    *,
    stamp: str = STAMP,
    years: tuple[int, ...] = YEARS,
) -> CountryPayload:
    record = HolidayRecord(
        name="Fixture",
        date=date(years[0], 1, 1),
        type=HolidayType.NATIONAL,
        description=Description(en="Fixture", ko="테스트"),
    )
    return CountryPayload.model_validate(
        {
            "country": code,
            "countryName": code,
            "lastUpdated": stamp,
            "supportedYears": list(years),
            "totalHolidays": 1,
            "holidays": [record.model_dump(mode="json")],
        }
    )


def review(code: str, statuses: dict[int, str]) -> CountryReview:
    years: dict[str, object] = {}
    for year, status in statuses.items():
        entry: dict[str, object] = {"status": status, "sources": [SOURCE]}
        entry["dates"] = [f"{year}-01-01"]
        years[str(year)] = entry
    return CountryReview.model_validate({"country": code, "years": years})


def coverage_of(html: str) -> tuple[str, dict[str, dict[str, object]]]:
    start = html.index(COVERAGE_OPEN_TAG) + len(COVERAGE_OPEN_TAG)
    end = html.index("</script>", start)
    raw = html[start:end]
    return raw, json.loads(raw)


def outside_block(html: str) -> str:
    start = html.index(COVERAGE_OPEN_TAG) + len(COVERAGE_OPEN_TAG)
    end = html.index("</script>", start)
    return html[:start] + html[end:]


def test_coverage_replaces_the_block_with_compact_ordered_json() -> None:
    rendered = render_coverage(
        PAGE,
        [payload("KR"), payload("US")],
        {"KR": review("KR", {2024: "verified", 2028: "provisional"})},
    )

    raw, data = coverage_of(rendered)
    assert raw == (
        '{"KR":{"lastUpdated":"2026-12-20T00:00:00.000Z",'
        '"verifiedYears":[2024],"supportedYears":[2024,2025,2026,2027,2028]},'
        '"US":{"lastUpdated":"2026-12-20T00:00:00.000Z",'
        '"verifiedYears":[],"supportedYears":[2024,2025,2026,2027,2028]}}'
    )
    assert list(data) == ["KR", "US"]
    assert all(
        list(entry) == ["lastUpdated", "verifiedYears", "supportedYears"]
        for entry in data.values()
    )
    assert "\n" not in raw
    assert outside_block(rendered) == outside_block(PAGE)
    assert rendered.count(COVERAGE_OPEN_TAG) == 1


def test_coverage_render_is_idempotent_and_pure() -> None:
    payloads = [payload("KR")]
    reviews = {"KR": review("KR", {2025: "verified"})}
    original = PAGE

    once = render_coverage(original, payloads, reviews)
    twice = render_coverage(once, payloads, reviews)

    assert twice == once
    assert original == PAGE


def test_coverage_never_invents_verified_years() -> None:
    rendered = render_coverage(
        PAGE,
        [payload("KR"), payload("CN"), payload("BR")],
        {
            "KR": review("KR", {2026: "verified", 2024: "verified", 2030: "verified"}),
            "CN": review("CN", {2027: "provisional", 2028: "provisional"}),
        },
    )

    _raw, data = coverage_of(rendered)
    assert data["KR"]["verifiedYears"] == [2024, 2026]
    assert data["CN"]["verifiedYears"] == []
    assert data["BR"]["verifiedYears"] == []
    for entry in data.values():
        assert entry["supportedYears"] == list(YEARS)


def test_coverage_uses_payload_last_updated_and_replaces_stale_value() -> None:
    newer = "2027-01-05T00:00:00.000Z"
    rendered = render_coverage(PAGE, [payload("KR", stamp=newer)], {})

    _raw, data = coverage_of(rendered)
    assert data["KR"]["lastUpdated"] == newer
    assert "2020-01-01T00:00:00.000Z" not in rendered
    assert render_coverage(rendered, [payload("KR")], {}) != rendered


@pytest.mark.parametrize(
    "stamp",
    [
        "2026-12-20",
        "2026-12-20T00:00:00Z",
        "2026-13-40T00:00:00.000Z",
        "</script><script>alert(1)</script>",
    ],
)
def test_coverage_rejects_malformed_last_updated(stamp: str) -> None:
    with pytest.raises(ValueError, match="lastUpdated"):
        _ = render_coverage(PAGE, [payload("KR", stamp=stamp)], {})


def test_coverage_escapes_markup_that_could_close_the_script() -> None:
    hostile = CountryPayload.model_construct(
        country="</script><b>&\u2028",
        country_name="x",
        last_updated=STAMP,
        supported_years=(2026,),
        total_holidays=0,
        holidays=(),
    )

    rendered = render_coverage(PAGE, [hostile], {})

    raw, data = coverage_of(rendered)
    assert "<" not in raw
    assert ">" not in raw
    assert "&" not in raw
    assert "\u2028" not in raw
    assert list(data) == ["</script><b>&\u2028"]
    assert rendered.count("</script>") == PAGE.count("</script>")


@pytest.mark.parametrize(
    ("html", "message"),
    [
        (PAGE.replace(COVERAGE_OPEN_TAG, "<script>"), "found 0"),
        (
            PAGE.replace("<p>coverage below</p>", f"{COVERAGE_OPEN_TAG}{{}}</script>"),
            "found 2",
        ),
        (
            PAGE.replace(
                "<p>coverage below</p>",
                '<script id="holiday-coverage" type="application/json">{}</script>',
            ),
            "found 2",
        ),
        (
            PAGE.replace(
                COVERAGE_OPEN_TAG,
                '<script id="holiday-coverage" type="application/json">',
            ),
            "must be",
        ),
        (
            PAGE.split(COVERAGE_OPEN_TAG, maxsplit=1)[0] + COVERAGE_OPEN_TAG + "{}",
            "closing",
        ),
    ],
    ids=["missing", "duplicate", "duplicate-variant", "reordered", "unclosed"],
)
def test_coverage_requires_exactly_one_canonical_marker(
    html: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _ = render_coverage(html, [payload("KR")], {})


def test_coverage_ignores_non_tag_mentions_of_the_marker_id() -> None:
    assert 'getElementById("holiday-coverage")' in PAGE
    assert render_coverage(PAGE, [payload("KR")], {}).count("holiday-coverage") == 2


def test_review_rejects_invalid_status() -> None:
    with pytest.raises(ValidationError):
        _ = review("KR", {2026: "approved"})


def test_coverage_rejects_invalid_status_that_bypassed_validation() -> None:
    year = ReviewYear.model_construct(
        status="approved",
        sources=(),
        dates=(),
        excluded=(),
        differences=(),
    )
    forged = CountryReview.model_construct(country="KR", years={"2026": year})

    with pytest.raises(ValueError, match="approved"):
        _ = render_coverage(PAGE, [payload("KR")], {"KR": forged})


@pytest.mark.parametrize(
    ("payloads", "reviews", "message"),
    [
        ([], {}, "at least one"),
        ([payload("KR"), payload("KR")], {}, "duplicate"),
        ([payload("KR")], {"US": review("US", {2026: "verified"})}, "without payloads"),
        ([payload("KR")], {"KR": review("US", {2026: "verified"})}, "describes US"),
    ],
    ids=["empty", "duplicate-payload", "unknown-review", "mismatched-review"],
)
def test_coverage_rejects_inconsistent_inputs(
    payloads: list[CountryPayload],
    reviews: dict[str, CountryReview],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        _ = render_coverage(PAGE, payloads, reviews)


def test_repository_payloads_without_reviews_list_no_verified_year() -> None:
    index = CountryIndex.model_validate_json(
        (ROOT / "api/countries.json").read_text(encoding="utf-8")
    )
    payloads = [
        CountryPayload.model_validate_json(
            (ROOT / f"api/holidays/{code.lower()}.json").read_text(encoding="utf-8")
        )
        for code in index.supported_countries
    ]

    _raw, data = coverage_of(render_coverage(PAGE, payloads, {}))

    assert list(data) == list(index.supported_countries)
    for item in payloads:
        entry = data[item.country]
        assert entry["lastUpdated"] == item.last_updated
        assert entry["supportedYears"] == list(item.supported_years)
        assert entry["verifiedYears"] == []


def test_dart_descriptions_are_const_maps() -> None:
    records = {
        "KR": (
            HolidayRecord(
                name="O'Day $x",
                date=date(2028, 10, 3),
                type=HolidayType.NATIONAL,
                description=Description(
                    en="Chuseok; National Foundation Day", ko="추석; 개천절"
                ),
            ),
        )
    }

    dart = render_dart(records, YEARS, "0.111")

    assert dart.count("description: const <String, String>{") == 1
    assert not re.search(r"description: <String, String>\{", dart)
    assert "name: 'O\\'Day \\$x'," in dart
    assert "'ko': '추석; 개천절'," in dart
    assert "final bundledHolidayData = <String, List<Holiday>>{" in dart
    assert "const bundledSupportedYears = <int>[2024, 2025, 2026, 2027, 2028];" in dart


def test_dart_entry_breaks_only_past_the_line_length() -> None:
    fits = "가" * 65
    records = {
        "KR": tuple(
            HolidayRecord(
                name=name,
                date=date(2028, 10, 3),
                type=HolidayType.NATIONAL,
                description=Description(en="Chuseok", ko="추석"),
            )
            for name in (fits, fits + "가")
        )
    }

    lines = render_dart(records, YEARS, "0.111").splitlines()

    assert f"      name: '{fits}'," in lines
    assert len(f"      name: '{fits}',") == 80
    broken = lines.index("      name:")
    assert lines[broken + 1] == f"          '{fits}가',"
