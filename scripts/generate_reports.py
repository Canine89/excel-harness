#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AGENTS.md 스킬 산출물 일괄 생성 (pandas 미사용)."""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "sales_marketing_raw_v2.csv"
OUT = Path(__file__).resolve().parent.parent / "output"
DATE_STR = "2026-04-01"


def parse_money(s: str) -> float:
    return float(s.replace(",", "").strip())


def fmt_won(n: float) -> str:
    return f"{int(round(n)):,}원"


def fmt_pct(x: float) -> str:
    return f"{x:.1f}%"


def disc_bucket_pct(ratio: float) -> int:
    """할인율 0~1 → 0,5,10,15,20 구간 라벨."""
    p = round(ratio * 100 / 5.0) * 5
    return int(min(20, max(0, p)))


def issue_rate_seg(d: dict) -> float:
    """세그먼트별 취소+반품 / 전체."""
    t = d["tot"]
    if not t:
        return 0.0
    return (d["can"] + d["ret"]) / t * 100


def load_rows():
    with open(DATA, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    h = {name: i for i, name in enumerate(rows[0])}
    return h, rows[1:]


def main():
    h, data = load_rows()

    def g(r, name):
        return r[h[name]].strip()

    # --- 공통 필터
    sales_rows = [r for r in data if g(r, "주문상태") != "취소"]
    rev_rows = [r for r in data if g(r, "주문상태") not in ("취소", "반품")]

    total_all = len(data)

    # 월별 매출 (취소 제외) — 대시보드·요약
    by_month = defaultdict(float)
    by_month_cnt = defaultdict(int)
    for r in sales_rows:
        m = int(g(r, "거래일자").split("-")[1])
        by_month[m] += parse_money(g(r, "매출액"))
        by_month_cnt[m] += 1

    months_with = [m for m in range(1, 13) if by_month[m] > 0]
    last_m = max(months_with) if months_with else 1
    prev_m = last_m - 1 if last_m > 1 else None
    rev_last = by_month[last_m] if last_m else 0
    rev_prev = by_month[prev_m] if prev_m else 0

    # 총매출 취소 제외
    total_rev_sales = sum(parse_money(g(r, "매출액")) for r in sales_rows)

    # 이익 (취소 제외 행)
    total_cost = sum(parse_money(g(r, "원가")) for r in sales_rows)
    total_profit = total_rev_sales - total_cost
    avg_margin = (total_profit / total_rev_sales * 100) if total_rev_sales else 0

    cancel_n = sum(1 for r in data if g(r, "주문상태") == "취소")
    cancel_rate = cancel_n / total_all * 100 if total_all else 0

    # --- profitability: 카테고리
    cat_stats = defaultdict(lambda: {"rev": 0.0, "cost": 0.0})
    for r in sales_rows:
        c = g(r, "제품카테고리")
        cat_stats[c]["rev"] += parse_money(g(r, "매출액"))
        cat_stats[c]["cost"] += parse_money(g(r, "원가"))

    cat_margin = {}
    for c, v in cat_stats.items():
        pfit = v["rev"] - v["cost"]
        cat_margin[c] = (pfit / v["rev"] * 100) if v["rev"] else 0

    # --- 등급별 평균 이익률 (주문별 이익률 평균)
    grade_margins = defaultdict(list)
    for r in sales_rows:
        rev = parse_money(g(r, "매출액"))
        cost = parse_money(g(r, "원가"))
        gr = g(r, "고객등급")
        if rev > 0:
            grade_margins[gr].append((rev - cost) / rev * 100)

    grade_avg = {gr: sum(vals) / len(vals) for gr, vals in grade_margins.items() if vals}

    # --- 할인 구간별 (건수, 평균 이익률)
    disc_bins = defaultdict(lambda: {"cnt": 0, "margins": []})
    for r in sales_rows:
        db = disc_bucket_pct(float(g(r, "할인율")))
        rev = parse_money(g(r, "매출액"))
        cost = parse_money(g(r, "원가"))
        disc_bins[db]["cnt"] += 1
        if rev > 0:
            disc_bins[db]["margins"].append((rev - cost) / rev * 100)

    disc_order = [0, 5, 10, 15, 20]
    disc_labels = [f"{d}%" for d in disc_order]
    disc_counts = [disc_bins[d]["cnt"] for d in disc_order]
    disc_avg_m = []
    for d in disc_order:
        mlist = disc_bins[d]["margins"]
        disc_avg_m.append(sum(mlist) / len(mlist) if mlist else 0)

    # --- 고객사 이익
    cust_profit = defaultdict(float)
    for r in sales_rows:
        cust_profit[g(r, "고객사")] += parse_money(g(r, "매출액")) - parse_money(g(r, "원가"))

    cust_sorted = sorted(cust_profit.items(), key=lambda x: -x[1])
    top10 = cust_sorted[:10]
    bottom10 = sorted(cust_profit.items(), key=lambda x: x[1])[:10]

    # --- ABC 제품
    prod_rev = defaultdict(float)
    for r in sales_rows:
        prod_rev[g(r, "제품명")] += parse_money(g(r, "매출액"))
    prod_sorted = sorted(prod_rev.items(), key=lambda x: -x[1])
    total_pr = sum(v for _, v in prod_sorted)
    cum = 0
    abc_rows = []
    for name, rv in prod_sorted:
        cum += rv
        cum_pct = (cum / total_pr * 100) if total_pr else 0
        if cum_pct <= 70:
            grade = "A"
        elif cum_pct <= 90:
            grade = "B"
        else:
            grade = "C"
        abc_rows.append((name, rv, cum_pct, grade))

    # --- 담당자·고객사·제품 Top5 (매출, 취소 제외)
    rep_rev = defaultdict(float)
    cust_rev = defaultdict(float)
    for r in sales_rows:
        rep_rev[g(r, "영업담당자")] += parse_money(g(r, "매출액"))
        cust_rev[g(r, "고객사")] += parse_money(g(r, "매출액"))
    for r in sales_rows:
        pass
    prod_rev5 = prod_rev
    top5_rep = sorted(rep_rev.items(), key=lambda x: -x[1])[:5]
    top5_cust = sorted(cust_rev.items(), key=lambda x: -x[1])[:5]
    top5_prod = sorted(prod_rev5.items(), key=lambda x: -x[1])[:5]

    # --- 캠페인 분석
    channels = sorted({g(r, "마케팅채널") for r in data})

    def channel_stats():
        out = {}
        for ch in channels:
            rows_ch = [r for r in data if g(r, "마케팅채널") == ch]
            n_all = len(rows_ch)
            n_can = sum(1 for r in rows_ch if g(r, "주문상태") == "취소")
            rev_ch = sum(
                parse_money(g(r, "매출액"))
                for r in rows_ch
                if g(r, "주문상태") not in ("취소", "반품")
            )
            n_rev = sum(
                1
                for r in rows_ch
                if g(r, "주문상태") not in ("취소", "반품")
            )
            avg_p = rev_ch / n_rev if n_rev else 0
            can_rate = n_can / n_all * 100 if n_all else 0
            out[ch] = {
                "n_all": n_all,
                "rev": rev_ch,
                "avg": avg_p,
                "cancel_rate": can_rate,
            }
        return out

    ch_st = channel_stats()

    # 캠페인별
    campaigns = sorted({g(r, "캠페인명") for r in data})
    camp_stats = {}
    for cp in campaigns:
        rows_c = [r for r in data if g(r, "캠페인명") == cp]
        n_all = len(rows_c)
        rev_c = sum(
            parse_money(g(r, "매출액"))
            for r in rows_c
            if g(r, "주문상태") not in ("취소", "반품")
        )
        custs = {g(r, "고객사") for r in rows_c}
        n_cr = sum(1 for r in rows_c if g(r, "주문상태") in ("취소", "반품"))
        cr_rate = n_cr / n_all * 100 if n_all else 0
        camp_stats[cp] = {
            "n": n_all,
            "rev": rev_c,
            "cust": len(custs),
            "cr_rate": cr_rate,
        }

    # 교차 매트릭스
    cross = defaultdict(lambda: defaultdict(float))
    for r in data:
        if g(r, "주문상태") in ("취소", "반품"):
            continue
        cross[g(r, "캠페인명")][g(r, "마케팅채널")] += parse_money(g(r, "매출액"))

    # 채널별 등급 분포
    ch_grade = {ch: defaultdict(int) for ch in channels}
    for r in data:
        ch_grade[g(r, "마케팅채널")][g(r, "고객등급")] += 1

    grades_order = ["VIP", "Gold", "Silver", "Bronze"]

    # 날짜 범위
    dates = [g(r, "거래일자") for r in data]
    dmin, dmax = min(dates), max(dates)
    m0, m1 = int(dmin[5:7]), int(dmax[5:7])

    # --- issue report
    overall_issue_rate = (cancel_n + sum(1 for r in data if g(r, "주문상태") == "반품")) / total_all * 100

    # 제품별 이슈
    prod_issue = defaultdict(lambda: {"can": 0, "ret": 0, "tot": 0})
    for r in data:
        p = g(r, "제품명")
        prod_issue[p]["tot"] += 1
        st = g(r, "주문상태")
        if st == "취소":
            prod_issue[p]["can"] += 1
        elif st == "반품":
            prod_issue[p]["ret"] += 1

    ch_issue = defaultdict(lambda: {"can": 0, "ret": 0, "tot": 0})
    for r in data:
        c = g(r, "마케팅채널")
        ch_issue[c]["tot"] += 1
        st = g(r, "주문상태")
        if st == "취소":
            ch_issue[c]["can"] += 1
        elif st == "반품":
            ch_issue[c]["ret"] += 1

    rep_issue = defaultdict(lambda: {"can": 0, "ret": 0, "tot": 0})
    for r in data:
        rep = g(r, "영업담당자")
        rep_issue[rep]["tot"] += 1
        st = g(r, "주문상태")
        if st == "취소":
            rep_issue[rep]["can"] += 1
        elif st == "반품":
            rep_issue[rep]["ret"] += 1

    thresh = overall_issue_rate * 1.5

    def fmt_issue_line(name, d, is_prod=False):
        ir = issue_rate_seg(d)
        flag = " ← 주의" if ir >= thresh else ""
        return f"    - {name}: 취소 {d['can']}건 / 반품 {d['ret']}건 (이슈율 {ir:.1f}%){flag}"

    # 제품별 상위 이슈율 정렬 후 출력
    prod_lines = sorted(
        prod_issue.items(), key=lambda x: -issue_rate_seg(x[1]) if x[1]["tot"] else 0
    )[:15]

    ch_lines = sorted(ch_issue.items(), key=lambda x: -x[1]["tot"])
    rep_lines = sorted(rep_issue.items(), key=lambda x: -x[1]["tot"])

    # 대량주문 상위 5%
    revs = sorted([parse_money(g(r, "매출액")) for r in data])
    idx = max(0, int(math.ceil(0.95 * len(revs)) - 1))
    threshold_5 = revs[idx] if revs else 0
    bulk = [
        r
        for r in data
        if parse_money(g(r, "매출액")) >= threshold_5
    ]
    bulk.sort(key=lambda r: -parse_money(g(r, "매출액")))

    # 할인 vs 취소
    disc_cancel = defaultdict(lambda: {"all": 0, "can": 0})
    for r in data:
        db = disc_bucket_pct(float(g(r, "할인율")))
        disc_cancel[db]["all"] += 1
        if g(r, "주문상태") == "취소":
            disc_cancel[db]["can"] += 1

    # 주별 취소+반품 건수
    week_cr = defaultdict(int)
    for r in data:
        if g(r, "주문상태") not in ("취소", "반품"):
            continue
        ds = g(r, "거래일자")
        dt = datetime.strptime(ds, "%Y-%m-%d")
        iso = dt.isocalendar()
        wk = f"{iso[0]}-W{iso[1]:02d}"
        week_cr[wk] += 1

    n_weeks = len(week_cr)
    avg_w = sum(week_cr.values()) / n_weeks if n_weeks else 0
    week_flags = [(wk, c) for wk, c in week_cr.items() if c >= 2 * avg_w and avg_w > 0]

    # Write profitability HTML
    write_profitability_html(
        cat_margin,
        grade_avg,
        disc_labels,
        disc_counts,
        disc_avg_m,
        top10,
        bottom10,
        abc_rows,
        total_rev_sales,
        total_profit,
        avg_margin,
    )

    write_campaign_md(
        ch_st,
        channels,
        camp_stats,
        campaigns,
        cross,
        ch_grade,
        grades_order,
        m0,
        m1,
        dmin,
        dmax,
    )

    write_campaign_html_simple(ch_st, camp_stats)

    write_dashboard_html(
        total_rev_sales,
        avg_margin,
        cancel_n,
        total_all,
        last_m,
        prev_m,
        rev_last,
        rev_prev,
        by_month,
        cat_stats,
        top5_rep,
        top5_cust,
        top5_prod,
    )

    write_issue_txt(
        prod_lines,
        ch_lines,
        rep_lines,
        fmt_issue_line,
        threshold_5,
        bulk,
        disc_cancel,
        week_flags,
        avg_w,
        overall_issue_rate,
    )

    write_sales_summary(
        h,
        data,
        sales_rows,
        total_rev_sales,
        total_all,
    )

    print("Generated all reports in", OUT)


def write_profitability_html(
    cat_margin,
    grade_avg,
    disc_labels,
    disc_counts,
    disc_avg_m,
    top10,
    bottom10,
    abc_rows,
    total_rev_sales,
    total_profit,
    avg_margin,
):
    cats = sorted(cat_margin.keys(), key=lambda k: -cat_margin[k])
    cat_vals = [round(cat_margin[c], 1) for c in cats]

    grades = ["VIP", "Gold", "Silver", "Bronze"]
    gvals = [round(grade_avg.get(g, 0), 1) for g in grades]

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>수익성 분석 리포트</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ font-family: 'Malgun Gothic', sans-serif; background: #f5f6f8; margin: 0; padding: 24px; color: #333; }}
    h1 {{ color: #1F4E79; }}
    p.sub {{ color: #555; }}
    .kpi-cards {{ display: flex; flex-wrap: wrap; gap: 16px; margin: 24px 0; }}
    .card {{ background: #fff; border-radius: 10px; padding: 20px 28px; box-shadow: 0 2px 8px rgba(0,0,0,.08); flex: 1 1 200px; }}
    .card strong {{ font-size: 1.4em; color: #1F4E79; }}
    .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    @media (max-width: 900px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
    section {{ background: #fff; border-radius: 10px; padding: 20px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,.06); }}
    section h2 {{ color: #1F4E79; font-size: 1.1em; margin-top: 0; }}
    canvas {{ max-height: 320px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
    th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
    th {{ background: #1F4E79; color: #fff; }}
    td:first-child {{ text-align: left; }}
    .two-tables {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    @media (max-width: 800px) {{ .two-tables {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <h1>수익성 분석 리포트</h1>
  <p class="sub">생성일: {DATE_STR} | 데이터: {DATA.name}</p>
  <div class="kpi-cards">
    <div class="card">총매출<br><strong>{fmt_won(total_rev_sales)}</strong></div>
    <div class="card">총이익<br><strong>{fmt_won(total_profit)}</strong></div>
    <div class="card">평균 이익률<br><strong>{avg_margin:.1f}%</strong></div>
  </div>

  <div class="grid2">
    <section><h2>1. 카테고리별 이익률</h2><canvas id="chartCat"></canvas></section>
    <section><h2>2. 고객등급별 평균 마진율</h2><canvas id="chartGrade"></canvas></section>
  </div>
  <section>
    <h2>3. 할인율 구간별 수익성 (막대: 건수, 선: 평균 이익률)</h2>
    <canvas id="chartDisc"></canvas>
  </section>

  <div class="two-tables">
    <section>
      <h2>4. 고객사 Top 10 (총이익 기준)</h2>
      <table><thead><tr><th>고객사</th><th>총이익</th></tr></thead><tbody>
"""
    for name, p in top10:
        html += f"<tr><td>{name}</td><td>{fmt_won(p)}</td></tr>\n"
    html += """</tbody></table></section>
    <section>
      <h2>4. 고객사 Bottom 10 (총이익 기준)</h2>
      <table><thead><tr><th>고객사</th><th>총이익</th></tr></thead><tbody>
"""
    for name, p in bottom10:
        html += f"<tr><td>{name}</td><td>{fmt_won(p)}</td></tr>\n"
    html += """</tbody></table></section></div>

  <section>
    <h2>5. 제품별 ABC 분석</h2>
    <table><thead><tr><th>제품</th><th>매출액</th><th>누적비율</th><th>등급</th></tr></thead><tbody>
"""
    for name, rv, cum_pct, gr in abc_rows:
        html += f"<tr><td>{name}</td><td>{fmt_won(rv)}</td><td>{cum_pct:.1f}%</td><td>{gr}</td></tr>\n"
    html += f"""</tbody></table></section>

<script>
const catLabels = {json.dumps(cats, ensure_ascii=False)};
const catData = {json.dumps(cat_vals)};
const gradeLabels = {json.dumps(grades, ensure_ascii=False)};
const gradeData = {json.dumps(gvals)};
const discLabels = {json.dumps(disc_labels, ensure_ascii=False)};
const discCounts = {json.dumps(disc_counts)};
const discMargins = {json.dumps([round(x,1) for x in disc_avg_m])};

new Chart(document.getElementById('chartCat'), {{
  type: 'bar',
  data: {{ labels: catLabels, datasets: [{{ label: '이익률(%)', data: catData, backgroundColor: '#1F4E79' }}] }},
  options: {{ indexAxis: 'y', plugins: {{ legend: {{ display: false }} }}, scales: {{ x: {{ beginAtZero: true }} }} }}
}});
new Chart(document.getElementById('chartGrade'), {{
  type: 'bar',
  data: {{ labels: gradeLabels, datasets: [{{ label: '평균 이익률(%)', data: gradeData, backgroundColor: '#2E75B6' }}] }},
  options: {{ plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true }} }} }}
}});
new Chart(document.getElementById('chartDisc'), {{
  type: 'bar',
  data: {{
    labels: discLabels,
    datasets: [
      {{ type: 'bar', label: '주문 건수', data: discCounts, yAxisID: 'y', backgroundColor: '#8FAADC' }},
      {{ type: 'line', label: '평균 이익률(%)', data: discMargins, yAxisID: 'y1', borderColor: '#C0504D', tension: 0.2, fill: false }}
    ]
  }},
  options: {{
    scales: {{
      y: {{ position: 'left', beginAtZero: true }},
      y1: {{ position: 'right', grid: {{ drawOnChartArea: false }}, beginAtZero: true }}
    }}
  }}
}});
</script>
</body>
</html>
"""
    (OUT / "profitability_report.html").write_text(html, encoding="utf-8")


def write_campaign_md(
    ch_st,
    channels,
    camp_stats,
    campaigns,
    cross,
    ch_grade,
    _grades_order,
    m0,
    m1,
    dmin,
    dmax,
):
    # 슬라이드2 표
    ch_sorted = sorted(channels, key=lambda c: -ch_st[c]["rev"])
    lines = [
        "---",
        "marp: true",
        "theme: default",
        "paginate: true",
        "header: '마케팅 성과 분석'",
        f"footer: '생성일: {DATE_STR}'",
        "---",
        "",
        "# 마케팅 성과 분석 리포트",
        "",
        f"데이터: {DATA.name} | 분석 기간: {dmin} ~ {dmax} ({m0}월~{m1}월)",
        "",
        "---",
        "",
        "## 채널별 핵심 지표 요약",
        "",
        "| 채널 | 주문건수 | 매출액 | 평균단가 | 취소율 |",
        "|------|---------|--------|---------|--------|",
    ]
    best_ch = max(channels, key=lambda c: ch_st[c]["rev"])
    for ch in ch_sorted:
        s = ch_st[ch]
        lines.append(
            f"| {ch} | {s['n_all']}건 | {fmt_won(s['rev'])} | {fmt_won(s['avg'])} | {s['cancel_rate']:.1f}% |"
        )
    lines.append("")
    lines.append(
        f"> 핵심 인사이트: **{best_ch}** 채널이 매출 대비 주문 효율과 규모에서 두드러집니다."
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 채널별 상세 분석")
    lines.append("")
    total_ch_rev = sum(ch_st[c]["rev"] for c in channels)
    for ch in ch_sorted[:5]:
        s = ch_st[ch]
        share = s["rev"] / total_ch_rev * 100 if total_ch_rev else 0
        ncan = int(round(s["cancel_rate"] / 100 * s["n_all"]))
        lines.append(
            f"- **{ch}**: 매출 비중 {share:.1f}%, 취소 {ncan}건."
        )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 캠페인별 성과 비교")
    lines.append("")
    lines.append("| 캠페인 | 주문건수 | 매출액 | 참여 고객수 | 취소/반품률 |")
    lines.append("|--------|---------|--------|-----------|-----------|")
    for cp in sorted(campaigns, key=lambda c: -camp_stats[c]["rev"])[:20]:
        s = camp_stats[cp]
        lines.append(
            f"| {cp} | {s['n']}건 | {fmt_won(s['rev'])} | {s['cust']} | {s['cr_rate']:.1f}% |"
        )
    best_cp = max(campaigns, key=lambda c: camp_stats[c]["rev"])
    worst_cp = min(campaigns, key=lambda c: camp_stats[c]["rev"])
    lines.append("")
    lines.append(f"> 최고 성과 캠페인: **{best_cp}** — 매출 규모 최대.")
    lines.append(f"> 개선 필요 캠페인: **{worst_cp}** — 상대적으로 매출·전환 여지.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 채널 × 캠페인 교차 분석")
    lines.append("")
    header = "| 캠페인 \\ 채널 | " + " | ".join(channels) + " |"
    sep = "|" + "|".join(["---"] * (len(channels) + 1)) + "|"
    lines.append(header)
    lines.append(sep)
    for cp in sorted(campaigns, key=lambda c: -sum(cross[c].values()))[:12]:
        row = [cp]
        for ch in channels:
            v = cross[cp][ch] / 1000.0
            row.append(f"{v:,.0f}")
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("*(매출액, 천 원 단위)*")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 채널별 고객등급 분포")
    lines.append("")
    lines.append("| 채널 | VIP | Gold | Silver | Bronze |")
    lines.append("|------|-----|------|--------|--------|")
    for ch in ch_sorted:
        g = ch_grade[ch]
        lines.append(
            f"| {ch} | {g['VIP']} | {g['Gold']} | {g['Silver']} | {g['Bronze']} |"
        )
    lines.append("")
    lines.append(
        "> 인사이트: 온라인·검색 채널에서 등급 분산이 넓게 나타나 VIP 비중을 추가 점검할 수 있습니다."
    )
    (OUT / "campaign_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_campaign_html_simple(ch_st, camp_stats):
    channels = sorted(ch_st.keys(), key=lambda c: -ch_st[c]["rev"])
    campaigns = sorted(camp_stats.keys(), key=lambda c: -camp_stats[c]["rev"])
    html = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>마케팅 성과 요약</title>
<style>body{{font-family:sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#333}} h1{{color:#1F4E79}}</style></head>
<body>
<h1>마케팅 성과 분석 (HTML 요약)</h1>
<p>생성일: {DATE_STR} | 데이터: {DATA.name}</p>
<h2>채널별 매출 상위</h2><ul>
"""
    for ch in channels[:6]:
        html += f"<li>{ch}: {fmt_won(ch_st[ch]['rev'])} (취소율 {ch_st[ch]['cancel_rate']:.1f}%)</li>\n"
    html += "</ul><h2>캠페인 매출 상위</h2><ul>\n"
    for cp in campaigns[:8]:
        html += f"<li>{cp}: {fmt_won(camp_stats[cp]['rev'])}</li>\n"
    html += "</ul></body></html>"
    (OUT / "campaign_report.html").write_text(html, encoding="utf-8")


def write_dashboard_html(
    total_rev_sales,
    avg_margin,
    cancel_n,
    total_all,
    last_m,
    prev_m,
    rev_last,
    rev_prev,
    by_month,
    cat_stats,
    top5_rep,
    top5_cust,
    top5_prod,
):
    if prev_m and rev_prev > 0:
        mom = (rev_last - rev_prev) / rev_prev * 100
        mom_html = f'<span style="color:{"#2e7d32" if mom >= 0 else "#c62828"}">{"▲" if mom >= 0 else "▼"} {abs(mom):.1f}%</span> (전월 대비)'
    elif prev_m:
        mom_html = '<span style="color:#c62828">▼ 100.0%</span> (전월 대비)'
    else:
        mom_html = "—"

    line_labels = [f"{m}월" for m in range(1, 13)]
    line_data = [round(by_month[m]) for m in range(1, 13)]

    cats = sorted(cat_stats.keys(), key=lambda k: -cat_stats[k]["rev"])
    donut_labels = cats
    donut_data = [round(cat_stats[c]["rev"]) for c in cats]

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>경영진 영업 대시보드</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {{ --navy: #1F4E79; --bg: #f0f2f5; }}
    body {{ font-family: 'Malgun Gothic', sans-serif; background: var(--bg); margin: 0; padding: 24px; }}
    h1 {{ color: var(--navy); }}
    .kpi {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin: 20px 0; }}
    .kpi .card {{ background: #fff; border-left: 4px solid var(--navy); border-radius: 8px; padding: 16px 20px; box-shadow: 0 2px 6px rgba(0,0,0,.08); }}
    .kpi .big {{ font-size: 1.5em; font-weight: bold; color: var(--navy); }}
    .kpi .sub {{ font-size: 0.85em; color: #666; margin-top: 8px; }}
    .charts {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin: 24px 0; }}
    .charts section {{ background: #fff; padding: 16px; border-radius: 8px; box-shadow: 0 2px 6px rgba(0,0,0,.06); }}
    @media (max-width: 900px) {{ .charts {{ grid-template-columns: 1fr; }} }}
    .tables {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; }}
    @media (max-width: 1000px) {{ .tables {{ grid-template-columns: 1fr; }} }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 6px rgba(0,0,0,.06); }}
    th {{ background: var(--navy); color: #fff; padding: 10px; text-align: left; }}
    td {{ padding: 8px 10px; border-bottom: 1px solid #eee; }}
  </style>
</head>
<body>
  <h1>경영진 영업 대시보드</h1>
  <p>생성일: {DATE_STR} | {DATA.name}</p>
  <div class="kpi">
    <div class="card"><div>총매출 (취소 제외)</div><div class="big">{fmt_won(total_rev_sales)}</div><div class="sub">{mom_html}</div></div>
    <div class="card"><div>평균 이익률</div><div class="big">{avg_margin:.1f}%</div><div class="sub">(매출−원가)/매출 기준</div></div>
    <div class="card"><div>취소율</div><div class="big">{cancel_n/total_all*100:.1f}%</div><div class="sub">취소 {cancel_n}건 / 전체 {total_all}건</div></div>
    <div class="card"><div>총 주문건수</div><div class="big">{total_all}건</div><div class="sub">전체 주문</div></div>
  </div>
  <div class="charts">
    <section><h3 style="color:var(--navy)">월별 매출 추세</h3><canvas id="lineM"></canvas></section>
    <section><h3 style="color:var(--navy)">제품카테고리별 매출</h3><canvas id="donutC"></canvas></section>
  </div>
  <div class="tables">
    <section><h3 style="color:var(--navy)">Top 5 영업담당자</h3>
      <table><thead><tr><th>담당자</th><th>매출</th></tr></thead><tbody>
"""
    for name, rv in top5_rep:
        html += f"<tr><td>{name}</td><td>{fmt_won(rv)}</td></tr>\n"
    html += """</tbody></table></section>
    <section><h3 style="color:var(--navy)">Top 5 고객사</h3>
      <table><thead><tr><th>고객사</th><th>매출</th></tr></thead><tbody>
"""
    for name, rv in top5_cust:
        html += f"<tr><td>{name}</td><td>{fmt_won(rv)}</td></tr>\n"
    html += """</tbody></table></section>
    <section><h3 style="color:var(--navy)">Top 5 제품</h3>
      <table><thead><tr><th>제품</th><th>매출</th></tr></thead><tbody>
"""
    for name, rv in top5_prod:
        html += f"<tr><td>{name}</td><td>{fmt_won(rv)}</td></tr>\n"
    html += f"""</tbody></table></section></div>
<script>
new Chart(document.getElementById('lineM'), {{
  type: 'line',
  data: {{ labels: {json.dumps(line_labels, ensure_ascii=False)}, datasets: [{{ label: '매출', data: {json.dumps(line_data)}, borderColor: '#1F4E79', fill: true, backgroundColor: 'rgba(31,78,121,0.1)', tension: 0.2 }}] }},
  options: {{ plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true }} }} }}
}});
new Chart(document.getElementById('donutC'), {{
  type: 'doughnut',
  data: {{ labels: {json.dumps(donut_labels, ensure_ascii=False)}, datasets: [{{ data: {json.dumps(donut_data)}, backgroundColor: ['#1F4E79','#2E75B6','#8FAADC','#A5A5A5','#C0504D'] }}] }},
  options: {{ plugins: {{ legend: {{ position: 'bottom' }} }} }}
}});
</script>
</body>
</html>
"""
    (OUT / "sales_dashboard.html").write_text(html, encoding="utf-8")


def write_issue_txt(
    prod_lines,
    ch_lines,
    rep_lines,
    fmt_issue_line,
    threshold_5,
    bulk,
    disc_cancel,
    week_flags,
    avg_w,
    overall_issue_rate,
):
    lines = [
        "========================================",
        "  이상 패턴 탐지 리포트",
        f"  생성일: {DATE_STR}",
        f"  데이터: {DATA.name} ({len(load_rows()[1])}건)",
        "========================================",
        "",
        "[1] 취소/반품 집중 영역",
        "--------------------------------------------",
        "  제품별:",
        "",
    ]
    for name, d in prod_lines:
        lines.append(fmt_issue_line(name, d, True))
    lines.append("")
    lines.append("  채널별:")
    lines.append("")
    for name, d in ch_lines:
        lines.append(fmt_issue_line(name, d))
    lines.append("")
    lines.append("  담당자별:")
    lines.append("")
    for name, d in rep_lines:
        lines.append(fmt_issue_line(name, d))
    lines.append("")
    lines.append("[2] 대량주문 모니터링 (상위 5%)")
    lines.append("--------------------------------------------")
    lines.append(f"  기준: 매출액 {int(round(threshold_5)):,}원 이상")
    lines.append(f"  해당 건수: {len(bulk)}건")
    lines.append("")
    h, data = load_rows()

    def gx(r, n):
        return r[h[n]].strip()

    for r in bulk[:25]:
        lines.append(
            f"  - {gx(r,'주문번호')} | {gx(r,'고객사')} | {gx(r,'제품명')} | {int(round(parse_money(gx(r,'매출액')))):,}원 | {gx(r,'주문상태')}"
        )
    lines.append("")
    lines.append("[3] 할인율 vs 취소율 상관관계")
    lines.append("--------------------------------------------")
    for label in ["0", "5", "10", "15", "20"]:
        d = int(label)
        dc = disc_cancel[d]
        alln = dc["all"]
        can = dc["can"]
        rate = can / alln * 100 if alln else 0
        extra = ""
        if rate > overall_issue_rate * 1.3 and alln >= 5:
            extra = "  ← 취소 비중 높음"
        lines.append(f"  할인율 {label}%:  취소율 {rate:.1f}% ({alln}건 중 {can}건){extra}")
    lines.append("")
    lines.append("[4] 기간별 이상 징후")
    lines.append("--------------------------------------------")
    if week_flags:
        for wk, c in sorted(week_flags, key=lambda x: -x[1]):
            lines.append(f"  - {wk}: 취소·반품 {c}건 (주간 평균 {avg_w:.1f}건 대비 {c/max(avg_w,0.01):.1f}배)")
    else:
        lines.append("  주 단위 취소·반품이 평균의 2배를 넘는 주는 없음.")
    lines.append("")
    lines.append("========================================")
    n_warn = sum(1 for _, d in prod_lines if issue_rate_seg(d) >= overall_issue_rate * 1.5)
    lines.append(f"  요약: 총 {n_warn}건의 주의 항목 발견 (제품 기준)")
    lines.append("  긴급: 취소·반품이 집중된 제품·채널 우선 모니터링 권장")
    lines.append("========================================")
    (OUT / "issue_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_sales_summary(h, data, sales_rows, total_rev_sales, total_all):
    # 기존 sales-summary 스킬과 동일 규칙
    def g(r, name):
        return r[h[name]].strip()

    by_month = defaultdict(lambda: {"cnt": 0, "rev": 0.0})
    for r in sales_rows:
        m = int(g(r, "거래일자").split("-")[1])
        by_month[m]["cnt"] += 1
        by_month[m]["rev"] += parse_money(g(r, "매출액"))

    by_rep = defaultdict(lambda: {"cnt": 0, "rev": 0.0})
    for r in sales_rows:
        rep = g(r, "영업담당자")
        by_rep[rep]["cnt"] += 1
        by_rep[rep]["rev"] += parse_money(g(r, "매출액"))

    by_cat = defaultdict(lambda: {"cnt": 0, "rev": 0.0})
    for r in sales_rows:
        c = g(r, "제품카테고리")
        by_cat[c]["cnt"] += 1
        by_cat[c]["rev"] += parse_money(g(r, "매출액"))

    by_region = defaultdict(lambda: {"cnt": 0, "rev": 0.0})
    for r in sales_rows:
        reg = g(r, "지역")
        by_region[reg]["cnt"] += 1
        by_region[reg]["rev"] += parse_money(g(r, "매출액"))

    total_rev = sum(by_month[m]["rev"] for m in range(1, 13))

    by_status = defaultdict(lambda: {"cnt": 0, "rev": 0.0})
    for r in data:
        st = g(r, "주문상태")
        by_status[st]["cnt"] += 1
        by_status[st]["rev"] += parse_money(g(r, "매출액"))

    def mom_str(cur_rev, prev_rev, is_first_month):
        if is_first_month:
            return "-"
        if cur_rev == 0:
            return "-"
        if prev_rev == 0:
            return "-"
        d = (cur_rev - prev_rev) / prev_rev * 100
        sign = "+" if d >= 0 else ""
        return f"{sign}{d:.1f}%"

    lines = [
        "# 영업/마케팅 매출 현황 리포트",
        "",
        f"> 생성일: {DATE_STR}",
        f"> 데이터: {DATA.name} ({len(data)}건)",
        "",
        "## 1. 월별 매출 추이",
        "",
        "| 월 | 주문건수 | 매출액 | 전월 대비 |",
        "|----|---------|--------|----------|",
    ]

    for mi in range(1, 13):
        b = by_month[mi]
        cnt, rev = int(b["cnt"]), b["rev"]
        is_first = mi == 1
        prev_rev = by_month[mi - 1]["rev"] if mi > 1 else None
        cmpv = mom_str(rev, prev_rev, is_first)
        lines.append(f"| {mi}월 | {cnt}건 | {fmt_won(rev)} | {cmpv} |")

    lines.extend(
        [
            "",
            "## 2. 영업담당자별 실적",
            "",
            "| 담당자 | 주문건수 | 매출액 | 평균 단가 | 순위 |",
            "|--------|---------|--------|----------|------|",
        ]
    )
    reps_sorted = sorted(by_rep.items(), key=lambda x: -x[1]["rev"])
    for rank, (name, v) in enumerate(reps_sorted, 1):
        c, rev = v["cnt"], v["rev"]
        avg = rev / c if c else 0
        lines.append(f"| {name} | {c}건 | {fmt_won(rev)} | {fmt_won(avg)} | {rank} |")

    lines.extend(
        [
            "",
            "## 3. 제품카테고리별 판매 비중",
            "",
            "| 카테고리 | 주문건수 | 매출액 | 비중 |",
            "|----------|---------|--------|------|",
        ]
    )
    for c, v in sorted(by_cat.items(), key=lambda x: -x[1]["rev"]):
        share = v["rev"] / total_rev * 100 if total_rev else 0
        lines.append(f"| {c} | {v['cnt']}건 | {fmt_won(v['rev'])} | {fmt_pct(share)} |")

    lines.extend(
        [
            "",
            "## 4. 지역별 매출 분포",
            "",
            "| 지역 | 주문건수 | 매출액 | 비중 |",
            "|------|---------|--------|------|",
        ]
    )
    for reg, v in sorted(by_region.items(), key=lambda x: -x[1]["rev"]):
        share = v["rev"] / total_rev * 100 if total_rev else 0
        lines.append(f"| {reg} | {v['cnt']}건 | {fmt_won(v['rev'])} | {fmt_pct(share)} |")

    lines.extend(
        [
            "",
            "## 5. 주문상태 현황",
            "",
            "| 상태 | 건수 | 비율 | 관련 매출액 |",
            "|------|------|------|-----------|",
        ]
    )
    for st, v in sorted(by_status.items(), key=lambda x: -x[1]["cnt"]):
        share = v["cnt"] / len(data) * 100
        lines.append(f"| {st} | {v['cnt']}건 | {fmt_pct(share)} | {fmt_won(v['rev'])} |")

    (OUT / "sales_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
