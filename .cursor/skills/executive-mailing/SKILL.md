---
name: executive-mailing
description: 5가지 분석 스킬의 산출물에서 경영진이 알아야 할 핵심 수치만 추려 발송 가능한 HTML 이메일 리포트를 생성한다. 대표 메일, 경영진 메일링, 주간 보고 메일, 요약 메일 등을 요청할 때 사용한다.
---

# 경영진 메일링 리포트

## 워크플로우

1. `output/` 폴더의 기존 분석 산출물을 Read 도구로 읽는다
2. 산출물이 없으면 해당 스킬을 먼저 실행하도록 안내한다
3. 각 산출물에서 대표님이 확인해야 할 핵심 수치만 추출한다
4. 결과를 `output/executive_mailing.html`에 이메일용 HTML로 저장한다

## 데이터 소스 (output/ 산출물 기반)

산출물 전부가 있을 필요는 없다. 존재하는 파일만 사용하되, **최소 1개 이상** 있어야 한다.

| 산출물 파일 | 추출 항목 |
|------------|----------|
| `sales_summary.md` | 총매출, 전월 대비 증감률, 매출 1위 담당자, 취소 건수·비율 |
| `profitability_report.html` | 총이익, 평균 이익률, 이익률 최하위 카테고리 |
| `sales_dashboard.html` | KPI 4종 (총매출·평균이익률·취소율·총주문건수) — sales_summary와 중복 시 대시보드 값 우선 |
| `campaign_report.md` | 최고 성과 채널, 최고/개선필요 캠페인 |
| `issue_report.txt` | 주의 항목 총건수, 긴급 이슈 1줄 요약 |

## 표준 출력 형태 (필수)

아래 구조·스타일·섹션 순서를 **반드시** 따른다.

- **파일**: `output/executive_mailing.html`, UTF-8.
- **호환성**: 이메일 클라이언트(Gmail, Outlook) 호환을 위해 **인라인 CSS만** 사용한다. `<style>` 블록, 외부 CSS, JavaScript, `<script>` 태그 일체 금지.
- **레이아웃**: 단일 `<table>` 기반 레이아웃, 최대 너비 `640px`, 중앙 정렬.
- **색상**: 배경 `#f5f6f8`, 본문 카드 `#ffffff`, 강조색 `#1F4E79`, 긍정 `#2e7d32`, 부정 `#c62828`.
- **구성 (위→아래 순서 고정)**:

### 1. 헤더
- 제목: `영업/마케팅 주간 리포트`
- 부제: `YYYY-MM-DD 기준 | 데이터: {파일명}`
- 배경 `#1F4E79`, 글자 `#ffffff`, 패딩 `24px`.

### 2. 핵심 KPI (카드 2×2 그리드)
- 4개 셀을 `<table>` 2행 2열로 배치.
- 각 셀: 라벨(작은 회색) + 숫자(큰 볼드) + 보조 텍스트(전월대비 등).
- 셀 순서:

| 위치 | 라벨 | 값 | 보조 |
|------|------|----|------|
| 좌상 | 총매출 | `N,NNN,NNN원` | `전월 대비 ▲X.X%` (증가 초록, 감소 빨강) |
| 우상 | 총이익 | `N,NNN,NNN원` | `이익률 X.X%` |
| 좌하 | 총주문 | `N건` | `취소 N건 (X.X%)` |
| 우하 | 최고 채널 | `{채널명}` | `매출 비중 X.X%` |

- 산출물이 부족하여 값을 구할 수 없는 셀은 `—`으로 표시한다.

### 3. 실적 하이라이트 (불릿 리스트)
- 제목: `주요 실적` (좌측 `#1F4E79` 세로선 4px 장식).
- 아래 항목 중 데이터가 있는 것만 포함 (최소 2개, 최대 5개):
  - 매출 1위 담당자: `{이름} — {매출액}원 (전체 N.N%)`
  - 최고 성과 캠페인: `{캠페인명} — {매출액}원`
  - 이익률 최하위 카테고리: `{카테고리} — 이익률 X.X% (주의)`
  - 개선 필요 캠페인: `{캠페인명} — 취소/반품률 X.X%`

### 4. 주의 사항 (조건부)
- `issue_report.txt`가 있고 주의 항목이 1건 이상일 때만 표시.
- 제목: `주의 사항`, 배경 `#fff3e0`, 좌측 테두리 `4px solid #e65100`.
- 내용: 긴급 이슈 1줄 + 주의 항목 총건수.
- 이슈가 없으면 이 섹션 자체를 생략한다.

