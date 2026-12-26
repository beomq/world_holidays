"""Behavior tests for the standalone web calendar."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import cast

import pytest

type JsonValue = (
    bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None
)

SCRIPT_PATTERN = re.compile(r"<script>(.*?)</script>", re.DOTALL)
TIME_ZONES = ("America/Los_Angeles", "Asia/Seoul", "UTC")

# A small DOM stand-in: enough for the calendar to render, read back
# text, and record every innerHTML write so tests can reject markup
# injection.
FAKE_DOM = r"""
globalThis.__innerHTMLWrites = [];
class FakeClassList {
  constructor() { this.values = new Set(); }
  add(...names) { names.forEach((name) => this.values.add(name)); }
  remove(...names) { names.forEach((name) => this.values.delete(name)); }
  toggle(name, force) {
    const on = force === undefined ? !this.values.has(name) : Boolean(force);
    if (on) this.values.add(name); else this.values.delete(name);
    return on;
  }
  contains(name) { return this.values.has(name); }
}
class FakeElement {
  constructor(tagName) {
    this.tagName = String(tagName).toUpperCase();
    this.children = [];
    this.attributes = {};
    this.dataset = {};
    this.style = {};
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.ownText = "";
    this.listeners = {};
    this.classList = new FakeClassList();
  }
  get className() { return [...this.classList.values].join(" "); }
  set className(value) {
    this.classList = new FakeClassList();
    String(value).split(/\s+/).filter(Boolean)
      .forEach((name) => this.classList.add(name));
  }
  get textContent() {
    return this.ownText + this.children.map((child) => child.textContent).join("");
  }
  set textContent(value) { this.ownText = String(value); this.children = []; }
  get innerHTML() { return this.textContent; }
  set innerHTML(value) {
    globalThis.__innerHTMLWrites.push(String(value));
    this.ownText = String(value);
    this.children = [];
  }
  append(...nodes) {
    for (const node of nodes) {
      this.children.push(
        typeof node === "string" ? document.createTextNode(node) : node
      );
    }
  }
  appendChild(node) { this.append(node); return node; }
  replaceChildren(...nodes) { this.children = []; this.append(...nodes); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) {
    return Object.hasOwn(this.attributes, name) ? this.attributes[name] : null;
  }
  removeAttribute(name) { delete this.attributes[name]; }
  toggleAttribute(name, force) {
    if (force) this.attributes[name] = ""; else delete this.attributes[name];
  }
  addEventListener(type, listener) {
    (this.listeners[type] ||= []).push(listener);
  }
  dispatch(type, event = {}) {
    for (const listener of this.listeners[type] || []) {
      listener({ target: this, currentTarget: this, preventDefault() {}, ...event });
    }
  }
  focus() { document.activeElement = this; }
  closest() { return null; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  findAll(predicate, found = []) {
    for (const child of this.children) {
      if (predicate(child)) found.push(child);
      if (child.findAll) child.findAll(predicate, found);
    }
    return found;
  }
}
const fakeElements = new Map();
globalThis.document = {
  documentElement: new FakeElement("html"),
  activeElement: null,
  visibilityState: "visible",
  title: "",
  listeners: {},
  getElementById(id) {
    if (!fakeElements.has(id)) {
      const element = new FakeElement("div");
      element.id = id;
      fakeElements.set(id, element);
    }
    return fakeElements.get(id);
  },
  createElement(tagName) { return new FakeElement(tagName); },
  createTextNode(text) {
    const node = new FakeElement("#text");
    node.ownText = String(text);
    return node;
  },
  createDocumentFragment() { return new FakeElement("#fragment"); },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener(type, listener) {
    (this.listeners[type] ||= []).push(listener);
  },
};
globalThis.window = globalThis;
const RealDate = Date;
globalThis.__now = null;
globalThis.Date = class FakeDate extends RealDate {
  constructor(...args) {
    if (args.length === 0 && globalThis.__now !== null) super(globalThis.__now);
    else super(...args);
  }
  static now() {
    return globalThis.__now === null ? RealDate.now() : globalThis.__now;
  }
};
globalThis.setNow = (...parts) => {
  globalThis.__now = new RealDate(...parts).getTime();
};
"""


def _calendar_script() -> str:
    html = Path("index.html").read_text(encoding="utf-8")
    scripts: list[str] = SCRIPT_PATTERN.findall(html)
    assert scripts
    return scripts[-1]


def _run_node(source: str, time_zone: str | None = None) -> JsonValue:
    node = shutil.which("node")
    assert node
    environment = dict(os.environ)
    if time_zone is not None:
        environment["TZ"] = time_zone
    with tempfile.TemporaryDirectory() as directory:
        temporary_directory = Path(directory)
        script_path = temporary_directory / "web-calendar-test.js"
        stdout_path = temporary_directory / "stdout.txt"
        stderr_path = temporary_directory / "stderr.txt"
        _ = script_path.write_text(source, encoding="utf-8")

        with (
            stdout_path.open("wb") as stdout_file,
            stderr_path.open("wb") as stderr_file,
        ):
            process_id = os.posix_spawn(
                node,
                [node, str(script_path)],
                environment,
                file_actions=[
                    (os.POSIX_SPAWN_DUP2, stdout_file.fileno(), 1),
                    (os.POSIX_SPAWN_DUP2, stderr_file.fileno(), 2),
                ],
            )
            _, status = os.waitpid(process_id, 0)

        stderr = stderr_path.read_text(encoding="utf-8")
        stdout = stdout_path.read_text(encoding="utf-8")

    assert os.waitstatus_to_exitcode(status) == 0, stderr
    return _load_json(stdout)


def _load_json(text: str) -> JsonValue:
    return cast("JsonValue", json.loads(text))


def _as_dict(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value


def _as_list(value: JsonValue) -> list[JsonValue]:
    assert isinstance(value, list)
    return value


def _as_strings(value: JsonValue) -> list[str]:
    items = _as_list(value)
    strings = [item for item in items if isinstance(item, str)]
    assert len(strings) == len(items)
    return strings


def _run_with_dom(body: str, time_zone: str | None = None) -> JsonValue:
    source = f"""
{FAKE_DOM}
{_calendar_script()}
(async () => {{
{body}
}})().catch((error) => {{
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
}});
"""
    return _run_node(source, time_zone)


def test_holiday_label_follows_selected_language() -> None:
    source = f"""
globalThis.document = {{ addEventListener() {{}} }};
{_calendar_script()}
const calendar = new HolidayCalendar();
const holiday = {{
  name: "Constitution Day",
  description: {{ en: "Constitution Day", ko: "제헌절" }},
}};
calendar.currentLanguage = "en";
const en = calendar.getHolidayLabel(holiday);
const enType = calendar.getHolidayTypeLabel("NATIONAL");
calendar.currentYear = 2026;
calendar.currentMonth = 6;
const enMonth = calendar.getMonthLabel();
const enDays = calendar.getDayNames();
calendar.currentLanguage = "ko";
const ko = calendar.getHolidayLabel(holiday);
const koType = calendar.getHolidayTypeLabel("NATIONAL");
const koMonth = calendar.getMonthLabel();
const koDays = calendar.getDayNames();
const fallback = calendar.getHolidayLabel({{ name: "Fallback Name" }});
console.log(JSON.stringify({{
  en,
  enType,
  enMonth,
  enDays,
  ko,
  koType,
  koMonth,
  koDays,
  fallback,
}}));
"""
    assert _run_node(source) == {
        "en": "Constitution Day",
        "enType": "National holiday",
        "enMonth": "July 2026",
        "enDays": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "ko": "제헌절",
        "koType": "공휴일",
        "koMonth": "2026년 7월",
        "koDays": ["일", "월", "화", "수", "목", "금", "토"],
        "fallback": "Fallback Name",
    }


BOUNDARY_HOLIDAYS = """[
  { name: "New Year's Eve", date: "2026-12-31", type: "NATIONAL",
    description: { en: "Year-end holiday", ko: "연말 휴일" } },
  { name: "New Year's Day", date: "2027-01-01", type: "NATIONAL",
    description: { en: "New Year's Day", ko: "새해 첫날" } },
]"""


def _year_stats_body(now_parts: str) -> str:
    return f"""
setNow({now_parts});
const calendar = new HolidayCalendar();
calendar.holidays = {BOUNDARY_HOLIDAYS};
calendar.updateRemainingHolidays();
console.log(JSON.stringify({{
  year: document.getElementById("current-year").textContent.trim(),
  total: document.getElementById("total-holidays-count").textContent.trim(),
  remaining: document.getElementById("remaining-count").textContent.trim(),
}}));
"""


@pytest.mark.parametrize("time_zone", TIME_ZONES)
@pytest.mark.parametrize(
    ("now_parts", "year"),
    [("2026, 11, 31, 12", "2026"), ("2027, 0, 1, 12", "2027")],
)
def test_year_boundary_counts_local_dates(
    time_zone: str, now_parts: str, year: str
) -> None:
    result = _run_with_dom(_year_stats_body(now_parts), time_zone)
    assert result == {"year": year, "total": "1", "remaining": "1"}


@pytest.mark.parametrize("time_zone", TIME_ZONES)
def test_year_boundary_rollover_after_midnight(time_zone: str) -> None:
    body = f"""
setNow(2026, 11, 31, 23, 59);
const calendar = new HolidayCalendar();
calendar.holidays = {BOUNDARY_HOLIDAYS};
calendar.updateRemainingHolidays();
const before = document.getElementById("current-year").textContent.trim();
setNow(2027, 0, 1, 0, 1);
calendar.refreshToday();
console.log(JSON.stringify({{
  before,
  after: document.getElementById("current-year").textContent.trim(),
  total: document.getElementById("total-holidays-count").textContent.trim(),
  remaining: document.getElementById("remaining-count").textContent.trim(),
}}));
"""
    assert _run_with_dom(body, time_zone) == {
        "before": "2026",
        "after": "2027",
        "total": "1",
        "remaining": "1",
    }


def test_same_day_rows_are_all_listed() -> None:
    body = """
setNow(2026, 6, 1, 12);
const calendar = new HolidayCalendar();
calendar.holidays = [
  { name: "A", date: "2026-07-17", type: "NATIONAL",
    description: { en: "Constitution Day", ko: "제헌절" } },
  { name: "B", date: "2026-07-17", type: "OBSERVANCE",
    description: { en: "Second Event", ko: "두 번째 행사" } },
  { name: "C", date: "2026-07-01", type: "NATIONAL",
    description: { en: "Mid-year", ko: "연중" } },
];
calendar.currentYear = 2026;
calendar.currentMonth = 6;
calendar.currentLanguage = "en";
const entries = calendar.getMonthEntries();
const cell = calendar.getMonthCells().find((item) => item.key === "2026-07-17");
calendar.updateRemainingHolidays();
calendar.currentLanguage = "ko";
const koNames = calendar.getMonthEntries().map((entry) =>
  entry.holidays.map((holiday) => calendar.getHolidayLabel(holiday))
);
console.log(JSON.stringify({
  dates: entries.map((entry) => entry.key),
  counts: entries.map((entry) => entry.holidays.length),
  cellCount: cell.holidays.length,
  koNames,
  total: document.getElementById("total-holidays-count").textContent.trim(),
}));
"""
    assert _run_with_dom(body) == {
        "dates": ["2026-07-01", "2026-07-17"],
        "counts": [1, 2],
        "cellCount": 2,
        "koNames": [["연중"], ["제헌절", "두 번째 행사"]],
        "total": "2",
    }


def test_leap_year_and_month_transitions() -> None:
    body = """
setNow(2026, 0, 15, 12);
const calendar = new HolidayCalendar();
calendar.holidays = [];
calendar.currentYear = 2028;
calendar.currentMonth = 1;
const cells = calendar.getMonthCells();
const inMonth = cells.filter((cell) => cell.inMonth).map((cell) => cell.key);
const first = cells[0];
const last = cells[cells.length - 1];
calendar.currentYear = 2026;
calendar.currentMonth = 11;
calendar.shiftMonth(1);
const forward = [calendar.currentYear, calendar.currentMonth];
calendar.shiftMonth(-1);
const back = [calendar.currentYear, calendar.currentMonth];
console.log(JSON.stringify({
  cellCount: cells.length,
  inMonthCount: inMonth.length,
  lastInMonth: inMonth[inMonth.length - 1],
  first: [first.key, first.inMonth],
  last: [last.key, last.inMonth],
  weekday: cells.findIndex((cell) => cell.inMonth),
  forward,
  back,
}));
"""
    assert _run_with_dom(body, "America/Los_Angeles") == {
        "cellCount": 42,
        "inMonthCount": 29,
        "lastInMonth": "2028-02-29",
        "first": ["2028-01-30", False],
        "last": ["2028-03-11", False],
        "weekday": 2,
        "forward": [2027, 0],
        "back": [2026, 11],
    }


COVERAGE_PATTERN = re.compile(
    r'<script type="application/json" id="holiday-coverage">(.*?)</script>',
    re.DOTALL,
)
COUNTRY_CODES = ("KR", "US", "JP", "CN", "VN", "MY", "TH", "CA", "BR", "TW")

# Controllable network and browser state for the landing page.
FAKE_BROWSER = r"""
globalThis.fetchLog = [];
globalThis.fetch = (url, options = {}) => {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  const entry = { url: String(url), resolve, reject, settled: false };
  globalThis.fetchLog.push(entry);
  if (options && options.signal) {
    options.signal.addEventListener("abort", () => {
      if (entry.settled) return;
      entry.settled = true;
      reject(new DOMException("The operation was aborted.", "AbortError"));
    });
  }
  return promise;
};
const pending = (path) => {
  const entry = globalThis.fetchLog.find(
    (item) => !item.settled && item.url.endsWith(path)
  );
  if (!entry) throw new Error(`no pending request for ${path}: ${
    JSON.stringify(globalThis.fetchLog.map((item) => item.url))}`);
  entry.settled = true;
  return entry;
};
globalThis.respond = async (path, status, body) => {
  pending(path).resolve({
    ok: status >= 200 && status < 300,
    status,
    json: async () => {
      if (body === "CORRUPT") throw new SyntaxError("Unexpected token");
      return JSON.parse(JSON.stringify(body));
    },
  });
  await flush();
};
globalThis.failNetwork = async (path) => {
  pending(path).reject(new TypeError("Failed to fetch"));
  await flush();
};
globalThis.flush = async () => {
  for (let i = 0; i < 20; i += 1) await new Promise((r) => setImmediate(r));
};
globalThis.urls = () => globalThis.fetchLog.map((item) => item.url);
globalThis.setLocation = (search) => {
  globalThis.location = {
    href: `http://localhost/index.html${search}`,
    search,
    pathname: "/index.html",
    hash: "",
  };
};
setLocation("");
globalThis.history = {
  urls: [],
  replaceState(_state, _title, url) { this.urls.push(String(url)); },
};
Object.defineProperty(globalThis, "navigator", {
  value: { languages: ["en-US"], language: "en-US" },
  configurable: true,
});
globalThis.setLanguages = (languages) => {
  Object.defineProperty(globalThis, "navigator", {
    value: { languages, language: languages[0] },
    configurable: true,
  });
};
globalThis.payload = (code, rows, extra = {}) => ({
  country: code,
  countryName: code,
  lastUpdated: "2026-08-21T00:00:00.000Z",
  supportedYears: [2024, 2025, 2026, 2027, 2028],
  totalHolidays: rows.length,
  holidays: rows,
  ...extra,
});
globalThis.row = (date, en, ko = en, name = en) => ({
  name, date, type: "NATIONAL", description: { en, ko },
});
globalThis.indexPayload = () => ({
  lastUpdated: "2026-08-21T00:00:00.000Z",
  totalCountries: 10,
  supportedCountries: ["KR", "US", "JP", "CN", "VN", "MY", "TH", "CA", "BR", "TW"],
  supportedYears: [2024, 2025, 2026, 2027, 2028],
  totalHolidays: 10,
  countries: ["KR", "US", "JP", "CN", "VN", "MY", "TH", "CA", "BR", "TW"].map(
    (code) => ({
      code,
      name: `Name ${code}`,
      flag: "",
      totalHolidays: 1,
      dataUrl: `https://example.invalid/api/holidays/${code.toLowerCase()}.json`,
      names: { en: `Name ${code}`, ko: `이름 ${code}` },
    })
  ),
});
globalThis.text = (id) => document.getElementById(id).textContent.trim();
globalThis.selectCountry = async (value) => {
  const select = document.getElementById("country-select");
  select.value = value;
  select.dispatch("change");
  await flush();
};
"""


def _coverage_json() -> str:
    html = Path("index.html").read_text(encoding="utf-8")
    match = COVERAGE_PATTERN.search(html)
    if match is None:
        return "null"
    raw: str = match.group(1)
    return raw


def _fixture_coverage() -> str:
    """Coverage that matches the fake ``payload()`` rows, with no verified year.

