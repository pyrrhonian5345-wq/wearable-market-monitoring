# AI 시장조사 결과물 패키지 규격 (사내 GitHub 업로드용) v1.0

사외에서 수집·정리한 결과를 메일로 받아 사내 GitHub에 그대로 업로드하고
HTML 대시보드로 구현할 수 있도록 고정한 규격임. 사내 환경 구축은 사내 AI가
담당하고, 사외 메인 AI는 이 규격에 맞는 파일만 전달함.

## 1. 메일 규격

- 발신: 연결된 Gmail / 수신: 사용자가 지정한 사내 메일
- 제목 패턴: `[AI시장조사][{구분}] {YYYY-MM-DD} 갤럭시웨어러블`
  - 구분: `일일` / `주간` / `긴급` / `주의`
  - 예: `[AI시장조사][일일] 2026-12-19 갤럭시웨어러블`
- 본문: 핵심 요약 5줄 이내 + 첨부 파일 목록 + 미확인 범위
- 첨부: 아래 5종 파일 (zip으로 묶지 않고 개별 첨부해 메일 검색·필터링 용이)

## 2. 첨부 파일 5종 (일일 기준)

| 파일 | 내용 | GitHub에서의 역할 |
|---|---|---|
| `{날짜}_daily.md` | 요약·해소/정정·특이사항·미확인 범위·액션 제안 | 그대로 렌더링되는 일일 보고 |
| `{날짜}_prices.csv` | 그날 관측값만 담은 증분 데이터 | `data/prices/`에 날짜별 누적 |
| `{날짜}_latest.json` | 그날 종료 시점 모델·채널·판매자별 최신가 스냅샷 | 대시보드 현재가 화면이 읽는 파일 |
| `{날짜}_events.json` | 가격 역전 등 이벤트를 모델·판매자별 최신 1건으로 중복 제거 | 대시보드 알림·역전 목록 |
| `{날짜}_manifest.json` | 스키마 버전, 행 수, 파일 해시, 확인/미확인 범위 | 업로드 검증·중복 업로드 방지 |

주간은 `{날짜}_weekly.md`와 주간 집계 CSV로 같은 패턴을 따름.
긴급 이벤트는 `events.json`만 첨부한 별도 메일로 보냄.

## 3. 사내 GitHub 저장소 권장 구조

```
data/
  prices/2026-12-18_prices.csv      # 날짜별 증분, 수정하지 않고 누적
  latest/2026-12-18_latest.json
  events/2026-12-18_events.json
reports/
  daily/2026-12-18_daily.md
  weekly/2026-12-21_weekly.md
manifests/
  2026-12-18_manifest.json
index.html                          # data/latest 최신 파일과 events를 읽어 표시
```

- 같은 날짜 파일을 다시 받으면 manifest의 해시를 비교해, 같으면 무시하고
  다르면 정정본으로 교체함(파일명 유지, 커밋 메시지에 `정정` 표기).
- 과거 날짜 파일은 수정하지 않음. 정정은 새 날짜 파일과 daily.md의
  해소·정정 항목으로 기록함.

## 4. prices.csv 열 규격 (스키마 v1.0)

고정 열 순서: `id, observed_at, product_key, channel_key, seller_key,
list_price, display_price, benefit_price, shipping_fee, comparable_price,
condition_text, promotion_text, stock_status, review_count, rating,
purchase_signal, url, verification_status, is_excluded, exclusion_reason,
source_run, raw_note, fingerprint`

- `observed_at`: ISO 8601 +09:00. 조사 시각이며 보고 시각과 다를 수 있음.
- `comparable_price`: 혜택가 → 표시가 → 정가 순으로 고른 가격 + 배송비.
  가격 비교와 대시보드 정렬은 이 열 기준임.
- `verification_status`: `verified`(전용페이지 확인) / `search_only`(검색 노출만) 등.
  `search_only` 행은 역전 판단에 쓰지 않음.
- `is_excluded=1`: 해외직구·한쪽 이어버드·크레들 단품·가개통 등 비교 제외.
  삭제하지 않고 사유와 함께 남겨 바이럴 신호 추적에 씀.
- `fingerprint`: 동일 관측 중복 제거 키. 대시보드·집계에서 중복 행 판정에 씀.
- 금액은 숫자(원), 빈 값은 빈 칸. 사은품·적립은 현금 가격에 합산하지 않음.

## 5. 연계 AI 역할과 산출물 규칙

| AI | 역할 | 산출물 |
|---|---|---|
| 메인 AI (방글이) | 총괄, 수집, 검증, DB 기록, 패키지 생성, 메일 발송(승인 후) | 본 규격 파일 5종 |
| Gemini | 자료량이 많은 커뮤니티·기사·경쟁사 동향 1차 요약 | 출처 URL 포함 요약 텍스트 |
| ChatGPT | 수집 데이터 구조화, 보고서 문장 정리 | 표·Markdown 초안 |
| Claude | 긴 문서 분석, 주간 심층 보고 교차 검증 | 검증 의견·반례 |
| Grok | 로그인된 무료 세션이 있을 때만 공개 반응 확인 보조 | 대리 신호로 표기한 반응 요약 |

- 네이버 bird는 맥미니 브라우저 미지원이고 S9 앱 화면 직접 조작이 불가능해 연계 대상에서 제외함(2026-12-19). 국내 맥락은 네이버 카페·스마트스토어 직접 조회로 대체함.

- 다른 AI의 산출물은 메인 AI가 출처·수치를 검증한 뒤에만 패키지에 반영함.
- 무료 사용량이 소진되면 다른 AI로 전환하거나 다음 주기로 넘기며,
  유료 전환은 사용자 승인 없이 하지 않음.
- 어떤 AI도 DB·메일에 직접 쓰지 않음. 기록과 발송은 메인 AI만 수행함.

## 6. 샘플

`sample/` 폴더에 실제 누적 데이터로 만든 2026-12-18 패키지 샘플이 있음.
사내 AI에 이 폴더와 본 문서를 함께 주면 대시보드 입력 규격으로 바로 쓸 수 있음.
