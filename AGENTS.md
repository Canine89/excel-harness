# Excel Expert Harness

영업/마케팅 데이터 분석 전문 프로젝트. 사용자가 `data/` 폴더에 엑셀 파일을 넣으면, 에이전트가 CSV 변환·품질 점검·분석까지 자율적으로 수행한다.

## 데이터 규칙

- 분석 시 반드시 `data/*.csv` 파일을 사용한다. xlsx 파일을 직접 열지 않는다.
- CSV가 없고 xlsx만 있으면, `openpyxl`로 변환 스크립트를 실행하여 CSV를 생성한다.
- CSV는 UTF-8 인코딩이며, 첫 번째 행이 헤더다.
- **분석 스킬 실행 전**: `csv-data-quality` 스킬을 따라 **전수 검사**(모든 데이터 행에 체크리스트 적용)로 이상치를 점검한다. 부분 샘플만 보고 **이상 없음**을 말하지 않는다. 스킬의 「행 단위 전수 체크리스트」「자가 검증」을 따른다.
- 품질 **판단·요약**은 에이전트가 한다. **규칙 가능 항목**(날짜·범위·매출 정합성·중복 등)의 **전수 적용**에는 표준 라이브러리(`csv` 등)로 행 단위 순회하는 것을 허용한다. **pandas 등으로 프로파일링만 하고 체크리스트를 건너뛰는 것**은 금지다. (예외: **xlsx→CSV 변환**은 기존대로 스크립트 허용.)
- 품질 점검에서 **진행 여부·행 제외·수정 후 재실행** 등 사용자 확인이 필요하면, **그 응답을 받기 전까지** 후속 분석 스킬과 산출물 작성을 시작하지 않는다. (`csv-data-quality` 스킬 4단계 「사용자 입력이 필요할 때」 참고.)

## 출력 규칙

- 모든 결과물은 `output/` 폴더에 저장한다.
- 파일명에 분석 유형을 명시한다 (예: `sales_summary.md`, `profitability_report.html`).
- **산출물 형태는 각 스킬의 `표준 출력 형태 (필수)` 절을 따른다** (마크다운/ HTML/ 텍스트 레이아웃·표 헤더·슬라이드 순서 등 고정).

## 기술 스택

- 에이전트가 CSV를 직접 읽고 분석한다. Python 라이브러리(pandas 등)에 의존하지 않는다.
- 마크다운 테이블, HTML+Chart.js, Marp 프레젠테이션, 플레인 텍스트 등 결과물 포맷에 맞는 도구를 사용한다.

## 스킬 라우팅

사용자 요청을 아래 키워드로 매칭하여 적절한 스킬을 선택한다.

| 키워드 | 스킬 | 결과물 |
|--------|------|--------|
| CSV 점검, 데이터 품질, 빈 값, 이상값, 분석 전 검증 | csv-data-quality | (대화로 요약; 산출물 없음) |
| 매출 현황, 월별 매출, 담당자 실적, 지역별, 주문 현황 | sales-summary | `output/sales_summary.md` |
| 수익성, 이익률, 마진, 원가 분석, 할인 영향 | profitability-analysis | `output/profitability_report.html` |
| 캠페인 성과, 채널 분석, 마케팅 효율, ROI | campaign-performance | `output/campaign_report.md` + `.html` |
| 대시보드, KPI, 경영진 보고, 요약 현황 | sales-dashboard | `output/sales_dashboard.html` (+ Canvas 인라인 가능) |
| 취소 분석, 반품 패턴, 이상 주문, 문제 감지 | order-issue-detector | `output/issue_report.txt` |
| 대표 메일, 경영진 메일링, 주간 보고 메일, 요약 메일 | executive-mailing | `output/executive_mailing.html` |

## 코드 작성 규칙

- 한글 주석 사용
- 파일 인코딩은 UTF-8
- 금액은 천 단위 구분 (예: 1,234,567)
- 비율은 소수점 1자리 퍼센트 (예: 12.3%)