    The generated block in index.html follows the real payloads, whose
    ``lastUpdated`` moves on every data change; state tests that compare it
    with fake payloads must not depend on that value.
    """
    entry = {
        "lastUpdated": "2026-08-21T00:00:00.000Z",
        "verifiedYears": [],
        "supportedYears": [2024, 2025, 2026, 2027, 2028],
    }
    return json.dumps(dict.fromkeys(COUNTRY_CODES, entry), separators=(",", ":"))


def _run_landing(body: str, coverage: str | None = None) -> JsonValue:
    coverage_source = _coverage_json() if coverage is None else coverage
    return _run_with_dom(
        f"""
{FAKE_BROWSER}
document.getElementById("holiday-coverage").textContent = {json.dumps(coverage_source)};
{body}
"""
    )


def test_coverage_summary_is_single_non_executable_block() -> None:
    html = Path("index.html").read_text(encoding="utf-8")
    assert html.count('id="holiday-coverage"') == 1
    matches: list[str] = COVERAGE_PATTERN.findall(html)
    assert len(matches) == 1
    raw = matches[0]
    assert "\n" not in raw
    coverage = _as_dict(_load_json(raw))
    assert tuple(coverage) == COUNTRY_CODES
    index = _as_dict(_load_json(Path("api/countries.json").read_text(encoding="utf-8")))
    assert tuple(_as_strings(index["supportedCountries"])) == COUNTRY_CODES
    for code in COUNTRY_CODES:
        entry = _as_dict(coverage[code])
        assert set(entry) == {"lastUpdated", "verifiedYears", "supportedYears"}
        payload = _as_dict(
            _load_json(
                Path(f"api/holidays/{code.lower()}.json").read_text(encoding="utf-8")
            )
        )
        assert entry["lastUpdated"] == payload["lastUpdated"]
        assert entry["supportedYears"] == payload["supportedYears"]
        supported = _as_list(entry["supportedYears"])
        verified = _as_list(entry["verifiedYears"])
        assert all(year in supported for year in verified)
    # The executable code stays in the last plain <script>.
    last_script = html.rfind("<script")
    assert html[last_script : last_script + len("<script>")] == "<script>"
    assert html.index('id="holiday-coverage"') < last_script


def test_static_head_has_no_stale_counts() -> None:
    html = Path("index.html").read_text(encoding="utf-8")
    head = html[: html.index("</head>")]
    index = _as_dict(_load_json(Path("api/countries.json").read_text(encoding="utf-8")))
    for stale in ("843", str(index["totalHolidays"]), "records"):
        assert stale not in head
    body = html[html.index("<body") :]
    assert "843" not in body
    assert 'href="./api/countries.json"' in body
    assert "https://beomq.github.io/world_holidays/api/holidays/" not in re.sub(
        r"<pre.*?</pre>", "", body, flags=re.DOTALL
    )


def test_load_starts_both_requests_and_reuses_selection() -> None:
    body = """
setNow(2026, 11, 20, 12);
setLocation("?country=US&lang=ko&month=2025-03");
const calendar = new HolidayCalendar();
const done = calendar.init();
const started = urls().slice().sort();
await respond("/api/holidays/us.json", 200, payload("US", [
  row("2025-03-17", "Test Day", "시험일"),
]));
await respond("/api/countries.json", 200, indexPayload());
await done;
const first = {
  country: calendar.selectedCountry,
  lang: calendar.currentLanguage,
  month: text("month-label"),
  list: calendar.getMonthEntries().map((entry) => entry.key),
  url: history.urls[history.urls.length - 1],
  example: text("holiday-response-example").includes('"country": "US"'),
};
await selectCountry("kr");
await respond("/api/holidays/kr.json", 200, payload("KR", [row("2025-03-01", "Kr")]));
await selectCountry("us");
const afterReselect = urls().length;
const language = document.getElementById("language-select");
language.value = "en";
language.dispatch("change");
await flush();
console.log(JSON.stringify({
  started,
  first,
  afterReselect,
  afterLanguage: urls().length,
  country: calendar.selectedCountry,
  url: history.urls[history.urls.length - 1],
  month: text("month-label"),
}));
"""
    assert _run_landing(body) == {
        "started": ["./api/countries.json", "./api/holidays/us.json"],
        "first": {
            "country": "us",
            "lang": "ko",
            "month": "2025년 3월",
            "list": ["2025-03-17"],
            "url": "/index.html?country=US&lang=ko&month=2025-03",
            "example": True,
        },
        "afterReselect": 3,
        "afterLanguage": 3,
        "country": "us",
        "url": "/index.html?country=US&lang=en&month=2025-03",
        "month": "March 2025",
    }


def test_country_flag_tracks_selection_when_index_arrives_late() -> None:
    body = """
setLocation("?country=KR&lang=ko&month=2027-12");
const calendar = new HolidayCalendar();
const done = calendar.init();
const flag = () => text("country-flag");
const initial = flag();
await selectCountry("us");
const beforeIndex = flag();
const index = indexPayload();
index.countries.find(item => item.code === "KR").flag = "🇰🇷";
index.countries.find(item => item.code === "US").flag = "🇺🇸";
index.countries.find(item => item.code === "JP").flag = "not a flag";
await respond("/api/countries.json", 200, index);
const resolved = flag();
await respond("/api/holidays/us.json", 200, payload("US", []));
await respond("/api/holidays/kr.json", 200, payload("KR", []));
await done;
const afterLateResponse = flag();
await selectCountry("kr");
const cached = flag();
await selectCountry("jp");
await failNetwork("/api/holidays/jp.json");
console.log(JSON.stringify([
  initial, beforeIndex, resolved, afterLateResponse, cached, flag(),
]));
"""
    assert _run_landing(body) == ["KR", "US", "🇺🇸", "🇺🇸", "🇰🇷", "JP"]


def test_race_late_response_cannot_override_selection() -> None:
    body = """
setNow(2026, 1, 10, 12);
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, indexPayload());
await selectCountry("jp");
await selectCountry("cn");
await respond("/api/holidays/cn.json", 200,
  payload("CN", [row("2026-02-17", "Spring Festival")]));