### 5. 푸터
- `이 리포트는 자동 생성되었습니다.` + `상세 분석은 첨부 파일을 참고해 주세요.`
- 글자 `#999999`, 크기 `12px`, 상단 구분선 `1px solid #e0e0e0`.

## 출력 템플릿 (뼈대)

```html
<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>영업/마케팅 주간 리포트</title>
</head>
<body style="margin:0; padding:0; background:#f5f6f8; font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:24px 16px;">

      <!-- 본문 카드 시작 -->
      <table width="640" cellpadding="0" cellspacing="0" style="background:#ffffff; border-radius:8px; overflow:hidden;">

        <!-- 1. 헤더 -->
        <tr>
          <td style="background:#1F4E79; color:#ffffff; padding:24px 32px;">
            <h1 style="margin:0; font-size:22px;">영업/마케팅 주간 리포트</h1>
            <p style="margin:8px 0 0; font-size:13px; opacity:0.85;">YYYY-MM-DD 기준 | 데이터: {파일명}</p>
          </td>
        </tr>

        <!-- 2. 핵심 KPI 2×2 -->
        <tr>
          <td style="padding:24px 32px;">
            <table width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">총매출</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">N,NNN,NNN원</strong><br>
                  <span style="font-size:12px; color:#2e7d32;">▲X.X% 전월 대비</span>
                </td>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">총이익</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">N,NNN,NNN원</strong><br>
                  <span style="font-size:12px; color:#666;">이익률 X.X%</span>
                </td>
              </tr>
              <tr>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">총주문</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">N건</strong><br>
                  <span style="font-size:12px; color:#c62828;">취소 N건 (X.X%)</span>
                </td>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">최고 채널</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">{채널명}</strong><br>
                  <span style="font-size:12px; color:#666;">매출 비중 X.X%</span>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- 3. 실적 하이라이트 -->
        <tr>
          <td style="padding:0 32px 24px;">
            <h2 style="font-size:16px; color:#1F4E79; border-left:4px solid #1F4E79; padding-left:12px; margin:0 0 12px;">주요 실적</h2>
            <ul style="margin:0; padding-left:20px; font-size:14px; color:#333; line-height:2;">
              <li>매출 1위: <strong>{담당자}</strong> — {매출액}원 (전체 N.N%)</li>
              <li>최고 캠페인: <strong>{캠페인명}</strong> — {매출액}원</li>
              <!-- 데이터 있는 항목만 -->
            </ul>
          </td>
        </tr>

        <!-- 4. 주의 사항 (이슈 있을 때만) -->
        <tr>
          <td style="padding:0 32px 24px;">
            <div style="background:#fff3e0; border-left:4px solid #e65100; padding:16px; border-radius:4px;">
              <strong style="color:#e65100; font-size:14px;">주의 사항</strong>
              <p style="margin:8px 0 0; font-size:13px; color:#333;">{긴급 이슈 요약} (주의 항목 총 N건)</p>
            </div>
          </td>
        </tr>

        <!-- 5. 푸터 -->
        <tr>
          <td style="padding:16px 32px; border-top:1px solid #e0e0e0;">
            <p style="margin:0; font-size:12px; color:#999;">이 리포트는 자동 생성되었습니다.</p>
            <p style="margin:4px 0 0; font-size:12px; color:#999;">상세 분석은 첨부 파일을 참고해 주세요.</p>
          </td>
        </tr>

      </table>
      <!-- 본문 카드 끝 -->

    </td></tr>
  </table>
</body>
</html>
```

## 작성 규칙

- **금액**: 천 단위 콤마 + `원` (예: `1,234,567원`)
- **비율**: 소수점 1자리 + `%` (예: `12.3%`)
- **증감 표시**: 증가 `▲` + 초록 `#2e7d32`, 감소 `▼` + 빨강 `#c62828`
- **데이터 부족 시**: 해당 셀/항목에 `—` 표시, 섹션 자체가 비면 섹션 생략
- **취소 건**: 매출/이익 집계에서 제외 (기존 스킬과 동일)
- **메일 호환**: 인라인 CSS만 사용, `<table>` 레이아웃, 이미지/JS/외부 리소스 금지

## 다른 스킬과의 관계

| 순서 | 스킬 | 역할 |
|------|------|------|
| 0 | csv-data-quality | 데이터 사전 점검 |
| 1~5 | sales-summary 외 4종 | 상세 분석·리포트 생성 |
| **6** | **executive-mailing (본 스킬)** | **산출물 종합 → 경영진 이메일 발송용 요약** |

본 스킬은 분석을 직접 수행하지 않고, 기존 산출물의 핵심 값을 **추출·요약**하는 마지막 단계다.
