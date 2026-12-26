<img src="https://raw.githubusercontent.com/beomq/world_holidays/main/logo.png" alt="World Holidays logo" width="96">

# World Holidays

[English](README.md) · **한국어**

Flutter 앱을 위한 공휴일 데이터 패키지입니다. 패키지에 내장된 데이터로
오프라인에서 조회하고, 정적 JSON API에서 새 데이터를 받을지와 받을 시점은
앱이 정합니다.

[pub.dev](https://pub.dev/packages/world_holidays) ·
[웹 달력](https://beomq.github.io/world_holidays/) ·
[JSON API](https://beomq.github.io/world_holidays/api/countries.json) ·
[변경 기록](https://pub.dev/packages/world_holidays/changelog) ·
[잘못된 날짜 제보](https://github.com/beomq/world_holidays/issues/new?template=holiday-correction.yml)

- **10개국** (2024~2028년, 2.1.2와 2.2.0 기준) — 대한민국, 미국, 일본, 중국, 베트남, 말레이시아,
  태국, 캐나다, 브라질, 대만.
- **오프라인 우선:** 지원하는 모든 날짜가 패키지에 들어 있습니다. API 키,
  계정, 백엔드가 필요 없습니다.
- **갱신 시점은 앱이 결정:** 패키지는 백그라운드에서 내려받지 않습니다.
  갱신 메서드를 호출하기 전에는 아무것도 받지 않습니다.
- **영어·한국어 설명:** 2.2.0에서는 대한민국 외 국가를 포함해
  모든 항목에 한국어 설명이 있습니다.

## 설치

```bash
flutter pub add world_holidays
```

| 용도 | Flutter | 참고 |
| --- | --- | --- |
| 앱에서 패키지 사용 | [pub.dev](https://pub.dev/packages/world_holidays)에 표시된 패키지 `environment` 제약을 만족하는 SDK | FVM, Python, 데이터 도구가 필요 없습니다. |
| [예제 앱](example/lib/main.dart) 실행 | 3.47 이상 | 예제는 Dart ^3.13.0과 별도 `material_ui` 패키지를 사용합니다. |
| 이 저장소에 기여 | `.fvmrc`에 고정된 3.50.3 | [기여하기](#기여하기)를 참고하세요. |

## 빠른 시작

```dart
import 'package:flutter/foundation.dart';
import 'package:world_holidays/world_holidays.dart';

void main() {
  final holidays = WorldHolidays();
  try {
    // 대한민국 임시공휴일.
    debugPrint('${holidays.isHoliday('KR', DateTime(2025, 1, 27))}');
    // 평범한 금요일.
    debugPrint('${holidays.isHoliday('KR', DateTime(2025, 1, 31))}');
    // 2025년 9월 30일 이후 첫 공휴일.
    final next = holidays.getNextHoliday('KR', from: DateTime(2025, 9, 30));
    debugPrint(next?.dateString);
  } finally {
    holidays.dispose();
  }
}
```

2.2.0 내장 데이터의 출력:

```text
true
false
2025-10-03
```

동기 조회는 설치한 버전에 내장된 데이터만 읽으므로, 온라인이든 오프라인이든,
무엇을 내려받았든 같은 결과를 냅니다.

## API 선택

| 하려는 일 | 호출 | 읽는 데이터 | 네트워크 |
| --- | --- | --- | --- |
| `build()`나 폼 검증처럼 동기적으로 날짜 확인 | `isHoliday`, `isTodayHoliday`, `getNextHoliday` | 내장 데이터만 | 사용 안 함 |
| 목록이나 달력 표시 | `await getHolidays(code, year: y)` | 받은 지 7일 이내의 저장 데이터, 없으면 내장 데이터 | 사용 안 함 |
| 최근에 받은 데이터를 반영해 한 번 확인 | `isHolidayAsync`, `isTodayHolidayAsync`, `getNextHolidayAsync`, `getHolidaysInRange` | `getHolidays`와 같음 | 사용 안 함 |
| 한 국가 또는 전체 국가의 새 데이터 받기 | `updateCountryHolidays(code)`, `updateAllHolidays()` | 호스팅 JSON | 국가당 GET 1회, 10초 제한 |

갱신에 성공하면 새 목록이 필요한 화면에 `outcome.holidays`를 바로 전달하세요.
동기 메서드는 항상 내장 데이터를 읽습니다. 캐시 저장에 실패하면 비동기
메서드도 이전 목록을 반환할 수 있습니다.

## 호스팅 데이터 갱신

`updateCountryHolidays`는 요청이 실패하거나, 시간이 초과되거나, 응답을
파싱할 수 없을 때 예외를 던지지 않고 `CountryUpdateOutcome`을 반환합니다.
`succeeded`는 호스팅 응답을 내려받아 파싱했다는 뜻이며, 이때 `holidays`에 그
응답이 들어 있습니다. 그렇지 않으면 `error`에 원인이, `holidays`에는 내장
데이터가 들어 있습니다. 지원하지 않는 국가 코드라면 빈 목록입니다. 이전에
받아 둔 데이터가 내장 데이터보다 새로울 수 있으므로, 실패했을 때는 화면의
데이터를 그대로 두세요.

```dart
import 'package:flutter/foundation.dart';
import 'package:world_holidays/world_holidays.dart';

/// 성공하면 호스팅 목록을, 실패하면 [current]를 그대로 반환합니다.
Future<List<Holiday>> refreshHolidays(
  WorldHolidays worldHolidays,
  String countryCode,
  List<Holiday> current,
) async {
  final outcome = await worldHolidays.updateCountryHolidays(countryCode);
  if (outcome.succeeded) return outcome.holidays;
  debugPrint('Holiday refresh failed: ${outcome.error}');
  return current;
}
```

로컬 데이터를 먼저 보여 주고, 요청할 때 갱신하고, 선택이 바뀐 뒤 도착한
결과는 버리고, 서비스를 해제하는 전체 화면 코드는
[`example/lib/main.dart`](example/lib/main.dart)를 참고하세요.

앱을 시작하거나 다시 열 때 하루 한 번 정도 갱신하는 방식을 권장합니다. 마지막
시도 시각은 앱 설정에 저장하고 필요하면 수동 새로고침을 제공하세요. 날짜나
달력 칸마다 요청하지 마세요.

### 설치한 버전, 저장소, 실제 응답

데이터는 세 곳에 있고, 언제든 서로 다를 수 있습니다.

- **설치한 릴리스:** 앱이 의존하는 패키지 버전에 내장된 데이터입니다. 동기
  조회는 항상 이 데이터를 씁니다.
- **저장소:** GitHub의 데이터 파일입니다. 아직 어떤 릴리스에도 들어가지 않은
  정정이 있을 수 있습니다.
- **실제 응답:** 앱이 `updateCountryHolidays`를 호출해 받은 데이터입니다.
  호스팅 JSON은 패키지와 별도로 배포됩니다. 실제 적용된 날짜는 갱신 결과에서 확인하세요.

서버 응답에 정정 내용이 포함되면 이전 버전의 앱도 갱신을 통해 받을 수 있습니다.
오프라인에서만 쓰는 앱은 정정 내용을 담은 패키지 버전으로 업그레이드하세요.

### 캐시 동작

- 패키지는 내려받은 목록을 SharedPreferences의
  `world_holidays_<소문자 국가 코드>` 키에 저장합니다. 저장에 실패해도
  `succeeded`는 `true`입니다. 새 목록은 `outcome.holidays`로 바로 사용하세요.
  앱을 다시 시작하면 이전에 저장한 목록이 남아 있을 수 있습니다.
- `getHolidays`와 비동기 메서드는 저장한 지 7일 이내인 캐시를 우선합니다.
  패키지를 업그레이드해도 예전에 받은 서버 응답이 새 내장 데이터보다 먼저
  표시될 수 있습니다. 캐시가 만료되거나 읽을 수 없으면 내장 데이터를 사용하며,
  자동으로 다시 내려받지 않습니다. 저장 시각이 기기의 현재 시각보다 늦은
  캐시도 만료된 것으로 봅니다.
- 업그레이드 직후 새 내장 데이터를 쓰려면 `clearCache()`를 호출하고 완료될
  때까지 기다리세요. 모든 국가의 캐시를 삭제하려고 시도합니다. 삭제에 실패하면
  만료되거나 새로 저장될 때까지 이전 캐시가 우선할 수 있습니다.
- Flutter 웹에서 2.1.2의 `Content-Type` 헤더는 CORS 사전 요청을 유발할 수
  있습니다. 2.2.0은 GET 요청에 `Accept` 헤더만 지정합니다. 어느 버전이든
  응답을 사용하기 전에 `succeeded`를 확인하세요.

## 달력, 기간, 언어

한 날짜에 공휴일이 여러 개일 수 있습니다. 값을 하나만 담는 맵은 마지막 항목만
남기므로, 날짜별 목록으로 묶으세요.

```dart
import 'package:world_holidays/world_holidays.dart';

/// [start]부터 [end]까지(양 끝 포함)의 공휴일을 날짜별로 묶습니다.
Future<Map<String, List<Holiday>>> holidaysByDate(
  WorldHolidays worldHolidays,
  String countryCode,
  DateTime start,
  DateTime end,
) async {
  final holidays =
      await worldHolidays.getHolidaysInRange(countryCode, start, end);
  final byDate = <String, List<Holiday>>{};
  for (final holiday in holidays) {
    (byDate[holiday.dateString] ??= []).add(holiday);
  }
  return byDate;
}
```

2.1.2와 2.2.0 모두 캐시가 없을 때 `KR`의 2025-10-01부터
2025-10-10까지 키는 `2025-10-03`, `2025-10-05`, `2025-10-06`, `2025-10-07`,
`2025-10-08`, `2025-10-09`입니다. 불러온 목록마다 맵을 한 번 만들고 달력 칸은
그 맵에서 찾으세요. `getHolidaysInRange`는 `end`가 `start`보다 앞서면
`ArgumentError`를 던집니다.

화면에는 `holiday.getDescription(languageCode) ?? holiday.name`을 사용하세요.
`getDescription`은 요청한 언어, 영어, 첫 번째 번역 순으로 찾고 설명이 없으면
`null`을 반환합니다. 한국 공휴일도 `name`이 영어인 경우가 있습니다. 정정 과정에서
이름이 바뀔 수 있으므로 고정 식별자로 쓰지 마세요.

## 알아 둘 점

- **서비스를 해제하세요.** `WorldHolidays`는 HTTP 클라이언트를 직접 만들고
  소유합니다. 소유한 객체가 사라질 때 `dispose()`를 호출하세요.
  `WorldHolidays(httpClient: ...)`로 넘긴 클라이언트는 호출한 쪽에서 닫습니다.
- **결과는 읽기 전용으로 다루세요.** 반환된 목록을 바꾸려면 먼저 복사하세요:
  `[...holidays]`.
- **엄격한 파싱.** `Holiday.fromJson`은 알 수 없는 `type`에
  `FormatException`을 던집니다. 호스팅 데이터와 저장 데이터를 읽을 때는 위에서
  설명한 대로 대체되지만, JSON을 직접 디코딩한다면 처리해야 합니다.
- **지원하지 않는 국가 코드.** 조회 메서드는 빈 목록, `false`, `null`을
  반환합니다. `updateCountryHolidays`는 요청을 보내지 않고 `succeeded`가
  `false`, `holidays`가 빈 목록, `error`에 해당 코드가 담긴 결과를 반환합니다.
  먼저 `getSupportedCountries()`와 `getSupportedYears()`로 확인하세요.

## 지원 범위와 정확성

국가 코드: `KR`, `US`, `JP`, `CN`, `VN`, `MY`, `TH`, `CA`, `BR`, `TW`.
저장소의 현재 지원 연도와 국가별 항목 수는
[`api/countries.json`](api/countries.json)에서 확인하세요. 국가별 파일에는
해당 국가의 `supportedYears`가 있습니다.
[호스팅 인덱스](https://beomq.github.io/world_holidays/api/countries.json)는
별도로 배포된 데이터를 기준으로 합니다.

### 포함 기준

2.2.0 내장 데이터는 모든 국가에 하나의 기준을 적용합니다. 전국 단위로 쉬는 날이며,
미국·캐나다·브라질·말레이시아는 연방 단위로 쉬는 날입니다. 포함하는 날은 다음과
같습니다.

- 공휴일 당일.
- 공식적으로 지정된 대체공휴일과 임시공휴일.
- 설 연휴처럼 공식 발표된 연휴의 모든 날. 연휴 안에 든 주말도 포함합니다.

제외하는 날은 다음과 같습니다.

- 특정 주나 도시 등 일부 지역에만 해당하는 공휴일.
- 은행이나 특정 기관만 쉬는 날.
- 브라질 연방 정부의 카니발 *ponto facultativo* 같은 선택적 휴무와 반일 휴무.
- 휴일을 주는 대신 주말을 근무일로 바꾸는 보충 근무일.
- 발표된 연휴에 포함되지 않은, 연휴 앞뒤의 주말.
- 말레이시아의 일요일 대체 휴일이나 캐나다의 주말 대체 휴일처럼 주나 고용주에
  따라 달라지는 대체 휴일.

2.1.2의 데이터에는 이 기준에 맞지 않는 날짜도 있습니다.
`REGIONAL`이나 `OBSERVANCE` 유형의 항목이 일부 있고, `isHoliday`는 이들에
대해서도 `true`를 반환합니다. `holiday.type == HolidayType.national`로 거르면
이런 항목은 빠지지만, 그 결과가 전국 휴일 전체를 검증한 목록은 아닙니다.
2.2.0 내장 데이터는 모든 항목이 `NATIONAL` 유형입니다.

### 2.2.0에서 정정한 날짜

두 버전에 내장된 데이터가 어떻게 달라졌는지 보여 주는 예시입니다.
호스팅 JSON은 패키지와 별도로 배포됩니다. 실제 적용된 날짜는 갱신 결과에서 확인하세요.

| 국가 | 날짜 | 2.1.2 내장 데이터 | 2.2.0 내장 데이터 |
| --- | --- | --- | --- |
| KR | 2024-10-01 | 공휴일 아님 | 국군의 날 임시공휴일 |
| KR | 2025-03-03 | 공휴일 아님 | 삼일절 대체 휴일 |
| KR | 2025-06-03 | 공휴일 아님 | 대통령 선거일 |
| US | 2026-07-04 | 공휴일 아님. 7월 3일(독립기념일 대체 휴일)만 있음 | 독립기념일. 7월 3일(대체 휴일)도 유지 |
| BR | 2026-02-16~2026-02-18 | 카니발 월요일·화요일·종료일, `NATIONAL` 유형 | 공휴일 아님 (선택적 휴무 *ponto facultativo*) |
| CN | 2026-02-15~2026-02-23 | 공휴일 아님. 춘절 연휴가 1월 9~17일로 잘못 들어가 있음 | 춘절 연휴 |

### 검증 연도와 잠정 연도

국가별 검토 파일(예를 들어 [대한민국](data/reviews/kr.json))에 연도별 출처와
상태를 기록합니다. `verified`(검증)는 공식 문서에 나온 그해 전체 날짜와 대조해
누락이나 초과가 없음을 확인했다는 뜻입니다. `provisional`(잠정)인 연도에는
[python-holidays](https://github.com/vacanza/holidays)로 계산한 날짜와 개별
정정 사항이 함께 들어갈 수 있습니다. 새 공고를 검토한 뒤 날짜가 바뀔 수 있으며,
검토 기록이 없는 연도도 잠정으로 보세요.

2.2.0의 지원 범위는 2024~2028년입니다. 설치한 버전의 지원 연도는
`getSupportedYears()`로 확인하세요. 저장소 데이터를 다시 생성할 때는 기준
연도에 따라 계산 범위가 달라지며 직접 관리하는 연도는 유지됩니다.
[데이터 유지보수 안내](data/README.md)에서 국가별 날짜·이름·유형·설명 변경
내역과 출처를 확인할 수 있습니다.

누락되거나 잘못된 날짜를 발견하면 정부 공식 자료 링크와 함께
[공휴일 정정](https://github.com/beomq/world_holidays/issues/new?template=holiday-correction.yml)
이슈를 등록해 주세요.

## JSON API

데이터는 GitHub Pages에서 정적 JSON으로도 제공되며
[웹 달력](https://beomq.github.io/world_holidays/)도 이 데이터를 사용합니다.

```bash
curl -s https://beomq.github.io/world_holidays/api/countries.json \
  | jq '.supportedCountries'

curl -s https://beomq.github.io/world_holidays/api/holidays/kr.json \
  | jq '.holidays[] | select(.date == "2025-01-27")'
```

2.2.0 내장 데이터와 같은 응답이라면 두 번째 명령은 아래 항목을 출력합니다.
호스팅 JSON은 패키지와 별도로 배포되므로 실제 출력은 다를 수 있습니다.

```json
{
  "name": "임시공휴일",
  "date": "2025-01-27",
  "type": "NATIONAL",
  "description": {
    "en": "Temporary Public Holiday",
    "ko": "임시공휴일"
  }
}
```

국가 파일은 `api/holidays/<소문자 국가 코드>.json`에 있으며,
`countries.json`의 각 항목에 `dataUrl`이 있습니다. 조회할 때마다 요청하지 말고
응답을 앱에서 캐시하세요.

## 업그레이드

- 2.0.x에서 올린다면 [마이그레이션 가이드](MIGRATION.md)를 따르세요. 주요
  시그니처는 그대로이며, 엄격한 유형 파싱, 갱신 결과, `dispose()`를
  확인하세요.
- `updateHolidays()`는 `List<Holiday>`를 반환하는 호환용 래퍼로 남아 있습니다.
  새 코드는 성공 여부, 출처, 오류를 알려 주는 `updateCountryHolidays()`나
  `updateAllHolidays()`를 사용하세요.
- 업그레이드한 뒤 새 내장 데이터를 이전 버전이 저장한 데이터보다 우선하려면
  `clearCache()`를 호출하세요.
- 릴리스 노트: [변경 기록](https://pub.dev/packages/world_holidays/changelog).

## 기여하기

저장소 개발에는 `.fvmrc`에 고정된 Flutter 3.50.3을 [FVM](https://fvm.app)으로
사용합니다.

```bash
fvm flutter pub get
fvm flutter analyze
fvm flutter test
```

예제 앱은 별도 패키지이며 자체 테스트가 있습니다.

```bash
cd example
fvm flutter pub get
fvm flutter analyze
fvm flutter test
cd ..
```

Flutter 3.29.2 같은 이전 SDK에서 패키지가 동작하는지 확인하려면 별도
체크아웃을 사용하세요. 그 SDK로 의존성을 풀면 `pubspec.lock`이 바뀝니다.
예제는 Flutter 3.47 이상이 필요하므로 제외합니다.

```bash
fvm spawn 3.29.2 pub get --no-example
fvm spawn 3.29.2 test --no-pub
```

공휴일 데이터는 검토된 보정 데이터와 python-holidays로 생성합니다.
`lib/src/generated/`는 직접 수정하지 마세요. 검토, 정정, 재생성 절차는
[`data/README.md`](data/README.md)에 있습니다.

## 라이선스

MIT. [LICENSE](LICENSE)를 참고하세요. 계산된 기본 날짜는 MIT 라이선스
python-holidays 프로젝트에서 가져오며, 검토된 정정 데이터는 이 저장소에서
관리합니다.