await respond("/api/holidays/jp.json", 200,
  payload("JP", [row("2026-02-11", "Foundation Day")]));
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
await done;
const afterLate = {
  country: calendar.selectedCountry,
  dates: calendar.getMonthEntries().map((entry) => entry.key),
  example: text("holiday-response-example").includes('"country": "CN"'),
  total: text("country-total"),
};
// Late answers were still cached: switching back sends nothing new.
const before = urls().length;
await selectCountry("jp");
console.log(JSON.stringify({
  afterLate,
  reuse: urls().length - before,
  jpDates: calendar.getMonthEntries().map((entry) => entry.key),
}));
"""
    assert _run_landing(body) == {
        "afterLate": {
            "country": "cn",
            "dates": ["2026-02-17"],
            "example": True,
            "total": "1",
        },
        "reuse": 0,
        "jpDates": ["2026-02-11"],
    }


def test_retry_recovers_after_404_and_corrupt_json() -> None:
    body = """
setNow(2026, 1, 10, 12);
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, indexPayload());
await respond("/api/holidays/kr.json", 404, {});
await done;
const failed = {
  errorHidden: document.getElementById("calendar-error").hidden,
  total: text("total-holidays-count"),
  remaining: text("remaining-count"),
  emptyHidden: document.getElementById("month-empty").hidden,
};
document.getElementById("retry-button").dispatch("click");
await flush();
await respond("/api/holidays/kr.json", 200, "CORRUPT");
const corruptHidden = document.getElementById("calendar-error").hidden;
document.getElementById("retry-button").dispatch("click");
await flush();
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
console.log(JSON.stringify({
  failed,
  corruptHidden,
  requests: urls().filter((url) => url.endsWith("kr.json")).length,
  recovered: {
    errorHidden: document.getElementById("calendar-error").hidden,
    total: text("total-holidays-count"),
    dates: calendar.getMonthEntries().map((entry) => entry.key),
  },
}));
"""
    assert _run_landing(body) == {
        "failed": {
            "errorHidden": False,
            "total": "—",
            "remaining": "—",
            "emptyHidden": True,
        },
        "corruptHidden": False,
        "requests": 3,
        "recovered": {"errorHidden": True, "total": "1", "dates": ["2026-02-16"]},
    }


def test_invalid_payloads_and_index_failure_are_reported() -> None:
    body = """
