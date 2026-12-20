"""Checks that both READMEs agree with the manifests and bundled JSON data."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import cast

import pytest
from holiday_sync.models import CountryReview, ReviewDifference

ROOT = Path(__file__).resolve().parents[2]
READMES = ("README.md", "README.ko.md")
DATE = r"\d{4}-\d{2}-\d{2}"
HANGUL = r"[\uac00-\ud7a3]"
DART_DATE = r"\('([A-Z]{2})', (?:from: )?DateTime\((\d+), (\d+), (\d+)\)\)"

type Record = dict[str, object]


@dataclass(frozen=True)
class Repo:
    root: Path
    package: str
    flutter_pin: str
    example_flutter: str
    example_dart: str
    countries: list[str]
    years: list[int]
    holidays: dict[str, list[Record]]

    def dates(self, code: str) -> list[str]:
        return sorted(cast("str", record["date"]) for record in self.holidays[code])


def _json(path: Path) -> dict[str, object]:
    return cast("dict[str, object]", json.loads(path.read_text(encoding="utf-8")))


def _manifest(path: Path, pattern: str) -> str:
    return _all(pattern, path.read_text(encoding="utf-8"))[0]


def load_repo(root: Path = ROOT) -> Repo:
    index = _json(root / "api/countries.json")
    countries = cast("list[str]", index["supportedCountries"])
    files = {c: _json(root / f"api/holidays/{c.lower()}.json") for c in countries}
    return Repo(
        root=root,
        package=_manifest(root / "pubspec.yaml", r"^name:\s*(\S+)"),
        flutter_pin=cast("str", _json(root / ".fvmrc")["flutter"]),
        example_flutter=_manifest(
            root / "example/pubspec.yaml", r'^\s+flutter:\s*">=(\d+\.\d+)'
        ),
        example_dart=_manifest(root / "example/pubspec.yaml", r"^  sdk: (\^\S+)"),
        countries=countries,
        years=cast("list[int]", index["supportedYears"]),
        holidays={c: cast("list[Record]", f["holidays"]) for c, f in files.items()},
    )


def _group(match: re.Match[str], index: int) -> str:
    value: str | None = match.group(index)
    assert value is not None
    return value


def _all(pattern: str, text: str) -> list[str]:
    flags = re.MULTILINE | re.DOTALL
    return [_group(m, 1) for m in re.finditer(pattern, text, flags)]


def _fences(text: str, language: str) -> list[str]:
    return _all(rf"```{language}\n(.*?)```", text)


def _iso(call: re.Match[str]) -> str:
    year, month, day = (int(_group(call, i)) for i in (2, 3, 4))
    return date(year, month, day).isoformat()


def problems(text: str, repo: Repo) -> list[str]:
    """Return every README claim that disagrees with the repository."""
    found: list[str] = []
    # The headline distinguishes the fixed release from the rolling index.
    if not (m := re.search(r"\*\*(\d+)\D+?(\d{4})[\u2013~](\d{4})", text)):
        found.append("missing country/year headline")
    elif int(_group(m, 1)) != len(repo.countries):
        found.append(f"stale country count {_group(m, 1)}")
    elif not set(range(int(_group(m, 2)), int(_group(m, 3)) + 1)) <= set(repo.years):
        found.append(f"years {_group(m, 2)}-{_group(m, 3)} not all in {repo.years}")

    if not re.search(r"\*\* \(2024(?:\u20132028 in |~2028년, )2\.1\.2", text):
        found.append("incorrect 2.1.2 coverage")

    codes = _all(r"^(?:Country codes|국가 코드): (.+?)$", text)
    if len(codes) != 1 or _all(r"`([A-Z]{2})`", codes[0]) != repo.countries:
        found.append("country code list differs from api/countries.json")
    tabled = set(_all(r"^\| ([A-Z]{2}) \|", text))
    found.extend(f"unknown country {code}" for code in tabled - set(repo.countries))

    if _all(r"flutter pub add (\S+)", text) != [repo.package]:
        found.append("install command does not name the package once")
    pins = _all(r"`\.fvmrc`[^\n\d]*(\d+\.\d+\.\d+)", text)
    pins += _all(r"(\d+\.\d+\.\d+), pinned in `\.fvmrc`", text)
    if not pins or set(pins) != {repo.flutter_pin}:
        found.append(f"Flutter pin {pins} differs from .fvmrc {repo.flutter_pin}")
    row = _all(r"^\|[^|\n]*\]\(example/lib/main\.dart\)[^|]*\| ([\d.]+)", text)
    if row != [repo.example_flutter]:
        found.append(f"example Flutter {row} != {repo.example_flutter}")
    if f"Dart {repo.example_dart}" not in text:
        found.append("incorrect example Dart requirement")
    found += _correction_problems(text, repo) + _data_claim_problems(text, repo)
    return found + _link_problems(text, repo) + _example_problems(text, repo)


def _correction_problems(text: str, repo: Repo) -> list[str]:
    # Rows of the 2.1.2 comparison table: the last cell describes the
    # repository data, which must hold the dates unless it says they are not
    # holidays.
    row = (
        rf"^\| ([A-Z]{{2}}) \| ({DATE})(?:(?: to |~)({DATE}))? "
        r"\|[^|\n]*\| ([^|\n]+) \|$"
    )
    rows = list(re.finditer(row, text, re.MULTILINE))
    expected = {
        ("KR", "2024-10-01", None),
        ("KR", "2025-03-03", None),
        ("KR", "2025-06-03", None),
        ("US", "2026-07-04", None),
        ("BR", "2026-02-16", "2026-02-18"),
        ("CN", "2026-02-15", "2026-02-23"),
    }
    found: list[str] = []
    if len(rows) != len(expected) or len(_all(r"^\| ([A-Z]{2}) \|", text)) != len(rows):
        found.append("incomplete or malformed correction table")
    if "2026-07-03" not in repo.dates("US"):
        found.append("missing US observed day")
    for m in rows:
        code = _group(m, 1)
        key = (code, _group(m, 2), m.group(3))
        if key not in expected:
            found.append(f"incorrect correction row {code} {key[1]}")
            continue
        expected.remove(key)
        first = date.fromisoformat(key[1])
        last = date.fromisoformat(key[2] or key[1])
        days = {
            date.fromordinal(d).isoformat()
            for d in range(first.toordinal(), last.toordinal() + 1)
        }
        absent = _group(m, 4).startswith(("Not holidays", "공휴일 아님"))
        known = set(repo.dates(code))
        held = days & known
        if held != (set() if absent else days):
            found.append(f"incorrect correction row {code} {_group(m, 2)}")
    return found


def _korean(record: Record) -> object:
    description = record.get("description")
    return (
        cast("Record", description).get("ko") if isinstance(description, dict) else None
    )


def _data_claim_problems(text: str, repo: Repo) -> list[str]:
    # Whole-data claims about the repository; each README states both.
    records = [r for rows in repo.holidays.values() for r in rows]
    claims = {
        "type `NATIONAL`": (
            r"every record is type `NATIONAL`|모든 항목이 `NATIONAL` 유형",
            all(r["type"] == "NATIONAL" for r in records),
        ),
        "Korean description": (
            r"Korean description for every record|모든 항목에 한국어 설명",
            all(re.search(HANGUL, str(_korean(r))) for r in records),
        ),
    }
    found: list[str] = []
    for claim, (pattern, holds) in claims.items():
        if not re.search(pattern, re.sub(r"\s+", " ", text)):
            found.append(f"missing data claim {claim}")
        elif not holds:
            found.append(f"stale data claim {claim}")
    return found


def _link_problems(text: str, repo: Repo) -> list[str]:
    anchors = {
        "#" + re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        for heading in _all(r"^#+ (.+?)$", text)
    }
    links = _all(r"\]\(([^)\s]+)\)", text)
    found = [f"broken anchor {t}" for t in links if t[0] == "#" and t not in anchors]
    found += [
        f"broken relative link {t}"
        for t in links
        if not t.startswith(("#", "https://")) and not (repo.root / t).is_file()
    ]
    for target in ("api/countries.json", "data/README.md", "data/reviews/kr.json"):
        if target not in links:
            found.append(f"missing link to {target}")
    api = _all(r"beomq\.github\.io/world_holidays/(api/[\w/.]+\.json)", text)
    return found + [f"missing {p}" for p in api if not (repo.root / p).is_file()]


def _example_problems(text: str, repo: Repo) -> list[str]:
    found: list[str] = []
    quick = next((c for c in _fences(text, "dart") if "getNextHoliday(" in c), "")
    calls = list(re.finditer(rf"isHoliday{DART_DATE}", quick))
    nexts = list(re.finditer(rf"getNextHoliday{DART_DATE}", quick))
    expected = [str(_iso(c) in repo.dates(_group(c, 1))).lower() for c in calls]
    # getNextHoliday returns the first holiday strictly after `from`.
    expected += [
        next(d for d in repo.dates(_group(c, 1)) if d > _iso(c)) for c in nexts
    ]
    printed = next(iter(_fences(text, "text")), "").split()
    if not calls or not nexts or printed != expected:
        found.append(f"incorrect quick start output {printed}, data: {expected}")

    if not (m := re.search(rf"`([A-Z]{{2}})`[^`]*?({DATE})\D+({DATE})([^.]*)\.", text)):
        found.append("missing range example")
    else:
        start, end = _group(m, 2), _group(m, 3)
        wanted = sorted({d for d in repo.dates(_group(m, 1)) if start <= d <= end})
        if _all(rf"`({DATE})`", _group(m, 4)) != wanted:
            found.append(f"incorrect range keys, data: {wanted}")

    curl = rf"holidays/(\w+)\.json[^\n]*\n[^\n]*\.date == \"({DATE})\""
    query = re.search(curl, text)
    examples = _fences(text, "json")
    if not query or not examples:
        return [*found, "missing JSON example"]
    country = _group(query, 1).upper()
    if country not in repo.holidays:
        return [*found, f"unknown country {country}"]
    holidays = repo.holidays[country]
    rows = [r for r in holidays if r["date"] == _group(query, 2)]
    try:
        example = cast("object", json.loads(examples[0]))
    except json.JSONDecodeError as error:
        return [*found, f"malformed JSON example: {error}"]
    if [example] != rows:
        found.append(f"incorrect JSON example, data: {rows}")
    return found


@pytest.fixture(scope="module")
def repo() -> Repo:
    return load_repo()


def readme(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def mutate(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"{old!r} must occur exactly once"
    return text.replace(old, new)


def rejected(text: str, repo: Repo, expected: str) -> bool:
    return any(expected in problem for problem in problems(text, repo))


@pytest.mark.parametrize("name", READMES)
def test_readme_matches_repository(name: str, repo: Repo) -> None:
    assert problems(readme(name), repo) == []


def test_readmes_link_to_each_other() -> None:
    assert "](README.ko.md)" in readme("README.md")
    assert "](README.md)" in readme("README.ko.md")


def test_newly_generated_year_is_accepted(repo: Repo) -> None:
    rolled = replace(repo, years=[*repo.years, max(repo.years) + 1])
    assert problems(readme("README.md"), rolled) == []


def test_stale_data_is_rejected(repo: Repo) -> None:
    grown = replace(repo, countries=[*repo.countries, "SG"])
    assert rejected(readme("README.ko.md"), grown, "stale country count")


@pytest.mark.parametrize("name", READMES)
def test_stale_repository_claim_is_rejected(name: str, repo: Repo) -> None:
    # Derived from the data so a horizon or SDK bump never makes these valid.
    text, beyond = readme(name), max(repo.years) + 1
    headline = r"(\*\*\d+\D+?\d{4}[\u2013~])\d{4}"
    year, count = re.subn(headline, rf"\g<1>{beyond}", text, count=1)
    assert count == 1
    assert rejected(year, repo, f"-{beyond} not all in")
    pinned = text.replace(repo.flutter_pin, "0.0.0", 1)
    assert pinned != text
    assert rejected(pinned, repo, "differs from .fvmrc")
    sdk = f"| {repo.example_flutter} "
    assert rejected(mutate(text, sdk, "| 0.1 "), repo, "example Flutter")
    assert rejected(mutate(text, repo.example_dart, "^0.0.0"), repo, "example Dart")


@pytest.mark.parametrize("name", READMES)
def test_stale_whole_data_claim_is_rejected(name: str, repo: Repo) -> None:
    first = repo.holidays["KR"][0]
    regional = {**first, "type": "REGIONAL"}
    english = {**first, "description": {"en": "Holiday", "ko": "Holiday"}}
    for record, claim in ((regional, "type `NATIONAL`"), (english, "Korean")):
        rows = [record, *repo.holidays["KR"][1:]]
        changed = replace(repo, holidays={**repo.holidays, "KR": rows})
        assert rejected(readme(name), changed, f"stale data claim {claim}")


EN, KO = READMES
MUTATIONS = {
    "stale-count": (EN, "**10 countries", "**11 countries", "stale country"),
    "incorrect-other-holiday": (EN, "2025-06-03", "2025-01-01", "row KR"),
    "incorrect-inverted": (KO, "02-15~2026-02-23", "02-23~2026-02-15", "row CN"),
    "incorrect-malformed": (EN, "2024-10-01", "2024-1-01", "malformed"),
    "incorrect-malformed-json": (KO, '"NATIONAL"', "NATIONAL", "malformed JSON"),
    "incorrect-json": (EN, '"NATIONAL"', '"OBSERVANCE"', "incorrect JSON"),
    "incorrect-quick-ko": (KO, "\n2025-10-03\n", "\n2025-10-05\n", "quick"),
    "incorrect-range-ko": (KO, "`2025-10-08`, ", "", "incorrect range"),
    "incorrect-install-ko": (KO, "add world_holidays", "add x", "install"),
    "incorrect-link": (EN, "guide](data/README.md)", "guide](x.md)", "relative link"),
    "incorrect-row": (EN, "| KR | 2025-06-03 |", "| KR | 2025-06-04 |", "row KR"),
    "incorrect-row-ko": (KO, "| US | 2026-07-04 |", "| US | 2026-07-05 |", "row US"),
    "incorrect-row-absent": (EN, "| Not holidays (", "| Holidays (", "row BR"),
    "incorrect-row-cn-ko": (
        KO,
        "| 2026-02-15~2026-02-23 |",
        "| 2026-01-09~2026-01-17 |",
        "row CN",
    ),
    "incorrect-anchor-ko": (KO, "(#기여하기)", "(#contributing)", "anchor"),
    "incorrect-codes": (EN, "`VN`, ", "", "country code list"),
}
CASES = MUTATIONS.values()


@pytest.mark.parametrize(("name", "old", "new", "expected"), CASES, ids=MUTATIONS)
def test_stale_or_incorrect_readme_is_rejected(
    name: str, old: str, new: str, expected: str, repo: Repo
) -> None:
    assert rejected(mutate(readme(name), old, new), repo, expected)


@pytest.mark.parametrize("name", READMES)
def test_incorrect_historical_years_after_rollover(name: str, repo: Repo) -> None:
    text = readme(name)
    rolled = replace(repo, years=[*repo.years, max(repo.years) + 1])
    assert problems(text, rolled) == []
    assert rejected(text.replace("2028", "2029", 1), rolled, "2.1.2 coverage")


@pytest.mark.parametrize("name", READMES)
def test_incorrect_partial_table(name: str, repo: Repo) -> None:
    text = readme(name)
    row = next(line for line in text.splitlines() if line.startswith("| CN |"))
    assert rejected(mutate(text, row, ""), repo, "correction table")


def test_incorrect_observed_day(repo: Repo) -> None:
    rows = [r for r in repo.holidays["US"] if r["date"] != "2026-07-03"]
    changed = replace(repo, holidays={**repo.holidays, "US": rows})
    assert rejected(readme(EN), changed, "US observed")


def test_maintenance_examples_match_review() -> None:
    guide = readme("data/README.md")
    sample, decision = _fences(guide, "json")
    review = CountryReview.model_validate_json(sample)
    actual = CountryReview.model_validate_json(readme("data/reviews/cn.json"))
    assert review.country == actual.country
    partial = review.years["2028"]
    full = actual.years["2028"]
    assert partial.status == full.status == "provisional"
    assert partial.official_dates <= full.official_dates
    assert partial.excluded_dates <= full.excluded_dates
    approval = ReviewDifference.model_validate_json(decision)
    source = full.sources[approval.source_index]
    assert partial.sources[approval.source_index].url == source.url
    assert any(
        item.direction == approval.direction
        and item.date == approval.date
        and item.name == approval.name
        and item.source_index == approval.source_index
        for item in full.differences
    )
    assert "](changes.md)" in guide
