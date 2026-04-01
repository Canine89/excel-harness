---
name: profitability-analysis
description: 영업/마케팅 CSV 데이터에서 수익성을 분석하여 인터랙티브 HTML 차트 리포트를 생성한다. 수익성, 이익률, 마진, 원가 분석, 할인 영향 등을 요청할 때 사용한다.
---

# 수익성 분석

## 워크플로우

1. `data/` 폴더에서 대상 CSV 파일을 Read 도구로 읽는다
2. 매출액, 원가 컬럼을 기반으로 이익(매출액 - 원가)과 이익률을 계산한다
3. 아래 5개 분석을 수행한다
4. 결과를 `output/profitability_report.html`에 Chart.js 임베딩 HTML로 저장한다

## 표준 출력 형태 (필수)

아래 HTML 뼈대·섹션 구성·차트 종류를 **반드시** 따른다. (단일 자립 HTML, 브라우저에서 바로 열림.)

- **파일**: `output/profitability_report.html`, UTF-8, `lang="ko"`.
- **CDN**: `<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>` 한 번만 head에 포함.
- **메타**: `<meta charset="UTF-8">`, `<meta name="viewport" content="width=device-width, initial-scale=1">`, `<title>수익성 분석 리포트</title>`.
- **스타일**: 본문 배경 `#f5f6f8`, 제목·강조색 `#1F4E79`, KPI 카드·섹션 카드(흰 배경·둥근 모서리·얕은 그림자), 2열 그리드 `.grid2`(좁은 화면 1열), 표는 테두리·첫 열 좌측 정렬, `canvas { max-height: 320px; }`.
- **상단**: `<h1>수익성 분석 리포트</h1>` + `<p class="sub">생성일: YYYY-MM-DD | 데이터: {파일명}</p>`.
- **KPI 카드 3개** (가로 flex·wrap): `총매출`(숫자만 굵게+`원`), `총이익`, `평균 이익률`(끝에 `%`).
- **차트 배치**:
  - `1. 카테고리별 이익률`: Chart.js **가로 막대** (`indexAxis: 'y'`), 캔버스 id `chartCat`.
  - `2. 고객등급별 평균 마진율`: Chart.js **세로 막대**(등급별 평균 이익률 %), id `chartGrade`.
  - `3. 할인율 구간별 수익성`: **콤보** — 막대=구간별 주문 건수, 선=구간별 평균 이익률, 이중 y축, 제목에 `(막대: 건수, 선: 평균 이익률)` 문구 포함, id `chartDisc`.
- **테이블**:
  - `4. 고객사 Top10 / Bottom10 (총이익 기준)`: 소제목 `Top 10` / `Bottom 10`, 각각 `<th>고객사</th><th>총이익</th>`, 금액 천 단위+`원`.
  - `5. 제품별 ABC 분석`: `<th>제품</th><th>매출액</th><th>누적비율</th><th>등급</th>`, 누적비율은 소수 1자리+%.
- 스크립트는 하단에 두고 `new Chart(...)`로 위 id 세 개를 채운다.

### 2. 고객등급별 시각화 참고

도넛 차트만으로는 평균 % 비교가 부자연스러우므로, **표준 형태는 세로 막대(위 규격)** 로 통일한다.

## 분석 항목

### 1. 카테고리별 이익률 비교
- 제품카테고리별 총매출, 총원가, 총이익, 이익률(%) 산출
- Chart.js 가로 막대 차트로 시각화

### 2. 고객등급별 평균 마진율
- VIP / Gold / Silver / Bronze 등급별 평균 이익률
- Chart.js 세로 막대 차트로 시각화 (표준 출력 형태 참고)

### 3. 할인율 구간별 수익성
- 할인율을 0%, 5%, 10%, 15%, 20% 구간으로 분류
- 각 구간의 평균 이익률과 주문건수
- Chart.js 콤보 차트 (막대: 건수, 선: 이익률)

### 4. 고객사 Top10 / Bottom10
- 총이익 기준 상위 10개, 하위 10개 고객사
- 테이블로 표시

### 5. 제품별 ABC 분석
- 전 제품을 매출 기여도 순으로 정렬
- 누적 비율 70%까지 A등급, 90%까지 B등급, 나머지 C등급
- 테이블로 표시

## HTML 구조

```html
<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <title>수익성 분석 리포트</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    /* 깔끔한 리포트 스타일: 카드 레이아웃, 반응형 */
  </style>
</head>
<body>
  <h1>수익성 분석 리포트</h1>
  <p>생성일: YYYY-MM-DD | 데이터: {파일명}</p>

  <!-- KPI 요약 카드 -->
  <div class="kpi-cards">
    <div class="card">총매출: 0,000원</div>
    <div class="card">총이익: 0,000원</div>
    <div class="card">평균 이익률: 00.0%</div>
  </div>

  <!-- 각 분석별 차트 + 테이블 섹션 -->
</body>
</html>
```

## 계산 규칙

- 이익 = 매출액 - 원가
- 이익률 = 이익 / 매출액 × 100
- 주문상태가 "취소"인 건은 분석에서 제외
- 금액: 천 단위 구분 | 비율: 소수점 1자리