setNow(2026, 1, 10, 12);
const calendar = new HolidayCalendar();
const done = calendar.init();
await failNetwork("/api/countries.json");
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
await done;
const indexFailure = {
  indexErrorHidden: document.getElementById("index-error").hidden,
  calendarErrorHidden: document.getElementById("calendar-error").hidden,
  dates: calendar.getMonthEntries().map((entry) => entry.key),
  apiCount: text("api-count-KR"),
};
const invalid = {};
const cases = {
  wrongCountry: payload("KR", [row("2026-02-11", "X")]),
  badDate: payload("US", [row("2026-02-30", "X")]),
  wrongTotal: payload("US", [row("2026-02-11", "X")], { totalHolidays: 5 }),
  notArray: payload("US", [], { holidays: { length: 0 } }),
};
for (const [name, body] of Object.entries(cases)) {
  await selectCountry("us");
  await respond("/api/holidays/us.json", 200, body);
  invalid[name] = {
    errorHidden: document.getElementById("calendar-error").hidden,
    dates: calendar.getMonthEntries().length,
  };
  await selectCountry("kr");
}
document.getElementById("index-retry").dispatch("click");
await flush();
await respond("/api/countries.json", 200, indexPayload());
console.log(JSON.stringify({
  indexFailure,
  invalid,
  indexRecovered: document.getElementById("index-error").hidden,
  apiCount: text("api-count-KR"),
}));
"""
    shown = {"errorHidden": False, "dates": 0}
    assert _run_landing(body) == {
        "indexFailure": {
            "indexErrorHidden": False,
            "calendarErrorHidden": True,
            "dates": ["2026-02-16"],
            "apiCount": "—",
        },
        "invalid": {
            "wrongCountry": shown,
            "badDate": shown,
            "wrongTotal": shown,
            "notArray": shown,
        },
        "indexRecovered": True,
        "apiCount": "1",
    }


def test_injection_and_invalid_selection_fall_back_safely() -> None:
    body = """
