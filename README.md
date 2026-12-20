# Galaxy Wearable 시장 모니터링

갤럭시 웨어러블 공개 가격 관측을 날짜별로 누적하고, 로컬 HTML 대시보드에서 확인하는 저장소입니다. 내부 셀아웃이나 실제 마켓쉐어를 추정하지 않습니다.

## 저장 구조

- `data/prices/`: 일자별 증분 패키지와 전체 초기 적재 CSV
- `data/latest/`, `data/events/`: 일자별 스냅샷과 이벤트
- `data/price_monitoring.sqlite3`: 306건 초기 DB 사본 (최신 동기화 ZIP에는 DB가 없어 306건 초기 사본으로 보존)
- `data/combined.json`: 대시보드에서 사용하는 누적 관측 데이터 (2026-12-19 17:00 KST, 369행 기준)
- `reports/daily/`, `reports/weekly/`: 날짜별 요약
- `manifests/`: 날짜별 입력 manifest
- `masters/`: 모델·판매자·채널 마스터 CSV. 공개 데이터 생성과 다음 점검 패키지 분류에 사용
- `archive/observations/`, `archive/checks/`, `archive/reports/`: 인수인계 기록 원본
- `dashboard/`: 정적 HTML 대시보드
- `incoming/`: 새로 받은 패키지를 임시로 놓는 폴더 (Git 제외)

## 입력 패키지와 검증

메일 제목 패턴은 `[AI시장조사][구분] 날짜 갤럭시웨어러블`이며 구분은 일일, 주간, 긴급, 주의입니다. 패키지는 `{날짜}_daily.md` 또는 `{날짜}_weekly.md`, `{날짜}_prices.csv`, `{날짜}_latest.json`, `{날짜}_events.json`, `{날짜}_manifest.json`으로 구성합니다. manifest의 파일 해시와 행 수를 확인하고, 날짜별 복사본을 저장합니다.

새 패키지를 `incoming/`에 받은 후 아래 명령을 실행합니다.

```sh
python3 scripts/sync.py incoming/2026-12-20_daily.md incoming/2026-12-20_prices.csv incoming/2026-12-20_latest.json incoming/2026-12-20_events.json incoming/2026-12-20_manifest.json
```

동일 fingerprint 행은 누적 자료에서 중복 반영하지 않습니다. 초기 적재 원본의 77개 중복 초과행은 인수인계 기준에 따라 그대로 보존했습니다. 2년 이전 데이터는 주간 정리 시 아카이브로 분리합니다.

## 채널과 가격 판정

구분자는 SOP, 쿠팡(경쟁 유통), 해외직구, 비인증점, 삼성닷컴입니다. SOP 공식판매처는 쇼마젠시, 올인포케이, DMAC(디맥), 제이유디지탈, 포디아이, 엠디텍(엠디텍인터네셔널), 쿠팡입니다. `masters/model_master.csv`, `seller_master.csv`, `channel_master.csv`를 모델·판매자·채널 판정 기준으로 사용합니다. 상점 표시명만으로 판매자 신원을 판정하지 않습니다. SOP 기준가는 쿠팡을 제외한 공식판매처별 최신가 중 최저가입니다. 쿠팡은 별도 경쟁 유통, 얼리텍은 해외직구, 나머지 판매자는 비인증점, 삼성닷컴은 외부 비교 채널입니다. 판매 경로는 가격비교와 온라인몰을 별도 표시하며, 무료픽업 등 픽업 조건은 혜택으로 분리합니다. 오프라인 매장가는 블로그·커뮤니티 근거가 있을 때만 표시하고, 온라인몰의 매장 픽업 가능 문구만으로 매장가라 하지 않습니다. 쿠팡과 해외직구 차액은 별도 표시합니다. 확인하지 않은 범위는 manifest 내용을 그대로 나타냅니다. 검색 전용 자료는 역전 판단에 쓰지 않으며, 해외직구 및 제외 지정된 제품은 역전 판정에서 제외합니다.

## 대시보드

`dashboard/index.html`을 브라우저에서 직접 열어 사용할 수 있습니다. 대시보드는 `data/combined.json`을 읽으며, 로컬 파일 접근이 제한된 브라우저에서는 저장소 폴더에서 `python3 -m http.server 8000`을 실행하고 `http://localhost:8000/dashboard/`로 접속하세요. 외부 사이트로 데이터를 전송하지 않습니다.

집중 모델 8종, 가격 역전 모델 수, 최대 차액, 최근 이벤트, 데이터 기준 시각, 미확인 범위, 모델별 가격과 채널별 시계열을 표시합니다. 반응형 레이아웃과 원 단위 표기를 사용합니다.

## GitHub 갱신

인증된 환경에서 변경 파일을 검토한 뒤 커밋하고 `main`에 푸시합니다. 저장소와 대시보드는 공개로 운영합니다. 인증 토큰·비밀번호·인증 코드는 저장소에 기록하지 않습니다.


## ZIP 점검 패키지 자동 동기화

`~/Desktop/ai-market-monitoring/incoming/`의 `masters-YYYY-MM-DD.zip`에 `model_master.csv`, `seller_master.csv`, `channel_master.csv`가 있으면 `masters/`에 반영합니다. 각 파일은 각각 `product_key,model_name`, `seller_key,seller_name,public_group`, `channel_key,channel_name,public_group` 열을 포함해야 합니다. 점검 패키지는 이 마스터로 모델·판매자·채널을 판정합니다. 같은 폴더의 `wearable-sync-YYYY-MM-DD-HHMM.zip`은 CSV 행 수·기준 시각과 점검 기록을 대조하고 원본 관측 JSON/점검 기록을 보관합니다. 누적 CSV의 반복 fingerprint 행은 임의로 제거하지 않습니다. 검증 후 누적 데이터를 갱신하고 비공개/공개 설정을 유지한 채 현재 `main`에 커밋·푸시하여 Pages를 다시 배포합니다.

처리 로그는 `~/Desktop/ai-market-monitoring/logs/wearable-sync.log`에 기록됩니다. 지원 패키지는 누적 `prices-all-날짜-HHMM.csv`, 같은 시각의 `observations-날짜-HHMM.json`, `날짜-HHMM-undercut-check.md` 파일을 포함해야 합니다. manifest가 없는 ZIP은 manifest 부재를 명시한 동기화 기록을 생성합니다.

버즈 관측 선택 열은 `business_info`, `stock_status`, `return_shipping_fee`, `product_condition`, `import_route`, `catalog_rank`, `verification_level`, `option_details`입니다. 값이 없는 과거 관측은 빈 값으로 보존합니다. 전체 정의와 원본 열 별칭은 `spec/observation-schema-v2.md`를 참고하세요.
