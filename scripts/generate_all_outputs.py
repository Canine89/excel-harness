# -*- coding: utf-8 -*-
"""sales_marketing_raw_v2.csv 전체 파이프라인 산출물 생성 (csv 모듈만 사용)."""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "sales_marketing_raw_v2.csv"
OUT = ROOT / "output"
TODAY = "2026-04-01"


def parse_row(r: dict) -> dict:
    rev = int(float(r["매출액"]))
    cost = int(float(r["원가"]))
    qty = int(float(r["수량"]))
    unit = int(float(r["단가"]))
    disc = float(r["할인율"])
    st = r["주문상태"].strip()
    d = r["거래일자"].strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", d)
    if not m:
        y, mo, day = 2026, 1, 1
    else:
        y, mo, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        date(y, mo, day)
    except ValueError:
        pass
    return {
        **r,
        "_rev": rev,
        "_cost": cost,
        "_qty": qty,
        "_unit": unit,
        "_disc": disc,
        "_st": st,
        "_month": mo,
        "_date": d,
    }


def fmt_money(n: int) -> str:
    return f"{n:,}원"


def fmt_pct(x: float) -> str:
    return f"{x:.1f}%"


def load_rows():
    rows = []
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        for r in rd:
            rows.append(parse_row(r))
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load_rows()
    n = len(rows)
    fname = CSV_PATH.name

    # ---------- 집계 헬퍼 ----------
    def is_cancel(st: str) -> bool:
        return st == "취소"

    def rev_ex_cancel(r) -> int:
        return 0 if is_cancel(r["_st"]) else r["_rev"]

    # 월별
    monthly_orders = defaultdict(int)
    monthly_rev = defaultdict(int)
    for r in rows:
        monthly_orders[r["_month"]] += 1
        monthly_rev[r["_month"]] += rev_ex_cancel(r)

    months_sorted = sorted(monthly_orders.keys())

    # 담당자
    rep_orders = defaultdict(int)
    rep_rev = defaultdict(int)
    for r in rows:
        rep = r["영업담당자"]
        rep_orders[rep] += 1
        rep_rev[rep] += rev_ex_cancel(r)

    # 카테고리·지역
    cat_orders = defaultdict(int)
    cat_rev = defaultdict(int)
    reg_orders = defaultdict(int)
    reg_rev = defaultdict(int)
    for r in rows:
        cat_orders[r["제품카테고리"]] += 1
        cat_rev[r["제품카테고리"]] += rev_ex_cancel(r)
        reg_orders[r["지역"]] += 1
        reg_rev[r["지역"]] += rev_ex_cancel(r)

    # 주문상태
    st_count = defaultdict(int)
    st_rev = defaultdict(int)
    for r in rows:
        st_count[r["_st"]] += 1
        st_rev[r["_st"]] += r["_rev"]

    total_rev_all_status = sum(r["_rev"] for r in rows)
    total_rev_net = sum(rev_ex_cancel(r) for r in rows)

    # 수익성 (취소 제외)
    prof_rows = [r for r in rows if not is_cancel(r["_st"])]
    total_profit = sum(r["_rev"] - r["_cost"] for r in prof_rows)
    avg_margin = (total_profit / total_rev_net * 100) if total_rev_net else 0.0

    # 카테고리별 이익률
    cat_p = defaultdict(lambda: [0, 0])  # rev, profit
    for r in prof_rows:
        c = r["제품카테고리"]
        cat_p[c][0] += r["_rev"]
        cat_p[c][1] += r["_rev"] - r["_cost"]

    # 등급별 평균 이익률
    gr_p = defaultdict(lambda: [0, 0])
    for r in prof_rows:
        g = r["고객등급"]
        gr_p[g][0] += r["_rev"]
        gr_p[g][1] += r["_rev"] - r["_cost"]

    # 할인 구간
    buckets = [0, 0.05, 0.10, 0.15, 0.20]
    disc_bucket = defaultdict(lambda: {"n": 0, "rev": 0, "profit": 0})
    for r in prof_rows:
        d = r["_disc"]
        b = min(buckets, key=lambda x: abs(x - d)) if d in buckets else round(d, 2)
        # 데이터는 0,0.05,... 만 있음
        key = round(d, 2)
        disc_bucket[key]["n"] += 1
        disc_bucket[key]["rev"] += r["_rev"]
        disc_bucket[key]["profit"] += r["_rev"] - r["_cost"]

    # 고객사 이익
    cust_profit = defaultdict(int)
    for r in prof_rows:
        cust_profit[r["고객사"]] += r["_rev"] - r["_cost"]

    # 제품 ABC
    prod_rev = defaultdict(int)
    for r in prof_rows:
        prod_rev[r["제품명"]] += r["_rev"]
    prod_sorted = sorted(prod_rev.items(), key=lambda x: -x[1])
    total_pr = sum(prod_rev.values())
    cum = 0
    abc_rows = []
    for name, rv in prod_sorted:
        prev_cum_pct = cum / total_pr * 100 if total_pr else 0
        cum += rv
        cr = cum / total_pr * 100 if total_pr else 0
        if prev_cum_pct < 70:
            grade = "A"
        elif prev_cum_pct < 90:
            grade = "B"
        else:
            grade = "C"
        abc_rows.append((name, rv, cr, grade))

    # 캠페인·채널
    ch_orders = defaultdict(int)
    ch_rev = defaultdict(int)
    ch_cancel = defaultdict(int)
    for r in rows:
        ch = r["마케팅채널"]
        ch_orders[ch] += 1
        if r["_st"] not in ("취소", "반품"):
            ch_rev[ch] += r["_rev"]
        if r["_st"] == "취소":
            ch_cancel[ch] += 1

    camp_orders = defaultdict(int)
    camp_rev = defaultdict(int)
    camp_cust = defaultdict(set)
    camp_cb = defaultdict(lambda: [0, 0])  # cancel+return count, total
    for r in rows:
        c = r["캠페인명"]
        camp_orders[c] += 1
        camp_cust[c].add(r["고객사"])
        if r["_st"] not in ("취소", "반품"):
            camp_rev[c] += r["_rev"]
        if r["_st"] in ("취소", "반품"):
            camp_cb[c][0] += 1
        camp_cb[c][1] += 1

    # 채널×캠페인 매트릭스
    channels = sorted(set(r["마케팅채널"] for r in rows))
    campaigns = sorted(set(r["캠페인명"] for r in rows))
    cc_mat = defaultdict(lambda: defaultdict(int))
    for r in rows:
        if r["_st"] not in ("취소", "반품"):
            cc_mat[r["캠페인명"]][r["마케팅채널"]] += r["_rev"]

    # 채널별 등급 분포
    ch_grade = defaultdict(lambda: defaultdict(int))
    for r in rows:
        ch_grade[r["마케팅채널"]][r["고객등급"]] += 1

    # 대시보드: 월별 매출
    line_m = [monthly_rev[m] for m in months_sorted]
    # 전월 대비 (마지막 월)
    last_m = months_sorted[-1]
    prev_m = months_sorted[-2] if len(months_sorted) > 1 else None
    mom_pct = None
    if prev_m and monthly_rev[prev_m]:
        mom_pct = (monthly_rev[last_m] - monthly_rev[prev_m]) / monthly_rev[prev_m] * 100

    cancel_count = st_count.get("취소", 0)
    cancel_rate = cancel_count / n * 100 if n else 0

    # 이슈 탐지
    prod_cr = defaultdict(lambda: [0, 0, 0])  # 취소, 반품, total
    for r in rows:
        p = r["제품명"]
        prod_cr[p][2] += 1
        if r["_st"] == "취소":
            prod_cr[p][0] += 1
        elif r["_st"] == "반품":
            prod_cr[p][1] += 1
    avg_issue = sum((a + b) / t for (a, b, t) in prod_cr.values() if t) / len(prod_cr) if prod_cr else 0

    ch_ir = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        c = r["마케팅채널"]
        ch_ir[c][2] += 1
        if r["_st"] == "취소":
            ch_ir[c][0] += 1
        if r["_st"] == "반품":
            ch_ir[c][1] += 1

    rep_ir = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        rp = r["영업담당자"]
        rep_ir[rp][2] += 1
        if r["_st"] == "취소":
            rep_ir[rp][0] += 1
        if r["_st"] == "반품":
            rep_ir[rp][1] += 1

    # 대량주문 상위 5%
    revs_sorted = sorted([r["_rev"] for r in rows], reverse=True)
    idx = max(0, int(len(revs_sorted) * 0.05) - 1)
    threshold = revs_sorted[idx] if revs_sorted else 0
    large = [r for r in rows if r["_rev"] >= threshold]
    large.sort(key=lambda x: -x["_rev"])

    # 할인 vs 취소
    disc_canc = defaultdict(lambda: [0, 0])
    for r in rows:
        b = round(r["_disc"], 2)
        disc_canc[b][1] += 1
        if r["_st"] == "취소":
            disc_canc[b][0] += 1

    # 주 단위 취소+반품
    week_cb = defaultdict(int)
    week_tot = defaultdict(int)
    for r in rows:
        iso = r["거래일자"]
        week_cb[iso] += 1 if r["_st"] in ("취소", "반품") else 0
        week_tot[iso] += 1
    # 집계를 주차로: 간단히 월-주 인덱스
    from collections import Counter

    wk = defaultdict(lambda: [0, 0])
    for r in rows:
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", r["_date"])
        if m:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            week_key = f"{y}-W{(mo * 4 + d // 7)}"
            wk[week_key][1] += 1
            if r["_st"] in ("취소", "반품"):
                wk[week_key][0] += 1
    avg_w = sum(a / b for a, b in wk.values() if b) / len(wk) if wk else 0
    spike_weeks = [k for k, (a, b) in wk.items() if b and a / b >= avg_w * 2 and a >= 2]

    # ---------- sales_summary.md ----------
    lines = [
        "# 영업/마케팅 매출 현황 리포트",
        "",
        f"> 생성일: {TODAY}",
        f"> 데이터: {fname} ({n}건)",
        "",
        "## 1. 월별 매출 추이",
        "",
        "| 월 | 주문건수 | 매출액 | 전월 대비 |",
        "|----|---------|--------|----------|",
    ]
    prev_rev = None
    for mi in months_sorted:
        mo_rev = monthly_rev[mi]
        mom = "-"
        if prev_rev is not None and prev_rev > 0:
            pct = (mo_rev - prev_rev) / prev_rev * 100
            mom = f"{pct:+.1f}%"
        elif prev_rev is not None and prev_rev == 0 and mo_rev > 0:
            mom = "+100.0%"
        lines.append(
            f"| {mi}월 | {monthly_orders[mi]}건 | {fmt_money(mo_rev)} | {mom} |"
        )
        prev_rev = mo_rev

    rep_rank = sorted(rep_rev.items(), key=lambda x: -x[1])
    lines += ["", "## 2. 영업담당자별 실적", "", "| 담당자 | 주문건수 | 매출액 | 평균 단가 | 순위 |", "|--------|---------|--------|----------|------|"]
    for i, (name, rv) in enumerate(rep_rank, 1):
        cnt_nc = sum(1 for r in rows if r["영업담당자"] == name and not is_cancel(r["_st"]))
        avg_u = rv // cnt_nc if cnt_nc else 0
        lines.append(f"| {name} | {rep_orders[name]}건 | {fmt_money(rv)} | {fmt_money(avg_u)} | {i} |")

    tr_cat = sum(cat_rev.values())
    lines += ["", "## 3. 제품카테고리별 판매 비중", "", "| 카테고리 | 주문건수 | 매출액 | 비중 |", "|----------|---------|--------|------|"]
    for c in sorted(cat_rev.keys(), key=lambda x: -cat_rev[x]):
        pct = cat_rev[c] / tr_cat * 100 if tr_cat else 0
        lines.append(f"| {c} | {cat_orders[c]}건 | {fmt_money(cat_rev[c])} | {fmt_pct(pct)} |")

    tr_reg = sum(reg_rev.values())
    lines += ["", "## 4. 지역별 매출 분포", "", "| 지역 | 주문건수 | 매출액 | 비중 |", "|------|---------|--------|------|"]
    for rg in sorted(reg_rev.keys(), key=lambda x: -reg_rev[x]):
        pct = reg_rev[rg] / tr_reg * 100 if tr_reg else 0
        lines.append(f"| {rg} | {reg_orders[rg]}건 | {fmt_money(reg_rev[rg])} | {fmt_pct(pct)} |")

    lines += ["", "## 5. 주문상태 현황", "", "| 상태 | 건수 | 비율 | 관련 매출액 |", "|------|------|------|-----------|"]
    for st in sorted(st_count.keys(), key=lambda s: -st_count[s]):
        pct = st_count[st] / n * 100 if n else 0
        lines.append(f"| {st} | {st_count[st]}건 | {fmt_pct(pct)} | {fmt_money(st_rev[st])} |")

    (OUT / "sales_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------- profitability_report.html ----------
    cat_margin = {c: (cat_p[c][1] / cat_p[c][0] * 100) if cat_p[c][0] else 0 for c in cat_p}
    worst_cat = min(cat_margin.keys(), key=lambda c: cat_margin[c])
    gr_margin = {g: (gr_p[g][1] / gr_p[g][0] * 100) if gr_p[g][0] else 0 for g in gr_p}
    order_gr = ["VIP", "Gold", "Silver", "Bronze"]
    gr_labels = [g for g in order_gr if g in gr_margin]
    gr_vals = [round(gr_margin[g], 1) for g in gr_labels]

    disc_keys = sorted(disc_bucket.keys())
    db_n = [disc_bucket[k]["n"] for k in disc_keys]
    db_m = [
        (
            disc_bucket[k]["profit"] / disc_bucket[k]["rev"] * 100
            if disc_bucket[k]["rev"]
            else 0
        )
        for k in disc_keys
    ]
    top10 = sorted(cust_profit.items(), key=lambda x: -x[1])[:10]
    bot10 = sorted(cust_profit.items(), key=lambda x: x[1])[:10]

    chart_cat_labels = list(cat_margin.keys())
    chart_cat_data = [round(cat_margin[c], 1) for c in chart_cat_labels]

    html_p = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>수익성 분석 리포트</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ font-family: 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; background: #f5f6f8; margin: 0; padding: 24px; color: #333; }}
    h1 {{ color: #1F4E79; }}
    .sub {{ color: #666; font-size: 14px; }}
    .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    @media (max-width: 900px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
    .kpi-cards {{ display: flex; flex-wrap: wrap; gap: 16px; margin: 20px 0; }}
    .card {{ background: #fff; border-radius: 8px; padding: 16px 20px; box-shadow: 0 1px 4px rgba(0,0,0,.08); flex: 1; min-width: 180px; }}
    .card strong {{ font-size: 22px; color: #1F4E79; }}
    section {{ background: #fff; border-radius: 8px; padding: 20px; margin-bottom: 20px; box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
    h2 {{ color: #1F4E79; font-size: 16px; margin-top: 0; }}
    table {{ border-collapse: collapse; width: 100%; margin-top: 8px; }}
    th, td {{ border: 1px solid #ddd; padding: 8px 10px; text-align: left; }}
    th {{ background: #f0f3f7; color: #1F4E79; }}
    canvas {{ max-height: 320px; }}
  </style>
</head>
<body>
  <h1>수익성 분석 리포트</h1>
  <p class="sub">생성일: {TODAY} | 데이터: {fname}</p>
  <div class="kpi-cards">
    <div class="card">총매출<br><strong>{fmt_money(total_rev_net)}</strong></div>
    <div class="card">총이익<br><strong>{fmt_money(total_profit)}</strong></div>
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
  <div class="grid2">
    <section>
      <h2>4. 고객사 Top 10 (총이익)</h2>
      <table><thead><tr><th>고객사</th><th>총이익</th></tr></thead><tbody>
"""
    for name, p in top10:
        html_p += f"<tr><td>{name}</td><td>{fmt_money(p)}</td></tr>\n"
    html_p += """</tbody></table></section><section><h2>4. 고객사 Bottom 10 (총이익)</h2>
      <table><thead><tr><th>고객사</th><th>총이익</th></tr></thead><tbody>
"""
    for name, p in bot10:
        html_p += f"<tr><td>{name}</td><td>{fmt_money(p)}</td></tr>\n"
    html_p += "</tbody></table></section></div>\n<section><h2>5. 제품별 ABC 분석</h2>\n<table><thead><tr><th>제품</th><th>매출액</th><th>누적비율</th><th>등급</th></tr></thead><tbody>\n"
    cum2 = 0
    for name, rv, cr, gr in abc_rows:
        html_p += f"<tr><td>{name}</td><td>{fmt_money(rv)}</td><td>{fmt_pct(cr)}</td><td>{gr}</td></tr>\n"
    html_p += f"""</tbody></table></section>
<script>
const chartCat = new Chart(document.getElementById('chartCat'), {{
  type: 'bar',
  data: {{
    labels: {json.dumps(chart_cat_labels, ensure_ascii=False)},
    datasets: [{{ label: '이익률(%)', data: {json.dumps(chart_cat_data)}, backgroundColor: '#1F4E79' }}]
  }},
  options: {{ indexAxis: 'y', responsive: true, plugins: {{ legend: {{ display: false }} }} }}
}});
const chartGrade = new Chart(document.getElementById('chartGrade'), {{
  type: 'bar',
  data: {{
    labels: {json.dumps(gr_labels, ensure_ascii=False)},
    datasets: [{{ label: '평균 이익률(%)', data: {json.dumps(gr_vals)}, backgroundColor: '#2E75B6' }}]
  }},
  options: {{ responsive: true, plugins: {{ legend: {{ display: false }} }} }}
}});
const chartDisc = new Chart(document.getElementById('chartDisc'), {{
  type: 'bar',
  data: {{
    labels: {[f'{int(k*100)}%' for k in disc_keys]},
    datasets: [
      {{ type: 'bar', label: '주문 건수', data: {json.dumps(db_n)}, yAxisID: 'y', backgroundColor: '#8FAADC' }},
      {{ type: 'line', label: '평균 이익률(%)', data: {[round(x,1) for x in db_m]}, yAxisID: 'y1', borderColor: '#C55A11', tension: 0.2 }}
    ]
  }},
  options: {{
    responsive: true,
    scales: {{
      y: {{ position: 'left', title: {{ display: true, text: '건수' }} }},
      y1: {{ position: 'right', title: {{ display: true, text: '이익률%' }}, grid: {{ drawOnChartArea: false }} }}
    }}
  }}
}});
</script>
</body>
</html>
"""
    (OUT / "profitability_report.html").write_text(html_p, encoding="utf-8")

    # ---------- campaign_report.md ----------
    best_ch = max(ch_rev.keys(), key=lambda c: ch_rev[c]) if ch_rev else ""
    insight_ch = f"**{best_ch}** 채널이 매출 규모가 가장 크며, 채널 특성에 맞는 캠페인 운영이 유효합니다."

    lines_m = [
        "---",
        "marp: true",
        "theme: default",
        "paginate: true",
        "header: '마케팅 성과 분석'",
        f"footer: '생성일: {TODAY}'",
        "---",
        "",
        "# 마케팅 성과 분석 리포트",
        "",
        f"데이터: {fname} | 월: {months_sorted[0]}월~{months_sorted[-1]}월",
        "",
        "---",
        "",
        "## 채널별 핵심 지표 요약",
        "",
        "| 채널 | 주문건수 | 매출액 | 평균단가 | 취소율 |",
        "|------|---------|--------|---------|--------|",
    ]
    for ch in sorted(ch_orders.keys(), key=lambda x: -ch_rev.get(x, 0)):
        cr = ch_cancel[ch] / ch_orders[ch] * 100 if ch_orders[ch] else 0
        rv = ch_rev[ch]
        cnt_eff = sum(1 for r in rows if r["마케팅채널"] == ch and r["_st"] not in ("취소", "반품"))
        ap = rv // cnt_eff if cnt_eff else 0
        lines_m.append(f"| {ch} | {ch_orders[ch]}건 | {fmt_money(rv)} | {fmt_money(ap)} | {fmt_pct(cr)} |")
    lines_m += ["", f"> 핵심 인사이트: {insight_ch}", "", "---", "", "## 채널별 상세 분석", ""]
    tot_ch = sum(ch_rev.values())
    top_chs = sorted(ch_rev.keys(), key=lambda x: -ch_rev[x])[:5]
    for ch in top_chs:
        pct = ch_rev[ch] / tot_ch * 100 if tot_ch else 0
        cc = ch_cancel[ch]
        lines_m.append(f"- **{ch}**: 매출 비중 {pct:.1f}%, 취소 {cc}건.")
    lines_m += ["", "---", "", "## 캠페인별 성과 비교", "", "| 캠페인 | 주문건수 | 매출액 | 참여 고객수 | 취소/반품률 |", "|--------|---------|--------|-----------|-----------|"]
    best_camp = max(camp_rev.keys(), key=lambda c: camp_rev[c]) if camp_rev else ""
    worst_camp = min(camp_rev.keys(), key=lambda c: camp_rev[c]) if camp_rev else ""
    for c in sorted(camp_orders.keys(), key=lambda x: -camp_rev.get(x, 0)):
        a, t = camp_cb[c]
        rate = a / t * 100 if t else 0
        lines_m.append(
            f"| {c} | {camp_orders[c]}건 | {fmt_money(camp_rev[c])} | {len(camp_cust[c])}명 | {fmt_pct(rate)} |"
        )
    lines_m += [
        "",
        f"> 최고 성과 캠페인: {best_camp} — 매출 및 고객 참여 규모가 가장 큼",
        f"> 개선 필요 캠페인: {worst_camp} — 상대적으로 매출이 낮거나 취소/반품 비중 점검 필요",
        "",
        "---",
        "",
        "## 채널 × 캠페인 교차 분석",
        "",
    ]
    head = "| 캠페인 \\ 채널 | " + " | ".join(channels) + " |"
    sep = "|" + "|".join(["---"] * (len(channels) + 1)) + "|"
    lines_m.append(head)
    lines_m.append(sep)
    for camp in campaigns:
        cells = [camp]
        for ch in channels:
            v = cc_mat[camp][ch]
            cells.append(f"{v:,}")
        lines_m.append("| " + " | ".join(cells) + " |")
    lines_m += ["", "---", "", "## 채널별 고객등급 분포", "", "| 채널 | VIP | Gold | Silver | Bronze |", "|------|-----|------|--------|--------|"]
    grades = ["VIP", "Gold", "Silver", "Bronze"]
    for ch in channels:
        row = [ch] + [str(ch_grade[ch].get(g, 0)) for g in grades]
        lines_m.append("| " + " | ".join(row) + " |")
    lines_m += ["", "> 인사이트: VIP·Gold 비중이 높은 채널은 프리미엄 캠페인에 적합하며, Bronze 유입이 많은 채널은 전환율 개선이 필요합니다.", ""]
    (OUT / "campaign_report.md").write_text("\n".join(lines_m) + "\n", encoding="utf-8")

    # campaign_report.html (요약)
    (OUT / "campaign_report.html").write_text(
        f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><title>캠페인 요약</title></head>
<body style="font-family:sans-serif;padding:24px;"><h1>마케팅 성과 요약 (HTML)</h1>
<p>상세는 <code>campaign_report.md</code> Marp 원고를 참고하세요.</p>
<p>데이터: {fname} | 생성일: {TODAY}</p>
<p>최고 채널 매출: {best_ch}</p>
</body></html>""",
        encoding="utf-8",
    )

    # ---------- sales_dashboard.html ----------
    donut_labels = sorted(cat_rev.keys())
    donut_data = [cat_rev[c] for c in donut_labels]
    top5_rep = sorted(rep_rev.items(), key=lambda x: -x[1])[:5]
    cust_rev = defaultdict(int)
    for r in rows:
        cust_rev[r["고객사"]] += rev_ex_cancel(r)
    top5_cust = sorted(cust_rev.items(), key=lambda x: -x[1])[:5]
    top5_prod = sorted(prod_rev.items(), key=lambda x: -x[1])[:5]

    mom_color = "#2e7d32" if (mom_pct or 0) >= 0 else "#c62828"
    mom_arrow = "▲" if (mom_pct or 0) >= 0 else "▼"
    mom_txt = f'{mom_arrow} {abs(mom_pct):.1f}%' if mom_pct is not None else "—"

    dash = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>경영진 영업 대시보드</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {{ --navy: #1F4E79; --bg: #f0f2f5; }}
    body {{ font-family: 'Apple SD Gothic Neo', sans-serif; background: var(--bg); margin: 0; padding: 24px; }}
    h1 {{ color: var(--navy); }}
    .kpi {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin: 20px 0; }}
    .kpi .card {{ background: #fff; border-left: 4px solid var(--navy); border-radius: 6px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,.1); }}
    .kpi .card strong {{ font-size: 24px; color: var(--navy); }}
    .charts {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    .tables {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; margin-top: 24px; }}
    @media (max-width: 900px) {{ .charts, .tables {{ grid-template-columns: 1fr; }} }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; }}
    th {{ background: var(--navy); color: #fff; padding: 8px; text-align: left; }}
    td {{ padding: 8px; border-bottom: 1px solid #ddd; }}
    canvas {{ max-height: 280px; }}
  </style>
</head>
<body>
  <h1>경영진 영업 대시보드</h1>
  <p>생성일: {TODAY} | {fname}</p>
  <div class="kpi">
    <div class="card"><div>총매출 (취소 제외)</div><strong>{fmt_money(total_rev_net)}</strong><div style="font-size:13px;color:{mom_color}">전월 대비 {mom_txt}</div></div>
    <div class="card"><div>평균 이익률</div><strong>{avg_margin:.1f}%</strong><div style="font-size:12px;color:#666">취소 제외 기준</div></div>
    <div class="card"><div>취소율</div><strong>{fmt_pct(cancel_rate)}</strong><div style="font-size:12px;color:#666">취소 {cancel_count}건 / 전체 {n}건</div></div>
    <div class="card"><div>총 주문건수</div><strong>{n}건</strong></div>
  </div>
  <div class="charts">
    <div><h3 style="color:var(--navy)">월별 매출 추세</h3><canvas id="lineM"></canvas></div>
    <div><h3 style="color:var(--navy)">제품카테고리별 매출</h3><canvas id="donutC"></canvas></div>
  </div>
  <div class="tables">
    <div><h4 style="color:var(--navy)">Top 5 영업담당자</h4><table><tr><th>담당자</th><th>매출</th></tr>
"""
    for name, rv in top5_rep:
        dash += f"<tr><td>{name}</td><td>{fmt_money(rv)}</td></tr>\n"
    dash += "</table></div><div><h4 style=\"color:var(--navy)\">Top 5 고객사</h4><table><tr><th>고객사</th><th>매출</th></tr>\n"
    for name, rv in top5_cust:
        dash += f"<tr><td>{name}</td><td>{fmt_money(rv)}</td></tr>\n"
    dash += "</table></div><div><h4 style=\"color:var(--navy)\">Top 5 제품</h4><table><tr><th>제품</th><th>매출</th></tr>\n"
    for name, rv in top5_prod:
        dash += f"<tr><td>{name}</td><td>{fmt_money(rv)}</td></tr>\n"
    dash += f"""</table></div></div>
<script>
new Chart(document.getElementById('lineM'), {{
  type: 'line',
  data: {{
    labels: {json.dumps([f'{m}월' for m in months_sorted], ensure_ascii=False)},
    datasets: [{{ label: '매출', data: {json.dumps(line_m)}, borderColor: '#1F4E79', fill: false, tension: 0.2 }}]
  }},
  options: {{ responsive: true }}
}});
new Chart(document.getElementById('donutC'), {{
  type: 'doughnut',
  data: {{
    labels: {json.dumps(donut_labels, ensure_ascii=False)},
    datasets: [{{ data: {json.dumps(donut_data)}, backgroundColor: ['#1F4E79','#2E75B6','#8FAADC','#C55A11','#70AD47'] }}]
  }},
  options: {{ responsive: true }}
}});
</script>
</body></html>
"""
    (OUT / "sales_dashboard.html").write_text(dash, encoding="utf-8")

    # ---------- issue_report.txt ----------
    def rate_issue(a, b, t):
        return (a + b) / t * 100 if t else 0

    prod_lines = []
    for p, (a, b, t) in sorted(
        prod_cr.items(), key=lambda x: -rate_issue(x[1][0], x[1][1], x[1][2])
    ):
        ir = rate_issue(a, b, t)
        flag = "  ← 주의" if avg_issue and ir >= avg_issue * 1.5 and t else ""
        prod_lines.append(f"    - {p}: 취소 {a}건 / 반품 {b}건 (이슈율 {ir:.1f}%){flag}")

    avg_ch_cancel = sum(a / t for (a, b, t) in ch_ir.values() if t) / len(ch_ir) if ch_ir else 0
    ch_lines = []
    for c, (a, b, t) in sorted(ch_ir.items(), key=lambda x: -(x[1][0] + x[1][1])):
        c_rate = a / t * 100 if t else 0
        flag = "  ← 주의" if avg_ch_cancel and c_rate >= avg_ch_cancel * 1.5 and t else ""
        ch_lines.append(f"    - {c}: 취소 {a}건 / 반품 {b}건 (취소율 {c_rate:.1f}%){flag}")

    rep_lines = []
    for rp, (a, b, t) in sorted(rep_ir.items(), key=lambda x: -(x[1][0] + x[1][1])):
        rep_lines.append(f"    - {rp}: 취소 {a}건 / 반품 {b}건 (취소율 {a/t*100 if t else 0:.1f}%)")

    warn_count = sum(1 for p, (a, b, t) in prod_cr.items() if rate_issue(a, b, t) >= avg_issue * 1.5 and t)

    disc_lines = []
    max_cr = 0
    max_dk = None
    for dk in sorted(disc_canc.keys()):
        ca, tot = disc_canc[dk]
        pct = ca / tot * 100 if tot else 0
        if tot and pct > max_cr:
            max_cr, max_dk = pct, dk
    for dk in sorted(disc_canc.keys()):
        ca, tot = disc_canc[dk]
        pct = ca / tot * 100 if tot else 0
        extra = "  ← 고할인 구간 취소 비중 점검" if dk == max_dk and max_cr >= 8 else ""
        disc_lines.append(f"  할인율 {int(dk*100)}%: 취소율 {pct:.1f}% ({tot}건 중 {ca}건){extra}")

    spike_txt = "없음 (주 단위 급증 패턴 미탐지)"
    if spike_weeks:
        spike_txt = "\n".join([f"  - {sw}: 취소/반품 집중" for sw in spike_weeks[:3]])

    issue_txt = f"""========================================
  이상 패턴 탐지 리포트
  생성일: {TODAY}
  데이터: {fname} ({n}건)
========================================

[1] 취소/반품 집중 영역
--------------------------------------------
  제품별:

{chr(10).join(prod_lines[:12])}

  채널별:

{chr(10).join(ch_lines)}

  담당자별:

{chr(10).join(rep_lines)}

[2] 대량주문 모니터링 (상위 5%)
--------------------------------------------
  기준: 매출액 {threshold:,}원 이상
  해당 건수: {len(large)}건

"""
    for r in large[:15]:
        issue_txt += f"  - {r['주문번호']} | {r['고객사']} | {r['제품명']} | {r['_rev']:,}원 | {r['_st']}\n"

    issue_txt += """
[3] 할인율 vs 취소율 상관관계
--------------------------------------------
"""
    issue_txt += "\n".join(disc_lines)
    issue_txt += f"""

[4] 기간별 이상 징후
--------------------------------------------
  {spike_txt}

========================================
  요약: 총 {warn_count}건의 주의 항목 발견
  긴급: 고액 주문 다건이 취소·반품 상태로 남아 있는지 계약·물류 프로세스를 점검할 것
========================================
"""
    (OUT / "issue_report.txt").write_text(issue_txt, encoding="utf-8")

    # ---------- executive_mailing.html ----------
    # 전월 대비: 마지막 두 달 매출
    if len(months_sorted) >= 2:
        m_last, m_prev = months_sorted[-1], months_sorted[-2]
        tr_mom = (
            (monthly_rev[m_last] - monthly_rev[m_prev]) / monthly_rev[m_prev] * 100
            if monthly_rev[m_prev]
            else 0
        )
    else:
        tr_mom = 0
    tr_mom_color = "#2e7d32" if tr_mom >= 0 else "#c62828"
    tr_mom_txt = f"{'▲' if tr_mom >= 0 else '▼'}{abs(tr_mom):.1f}% 전월 대비"

    top_rep_name = rep_rank[0][0] if rep_rank else "—"
    top_rep_pct = rep_rank[0][1] / total_rev_net * 100 if rep_rank and total_rev_net else 0
    ch_share = ch_rev[best_ch] / tot_ch * 100 if tot_ch else 0

    bullets = [
        f"<li>매출 1위: <strong>{top_rep_name}</strong> — {fmt_money(rep_rank[0][1])} (전체 {top_rep_pct:.1f}%)</li>",
        f"<li>최고 캠페인: <strong>{best_camp}</strong> — {fmt_money(camp_rev.get(best_camp, 0))}</li>",
        f"<li>이익률 최하위 카테고리: <strong>{worst_cat}</strong> — 이익률 {cat_margin[worst_cat]:.1f}% (주의)</li>",
        f"<li>개선 필요 캠페인: <strong>{worst_camp}</strong> — 상대적 저매출</li>",
    ]

    warn_block = ""
    if warn_count > 0:
        warn_block = f"""        <tr>
          <td style="padding:0 32px 24px;">
            <div style="background:#fff3e0; border-left:4px solid #e65100; padding:16px; border-radius:4px;">
              <strong style="color:#e65100; font-size:14px;">주의 사항</strong>
              <p style="margin:8px 0 0; font-size:13px; color:#333;">고액·고빈도 취소/반품 패턴 점검 (주의 항목 총 {warn_count}건)</p>
            </div>
          </td>
        </tr>
"""

    exec_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>영업/마케팅 주간 리포트</title>
</head>
<body style="margin:0; padding:0; background:#f5f6f8; font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:24px 16px;">
      <table width="640" cellpadding="0" cellspacing="0" style="background:#ffffff; border-radius:8px; overflow:hidden;">
        <tr>
          <td style="background:#1F4E79; color:#ffffff; padding:24px 32px;">
            <h1 style="margin:0; font-size:22px;">영업/마케팅 주간 리포트</h1>
            <p style="margin:8px 0 0; font-size:13px; opacity:0.85;">{TODAY} 기준 | 데이터: {fname}</p>
          </td>
        </tr>
        <tr>
          <td style="padding:24px 32px;">
            <table width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">총매출</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">{fmt_money(total_rev_net)}</strong><br>
                  <span style="font-size:12px; color:{tr_mom_color};">{tr_mom_txt}</span>
                </td>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">총이익</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">{fmt_money(total_profit)}</strong><br>
                  <span style="font-size:12px; color:#666;">이익률 {avg_margin:.1f}%</span>
                </td>
              </tr>
              <tr>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">총주문</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">{n}건</strong><br>
                  <span style="font-size:12px; color:#c62828;">취소 {cancel_count}건 ({fmt_pct(cancel_rate)})</span>
                </td>
                <td width="50%" style="padding:12px; border:1px solid #e0e0e0; border-radius:6px;">
                  <span style="font-size:12px; color:#888;">최고 채널</span><br>
                  <strong style="font-size:22px; color:#1F4E79;">{best_ch}</strong><br>
                  <span style="font-size:12px; color:#666;">매출 비중 {ch_share:.1f}%</span>
                </td>
              </tr>
            </table>
          </td>
        </tr>
        <tr>
          <td style="padding:0 32px 24px;">
            <h2 style="font-size:16px; color:#1F4E79; border-left:4px solid #1F4E79; padding-left:12px; margin:0 0 12px;">주요 실적</h2>
            <ul style="margin:0; padding-left:20px; font-size:14px; color:#333; line-height:2;">
{chr(10).join(bullets)}
            </ul>
          </td>
        </tr>
{warn_block}        <tr>
          <td style="padding:16px 32px; border-top:1px solid #e0e0e0;">
            <p style="margin:0; font-size:12px; color:#999;">이 리포트는 자동 생성되었습니다.</p>
            <p style="margin:4px 0 0; font-size:12px; color:#999;">상세 분석은 첨부 파일을 참고해 주세요.</p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""
    (OUT / "executive_mailing.html").write_text(exec_html, encoding="utf-8")

    print("OK", n, "rows -> output/*. [sales_summary, profitability, campaign md+html, dashboard, issue, executive]")


if __name__ == "__main__":
    main()