setNow(2026, 11, 20, 12);
setLanguages(["fr-FR", "ko-KR", "en"]);
setLocation("?country=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E&lang=xx&month=1999-13");
const calendar = new HolidayCalendar();
const done = calendar.init();
const started = urls().slice().sort();
const hostile = "<img src=x onerror=alert(1)>";
await respond("/api/holidays/kr.json", 200, payload("KR", [
  row("2026-12-25", hostile, hostile, hostile),
]));
await respond("/api/countries.json", 200, indexPayload());
await done;
calendar.showHolidayInfo("2026-12-25");
const traversal = new HolidayCalendar();
setLocation("?country=..%2Fcountries&month=2031-01");
traversal.coverage = calendar.coverage;
const selection = traversal.readSelection(location.search);
console.log(JSON.stringify({
  started,
  country: calendar.selectedCountry,
  lang: calendar.currentLanguage,
  month: [calendar.currentYear, calendar.currentMonth],
  url: history.urls[history.urls.length - 1],
  markup: __innerHTMLWrites.filter((value) => value.includes("<")).length,
  details: text("holiday-details").includes(hostile),
  traversal: selection,
}));
"""
    assert _run_landing(body) == {
        "started": ["./api/countries.json", "./api/holidays/kr.json"],
        "country": "kr",
        "lang": "ko",
        "month": [2026, 11],
        "url": "/index.html?country=KR&lang=ko&month=2026-12",
        "markup": 0,
        "details": True,
        "traversal": {"country": "KR", "language": "ko", "year": 2026, "month": 11},
    }


def test_month_range_is_clamped_and_navigation_disabled() -> None:
    body = """
setNow(2031, 5, 1, 12);
setLocation("?country=JP&lang=en");
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, indexPayload());
await respond("/api/holidays/jp.json", 200, payload("JP", []));
await done;
const clamped = [calendar.currentYear, calendar.currentMonth];
const nextDisabled = document.getElementById("next-month").disabled;
calendar.shiftMonth(1);
const afterNext = [calendar.currentYear, calendar.currentMonth];
setLocation("?month=2024-01");
const early = new HolidayCalendar();
early.coverage = calendar.coverage;
const selection = early.readSelection(location.search);
early.selectedCountry = "jp";
early.currentYear = selection.year;
early.currentMonth = selection.month;
console.log(JSON.stringify({
  clamped,
  nextDisabled,
  afterNext,
  early: [selection.year, selection.month],
  canGoBack: early.canShift(-1),
  canGoForward: early.canShift(1),
}));
"""
    assert _run_landing(body) == {
        "clamped": [2028, 11],
        "nextDisabled": True,
        "afterNext": [2028, 11],
        "early": [2024, 0],
        "canGoBack": False,
        "canGoForward": True,
    }


def test_country_switch_clears_verification_until_retry_succeeds() -> None:
    body = """
setLocation("?country=US&lang=en&month=2028-07");
const node = document.getElementById("holiday-coverage");
const coverage = JSON.parse(node.textContent);
coverage.US.verifiedYears = [2028];
node.textContent = JSON.stringify(coverage);
const us = payload("US", [row("2028-07-04", "Independence Day")]);
const done = new HolidayCalendar().init();
await respond("/api/countries.json", 200, indexPayload());
await respond("/api/holidays/us.json", 200, us);
await done;

const notice = document.getElementById("verification-status");
const view = () => ({
  hidden: notice.hidden, state: notice.getAttribute("data-state"),
  text: notice.textContent, alert: !document.getElementById("calendar-error").hidden,
  busy: document.getElementById("calendar-grid").getAttribute("aria-busy"),
});
const verified = view();
await selectCountry("kr");
const loading = view();
await respond("/api/holidays/kr.json", 200, us);
const failed = view();
document.getElementById("retry-button").dispatch("click");
const retrying = view();
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2028-07-17", "Constitution Day")]));
console.log(JSON.stringify({
  verified, loading, failed, retrying, recovered: view(),
  month: text("month-label"),
  holiday: text("month-holidays").includes("Constitution Day"),
}));
"""
    pending = {
        "hidden": True,
        "state": None,
        "text": "",
        "alert": False,
        "busy": "true",
    }
    assert _run_landing(body, _fixture_coverage()) == {
        "verified": {
            "hidden": False,
            "state": "verified",
            "text": "2028 dates are verified against official notices.",
            "alert": False,
            "busy": "false",
        },
        "loading": pending,
        "failed": {**pending, "alert": True, "busy": "false"},
        "retrying": pending,
        "recovered": {
            "hidden": False,
            "state": "provisional",
            "text": (
                "2028 dates are provisional. "
                "Verification for the full year is incomplete."
            ),
            "alert": False,
            "busy": "false",
        },
        "month": "July 2028",
        "holiday": True,
    }


def test_sixth_week_and_month_list_share_the_same_detail_selection() -> None:
    body = """
setLocation("?country=US&lang=en&month=2026-05");
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, indexPayload());
await respond("/api/holidays/us.json", 200,
  payload("US", [row("2026-05-31", "Month-end event")]));
await done;
const buttons = id => document.getElementById(id)
  .findAll(node => node.tagName === "BUTTON");
const lastDay = buttons("calendar-grid")[0];
const entry = buttons("month-holidays")[0];
const panel = document.getElementById("holiday-info");
lastDay.dispatch("click");
const opened = !panel.hidden && text("holiday-details").includes("Month-end event");
entry.dispatch("click");
const closed = panel.hidden && text("holiday-details") === "";
entry.dispatch("click");
const reopened = !panel.hidden;
document.getElementById("next-month").dispatch("click");
console.log(JSON.stringify({
  opened, closed, reopened, reset: panel.hidden,
  nextMonth: text("month-label"), days: text("month-count"),
}));
"""
    assert _run_landing(body) == {
        "opened": True,
        "closed": True,
        "reopened": True,
        "reset": True,
        "nextMonth": "June 2026",
        "days": "0",
    }


def _holiday_view_from_api(code: str, day: str, language: str) -> dict[str, JsonValue]:
    index = Path("api/countries.json").read_text(encoding="utf-8")
    path = Path(f"api/holidays/{code.lower()}.json")
    body = f"""
