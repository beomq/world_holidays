"""Check published descriptions independently of the provider and overrides."""

from datetime import date
from pathlib import Path

import pytest

from tool.holiday_sync.models import CountryPayload

PAYLOADS = Path(__file__).resolve().parents[2] / "api/holidays"


# Reviewed event names for the dates in the country calendars. The two
# coincident events in CN and TH must each survive in both languages.
@pytest.mark.parametrize(
    ("code", "day", "english", "korean"),
    [
        ("KR", "2025-01-27", "Temporary Public Holiday", "임시공휴일"),
        (
            "KR",
            "2026-05-25",
            "Buddha's Birthday Substitute Holiday",
            "부처님 오신 날 대체 휴일",
        ),
        ("KR", "2027-01-01", "New Year's Day", "신정"),
        ("KR", "2027-05-13", "Buddha's Birthday", "부처님 오신 날"),
        ("KR", "2027-12-25", "Christmas Day", "크리스마스"),
        (
            "KR",
            "2027-12-27",
            "Alternative holiday for Christmas Day",
            "크리스마스 대체 휴일",
        ),
        ("KR", "2028-01-01", "New Year's Day", "신정"),
        (
            "KR",
            "2028-04-12",
            "National Assembly Election Day",
            "제23대 국회의원 선거일",
        ),
        ("KR", "2028-05-02", "Buddha's Birthday", "부처님 오신 날"),
        ("KR", "2028-12-25", "Christmas Day", "크리스마스"),
        ("CA", "2027-09-06", "Labour Day", "노동절"),
        ("CA", "2028-09-04", "Labour Day", "노동절"),
        (
            "TW",
            "2027-02-04",
            "Day before Chinese New Year's Eve",
            "섣달그믐 전날 (설 연휴)",
        ),
        (
            "CN",
            "2028-10-03",
            "Mid-Autumn Festival; National Day",
            "중추절 (추석); 국경절",
        ),
        ("VN", "2026-11-24", "Vietnam Culture Day", "베트남 문화의 날"),
        (
            "TH",
            "2028-08-12",
            (
                "HM Queen Sirikit The Queen Mother's Birthday Anniversary; "
                "National Mother's Day"
            ),
            "시리낏 왕대비 탄신 기념일; 어머니의 날",
        ),
        ("MY", "2026-08-31", "Malaysia's National Day", "말레이시아 국경절"),
    ],
)
def test_reviewed_descriptions(code: str, day: str, english: str, korean: str) -> None:
    path = PAYLOADS / f"{code.lower()}.json"
    payload = CountryPayload.model_validate_json(path.read_text(encoding="utf-8"))
    target = date.fromisoformat(day)
    assert [
        (row.description.en, row.description.ko)
        for row in payload.holidays
        if row.date == target
    ] == [(english, korean)]
