"""Korean labels and nationwide scope of the calculated baseline."""

from __future__ import annotations

import json
import re
from datetime import date
from typing import TYPE_CHECKING, cast

import holidays
import pytest
from pydantic import ValidationError

from tool.holiday_sync import providers
from tool.holiday_sync.labels import (
    DEFAULT_NAMES_PATH,
    NAMES_RELATIVE_PATH,
    HolidayNames,
    UnmappedHolidayNameError,
    has_hangul,
    load_holiday_names,
)
from tool.holiday_sync.providers import (
    SATURDAY,
    PythonHolidaysProvider,
    StatutoryDay,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tool.holiday_sync.models import HolidayRecord

COUNTRIES = ("KR", "US", "JP", "CN", "VN", "MY", "TH", "CA", "BR", "TW")
YEARS = tuple(range(2024, 2031))
CA_GENERAL_HOLIDAYS = {
    "New Year's Day",
    "Good Friday",
    "Victoria Day",
    "Canada Day",
    "Labor Day",
    "National Day for Truth and Reconciliation",
    "Thanksgiving Day",
    "Remembrance Day",
    "Christmas Day",
    "Boxing Day",
}


@pytest.fixture(scope="module")
def provider() -> PythonHolidaysProvider:
    return PythonHolidaysProvider()


@pytest.fixture(scope="module")
def calculated(
    provider: PythonHolidaysProvider,
) -> dict[str, tuple[HolidayRecord, ...]]:
    return {code: provider.holidays_for(code, YEARS) for code in COUNTRIES}


def by_date(records: tuple[HolidayRecord, ...]) -> dict[date, HolidayRecord]:
    return {record.date: record for record in records}


def raw_names(code: str, categories: tuple[str, ...]) -> dict[date, str]:
    return dict(
        holidays.country_holidays(
            code, years=list(YEARS), language="en_US", categories=categories
        ).items()
    )


def table(path: Path, edit: dict[str, object] | None = None) -> Path:
    document = cast(
        "dict[str, object]",
        json.loads(DEFAULT_NAMES_PATH.read_text(encoding="utf-8")),
    )
    for dotted, value in (edit or {}).items():
        *parents, leaf = dotted.split(".")
        node = document
        for key in parents:
            node = cast("dict[str, object]", node[key])
        if value is None:
            del node[leaf]
        else:
            node[leaf] = value
    target = path / NAMES_RELATIVE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    _ = target.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return target


@pytest.mark.parametrize("code", COUNTRIES)
def test_every_calculated_year_has_a_real_korean_label(
    code: str, calculated: dict[str, tuple[HolidayRecord, ...]]
) -> None:
    records = calculated[code]
    years = {record.date.year for record in records}
    assert years == set(YEARS)
    untranslated = [
        (record.date.isoformat(), record.name, record.description.ko)
        for record in records
        if not has_hangul(record.description.ko)
        or record.description.ko == record.description.en
    ]
    assert untranslated == []
    assert all(record.description.en == record.name for record in records)
    assert records == tuple(sorted(records, key=lambda item: (item.date, item.name)))


@pytest.mark.parametrize("code", ["KR", "US", "JP", "CN", "MY", "BR", "TW"])
def test_names_and_dates_are_the_raw_library_output(
    code: str, calculated: dict[str, tuple[HolidayRecord, ...]]
) -> None:
    expected = raw_names(code, ("public",))
    assert {record.date: record.name for record in calculated[code]} == expected


@pytest.mark.parametrize("year", [2027, 2028])
@pytest.mark.parametrize("code", COUNTRIES)
def test_rollover_year_alone_matches_the_full_range(
    code: str,
    year: int,
    provider: PythonHolidaysProvider,
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    alone = provider.holidays_for(code, [year])
    assert alone == tuple(r for r in calculated[code] if r.date.year == year)


def test_korea_keeps_the_official_korean_names(
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    official = dict(
        holidays.country_holidays("KR", years=list(YEARS), language="ko").items()
    )
    kr = calculated["KR"]
    assert {record.date: record.description.ko for record in kr} == official
    assert by_date(kr)[date(2024, 10, 1)].description.ko == "국군의 날"


KNOWN_LABELS: tuple[tuple[str, date, str, str], ...] = (
    ("US", date(2026, 2, 16), "Washington's Birthday", "대통령의 날"),
    (
        "US",
        date(2027, 6, 18),
        "Juneteenth National Independence Day (observed)",
        "준틴스 대체 휴일",
    ),
    ("JP", date(2026, 5, 6), "Substitute Holiday", "헌법기념일 대체 휴일"),
    ("JP", date(2024, 8, 12), "Substitute Holiday", "산의 날 대체 휴일"),
    ("JP", date(2026, 9, 22), "National Holiday", "국민의 휴일"),
    ("VN", date(2029, 1, 1), "New Year's Day", "신정"),
    ("CN", date(2025, 10, 6), "Mid-Autumn Festival", "중추절 (추석)"),
    (
        "CN",
        date(2026, 1, 2),
        "Day off (substituted from 01/04/2026)",
        "조정 휴무일 (2026-01-04 대체 근무)",
    ),
    (
        "CN",
        date(2028, 10, 3),
        "Mid-Autumn Festival; National Day",
        "중추절 (추석); 국경절",
    ),
    (
        "VN",
        date(2026, 4, 27),
        "Hung Kings' Commemoration Day (observed)",
        "흥왕제 (베트남 건국 기념일) 대체 휴일",
    ),
    (
        "VN",
        date(2026, 4, 30),
        "Liberation Day/Reunification Day",
        "통일절 (사이공 해방일)",
    ),
    ("CN", date(2027, 2, 6), "Chinese New Year (Spring Festival)", "춘절 (중국 설날)"),
    (
        "CN",
        date(2027, 2, 9),
        "Chinese New Year (Spring Festival) (observed)",
        "춘절 (중국 설날) 대체 휴일",
    ),
    (
        "CN",
        date(2030, 2, 6),
        "Chinese New Year's Eve (observed)",
        "춘절 전야 대체 휴일",
    ),
    ("MY", date(2027, 2, 6), "Chinese New Year", "춘절 (음력 설)"),
    (
        "MY",
        date(2027, 2, 7),
        "Chinese New Year (Second Day)",
        "춘절 둘째 날 (클란탄·트렝가누 제외)",
    ),
    (
        "MY",
        date(2027, 2, 8),
        "Chinese New Year (Second Day) (observed)",
        "춘절 둘째 날 (클란탄·트렝가누 제외) 대체 휴일",
    ),
    ("MY", date(2028, 1, 26), "Chinese New Year (estimated)", "춘절 (음력 설) (추정)"),
    (
        "MY",
        date(2028, 1, 27),
        "Chinese New Year (Second Day) (estimated)",
        "춘절 둘째 날 (클란탄·트렝가누 제외) (추정)",
    ),
    (
        "MY",
        date(2030, 2, 4),
        "Chinese New Year (Second Day) (estimated)",
        "춘절 둘째 날 (클란탄·트렝가누 제외) (추정)",
    ),
    (
        "MY",
        date(2030, 2, 6),
        "Chinese New Year (observed, estimated)",
        "춘절 (음력 설) 대체 휴일 (추정)",
    ),
    (
        "MY",
        date(2028, 2, 29),
        "Eid al-Fitr (observed, estimated)",
        "하리 라야 푸아사 (이드 알 피트르) 대체 휴일 (추정)",
    ),
    ("TH", date(2027, 7, 20), "Asarnha Bucha (in lieu)", "아살하 부차 대체 휴일"),
    ("TH", date(2027, 4, 13), "Songkran Festival", "송크란 (태국 전통 설)"),
    (
        "TH",
        date(2028, 4, 17),
        "Songkran Festival (in lieu)",
        "송크란 (태국 전통 설) 대체 휴일",
    ),
    ("CA", date(2029, 7, 2), "Canada Day (observed)", "캐나다 데이 대체 휴일"),
    (
        "BR",
        date(2027, 11, 20),
        "National Day of Zumbi and Black Awareness",
        "흑인 의식의 날",
    ),
    ("TW", date(2026, 2, 15), "Chinese New Year's Eve", "섣달그믐 전날 (설 연휴)"),
    ("TW", date(2026, 2, 16), "Chinese New Year's Eve", "설날 전야"),
    (
        "TW",
        date(2026, 2, 20),
        "Chinese New Year's Eve (observed)",
        "섣달그믐 전날 (설 연휴) 대체 휴일",
    ),
    (
        "TW",
        date(2030, 2, 6),
        "Chinese New Year's Eve (observed)",
        "설날 전야 대체 휴일",
    ),
    (
        "TW",
        date(2025, 10, 25),
        "Taiwan Restoration and Guningtou Victory Memorial Day",
        "대만 광복 및 구닝터우 대첩 기념일",
    ),
    (
        "TW",
        date(2024, 2, 8),
        "Day off (substituted from 02/17/2024)",
        "조정 휴무일 (2024-02-17 대체 근무)",
    ),
)


@pytest.mark.parametrize(
    "case", KNOWN_LABELS, ids=[f"{case[0]}-{case[1]}" for case in KNOWN_LABELS]
)
def test_known_labels(
    case: tuple[str, date, str, str],
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    code, day, name, korean = case
    record = by_date(calculated[code])[day]
    names = record.name.split("; ")
    labels = record.description.ko.split("; ")
    assert len(names) == len(labels)
    if "; " in name:
        assert (record.name, record.description.ko) == (name, korean)
    else:
        assert labels[names.index(name)] == korean


TRADITIONAL_NEW_YEARS = {
    "CN": ("Chinese New Year", "춘절"),
    "MY": ("Chinese New Year", "춘절"),
    "TH": ("Songkran Festival", "송크란"),
}


@pytest.mark.parametrize("code", sorted(TRADITIONAL_NEW_YEARS))
def test_traditional_new_year_is_never_called_the_solar_new_year(
    code: str, calculated: dict[str, tuple[HolidayRecord, ...]]
) -> None:
    provider_name, korean = TRADITIONAL_NEW_YEARS[code]
    labels = [
        (record.date, label)
        for record in calculated[code]
        for name, label in zip(
            record.name.split("; "),
            record.description.ko.split("; "),
            strict=True,
        )
        if name.startswith(provider_name) and not name.startswith(f"{provider_name}'s")
    ]
    assert {day.year for day, _ in labels} == set(YEARS)
    wrong = [(day, label) for day, label in labels if "신정" in label]
    assert wrong == []
    assert all(label.startswith(korean) for _, label in labels)


def test_canada_uses_the_labour_code_general_holidays(
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    ca = calculated["CA"]
    for year in YEARS:
        names = {r.name for r in ca if r.date.year == year}
        expected = CA_GENERAL_HOLIDAYS | (
            {"Canada Day (observed)"} if date(year, 7, 1).weekday() == 6 else set[str]()
        )
        assert names == expected, year
    assert date(2029, 7, 2) in by_date(ca)
    for day in (date(2027, 12, 27), date(2027, 12, 28), date(2028, 1, 3)):
        assert day not in by_date(ca)


def test_thailand_drops_childrens_day_and_bank_labour_day(
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    names = {part for r in calculated["TH"] for part in r.name.split("; ")}
    assert "National Children's Day" not in names
    assert "National Labor Day" not in names
    assert "National Labor Day (in lieu)" not in names
    assert date(2027, 5, 1) not in by_date(calculated["TH"])
    assert "Buddhist Lent Day" in names


def test_brazil_excludes_optional_days(
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    optional = raw_names("BR", ("optional",))
    br = by_date(calculated["BR"])
    assert optional
    assert not set(optional) & set(br)
    assert all(len([d for d in br if d.year == y]) == 10 for y in YEARS)


@pytest.mark.parametrize("code", ["CN", "TW", "VN"])
def test_makeup_working_days_are_never_holidays(
    code: str, calculated: dict[str, tuple[HolidayRecord, ...]]
) -> None:
    records = calculated[code]
    worked = {
        date(int(found["year"]), int(found["month"]), int(found["day"]))
        for record in records
        for found in re.finditer(
            r"substituted from (?P<month>\d\d)/(?P<day>\d\d)/(?P<year>\d{4})",
            record.name,
        )
    }
    assert worked
    assert not worked & set(by_date(records))
    assert all(day.weekday() >= SATURDAY for day in worked)


def test_vietnam_statutory_days_start_in_their_legal_year(
    calculated: dict[str, tuple[HolidayRecord, ...]],
) -> None:
    vn = by_date(calculated["VN"])
    assert date(2025, 11, 24) not in vn
    assert vn[date(2026, 11, 24)].name == "Vietnam Cultural Day"
    assert date(2026, 7, 27) not in vn
    for year in range(2027, 2031):
        assert vn[date(year, 7, 27)].name == "War Invalids and Martyrs Day"
    assert vn[date(2030, 7, 29)].name == "War Invalids and Martyrs Day (observed)"
    assert vn[date(2027, 7, 27)].description.ko == "국가 보은의 날 - 상이군인·열사의 날"


def test_statutory_addition_fails_when_the_library_already_has_the_date(
    monkeypatch: pytest.MonkeyPatch, provider: PythonHolidaysProvider
) -> None:
    clash = StatutoryDay(name="Clash", month=9, day=2, since=2027, source="test")
    monkeypatch.setitem(
        providers.SCOPES, "VN", providers.CountryScope(additions=(clash,))
    )
    with pytest.raises(ValueError, match="VN 2027-09-02: python-holidays now returns"):
        _ = provider.holidays_for("VN", [2027])


def test_unmapped_name_reports_country_date_and_name(tmp_path: Path) -> None:
    _ = table(tmp_path, {"countries.VN.names.Vietnam Cultural Day": None})
    provider = PythonHolidaysProvider(root=tmp_path)
    assert provider.holidays_for("VN", [2025])
    with pytest.raises(UnmappedHolidayNameError) as error:
        _ = provider.holidays_for("VN", [2026])
    assert (error.value.country, error.value.day, error.value.name) == (
        "VN",
        date(2026, 11, 24),
        "Vietnam Cultural Day",
    )
    assert "countries.VN.names in data/holiday-names.json" in str(error.value)


def test_unknown_country_and_unknown_name_shapes_fail() -> None:
    names = load_holiday_names()
    calendar = {
        date(2027, 1, 1): "Brand New Day",
        date(2027, 1, 2): "Day off (substituted from 02/30/2027)",
        date(2027, 1, 4): "Substitute Holiday",
    }
    with pytest.raises(UnmappedHolidayNameError, match="no Korean label"):
        _ = names.korean("US", date(2027, 1, 1), calendar)
    with pytest.raises(UnmappedHolidayNameError, match="invalid substituted date"):
        _ = names.korean("CN", date(2027, 1, 2), calendar)
    with pytest.raises(UnmappedHolidayNameError, match="no Sunday holiday"):
        _ = names.korean("JP", date(2027, 1, 4), calendar)
    with pytest.raises(UnmappedHolidayNameError, match="no Korean vocabulary"):
        _ = names.korean("DE", date(2027, 1, 1), calendar)
    partial = {date(2027, 1, 1): "New Year's Day; Brand New Day"}
    with pytest.raises(UnmappedHolidayNameError, match="'Brand New Day'"):
        _ = names.korean("US", date(2027, 1, 1), partial)


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        ({"countries.US.names.Labor Day": "Labor Day"}, "has no Hangul"),
        ({"countries.US.names.Labor Day": "<script>x</script>"}, "has no Hangul"),
        ({"countries.US.names.Labor Day": " 노동절"}, "is not a translation"),
        ({"countries.US.names.A; B": "가"}, "list each same-date name"),
        ({"templates.observed": "대체 휴일"}, "exactly one {name}"),
        ({"templates.substitutedDayOff": "조정 휴무일"}, "exactly one {date}"),
        ({"countries.US.extra": {}}, "Extra inputs are not permitted"),
        ({"countries.us": {"names": {"A": "가"}}}, "String should match pattern"),
        ({"countries.TW.dayBeforeRepeat.Nope": "가"}, "need a plain label"),
        ({"countries.JP.names.Substitute Holiday": "대체 휴일"}, "fixed label"),
        ({"version": 2}, "Input should be 1"),
    ],
)
def test_malformed_name_table_is_rejected(
    tmp_path: Path, edit: dict[str, object], message: str
) -> None:
    path = table(tmp_path, edit)
    with pytest.raises(ValidationError, match=message):
        _ = load_holiday_names(path)
    with pytest.raises(ValidationError, match=message):
        _ = PythonHolidaysProvider(root=tmp_path)


def test_explicit_root_is_used_and_default_is_this_checkout(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        _ = PythonHolidaysProvider(root=tmp_path)
    _ = table(tmp_path, {"countries.US.names.Labor Day": "근로자의 날"})
    custom = by_date(PythonHolidaysProvider(root=tmp_path).holidays_for("US", [2027]))
    assert custom[date(2027, 9, 6)].description.ko == "근로자의 날"
    default = by_date(PythonHolidaysProvider().holidays_for("US", [2027]))
    assert default[date(2027, 9, 6)].description.ko == "노동절"
    assert DEFAULT_NAMES_PATH.parent.name == "data"
    assert isinstance(load_holiday_names(), HolidayNames)