setLocation("?country={code}&lang={language}&month={day[:7]}");
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, {index});
await respond("/{path.as_posix()}", 200, {path.read_text(encoding="utf-8")});
await done;
calendar.showHolidayInfo("{day}");
const notice = document.getElementById("verification-status");
console.log(JSON.stringify({{
  hidden: notice.hidden, state: notice.getAttribute("data-state"),
  notice: text("verification-status"),
  detailsHidden: document.getElementById("holiday-info").hidden,
  details: document.getElementById("holiday-details")
    .findAll(node => node.tagName === "DD").map(node => node.textContent),
}}));
"""
    return _as_dict(_run_landing(body))


@pytest.mark.parametrize(
    ("language", "notice", "detail"),
    [
        (
            "en",
            "2027 dates are provisional. Verification for the full year is incomplete.",
            "National Day · National holiday",
        ),
        (
            "ko",
            "2027년 공휴일 일정은 잠정적입니다. 연간 검증이 끝나지 않았습니다.",
            "말레이시아 국경절 · 공휴일 · API 이름: National Day",
        ),
    ],
)
def test_partial_review_marks_the_year_provisional(
    language: str, notice: str, detail: str
) -> None:
    review = _as_dict(
        _load_json(Path("data/reviews/my.json").read_text(encoding="utf-8"))
    )
    year = _as_dict(_as_dict(review["years"])["2027"])
    assert year["status"] == "provisional"
    assert "2027-08-31" in _as_list(year["dates"])
    assert _holiday_view_from_api("MY", "2027-08-31", language) == {
        "hidden": False,
        "state": "provisional",
        "notice": notice,
        "detailsHidden": False,
        "details": [detail],
    }


@pytest.mark.parametrize(
    ("language", "detail"),
    [
        ("en", "Labour Day · National holiday · API name: Labor Day"),
        ("ko", "노동절 · 공휴일 · API 이름: Labor Day"),
    ],
)
def test_canadian_labour_day_distinguishes_api_name(language: str, detail: str) -> None:
    view = _holiday_view_from_api("CA", "2027-09-06", language)
    assert view["detailsHidden"] is False
    assert view["details"] == [detail]


def test_verification_state_requires_matching_summary() -> None:
    body = """
setNow(2026, 1, 10, 12);
setLocation("?country=KR&lang=en&month=2025-03");
const coverage = JSON.parse(document.getElementById("holiday-coverage").textContent);
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, indexPayload());
await respond("/api/holidays/kr.json", 200, payload("KR", [row("2025-03-03", "Sub")]));
await done;
const states = {};
states.unverified = calendar.getVerificationState();
coverage.KR.verifiedYears = [2025];
calendar.coverage = coverage;
states.verified = calendar.getVerificationState();
coverage.KR.lastUpdated = "2020-01-01T00:00:00.000Z";
states.stale = calendar.getVerificationState();
delete coverage.KR;
states.missing = calendar.getVerificationState();
calendar.coverage = null;
states.noSummary = calendar.getVerificationState();
calendar.renderVerification();
const element = document.getElementById("verification-status");
console.log(JSON.stringify({
  states,
  shown: element.getAttribute("data-state"),
  textMentionsVerified: /verified against/i.test(element.textContent),
}));
"""
    assert _run_landing(body, _fixture_coverage()) == {
        "states": {
            "unverified": "provisional",
            "verified": "verified",
            "stale": "stale",
            "missing": "stale",
            "noSummary": "stale",
        },
        "shown": "stale",
        "textMentionsVerified": False,
    }


@pytest.mark.parametrize(
    "change",
    [
        "delete summary.supportedYears",
        "summary.supportedYears = [2024, 2025, 2027, 2028]",
        "summary.supportedYears = [2027, 2028]",
        "summary.supportedYears = [2024, 2025]; summary.verifiedYears = [2025]",
        "summary.supportedYears.pop()",
        "summary.supportedYears.push('2029')",
        "summary.verifiedYears.push(2029)",
        "summary.verifiedYears.push(2026)",
        "summary.verifiedYears.push('2025')",
        "delete summary.verifiedYears",
        "delete data.supportedYears",
        "data.supportedYears.pop()",
        "data.supportedYears = [2024, 2025]",
        "data.supportedYears = ['2026']",
        "data.lastUpdated = summary.lastUpdated = '0'",
        "data.lastUpdated = summary.lastUpdated = '2026-02-30T00:00:00.000Z'",
    ],
)
def test_inconsistent_metadata_keeps_calendar_but_shows_stale(change: str) -> None:
    body = f"""
setNow(2025, 0, 1, 12);
setLocation("?country=US&lang=en&month=2026-07");
const node = document.getElementById("holiday-coverage");
const coverage = JSON.parse(node.textContent);
const summary = coverage.US;
summary.verifiedYears = [2026];
const data = payload("US", [row("2026-07-04", "Independence Day")]);
{change};
node.textContent = JSON.stringify(coverage);
const done = new HolidayCalendar().init();
await respond("/api/countries.json", 200, indexPayload());
await respond("/api/holidays/us.json", 200, data);
await done;
const status = document.getElementById("verification-status");
console.log(JSON.stringify({{
  state: status.getAttribute("data-state"),
  hidden: status.hidden,
  holiday: text("month-holidays").includes("Independence Day"),
  month: text("month-label"),
}}));
"""
    assert _run_landing(body, _fixture_coverage()) == {
        "state": "stale",
        "hidden": False,
        "holiday": True,
        "month": "July 2026",
    }


def test_partial_coverage_cannot_change_country_selection() -> None:
    body = """
const calendar = new HolidayCalendar();
setLocation("?country=US&lang=en&month=2026-07");
const done = calendar.init();
await respond("/api/holidays/us.json", 200, payload("US", [
  row("2026-07-04", "US holiday"),
]));
await respond("/api/countries.json", 200, indexPayload());
await done;
const selected = (country) => calendar.readSelection("?country=" + country).country;
console.log(JSON.stringify({
  country: document.getElementById("country-select").value,
  holiday: text("month-holidays").includes("US holiday"),
  codes: indexPayload().supportedCountries.map(selected),
  unknown: selected("ZZ"),
  index: text("api-count-all"),
}));
"""
    assert _run_landing(body, '{"KR": {}, "ZZ": {}}') == {
        "country": "us",
        "holiday": True,
        "codes": list(COUNTRY_CODES),
        "unknown": "KR",
        "index": "10",
    }


@pytest.mark.parametrize(
    "change",
    [
        "index.totalHolidays++",
        "index.countries[0].totalHolidays = -1; index.totalHolidays -= 2",
        "index.countries[0].totalHolidays = index.totalHolidays = 2 ** 60",
        "index.countries[0].code = 'US'",
        "index.countries.pop(); index.totalHolidays--",
        "index.supportedCountries[0] = 'US'",
        "index.supportedCountries[0] = 'ZZ'",
        "index.supportedCountries = null",
        "index.totalCountries--",
        "index.supportedYears = []",
        "index.supportedYears = ['2026']",
        "index.supportedYears = [2026, 2026]",
        "index.supportedYears = [2026, 2025]",
        "index.supportedYears = [2024, 2026]",
        "index.supportedYears = [1899]",
        "index.supportedYears = [2201]",
    ],
)
def test_invalid_index_success_requires_independent_retry(change: str) -> None:
    body = f"""
