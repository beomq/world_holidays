# Holiday data changes for 2024–2028 by country and date

The reviewed files in `api/holidays/` differ from commit `6fccab4` on
**553 distinct country/date pairs**, including edits to descriptions alone.
A date counts once per country even if several records or fields changed.

The [coverage rules](README.md#which-days-count) include nationwide or federal
holidays, their official substitute days and every day in a declared holiday
block. They exclude optional days, state-only holidays, make-up working days
and ordinary weekends next to a block.

## How to read the tables

- **Added** and **Removed** mean a date gained or lost records. **Renamed**
  means it both gained and lost records, including splits and name swaps.
  Each record is identified by `date` and `name`.
- **Type** covers reclassification and any accompanying description edits.
  **Label** covers edits to `description` alone. Both keep the same identity.
  A date can appear in multiple rows when different records changed.
- Each **Korean labels** count covers records kept in 2027–2028 where Korean
  replaced English in `description.ko`. See [holiday-names.json](holiday-names.json)
  and [overrides.json](overrides.json).
  If the English description also changed, its date appears under **Label**.
- Ranges include both endpoints. Each country's review lists sources checked
  on 2026-12-20 and the years they cover. **Provisional** years may change.
  The Source column documents the event or rule. Display wording and spacing
  follow the project's labels.

## KR: South Korea

Review: [reviews/kr.json](reviews/kr.json). 2024–2027 verified, 2028
provisional.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Added | 2024-10-01 | Armed Forces Day, temporary public holiday designated by the Cabinet on 2024-09-03. The 2024 gazette table lists 18 days, so the year now has 19. | [MPM 2024-09-03](https://www.mpm.go.kr/mpm/comm/newsPress/newsPressRelease/?boardId=bbs_0000000000000029&mode=view&cntId=3940) |
| Added | 2025-03-03 | Substitute holiday for Independence Movement Day (Saturday 1 March), listed in the 2025 gazette table. | [Gazette, 2025 calendar](https://gwanbo.go.kr/ezpdf/customLayout.jsp?contentId=I0000000000000001718691575469000&tocId=I0000000000000001718610362021000) |
| Added | 2025-06-03 | 21st presidential election day, a temporary public holiday. With the 27 January temporary holiday the year has 19 records (gazette 17 + 2). | [korea.kr 2025-04-08](https://m.korea.kr/news/policyNewsView.do?newsId=148941443) |
| Label | 2025-05-06 | The substitute day is described as covering both Buddha's Birthday and Children's Day, which both fell on Monday 5 May. | [Gazette, 2025 calendar](https://gwanbo.go.kr/ezpdf/customLayout.jsp?contentId=I0000000000000001718691575469000&tocId=I0000000000000001718610362021000) |
| Label | 2026-03-02, 2026-05-25, 2026-08-17, 2026-10-05 | Substitute holidays were described as the original holiday; they now say "Substitute Holiday". | [2026 calendar](https://www.korea.kr/briefing/pressReleaseView.do?newsId=156738544) |
| Label | 2026-06-03 | Local election day described as the 9th nationwide local elections. | [2026 calendar](https://www.korea.kr/briefing/pressReleaseView.do?newsId=156738544) |
| Label | 2027-01-01, 2028-01-01 | 신정연휴 becomes 신정 because New Year's Day is a single holiday. The 2028 calendar is provisional. | [2027 calendar](https://m.korea.kr/briefing/pressReleaseView.do?newsId=156768474), [Public holiday regulation, Art. 2](https://www.law.go.kr/%EB%B2%95%EB%A0%B9/%EA%B4%80%EA%B3%B5%EC%84%9C%EC%9D%98%EA%B3%B5%ED%9C%B4%EC%9D%BC%EC%97%90%EA%B4%80%ED%95%9C%EA%B7%9C%EC%A0%95) |
| Label | 2027-05-13, 2028-05-02 | 부처님오신날 becomes 부처님 오신 날 to match the spacing used for Buddha's Birthday in earlier years. The 2028 date is provisional. | [2027 calendar](https://m.korea.kr/briefing/pressReleaseView.do?newsId=156768474), [KASI 2028 calendar](https://astro.kasi.re.kr/life/post/calendarData?year=2028) |
| Label | 2028-04-12 | The Korean description now identifies the 23rd National Assembly election as 제23대 국회의원 선거일. Article 34 sets the date rule for this provisional year. | [Public Official Election Act, Art. 34](https://www.law.go.kr/%EB%B2%95%EB%A0%B9/%EA%B3%B5%EC%A7%81%EC%84%A0%EA%B1%B0%EB%B2%95) |

Not changed: 2024-09-19 and 2025-01-31 stay absent (no substitute day and not
designated). KR records already used Korean labels, so there are no label
fills.

## JP: Japan

Review: [reviews/jp.json](reviews/jp.json). 2024–2027 verified, 2028
provisional (the 2028 equinoxes are announced in February 2027).

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Added | 2024-08-11 | Mountain Day on its actual date, a Sunday. The substitute holiday on 2024-08-12 was already present; both are kept. | [Cabinet Office CSV](https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv) |

- **Korean labels:** all 33 records kept in 2027–2028.

## TW: Taiwan

Review: [reviews/tw.json](reviews/tw.json). 2024–2027 verified against the
DGPA office calendars (113–116), 2028 provisional (the review did not verify
the 117 calendar as of 2026-12-20). A weekend counts only when the calendar
gives it a holiday name. Blank weekends are ordinary rest days.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Removed | 2024-04-06, 2024-04-07 | Ordinary weekend after the 4–5 April holidays, with no holiday name in the calendar. | [DGPA 113](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv) |
| Removed | 2024-05-01, 2025-05-01 | Labor Day (private sector only, type `REGIONAL`). Before the 2025-05-28 statute it was a day off for workers under the Labor Standards Act only, not a government day off. | [DGPA 113](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv), [DGPA 114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv) |
| Removed | 2025-02-01, 2025-02-02 | Ordinary weekend after the 27–31 January Lunar New Year days. | [DGPA 114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv) |
| Added | 2025-09-28 | Teachers' Day on its actual date (Sunday), a day off under the 2025 statute. The substitute on 2025-09-29 is kept. | [Holiday statute](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=D0020095), [DGPA 114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv) |
| Added | 2025-10-25 | Taiwan Retrocession and Guningtou Victory Memorial Day on its actual date (Saturday), new under the 2025 statute. The substitute on 2025-10-24 is kept. | [Holiday statute](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=D0020095), [DGPA 114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv) |
| Removed | 2026-02-14, 2026-02-21, 2026-02-22 | Ordinary Saturday before the day before Lunar New Year's Eve, and the ordinary weekend after the 20 February substitute day. | [DGPA 115](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv) |
| Added | 2026-02-28, 2026-04-04, 2026-10-10, 2026-10-25 | Actual dates on weekends: Peace Memorial Day (Saturday), Children's Day (Saturday), National Day (Saturday), Retrocession Day (Sunday). Their substitutes on 2026-02-27, 2026-04-03, 2026-10-09 and 2026-10-26 were already present and are kept. | [DGPA 115](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv) |
| Renamed | 2027-02-04, 2028-01-24 | "Chinese New Year's Eve" becomes "Day before Chinese New Year's Eve" (小年夜). The eve itself is on 2027-02-05 and 2028-01-25 and keeps its name. 2028 is provisional. | [DGPA 116](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202607/f538b1ff-ba60-4c63-9477-10db8e6612d1.csv&nfix=&name=116.csv), [Holiday statute](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=D0020095) |
| Label | 2024-01-01, 2025-01-01, 2026-01-01 | English description names the Founding Day of the Republic of China. | DGPA [113](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv), [114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv), [115](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv) |
| Label | 2024-02-08, 2025-01-27, 2026-02-15 | "Lunar New Year Holiday" described as the day before Lunar New Year's Eve. | DGPA [113](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv), [114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv), [115](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv) |
| Label | 2024-02-13, 2024-02-14, 2024-04-05, 2025-04-03, 2025-05-30, 2025-09-29, 2025-10-24, 2026-02-20, 2026-04-06, 2026-10-26 | Substitute days described as "(Observed)" for the holiday they replace. | DGPA [113](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv), [114](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv), [115](https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv) |
| Label | 2026-09-28 | Teachers' Day described as Confucius' Birthday. | [Holiday statute](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=D0020095) |

- **Korean labels:** all 39 records kept in 2027–2028.

## CN: China

Review: [reviews/cn.json](reviews/cn.json). 2024–2027 verified against each
year's State Council 放假调休 notice, 2028 provisional (statutory days of
[State Council Decree 795](https://www.gov.cn/zhengce/content/202411/content_6986380.htm)
only). Several baseline blocks sat on the wrong lunar dates; they are listed
as a removal of the old days and an addition of the official block.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Removed | 2024-01-28 to 2024-02-04 | Spring Festival block on wrong dates (2024-02-04 was a make-up working day). | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Added | 2024-02-10 to 2024-02-17 | Official Spring Festival block; 2024-02-10 is New Year's Day of the lunar calendar. 2024-02-09 (除夕) stays out: it became statutory only in 2025. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Renamed | 2024-04-04, 2024-04-05 | Names swapped: Qingming falls on 4 April in 2024, so "Qing Ming Jie" is 04-04 and "Qing Ming Jie holiday" is 04-05 (block 4–6 April). | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Added | 2024-05-04 | Missing day of the 1–5 May Labour Day block. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Removed | 2024-05-31 to 2024-06-02 | Dragon Boat Festival on wrong dates. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Added | 2024-06-10 | Dragon Boat Festival, the only notified day off. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Added | 2024-09-15 to 2024-09-17 | Mid-Autumn Festival block; the festival is on 2024-09-17. The baseline had no 2024 Mid-Autumn days. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Renamed | 2024-10-06 | "National Day Golden Week Holiday / Mid-Autumn Festival" becomes "National Day Golden Week Holiday": Mid-Autumn 2024 is 17 September, not inside the National Day block. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Removed | 2024-10-08 | The National Day block ends on 7 October. | [国办发明电〔2023〕7号](https://www.gov.cn/zhengce/content/202310/content_6911527.htm) |
| Label | 2024-10-02 to 2024-10-05, 2024-10-07 | Korean label 국경절 황금주간 연휴 shortened to 국경절 연휴. | [Review](reviews/cn.json) |
| Removed | 2025-01-25 to 2025-01-27 | Not in the 28 January–4 February block; 2025-01-26 was a make-up working day. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Renamed | 2025-01-28, 2025-01-29 | Block days now named for their events: Spring Festival Eve (除夕, statutory from 2025) and Chinese New Year. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html), [Decree 795](https://www.gov.cn/zhengce/content/202411/content_6986380.htm) |
| Label | 2025-01-30 to 2025-02-02 | Korean label 춘절 황금주간 연휴 shortened to 춘절 연휴. | [Review](reviews/cn.json) |
| Added | 2025-02-03, 2025-02-04 | Last two days of the Spring Festival block. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Added | 2025-04-04 | Qingming (Qing Ming Jie) on its actual date. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Renamed | 2025-04-05 | "Qing Ming Jie" becomes "Qing Ming Jie holiday", a block day. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Added | 2025-05-04 | Missing day of the 1–5 May Labour Day block. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Removed | 2025-05-19 to 2025-05-21 | Dragon Boat Festival on wrong dates. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Added | 2025-05-31 to 2025-06-02 | Official Dragon Boat Festival block. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Removed | 2025-09-25 to 2025-09-27 | Mid-Autumn 2025 falls on 6 October, inside the National Day block. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Added | 2025-10-06 | Mid-Autumn Festival as a second record beside the National Day block record on the same date: two official events, two records. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Label | 2025-10-02 to 2025-10-06 | Korean label 국경절 황금주간 연휴 shortened to 국경절 연휴. | [Review](reviews/cn.json) |
| Added | 2025-10-07, 2025-10-08 | The merged National Day and Mid-Autumn block runs 1–8 October. | [国办发明电〔2024〕12号](https://www.gov.cn/gongbao/2024/issue_11726/202411/content_6989767.html) |
| Added | 2026-01-02, 2026-01-03 | New Year block 1–3 January. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Removed | 2026-01-09 to 2026-01-17 | Spring Festival block a lunar month early. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Added | 2026-02-15 to 2026-02-23 | Official Spring Festival block; Eve 2026-02-16, Chinese New Year 2026-02-17. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Renamed | 2026-04-04, 2026-04-05 | Names swapped: Qingming falls on 5 April in 2026, so 04-04 is the block day and 04-05 is Qing Ming Jie. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Removed | 2026-05-10 to 2026-05-12 | Dragon Boat Festival on wrong dates. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Added | 2026-06-19 to 2026-06-21 | Official Dragon Boat Festival block. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Removed | 2026-09-15 to 2026-09-17 | Mid-Autumn Festival on wrong dates. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Added | 2026-09-25 to 2026-09-27 | Official Mid-Autumn Festival block. | [国办发明电〔2025〕7号](https://www.gov.cn/gongbao/2025/issue_12406/202511/content_7048922.html) |
| Label | 2026-10-02 to 2026-10-07 | Korean label 국경절 황금주간 연휴 shortened to 국경절 연휴. | [Review](reviews/cn.json) |
| Added | 2027-01-02, 2027-01-03, 2027-02-11 to 2027-02-13, 2027-04-03, 2027-04-04, 2027-05-05, 2027-10-06, 2027-10-07 | Block days missing from the calculated year: New Year 1–3 January, Spring Festival 5–13 February, Qingming 3–5 April, Labour Day 1–5 May, National Day 1–7 October. | [国办发明电〔2026〕10号](https://www.gov.cn/zhengce/content/202611/content_7085101.htm) |
| Removed | 2028-01-03, 2028-05-29, 2028-10-04 | Provisional. Calculated substitutes for New Year (Saturday), Dragon Boat Festival (Sunday) and National Day (starts on Sunday). Decree 795 Art.6 requires a weekday substitute, but the annual notice picks the day and the review has no confirmed notice for 2028. | [Decree 795](https://www.gov.cn/zhengce/content/202411/content_6986380.htm) |

- **Korean labels:** all 31 records kept in 2027–2028.
- 2028-10-03 stays one record named "Mid-Autumn Festival; National Day"
  (provisional). Only its Korean label changed.

## VN: Vietnam

Review: [reviews/vn.json](reviews/vn.json). 2024–2027 verified, 2028
provisional. Days swapped for civil servants only and the weekly rest days
next to a holiday are not nationwide holidays.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Label | 2024-01-01, 2025-01-01, 2026-01-01 | Korean label 국제 신정 shortened to 신정. | [Review](reviews/vn.json) |
| Removed | 2024-04-29 | Day swapped for civil servants and public employees only, worked back on Saturday 4 May. | [Government portal](https://xaydungchinhsach.chinhphu.vn/lich-nghi-le-chien-thang-30-4-va-quoc-te-lao-dong-1-5-2024-119240412195459548.htm) |
| Removed | 2024-08-31, 2024-09-01 | Weekly rest days next to the 2–3 September National Day holiday. | [Ha Tinh portal](https://hatinh.gov.vn/vi/bai-viet/thong-bao-lich-nghi-le-quoc-khanh-29-nam-2024) |
| Removed | 2025-01-25, 2025-01-26, 2025-02-01, 2025-02-02 | Weekly rest days around the five Tet days of 27–31 January. | [Government portal](https://xaydungchinhsach.chinhphu.vn/lich-nghi-tet-nguyen-dan-at-ty-2025-119241127052424956.htm) |
| Removed | 2025-04-26, 2025-05-02 | Civil-servant swap: 2 May off, worked back on Saturday 26 April (the record named "Working Day for May 2", type `OBSERVANCE`, is removed too). | [Government portal](https://xaydungchinhsach.chinhphu.vn/lich-nghi-tet-nguyen-dan-at-ty-2025-119241127052424956.htm) |
| Removed | 2026-02-21 | Weekly rest day after the five Tet days of 16–20 February. | [Ministry of Home Affairs](https://moha.gov.vn/tin-tuc/bo-noi-vu-thong-bao-ve-viec-nghi-tet-am-lich-nghi----oid57695) |
| Added | 2026-04-27 | Substitute day (nghỉ bù) for the Hung Kings Festival on Sunday 26 April. | [Government portal](https://xaydungchinhsach.chinhphu.vn/lich-nghi-le-gio-to-hung-vuong-30-4-1-5-quoc-khanh-2-9-nam-2026-119260222115822151.htm) |
| Added | 2026-09-01 | Second National Day holiday: 1–2 September are the statutory days in 2026. | [Ministry of Home Affairs](https://moha.gov.vn/tin-tuc/bo-noi-vu-thong-bao-ve-viec-nghi-tet-am-lich-nghi----oid57695) |
| Added | 2026-11-24 | Vietnam Culture Day, a paid public holiday from 2026 under Resolution 28/2026/QH16 Art.2, in force 2026-07-01. 2025-11-24 stays out: not retroactive. | [Resolution 28/2026/QH16](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/4/nq28phattrienvanhoa.pdf) |
| Renamed | 2027-02-04 | "29 of Lunar New Year" becomes "Tet Holiday". The 4–10 February break starts on the 28th of the last lunar month and includes five Tet days plus two substitute days. | [Notice 11483/TB-BNV report](https://xaydungchinhsach.chinhphu.vn/de-xuat-2-phuong-an-nghi-tet-nguyen-dan-2027-tet-dinh-mui-11926080513033257.htm), [Lai Châu government repost](https://laichau.gov.vn/tin-tuc-su-kien/chuyen-de/tin-trong-nuoc/lich-nghi-tet-nguyen-dan-dinh-mui-nghi-le-quoc-khanh-20272.html) |
| Added | 2027-05-02 | Sunday inside the declared four-day break of 30 April–3 May. | [2027 schedule](https://xaydungchinhsach.chinhphu.vn/lich-nghi-tet-nghi-le-2027-119261115134738791.htm) |
| Added | 2027-07-27, 2027-11-24 | Fatherland Gratitude Day (War Invalids and Martyrs Day) and Vietnam Culture Day, added to Labour Code Art.112(1) by Law 52/2026/QH16 Art.1(8), in force 2027-03-01 (Art.6(1)). 2026-07-27 stays out: not retroactive. | [Law 52/2026/QH16](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/luatso52suadoibosungmotsodieucuablld_luat.signed.pdf) |
| Removed | 2028-01-24, 2028-01-28, 2028-01-29 | Provisional. Each is a Tet day under only some of the lawful placements of the five Tet days around 26 January; only 25–27 January are common to all. The review has no confirmed Tet notice for 2028. | [Labour Code list](https://xaydungchinhsach.chinhphu.vn/lich-nghi-le-gio-to-hung-vuong-30-4-1-5-quoc-khanh-2-9-nam-2026-119260222115822151.htm), [HKO 2028 calendar](https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T2028c.txt) |
| Removed | 2028-09-01 | Provisional. The additional National Day holiday is 1 or 3 September at the employer's choice, so neither is a nationwide date. | [Labour Code list](https://xaydungchinhsach.chinhphu.vn/lich-nghi-le-gio-to-hung-vuong-30-4-1-5-quoc-khanh-2-9-nam-2026-119260222115822151.htm) |
| Added | 2028-07-27, 2028-11-24 | Provisional year. The two days added by Law 52/2026/QH16; both fall on weekdays. | [Law 52/2026/QH16](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/luatso52suadoibosungmotsodieucuablld_luat.signed.pdf) |

- **Korean labels:** all 24 records kept in 2027–2028.
- Kept as provisional: 2028-01-03 and 2028-09-04, substitute days under the
  Saturday–Sunday weekly rest used by the government schedules. 2028-09-04 is
  off under either choice of the additional National Day holiday.
- Sources: the official texts of Resolution 28/2026/QH16 (for 2026) and Law
  52/2026/QH16 (for 2027 and 2028) were added to the review file. They confirm
  the dates already taken from the government portal reports and identify the
  acts exactly: the resolution is the National Assembly resolution on
  developing Vietnamese culture. No date, status or scope changed with them.

## MY: Malaysia

Review: [reviews/my.json](reviews/my.json). 2024–2026 verified against the
federal holiday tables, 2027 provisional (its table marks some rows subject to
change), 2028 provisional (no 2028 federal table verified as of 2026-12-20).
A Sunday replacement day is excluded. Under the
[Holidays Act 1951 (Act 369)](https://www.kabinet.gov.my/storage/2024/11/1951_12_31_akta369.pdf)
sections 1–3 it applies only in states whose weekly holiday is Sunday, and a
state may gazette another day, so it has no single nationwide date. State-only
rows are excluded too.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Label | 2024-02-10, 2025-01-29, 2026-02-17 | Korean label for Chinese New Year changed from 중국 신정 to 춘절 (음력 설). | [Review](reviews/my.json) |
| Label | 2024-02-11, 2025-01-30, 2026-02-18 | Second day of Chinese New Year: "(Most regions)" replaced by "(not in Kelantan and Terengganu)", as in the federal tables. | [HKA 2024](https://www.kabinet.gov.my/storage/2024/11/hka_2024.pdf), [HKA 2025](https://www.kabinet.gov.my/storage/2024/11/hka_2025.pdf), [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Removed | 2024-02-12 | Sunday replacement for the second day of Chinese New Year; state-dependent. | [Act 369](https://www.kabinet.gov.my/storage/2024/11/1951_12_31_akta369.pdf) |
| Removed | 2024-06-18, 2025-06-08, 2026-05-28 | Second day of Hari Raya Haji: ticked only for Kelantan and Terengganu. | [HKA 2024](https://www.kabinet.gov.my/storage/2024/11/hka_2024.pdf), [HKA 2025](https://www.kabinet.gov.my/storage/2024/11/hka_2025.pdf), [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Renamed | 2024-09-16 | One joined record "The Prophet Muhammad's Birthday / Malaysia Day" split into two records, Malaysia Day and The Prophet Muhammad's Birthday: the federal table has two rows on that date. | [HKA 2024](https://www.kabinet.gov.my/storage/2024/11/hka_2024.pdf) |
| Label | 2024-10-31, 2025-10-20 | Deepavali: "(Most regions)" replaced by "(not in Sarawak)". | [HKA 2024](https://www.kabinet.gov.my/storage/2024/11/hka_2024.pdf), [HKA 2025](https://www.kabinet.gov.my/storage/2024/11/hka_2025.pdf) |
| Renamed | 2026-03-20, 2026-03-21 | Hari Raya Puasa was declared for Saturday 21 March, so 03-20 becomes the additional holiday announced by the Prime Minister and 03-21 becomes Hari Raya Puasa (it was "Day 2"). | [RTM 19 Mar 2026](https://berita.rtm.gov.my/nasional/senarai-berita-nasional/senarai-artikel/umat-islam-di-malaysia-sambut-aidilfitri-pada-sabtu-21-mac/), [RTM 15 Mar 2026](https://berita.rtm.gov.my/nasional/senarai-berita-nasional/senarai-artikel/pm-umum-cuti-tambahan-hari-raya-aidifitri/) |
| Added | 2026-03-22 | Hari Raya Puasa day 2. Its Sunday replacement (23 March, 24 March in Johor) is state-dependent and stays out. | [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Added | 2026-05-31 | Wesak Day (Sunday), missing at the baseline. The replacement on 2 June is state-dependent and stays out. | [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Removed | 2026-08-26 | The Prophet Muhammad's Birthday on the wrong date. | [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Added | 2026-08-25 | The Prophet Muhammad's Birthday per the federal table. | [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Added | 2026-11-08 | Deepavali (Sunday; not in Sarawak), missing at the baseline. The replacement on 9 November is state-dependent and stays out. | [HKA 2026](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| Renamed | 2027-02-06, 2027-02-07, 2027-05-20, 2027-06-06 | "(estimated)" dropped from Chinese New Year, its second day, Vesak Day and Islamic New Year: the 2027 federal table lists these dates. Provisional year; Islamic New Year is not asserted by the review. | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf) |
| Removed | 2027-02-08, 2027-08-14 | Sunday replacement for the second day of Chinese New Year (state-dependent), and a calculated Prophet's Birthday one day early. | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf), [Act 369](https://www.kabinet.gov.my/storage/2024/11/1951_12_31_akta369.pdf) |
| Added | 2027-08-15 | The Prophet Muhammad's Birthday per the 2027 federal table (Sunday; its replacement on 16 August is state-dependent and stays out). | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf) |
| Removed | 2027-03-09, 2027-05-16 | Calculated Hari Raya Puasa and Hari Raya Haji one day earlier than the federal table. | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf) |
| Renamed | 2027-03-10, 2027-05-17 | Now Hari Raya Puasa day 1 (was day 2) and Hari Raya Haji (was its calculated observed day), per the federal table. Both rows are marked subject to change; they stay "(estimated)" and provisional. | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf) |
| Added | 2027-03-11 | Hari Raya Puasa day 2, estimated and subject to change. | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf) |
| Added | 2027-10-28 | Deepavali (estimated; subject to change; not in Sarawak). A federal row in the 2027 table; the calculated baseline had none. | [HKA 2027](https://www.kabinet.gov.my/storage/2026/08/HKA_2027.pdf) |
| Removed | 2028-02-26, 2028-05-25, 2028-08-03 | Provisional. Older estimates for Hari Raya Puasa, Islamic New Year and the Prophet's Birthday, replaced by the python-holidays 0.111 estimates one day later. | [Federal table index](https://www.kabinet.gov.my/hari-kelepasan-am/) |
| Renamed | 2028-02-27, 2028-02-28 | Provisional. Hari Raya Puasa day 1 and day 2 estimates now fall on these dates; the calculated Sunday replacement on 02-28 is dropped as state-dependent. The replacement on 29 February is excluded. | [Act 369](https://www.kabinet.gov.my/storage/2024/11/1951_12_31_akta369.pdf) |
| Added | 2028-05-26, 2028-08-04 | Provisional estimates for Islamic New Year and the Prophet's Birthday. | [Federal table index](https://www.kabinet.gov.my/hari-kelepasan-am/) |
| Added | 2028-10-17 | Provisional estimate for Deepavali. The review did not confirm the official date. See the note below. | [Review](reviews/my.json) |
| Label | 2028-01-27 | Second day of Chinese New Year (estimated): "not in Kelantan and Terengganu" added. | [Review](reviews/my.json) |

- **Korean labels:** all 14 records kept in 2027–2028.
- **Deepavali 2028-10-17 is not verified.** On 2026-12-20, the federal holiday
  table index covered only 2023–2027. The python-holidays Malaysian table
  ends in 2027, and its generic fallback (15 November) contradicts Malaysia's
  actual dates in earlier years.
  17 October follows the astronomical analogue of 2009 (observed 2009-10-17).
  A university calendar, the
  [Heriot-Watt University Malaysia campus forecast](https://www.hw.ac.uk/document-library/malaysia/study/Malaysia-Campus-Holidays-2027-2031.pdf#page=2)
  for academic year 2028/29, lists the same date as subject to change. It is
  not a government source and does not confirm the date. Check the estimate
  against Act 369 and the official 2028 federal table.

## TH: Thailand

Review: [reviews/th.json](reviews/th.json). 2024–2026 verified against the
Cabinet's government holiday lists, 2027 and 2028 provisional (no Cabinet
overview verified for either year as of 2026-12-20). National Labour Day and
National Children's Day are not on the government list. The first is a bank
and private-sector holiday, the second an observance.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Added | 2024-02-24, 2024-04-06, 2024-05-04, 2024-07-28, 2024-10-13 | Actual dates on weekends: Makha Bucha, Chakri Day, Coronation Day, the King's Birthday and King Bhumibol Memorial Day. Their substitutes were already present and are kept. | [Cabinet ว 435 (2024 list)](https://www.soc.go.th/wp-content/uploads//2023/10/v_66_435.pdf) |
| Renamed | 2024-04-12 | "Songkran Holiday" becomes "Bridge Public Holiday": the Cabinet added Friday 12 April as a special holiday; Songkran itself is 13–15 April. | [Cabinet ว 81](https://www.soc.go.th/wp-content/uploads//2024/02/%E0%B8%A7-81-1.pdf) |
| Label | 2024-04-13, 2025-04-13, 2026-04-13 | Korean label for Songkran changed from 태국 신정 to 태국 전통 설. | [Review](reviews/th.json) |
| Added | 2024-07-20, 2024-07-21 | Asalha Bucha (Saturday) and Buddhist Lent Day (Sunday), missing at the baseline. | [Cabinet ว 435](https://www.soc.go.th/wp-content/uploads//2023/10/v_66_435.pdf) |
| Renamed | 2024-07-22 | "Asalha Bucha (Observed)" becomes "Buddhist Lent Day (Observed)": the Cabinet gave a single substitute day for the weekend pair, named for Buddhist Lent Day. | [Cabinet ว 435](https://www.soc.go.th/wp-content/uploads//2023/10/v_66_435.pdf) |
| Added | 2025-04-06, 2025-05-04, 2025-05-11 | Actual dates on Sundays: Chakri Day, Coronation Day, Visakha Bucha. Substitutes already present. | [Cabinet ว 497 (2025 list)](https://www.soc.go.th/wp-content/uploads//2024/11/2567-OPM-0505-%E0%B8%A7-497-1.pdf) |
| Added | 2025-07-11 | Buddhist Lent Day, missing at the baseline. | [Cabinet ว 497](https://www.soc.go.th/wp-content/uploads//2024/11/2567-OPM-0505-%E0%B8%A7-497-1.pdf) |
| Added | 2026-05-13, 2026-05-31, 2026-07-30 | Royal Ploughing Ceremony Day, Visakha Bucha (Sunday; substitute 1 June already present) and Buddhist Lent Day, missing at the baseline. | [2026 government calendar](https://www.soc.go.th/?p=33672) |
| Label | 2026-08-12 | 12 August described as Queen Sirikit The Queen Mother's Birthday Anniversary and Mother's Day. | [2026 government calendar](https://www.soc.go.th/?p=33672) |
| Added | 2026-12-16 | Special government holiday for the Royal Cremation of Queen Sirikit, nationwide. | [Cabinet ว 1204](https://www.soc.go.th/wp-content/uploads//2026/11/V1204-69.pdf), [Royal Gazette](https://ratchakitcha.soc.go.th/documents/138491.pdf) |
| Removed | 2027-01-09, 2028-01-08 | National Children's Day: an observance, not a government holiday. 2027 and 2028 are provisional. | [Government list](https://www.soc.go.th/?p=33672) |
| Removed | 2027-05-01, 2027-05-03, 2028-05-01 | National Labour Day and its 2027 substitute: bank and private-sector days only. 2027 and 2028 are provisional. | [Government list](https://www.soc.go.th/?p=33672) |
| Removed | 2027-07-20 | Provisional. Calculated Asarnha Bucha substitute, not confirmed: in 2024 the Cabinet gave one substitute for the Asarnha Bucha and Buddhist Lent pair, and the Bank of Thailand 2027 list has no 20 July day. | [Government list](https://www.soc.go.th/?p=33672) |
| Label | 2027-08-12, 2028-08-12, 2028-08-14 | Provisional. The Queen Mother's birthday is described as "Birthday Anniversary"; 12 August remains an annual government holiday. The name of each record is unchanged. | [Cabinet ว 579](https://www.soc.go.th/wp-content/uploads//2026/08/P_416078_1.pdf) |

- **Korean labels:** all 44 records kept in 2027–2028.
- Not changed: Royal Ploughing Ceremony Day 2024-05-10 was already present and
  is confirmed by the
  [Royal Gazette schedule](https://ratchakitcha.soc.go.th/documents/29334.pdf).

## US: United States

Review: [reviews/us.json](reviews/us.json). 2024–2028 verified against
[5 U.S.C. 6103](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partIII-subpartE-chap61-subchapI-sec6103.htm)
and the [OPM schedules](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/).
One-off executive closures are not legal public holidays.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Removed | 2024-12-24 | Christmas Eve (type `OBSERVANCE`): an executive-branch closure by E.O. 14129 only. | [E.O. 14129](https://www.federalregister.gov/documents/2024/12/26/2024-31143/providing-for-the-closing-of-executive-departments-and-agencies-of-the-federal-government-on) |
| Removed | 2025-01-09 | National Day of Mourning for Jimmy Carter: an executive-branch closure by E.O. 14133 only. | [E.O. 14133](https://www.federalregister.gov/documents/2025/01/03/2024-31766/providing-for-the-closing-of-executive-departments-and-agencies-of-the-federal-government-on-january) |
| Renamed | 2025-01-20 | "Martin Luther King Jr. Day / Inauguration Day" becomes "Martin Luther King Jr. Day": Inauguration Day is a holiday only in the Washington, D.C. area (6103(c)). | [5 U.S.C. 6103](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partIII-subpartE-chap61-subchapI-sec6103.htm) |
| Added | 2026-07-04 | Independence Day on its actual date (Saturday). The observed day 2026-07-03 was already present; both are kept. | [5 U.S.C. 6103](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partIII-subpartE-chap61-subchapI-sec6103.htm) |

- **Korean labels:** all 27 records kept in 2027–2028.

## CA: Canada

Review: [reviews/ca.json](reviews/ca.json). 2024–2026 verified, 2027 and 2028
provisional (statutory-rule dates; no dated federal list found). The ten
general holidays of
[Canada Labour Code s.166](https://laws-lois.justice.gc.ca/eng/acts/L-2/section-166.html)
are federal days. The substitute for a weekend holiday is left to each
employer, so it is not recorded; the only statutory move is Canada Day to
2 July when 1 July is a Sunday.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Removed | 2024-04-01, 2025-04-21, 2026-04-06 | Easter Monday: not a s.166 general holiday. | [Canada Labour Code s.166](https://laws-lois.justice.gc.ca/eng/acts/L-2/section-166.html) |
| Type | 2024-05-20, 2024-10-14, 2024-11-11, 2024-12-26, 2025-05-19, 2025-10-13, 2025-11-11, 2025-12-26, 2026-05-18, 2026-10-12, 2026-11-11, 2026-12-26 | Victoria Day, Thanksgiving, Remembrance Day and Boxing Day: `REGIONAL` becomes `NATIONAL` and "(Many regions)" or "(Most regions)" is dropped, because each is a s.166 general holiday. | [Canada Labour Code s.166](https://laws-lois.justice.gc.ca/eng/acts/L-2/section-166.html) |
| Added | 2027-05-24, 2027-09-30, 2027-10-11, 2027-11-11, 2027-12-26, 2028-05-22, 2028-09-30, 2028-10-09, 2028-11-11, 2028-12-26 | Provisional. The same four general holidays plus the National Day for Truth and Reconciliation were missing from the calculated years. Victoria Day is the Monday before 25 May (Holidays Act s.4); weekend dates (2027-12-26, 2028-09-30, 2028-11-11) are kept on the actual date. | [Canada Labour Code s.166](https://laws-lois.justice.gc.ca/eng/acts/L-2/section-166.html), [Holidays Act](https://raw.githubusercontent.com/justicecanada/laws-lois-xml/main/eng/acts/H-5.xml) |
| Removed | 2027-12-27, 2028-01-03 | Provisional. Calculated "observed" days for Christmas and New Year's Day: the substitute is employer-specific under s.193(2). | [Canada Labour Code s.166](https://laws-lois.justice.gc.ca/eng/acts/L-2/section-166.html), [ESDC](https://www.canada.ca/en/services/jobs/workplace/federal-labour-standards/vacations-holidays.html) |
| Label | 2027-09-06, 2028-09-04 | In both provisional years, `description.en` uses the Canadian spelling “Labour Day” and `description.ko` reads 노동절. The `name` remains `Labor Day`. | [Federal labour standards](https://www.canada.ca/en/services/jobs/workplace/federal-labour-standards/vacations-holidays.html) |

- **Korean labels:** all 10 records kept in 2027–2028.

## BR: Brazil

Review: [reviews/br.json](reviews/br.json). 2024–2027 verified against the
federal laws and the annual MGI calendars. Only 2028 remains provisional.
The [2027 calendar (Portaria MGI 10.334/2026)](https://www.gov.br/gestao/pt-br/assuntos/noticias/2026/dezembro/confira-o-calendario-oficial-de-feriados-nacionais-e-pontos-facultativos-em-2027)
confirms all ten dates without changes. The two Brasília-only dates,
28 May and the 1 November observance instead of 28 October are excluded. Only
*feriados nacionais* count. Days marked *ponto facultativo* are optional.

| Change | Dates | Details and reason | Source |
| --- | --- | --- | --- |
| Removed | 2024-02-12 to 2024-02-14, 2024-05-30, 2024-10-28, 2024-12-24, 2024-12-31 | Carnival Monday and Tuesday, Ash Wednesday (until 2 pm), Corpus Christi, Public Servant's Day, and the afternoons of 24 and 31 December: all *ponto facultativo*. | [Portaria MGI 8.617/2023](https://www.in.gov.br/en/web/dou/-/portaria-mgi-n-8.617-de-26-de-dezembro-de-2023-533937211) |
| Removed | 2025-03-03 to 2025-03-05, 2025-06-19, 2025-10-28, 2025-12-24, 2025-12-31 | The same optional days in 2025. Public Servant's Day was observed on 27 October and is optional too. | [Portaria MGI 9.783/2024](https://www.gov.br/inpe/pt-br/repositorio-de-arquivos/cogrh-informa_007-anexo-portaria-mgi-no-9-783-de-27-de-dezembro-de-2024.pdf) |
| Removed | 2026-02-16 to 2026-02-18, 2026-06-04, 2026-10-28, 2026-12-24, 2026-12-31 | The same optional days in 2026. Public Servant's Day was moved to 30 October and is optional too. | [Portaria MGI 11.460/2025](https://www.in.gov.br/web/dou/-/portaria-mgi-n-11.460-de-29-de-dezembro-de-2025-678388627), [Portaria MGI 8.821/2026](https://www.in.gov.br/web/dou/-/portaria-mgi-n-8.821-de-26-de-outubro-de-2026-740421653) |

- **Korean labels:** all 20 records kept in 2027–2028.