setLocation("?country=US&lang=en&month=2026-07");
const done = new HolidayCalendar().init();
const index = indexPayload();
{change};
await respond("/api/holidays/us.json", 200, payload("US", [row("2026-07-04", "US")]));
await respond("/api/countries.json", 200, index);
await done;
const view = () => [
  document.getElementById("index-error").hidden, text("api-count-all"),
  text("api-count-US"), text("country-total"), text("month-holidays").includes("US")
];
const failed = view();
const summary = text("data-summary");
document.getElementById("index-retry").dispatch("click");
const legacy = indexPayload();
delete legacy.totalCountries;
delete legacy.supportedCountries;
await respond("/api/countries.json", 200, legacy);
console.log(JSON.stringify({{ failed, summary, recovered: view(), requests: urls() }}));
"""
    assert _run_landing(body) == {
        "failed": [False, "—", "—", "1", True],
        "summary": "",
        "recovered": [True, "10", "1", "1", True],
        "requests": [
            "./api/countries.json",
            "./api/holidays/us.json",
            "./api/countries.json",
        ],
    }


def test_retry_after_request_timeout() -> None:
    body = """
setNow(2026, 1, 10, 12);
// Captured timers: the abort fires on demand, no real waiting.
const timers = [];
const cleared = new Set();
globalThis.setTimeout = (callback, ms) => {
  timers.push({ callback, ms });
  return timers.length;
};
globalThis.clearTimeout = (id) => { cleared.add(id); };
const calendar = new HolidayCalendar();
const done = calendar.init();
await respond("/api/countries.json", 200, indexPayload());
const pendingTimers = timers
  .map((timer, index) => ({ ...timer, id: index + 1 }))
  .filter((timer) => !cleared.has(timer.id));
if (pendingTimers.length !== 1) throw new Error(`timers: ${pendingTimers.length}`);
const delay = pendingTimers[0].ms;
pendingTimers[0].callback();
await flush();
await done;
const timedOut = {
  delay,
  errorHidden: document.getElementById("calendar-error").hidden,
  total: text("total-holidays-count"),
  busy: document.getElementById("calendar-grid").getAttribute("aria-busy"),
};
document.getElementById("retry-button").dispatch("click");
await flush();
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
console.log(JSON.stringify({
  timedOut,
  recovered: document.getElementById("calendar-error").hidden,
  requests: urls().filter((url) => url.endsWith("kr.json")).length,
}));
"""
    assert _run_landing(body) == {
        "timedOut": {
            "delay": 15000,
            "errorHidden": False,
            "total": "—",
            "busy": "false",
        },
        "recovered": True,
        "requests": 2,
    }


COPY_BODY = r"""
const timers = [];
globalThis.setTimeout = (callback, ms) => {
  timers.push({ callback, ms });
  return timers.length;
};
globalThis.clearTimeout = () => {};
const selected = [];
let cleared = 0;
globalThis.getSelection = () => ({
  removeAllRanges() { cleared += 1; },
  addRange(range) { selected.push(range.node.id); },
});
document.createRange = () => ({
  selectNodeContents(node) { this.node = node; },
});
const written = [];
const clipboards = {
  ok: { writeText: async (value) => { written.push(value); } },
  refused: {
    writeText: async () => {
      throw new DOMException("Write permission denied.", "NotAllowedError");
    },
  },
  missing: undefined,
};
const results = {};
for (const [mode, clipboard] of Object.entries(clipboards)) {
  Object.defineProperty(globalThis, "navigator", {
    value: { languages: ["ko-KR"], language: "ko-KR", clipboard },
    configurable: true,
  });
  const calendar = new HolidayCalendar();
  calendar.currentLanguage = mode === "ok" ? "en" : "ko";
  const command = document.getElementById(`command-${mode}`);
  command.textContent = "  flutter pub add world_holidays\n";
  const button = document.getElementById(`copy-${mode}`);
  button.textContent = calendar.t().copy;
  button.dataset.copyTarget = `command-${mode}`;
  button.dataset.copyHint = `hint-${mode}`;
  const hint = document.getElementById(`hint-${mode}`);
  hint.hidden = true;
  const outcome = await calendar.copyCommand(button);
  const timer = timers[timers.length - 1];
  const during = {
    outcome,
    label: button.textContent,
    state: button.dataset.state,
    hintHidden: hint.hidden,
    hint: hint.textContent,
    status: text("copy-status"),
    delay: timer.ms,
  };
  timer.callback();
  results[mode] = {
    during,
    reset: { label: button.textContent, state: button.dataset.state ?? null },
  };
}
const empty = new HolidayCalendar();
const blank = document.getElementById("copy-blank");
blank.dataset.copyTarget = "command-blank";
document.getElementById("command-blank").textContent = "   ";
results.empty = await empty.copyCommand(blank);
console.log(JSON.stringify({ results, written, selected, cleared }));
"""


def test_copy_command_uses_clipboard_or_manual_fallback() -> None:
    manual_ko = (
        "이 환경에서는 자동 복사가 막혀 있습니다. "
        "명령어를 선택해 두었으니 Ctrl+C(Mac은 ⌘C)를 누르세요."
    )
    manual = {
        "outcome": "manual",
        "label": "복사",
        "state": "manual",
        "hintHidden": False,
        "hint": manual_ko,
        "status": manual_ko,
        "delay": 2000,
    }
    assert _run_landing(COPY_BODY) == {
        "results": {
            "ok": {
                "during": {
                    "outcome": "copied",
                    "label": "Copied",
                    "state": "copied",
                    "hintHidden": True,
                    "hint": "",
                    "status": "Command copied to the clipboard.",
                    "delay": 2000,
                },
                "reset": {"label": "Copy", "state": None},
            },
            "refused": {
                "during": manual,
                "reset": {"label": "복사", "state": None},
            },
            "missing": {
                "during": manual,
                "reset": {"label": "복사", "state": None},
            },
            "empty": "empty",
        },
        "written": ["flutter pub add world_holidays"],
        "selected": ["command-refused", "command-missing"],
        "cleared": 2,
    }


I18N_KEY_PATTERN = re.compile(r'data-i18n="([A-Za-z]+)"')
COPY_TARGET_PATTERN = re.compile(r'data-copy-target="([a-z-]+)"')


def test_translations_cover_page_and_hero_is_concise() -> None:
    html = Path("index.html").read_text(encoding="utf-8")
    body = """
const calendar = new HolidayCalendar();
const describe = (table) => Object.fromEntries(
  Object.entries(table).map(([key, value]) => [key, typeof value])
);
console.log(JSON.stringify({
  en: describe(calendar.translations.en),
  ko: describe(calendar.translations.ko),
  koText: Object.values(calendar.translations.ko)
    .filter((value) => typeof value === "string"),
  title: [calendar.translations.en.title, calendar.translations.ko.title],
  lead: [
    calendar.translations.en.headerDescription,
    calendar.translations.ko.headerDescription,
  ],
}));
"""
    result = _as_dict(_run_with_dom(body))
    english = _as_dict(result["en"])
    assert english == result["ko"]
    keys: list[str] = I18N_KEY_PATTERN.findall(html)
    for key in set(keys):
        assert english.get(key) == "string", key
    assert result["title"] == ["World holiday calendar", "세계 공휴일 달력"]
    for lead in _as_strings(result["lead"]):
        for name in ("Vietnam", "Malaysia", "Brazil", "베트남", "말레이시아"):
            assert name not in lead
    korean = _as_strings(result["koText"])
    for confusing in ("Flutter 설치", "레코드"):
        assert all(confusing not in value for value in korean)
    intro = html[html.index('<div class="wrap intro">') : html.index("</header>")]
    assert "Vietnam" not in intro
    targets: list[str] = COPY_TARGET_PATTERN.findall(html)
    assert targets == ["hero-install-command", "hero-json-command", "install-command"]
    for target in targets:
        assert html.count(f'id="{target}"') == 1
    assert '<code id="install-command">flutter pub add world_holidays</code>' in html
    assert (
        'id="hero-install-command" data-prompt="$">flutter pub add world_holidays<'
        in html
    )


# Browsers blur a focused control when an ancestor becomes hidden; the fake
# DOM does not, so this helper models it for the index alert.
HIDE_BLURS = r"""
document.body = document.createElement("body");
const activeId = () => document.activeElement?.id ?? document.activeElement?.tagName;
const indexError = document.getElementById("index-error");
const indexRetry = document.getElementById("index-retry");
let indexHidden = false;
Object.defineProperty(indexError, "hidden", {
  get() { return indexHidden; },
  set(value) {
    indexHidden = Boolean(value);
    if (indexHidden && document.activeElement === indexRetry) {
      document.activeElement = document.body;
    }
  },
});
"""


def test_index_retry_keeps_keyboard_focus() -> None:
    body = f"""
{HIDE_BLURS}
setNow(2026, 1, 10, 12);
const calendar = new HolidayCalendar();
const done = calendar.init();
await failNetwork("/api/countries.json");
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
await done;
const retryWith = async (status) => {{
  indexRetry.focus();
  indexRetry.dispatch("click");
  await flush();
  const loading = {{ active: activeId(), hidden: indexError.hidden }};
  await respond("/api/countries.json", status,
    status === 200 ? indexPayload() : {{}});
  return {{ loading, settled: {{ active: activeId(), hidden: indexError.hidden }} }};
}};
const failedRetry = await retryWith(500);
const recovered = await retryWith(200);
console.log(JSON.stringify({{
  failedRetry,
  recovered,
  apiCount: text("api-count-KR"),
}}));
"""
    assert _run_landing(body) == {
        "failedRetry": {
            "loading": {"active": "api-title", "hidden": True},
            "settled": {"active": "api-title", "hidden": False},
        },
        "recovered": {
            "loading": {"active": "api-title", "hidden": True},
            "settled": {"active": "api-title", "hidden": True},
        },
        "apiCount": "1",
    }


def test_index_retry_does_not_steal_focus() -> None:
    body = f"""
{HIDE_BLURS}
setNow(2026, 1, 10, 12);
const calendar = new HolidayCalendar();
const done = calendar.init();
await failNetwork("/api/countries.json");
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
await done;
// A pointer click that does not focus the button (Safari) while the
// month heading holds focus.
const monthLabel = document.getElementById("month-label");
monthLabel.focus();
indexRetry.dispatch("click");
await flush();
const pointerLoading = activeId();
await respond("/api/countries.json", 500, {{}});
const pointerFailed = activeId();
// Keyboard retry, then the user moves on before the index arrives.
indexRetry.focus();
indexRetry.dispatch("click");
await flush();
document.getElementById("next-month").focus();
await respond("/api/countries.json", 200, indexPayload());
console.log(JSON.stringify({{
  pointerLoading,
  pointerFailed,
  movedOn: activeId(),
  hidden: indexError.hidden,
}}));
"""
    assert _run_landing(body) == {
        "pointerLoading": "month-label",
        "pointerFailed": "month-label",
        "movedOn": "next-month",
        "hidden": True,
    }


def test_language_change_keeps_copied_label_and_local_names() -> None:
    body = r"""
setNow(2026, 1, 10, 12);
setLanguages(["ko-KR"]);
Object.defineProperty(globalThis, "navigator", {
  value: {
    languages: ["ko-KR"],
    language: "ko-KR",
    clipboard: { writeText: async () => {} },
  },
  configurable: true,
});
globalThis.setTimeout = () => 1;
globalThis.clearTimeout = () => {};
const button = document.getElementById("copy-install");
button.dataset.i18n = "copy";
button.dataset.copyTarget = "install-command";
const command = document.getElementById("install-command");
command.textContent = "flutter pub add world_holidays";
const options = ["kr", "us", "tw"].map((value) => {
  const option = document.createElement("option");
  option.value = value;
  option.textContent = "English";
  return option;
});
document.getElementById("country-select").options = options;
const cell = document.createElement("td");
cell.dataset.countryName = "JP";
cell.textContent = "Japan";
document.querySelectorAll = (selector) => {
  if (selector === "[data-i18n]") return [button];
  if (selector === "[data-country-name]") return [cell];
  return [];
};
const calendar = new HolidayCalendar();
const done = calendar.init();
await failNetwork("/api/countries.json");
await respond("/api/holidays/kr.json", 200,
  payload("KR", [row("2026-02-16", "Seollal")]));
await done;
const names = () => [...options.map((option) => option.textContent), cell.textContent];
const koWithoutIndex = names();
await calendar.copyCommand(button);
const language = document.getElementById("language-select");
language.value = "en";
language.dispatch("change");
const copiedEn = { label: button.textContent, state: button.dataset.state };
const enWithoutIndex = names();
language.value = "ko";
language.dispatch("change");
const copiedKo = button.textContent;
delete button.dataset.state;
language.value = "en";
language.dispatch("change");
const reset = button.textContent;
language.value = "ko";
language.dispatch("change");
document.getElementById("index-retry").dispatch("click");
await flush();
await respond("/api/countries.json", 200, indexPayload());
console.log(JSON.stringify({
  koWithoutIndex,
  enWithoutIndex,
  copiedEn,
  copiedKo,
  reset,
  koWithIndex: names(),
}));
"""
    assert _run_landing(body) == {
        "koWithoutIndex": ["대한민국", "미국", "대만", "일본"],
        "enWithoutIndex": ["South Korea", "United States", "Taiwan", "Japan"],
        "copiedEn": {"label": "Copied", "state": "copied"},
        "copiedKo": "복사됨",
        "reset": "Copy",
        "koWithIndex": ["이름 KR", "이름 US", "이름 TW", "이름 JP"],
    }


def test_markup_has_no_blank_runs_and_nav_targets_are_sized() -> None:
    html = Path("index.html").read_text(encoding="utf-8")
    assert "\n\n\n" not in html
    brand = html[html.index("      .brand {") : html.index("      .brand picture {")]
    assert "min-height: 2.75rem;" in brand
    start = html.index("      .topnav a {")
    nav_link = html[start : html.index("      .topnav a:hover")]
    assert "min-height: 2.75rem;" in nav_link
    assert "min-width: 2.75rem;" in nav_link
