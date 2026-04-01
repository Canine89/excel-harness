# -*- coding: utf-8 -*-
# sales_marketing_raw_v2.csv 기준 5종 스킬 산출물 생성 (csv 표준라이브러리만 사용)
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "sales_marketing_raw_v2.csv"
OUT = ROOT / "output"
REPORT_DATE = "2026-04-01"


def load_rows():
    rows = []
    with open(CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["_매출"] = int(row["매출액"])
            row["_원가"] = int(row["원가"])
            row["_할인"] = float(row["할인율"])
            row["_월"] = int(row["거래일자"].split("-")[1])
            row["_상태"] = row["주문상태"].strip()
            rows.append(row)
    return rows


def is_cancel(r):
    return r["_상태"] == "취소"


def is_cancel_or_ret(r):
    return r["_상태"] in ("취소", "반품")


def fmt_money(x):
    return f"{x:,}"


def fmt_pct(x):
    return f"{x:.1f}%"


def bucket_discount(d):
    for b in (0.0, 0.05, 0.1, 0.15, 0.2):
        if abs(d - b) < 1e-9:
            return str(b)
    return str(round(d, 2))


def main():
    rows = load_rows()
    n = len(rows)

    # ----- 집계 -----
    month_data = defaultdict(lambda: {"cnt": 0, "rev": 0})
    for r in rows:
        if not is_cancel(r):
            m = r["_월"]
            month_data[m]["cnt"] += 1
            month_data[m]["rev"] += r["_매출"]

    months_sorted = sorted(month_data.keys())
    rev_by_month = {m: month_data[m]["rev"] for m in months_sorted}
    mom_pct = {}
    for i, m in enumerate(months_sorted):
        if i == 0:
            mom_pct[m] = None
        else:
            pr = rev_by_month[months_sorted[i - 1]]
            cr = rev_by_month[m]
            mom_pct[m] = (cr - pr) / pr * 100 if pr else 0.0

    rep_agg = defaultdict(lambda: {"cnt": 0, "rev": 0})
    cat_agg = defaultdict(lambda: {"cnt": 0, "rev": 0})
    reg_agg = defaultdict(lambda: {"cnt": 0, "rev": 0})
    for r in rows:
        if is_cancel(r):
            continue
        rep_agg[r["영업담당자"]]["cnt"] += 1
        rep_agg[r["영업담당자"]]["rev"] += r["_매출"]
        cat_agg[r["제품카테고리"]]["cnt"] += 1
        cat_agg[r["제품카테고리"]]["rev"] += r["_매출"]
        reg_agg[r["지역"]]["cnt"] += 1
        reg_agg[r["지역"]]["rev"] += r["_매출"]

    total_rev_active = sum(r["_매출"] for r in rows if not is_cancel(r))

    status_agg = defaultdict(lambda: {"cnt": 0, "rev": 0})
    for r in rows:
        status_agg[r["_상태"]]["cnt"] += 1
        status_agg[r["_상태"]]["rev"] += r["_매출"]

    prof_rows = [r for r in rows if not is_cancel(r)]
    total_sales = sum(r["_매출"] for r in prof_rows)
    total_cost = sum(r["_원가"] for r in prof_rows)
    total_profit = total_sales - total_cost
    avg_margin_pct = (total_profit / total_sales * 100) if total_sales else 0.0

    cat_prof = {}
    for r in prof_rows:
        c = r["제품카테고리"]
        if c not in cat_prof:
            cat_prof[c] = {"sales": 0, "cost": 0}
        cat_prof[c]["sales"] += r["_매출"]
        cat_prof[c]["cost"] += r["_원가"]
    for c in cat_prof:
        s, co = cat_prof[c]["sales"], cat_prof[c]["cost"]
        cat_prof[c]["margin"] = (s - co) / s * 100 if s else 0

    grade_margin = defaultdict(lambda: {"sales": 0, "profit": 0})
    for r in prof_rows:
        g = r["고객등급"]
        grade_margin[g]["sales"] += r["_매출"]
        grade_margin[g]["profit"] += r["_매출"] - r["_원가"]
    grade_avg = {
        g: (v["profit"] / v["sales"] * 100 if v["sales"] else 0)
        for g, v in grade_margin.items()
    }

    disc_buckets = ["0.0", "0.05", "0.1", "0.15", "0.2"]
    disc_stat = {b: {"n": 0, "margins": []} for b in disc_buckets}
    for r in prof_rows:
        b = bucket_discount(r["_할인"])
        if b not in disc_stat:
            b = min(disc_stat.keys(), key=lambda x: abs(float(x) - r["_할인"]))
        disc_stat[b]["n"] += 1
        m = r["_매출"] - r["_원가"]
        disc_stat[b]["margins"].append(m / r["_매출"] * 100 if r["_매출"] else 0)

    cust_profit = defaultdict(int)
    for r in prof_rows:
        cust_profit[r["고객사"]] += r["_매출"] - r["_원가"]
    cust_list = sorted(cust_profit.items(), key=lambda x: -x[1])
    top10 = cust_list[:10]
    bottom10 = list(reversed(cust_list[-10:]))

    prod_rev = defaultdict(int)
    for r in prof_rows:
        prod_rev[r["제품명"]] += r["_매출"]
    prod_sorted = sorted(prod_rev.items(), key=lambda x: -x[1])
    cum2 = 0.0
    abc_clean = []
    for name, rev in prod_sorted:
        cum2 += rev
        cp = cum2 / total_sales * 100 if total_sales else 0
        if cp <= 70:
            lbl = "A"
        elif cp <= 90:
            lbl = "B"
        else:
            lbl = "C"
        abc_clean.append((name, rev, cp, lbl))

    ch_agg = defaultdict(lambda: {"n": 0, "rev": 0, "cancel": 0})
    camp_agg = {}
    cross_rev = defaultdict(lambda: defaultdict(int))
    ch_grade = defaultdict(lambda: defaultdict(int))

    for r in rows:
        ch = r["마케팅채널"]
        camp = r["캠페인명"]
        ch_agg[ch]["n"] += 1
        if r["_상태"] == "취소":
            ch_agg[ch]["cancel"] += 1
        if not is_cancel_or_ret(r):
            ch_agg[ch]["rev"] += r["_매출"]
        if camp not in camp_agg:
            camp_agg[camp] = {
                "n": 0,
                "rev": 0,
                "cust": set(),
                "cancel": 0,
                "ret": 0,
            }
        camp_agg[camp]["n"] += 1
        camp_agg[camp]["cust"].add(r["고객사"])
        if r["_상태"] == "취소":
            camp_agg[camp]["cancel"] += 1
        if r["_상태"] == "반품":
            camp_agg[camp]["ret"] += 1
        if not is_cancel_or_ret(r):
            camp_agg[camp]["rev"] += r["_매출"]
            cross_rev[camp][ch] += r["_매출"]
        ch_grade[ch][r["고객등급"]] += 1

    cancel_cnt = sum(1 for r in rows if r["_상태"] == "취소")
    kpi_cancel_rate = cancel_cnt / n * 100 if n else 0

    if len(months_sorted) >= 2:
        lm, pm = months_sorted[-1], months_sorted[-2]
        dash_mom = (
            (rev_by_month[lm] - rev_by_month[pm]) / rev_by_month[pm] * 100
            if rev_by_month[pm]
            else 0
        )
    else:
        dash_mom = 0.0

    top5_rep = sorted(rep_agg.items(), key=lambda x: -x[1]["rev"])[:5]
    top5_cust = defaultdict(int)
    for r in prof_rows:
        top5_cust[r["고객사"]] += r["_매출"]
    top5_cust = sorted(top5_cust.items(), key=lambda x: -x[1])[:5]
    top5_prod = prod_sorted[:5]

    # Issue detector
    prod_cr = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["_상태"] == "취소":
            prod_cr[r["제품명"]][0] += 1
        elif r["_상태"] == "반품":
            prod_cr[r["제품명"]][1] += 1

    ch_cr = defaultdict(lambda: [0, 0])
    rep_cr = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["_상태"] == "취소":
            ch_cr[r["마케팅채널"]][0] += 1
            rep_cr[r["영업담당자"]][0] += 1
        elif r["_상태"] == "반품":
            ch_cr[r["마케팅채널"]][1] += 1
            rep_cr[r["영업담당자"]][1] += 1
    ch_tot = defaultdict(int)
    for r in rows:
        ch_tot[r["마케팅채널"]] += 1

    disc_cancel = defaultdict(lambda: [0, 0])
    for r in rows:
        b = bucket_discount(r["_할인"])
        if b not in disc_stat:
            b = "0.0"
        disc_cancel[b][1] += 1
        if r["_상태"] == "취소":
            disc_cancel[b][0] += 1

    week_issue = defaultdict(int)
    week_tot = defaultdict(int)
    for r in rows:
        d = datetime.strptime(r["거래일자"], "%Y-%m-%d")
        wk = f"{d.year}-W{d.isocalendar()[1]:02d}"
        week_tot[wk] += 1
        if r["_상태"] in ("취소", "반품"):
            week_issue[wk] += 1

    avg_week_issue = sum(week_issue.values()) / len(week_issue) if week_issue else 0

    revs = sorted([r["_매출"] for r in rows])
    th = revs[int(len(revs) * 0.95)] if revs else 0
    large_orders = sorted(
        [r for r in rows if r["_매출"] >= th], key=lambda x: -x["_매출"]
    )[:12]

    issue_rate_global = (
        sum(1 for r in rows if r["_상태"] in ("취소", "반품")) / n * 100 if n else 0
    )

    # ---------- 1. sales_summary.md ----------
    lines = [
        "# 영업/마케팅 매출 현황 리포트",
        "",
        f"> 생성일: {REPORT_DATE}",
        f"> 데이터: sales_marketing_raw_v2.csv ({n}건)",
        "",
        "## 1. 월별 매출 추이",
        "",
        "| 월 | 주문건수 | 매출액 | 전월 대비 |",
        "|----|---------|--------|----------|",
    ]
    for m in months_sorted:
        d = month_data[m]
        mom = mom_pct[m]
        mom_s = "-" if mom is None else f"{mom:+.1f}%"
        lines.append(
            f"| {m}월 | {d['cnt']}건 | {fmt_money(d['rev'])}원 | {mom_s} |"
        )
    lines += [
        "",
        "## 2. 영업담당자별 실적",
        "",
        "| 담당자 | 주문건수 | 매출액 | 평균 단가 | 순위 |",
        "|--------|---------|--------|----------|------|",
    ]
    rep_rank = sorted(rep_agg.items(), key=lambda x: -x[1]["rev"])
    for i, (name, v) in enumerate(rep_rank, 1):
        avg = v["rev"] // v["cnt"] if v["cnt"] else 0
        lines.append(
            f"| {name} | {v['cnt']}건 | {fmt_money(v['rev'])}원 | {fmt_money(avg)}원 | {i} |"
        )
    lines += [
        "",
        "## 3. 제품카테고리별 판매 비중",
        "",
        "| 카테고리 | 주문건수 | 매출액 | 비중 |",
        "|----------|---------|--------|------|",
    ]
    for c, v in sorted(cat_agg.items(), key=lambda x: -x[1]["rev"]):
        pct = v["rev"] / total_rev_active * 100 if total_rev_active else 0
        lines.append(
            f"| {c} | {v['cnt']}건 | {fmt_money(v['rev'])}원 | {fmt_pct(pct)} |"
        )
    lines += [
        "",
        "## 4. 지역별 매출 분포",
        "",
        "| 지역 | 주문건수 | 매출액 | 비중 |",
        "|------|---------|--------|------|",
    ]
    for reg, v in sorted(reg_agg.items(), key=lambda x: -x[1]["rev"]):
        pct = v["rev"] / total_rev_active * 100 if total_rev_active else 0
        lines.append(
            f"| {reg} | {v['cnt']}건 | {fmt_money(v['rev'])}원 | {fmt_pct(pct)} |"
        )
    lines += [
        "",
        "## 5. 주문상태 현황",
        "",
        "| 상태 | 건수 | 비율 | 관련 매출액 |",
        "|------|------|------|-----------|",
    ]
    for st in ["완료", "배송중", "취소", "반품"]:
        if st not in status_agg:
            continue
        v = status_agg[st]
        pct = v["cnt"] / n * 100 if n else 0
        lines.append(
            f"| {st} | {v['cnt']}건 | {fmt_pct(pct)} | {fmt_money(v['rev'])}원 |"
        )
    (OUT / "sales_summary.md").write_text("\n".join(lines), encoding="utf-8")

    # ---------- 2. profitability_report.html ----------
    cats = sorted(cat_prof.keys(), key=lambda x: -cat_prof[x]["sales"])
    cat_labels = json.dumps(cats, ensure_ascii=False)
    cat_margins = json.dumps([round(cat_prof[c]["margin"], 1) for c in cats])
    grades_order = ["VIP", "Gold", "Silver", "Bronze"]
    g_m = [round(grade_avg.get(g, 0), 1) for g in grades_order if g in grade_avg]
    g_labels = [g for g in grades_order if g in grade_avg]
    disc_labels = ["0%", "5%", "10%", "15%", "20%"]
    disc_keys = ["0.0", "0.05", "0.1", "0.15", "0.2"]
    disc_ns = [disc_stat[k]["n"] for k in disc_keys]
    disc_mavg = [
        round(
            sum(disc_stat[k]["margins"]) / len(disc_stat[k]["margins"]),
            1,
        )
        if disc_stat[k]["margins"]
        else 0
        for k in disc_keys
    ]

    html_pf = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>수익성 분석 리포트</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ font-family: 'Segoe UI', sans-serif; margin: 0; background: #f5f6f8; color: #222; }}
    h1 {{ color: #1F4E79; padding: 1rem 1.5rem; margin: 0; }}
    .sub {{ padding: 0 1.5rem 1rem; color: #555; }}
    .kpi-cards {{ display: flex; flex-wrap: wrap; gap: 1rem; padding: 0 1.5rem 1.5rem; }}
    .card {{ background: #fff; border-radius: 8px; padding: 1rem 1.25rem; box-shadow: 0 1px 4px rgba(0,0,0,.08); min-width: 180px; }}
    .card b {{ font-size: 1.4rem; color: #1F4E79; }}
    section {{ background: #fff; margin: 1rem 1.5rem; padding: 1rem; border-radius: 8px; box-shadow: 0 1px 4px rgba(0,0,0,.06); }}
    h2 {{ color: #1F4E79; font-size: 1.1rem; margin-top: 0; }}
    .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }}
    @media (max-width: 900px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
    th, td {{ border: 1px solid #ddd; padding: 0.4rem 0.6rem; text-align: right; }}
    th:first-child, td:first-child {{ text-align: left; }}
    canvas {{ max-height: 320px; }}
  </style>
</head>
<body>
  <h1>수익성 분석 리포트</h1>
  <p class="sub">생성일: {REPORT_DATE} | 데이터: sales_marketing_raw_v2.csv</p>
  <div class="kpi-cards">
    <div class="card">총매출<br><b>{fmt_money(total_sales)}</b>원</div>
    <div class="card">총이익<br><b>{fmt_money(total_profit)}</b>원</div>
    <div class="card">평균 이익률<br><b>{avg_margin_pct:.1f}%</b></div>
  </div>

  <div class="grid2">
    <section><h2>1. 카테고리별 이익률</h2><canvas id="chartCat"></canvas></section>
    <section><h2>2. 고객등급별 평균 마진율</h2><canvas id="chartGrade"></canvas></section>
  </div>
  <section><h2>3. 할인율 구간별 수익성 (막대: 건수, 선: 평균 이익률)</h2><canvas id="chartDisc"></canvas></section>

  <section><h2>4. 고객사 Top10 / Bottom10 (총이익 기준)</h2>
  <h3>Top 10</h3>
  <table><thead><tr><th>고객사</th><th>총이익</th></tr></thead><tbody>
"""
    for name, p in top10:
        html_pf += f"<tr><td>{name}</td><td>{fmt_money(p)}원</td></tr>\n"
    html_pf += "</tbody></table><h3>Bottom 10</h3><table><thead><tr><th>고객사</th><th>총이익</th></tr></thead><tbody>\n"
    for name, p in bottom10:
        html_pf += f"<tr><td>{name}</td><td>{fmt_money(p)}원</td></tr>\n"
    html_pf += "</tbody></table></section>\n<section><h2>5. 제품별 ABC 분석</h2><table><thead><tr><th>제품</th><th>매출액</th><th>누적비율</th><th>등급</th></tr></thead><tbody>\n"
    for name, rev, cp, lbl in abc_clean[:30]:
        html_pf += f"<tr><td>{name}</td><td>{fmt_money(rev)}원</td><td>{cp:.1f}%</td><td>{lbl}</td></tr>\n"
    html_pf += f"""</tbody></table></section>
<script>
const catLabels = {cat_labels};
const catData = {cat_margins};
new Chart(document.getElementById('chartCat'), {{
  type: 'bar',
  data: {{
    labels: catLabels,
    datasets: [{{ label: '이익률(%)', data: catData, backgroundColor: '#4472C4' }}]
  }},
  options: {{ indexAxis: 'y', responsive: true, plugins: {{ legend: {{ display: false }} }} }}
}});
new Chart(document.getElementById('chartGrade'), {{
  type: 'bar',
  data: {{
    labels: {json.dumps(g_labels, ensure_ascii=False)},
    datasets: [{{ label: '평균 이익률(%)', data: {json.dumps(g_m)}, backgroundColor: ['#1F4E79','#2E75B6','#9DC3E6','#BDD7EE'] }}]
  }},
  options: {{ plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true, title: {{ display: true, text: '%' }} }} }} }}
}});
new Chart(document.getElementById('chartDisc'), {{
  type: 'bar',
  data: {{
    labels: {json.dumps(disc_labels)},
    datasets: [
      {{ type: 'bar', label: '주문건수', data: {json.dumps(disc_ns)}, backgroundColor: '#8FAADC', yAxisID: 'y' }},
      {{ type: 'line', label: '평균 이익률(%)', data: {json.dumps(disc_mavg)}, borderColor: '#C55A11', yAxisID: 'y1', fill: false }}
    ]
  }},
  options: {{
    responsive: true,
    scales: {{
      y: {{ position: 'left', title: {{ display: true, text: '건수' }} }},
      y1: {{ position: 'right', grid: {{ drawOnChartArea: false }}, title: {{ display: true, text: '이익률%' }} }}
    }}
  }}
}});
</script>
</body>
</html>
"""
    (OUT / "profitability_report.html").write_text(html_pf, encoding="utf-8")

    # ---------- 3. campaign_report.md (Marp) ----------
    best_ch = max(ch_agg.items(), key=lambda x: x[1]["rev"])[0]
    camps_sorted = sorted(
        camp_agg.items(), key=lambda x: -x[1]["rev"]
    )
    best_camp = camps_sorted[0][0] if camps_sorted else "-"
    worst_camp = camps_sorted[-1][0] if camps_sorted else "-"

    ch_list = sorted(ch_agg.keys())
    camp_list = sorted(cross_rev.keys())

    md_c = f"""---
marp: true
theme: default
paginate: true
header: '마케팅 성과 분석'
footer: '생성일: {REPORT_DATE}'
---

# 마케팅 성과 분석 리포트

데이터: sales_marketing_raw_v2.csv | 월: 1~6월

---

## 채널별 핵심 지표 요약

| 채널 | 주문건수 | 매출액 | 평균단가 | 취소율 |
|------|---------|--------|---------|--------|
"""
    for ch in sorted(ch_agg.keys(), key=lambda x: -ch_agg[x]["rev"]):
        v = ch_agg[ch]
        valid_n = sum(
            1
            for r in rows
            if r["마케팅채널"] == ch and not is_cancel_or_ret(r)
        )
        avg_p = v["rev"] // valid_n if valid_n else 0
        cr = v["cancel"] / v["n"] * 100 if v["n"] else 0
        md_c += f"| {ch} | {v['n']}건 | {fmt_money(v['rev'])}원 | {fmt_money(avg_p)}원 | {cr:.1f}% |\n"

    md_c += f"""
> 핵심 인사이트: 매출 기준 최대 채널은 **{best_ch}**입니다.

---

## 채널별 상세 분석

"""
    for ch in sorted(ch_agg.keys(), key=lambda x: -ch_agg[x]["rev"])[:4]:
        v = ch_agg[ch]
        pct = v["rev"] / total_rev_active * 100 if total_rev_active else 0
        md_c += f"- **{ch}**: 매출 비중 {pct:.1f}%, 취소 {v['cancel']}건.\n"

    md_c += """
---

## 캠페인별 성과 비교

| 캠페인 | 주문건수 | 매출액 | 참여 고객수 | 취소/반품률 |
|--------|---------|--------|-----------|-----------|
"""
    for camp, v in sorted(camp_agg.items(), key=lambda x: -x[1]["rev"])[:15]:
        nc = len(v["cust"])
        bad = v["cancel"] + v["ret"]
        rate = bad / v["n"] * 100 if v["n"] else 0
        md_c += f"| {camp} | {v['n']}건 | {fmt_money(v['rev'])}원 | {nc} | {rate:.1f}% |\n"

    md_c += f"""
> 최고 성과 캠페인: **{best_camp}** — 매출 규모 최상위.
> 개선 필요 캠페인: **{worst_camp}** — 상대적으로 매출이 낮음.

---

## 채널 × 캠페인 교차 분석 (매출액)

| 캠페인 \\ 채널 | {' | '.join(ch_list)} |
|--------------|{'|'.join(['---'] * len(ch_list))}|
"""
    for camp in camp_list[:12]:
        row_vals = [fmt_money(cross_rev[camp].get(ch, 0)) for ch in ch_list]
        md_c += f"| {camp} | {' | '.join(row_vals)} |\n"

    md_c += """
---

## 채널별 고객등급 분포 (건수)

| 채널 | VIP | Gold | Silver | Bronze |
|------|-----|------|--------|--------|
"""
    for ch in sorted(ch_grade.keys()):
        g = ch_grade[ch]
        md_c += f"| {ch} | {g.get('VIP',0)} | {g.get('Gold',0)} | {g.get('Silver',0)} | {g.get('Bronze',0)} |\n"

    md_c += """
> 인사이트: 채널별로 VIP·Gold 비중이 높은 곳은 고가 제품·B2B 캠페인과 연계하기 좋습니다.
"""
    (OUT / "campaign_report.md").write_text(md_c, encoding="utf-8")

    # 간단 HTML (캠페인 요약)
    (OUT / "campaign_report.html").write_text(
        f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><title>캠페인 요약</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;}} h1{{color:#1F4E79;}}</style></head><body>
<h1>마케팅 성과 (HTML 요약)</h1>
<p>상세 슬라이드는 <code>campaign_report.md</code> (Marp)를 참고하세요.</p>
<p>최고 매출 채널: {best_ch}, 최고 매출 캠페인: {best_camp}</p>
</body></html>""",
        encoding="utf-8",
    )

    # ---------- 4. sales_dashboard.html ----------
    mom_arrow = "▲" if dash_mom >= 0 else "▼"
    mom_color = "#217346" if dash_mom >= 0 else "#C00000"
    cat_labels_d = [c for c, _ in sorted(cat_agg.items(), key=lambda x: -x[1]["rev"])]
    cat_revs_d = [cat_agg[c]["rev"] for c in cat_labels_d]
    dash_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>경영진 영업 대시보드</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {{ --navy: #1F4E79; --bg: #f0f2f5; }}
    body {{ font-family: 'Segoe UI', sans-serif; margin: 0; background: var(--bg); color: #222; }}
    h1 {{ color: var(--navy); padding: 1rem 1.5rem; margin: 0; }}
    .kpi {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; padding: 1rem 1.5rem; }}
    .kpi .card {{ background: #fff; border-radius: 10px; padding: 1.25rem; box-shadow: 0 2px 8px rgba(31,78,121,.12); border-left: 4px solid var(--navy); }}
    .kpi .num {{ font-size: 1.75rem; font-weight: 700; color: var(--navy); }}
    .kpi .delta {{ font-size: 0.9rem; margin-top: 0.35rem; }}
    .charts {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; padding: 0 1.5rem 1rem; }}
    @media (max-width: 900px) {{ .charts {{ grid-template-columns: 1fr; }} }}
    .panel {{ background: #fff; border-radius: 10px; padding: 1rem; box-shadow: 0 1px 6px rgba(0,0,0,.08); }}
    .tables {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem; padding: 0 1.5rem 2rem; }}
    @media (max-width: 1100px) {{ .tables {{ grid-template-columns: 1fr; }} }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
    th, td {{ padding: 0.35rem 0.5rem; border-bottom: 1px solid #eee; text-align: right; }}
    th:first-child, td:first-child {{ text-align: left; }}
    th {{ color: var(--navy); }}
  </style>
</head>
<body>
  <h1>경영진 영업 대시보드</h1>
  <p style="padding:0 1.5rem;color:#555;">생성일: {REPORT_DATE} | sales_marketing_raw_v2.csv</p>
  <div class="kpi">
    <div class="card"><div>총매출 (취소 제외)</div><div class="num">{fmt_money(total_rev_active)}원</div>
      <div class="delta" style="color:{mom_color}">{mom_arrow} 전월 대비 최종월 기준 {abs(dash_mom):.1f}%</div></div>
    <div class="card"><div>평균 이익률</div><div class="num">{avg_margin_pct:.1f}%</div><div class="delta">전체 완료·배송중 주문</div></div>
    <div class="card"><div>취소율</div><div class="num">{kpi_cancel_rate:.1f}%</div><div class="delta">취소 {cancel_cnt}건 / 전체 {n}건</div></div>
    <div class="card"><div>총 주문건수</div><div class="num">{n}건</div><div class="delta">원본 주문 라인</div></div>
  </div>
  <div class="charts">
    <div class="panel"><h3 style="margin-top:0;color:var(--navy);">월별 매출 추세</h3><canvas id="lineM"></canvas></div>
    <div class="panel"><h3 style="margin-top:0;color:var(--navy);">제품카테고리별 매출</h3><canvas id="donutC"></canvas></div>
  </div>
  <div class="tables">
    <div class="panel"><h4 style="color:var(--navy);margin-top:0;">Top 5 영업담당자</h4>
      <table><thead><tr><th>담당자</th><th>매출</th></tr></thead><tbody>
"""
    for name, v in top5_rep:
        dash_html += f"<tr><td>{name}</td><td>{fmt_money(v['rev'])}원</td></tr>\n"
    dash_html += """</tbody></table></div>
    <div class="panel"><h4 style="color:var(--navy);margin-top:0;">Top 5 고객사</h4>
      <table><thead><tr><th>고객사</th><th>매출</th></tr></thead><tbody>
"""
    for name, rev in top5_cust:
        dash_html += f"<tr><td>{name}</td><td>{fmt_money(rev)}원</td></tr>\n"
    dash_html += """</tbody></table></div>
    <div class="panel"><h4 style="color:var(--navy);margin-top:0;">Top 5 제품</h4>
      <table><thead><tr><th>제품</th><th>매출</th></tr></thead><tbody>
"""
    for name, rev in top5_prod:
        dash_html += f"<tr><td>{name}</td><td>{fmt_money(rev)}원</td></tr>\n"
    dash_html += f"""</tbody></table></div>
  </div>
<script>
const ml = {json.dumps([f"{m}월" for m in months_sorted])};
const mr = {json.dumps([rev_by_month[m] for m in months_sorted])};
new Chart(document.getElementById('lineM'), {{
  type: 'line',
  data: {{ labels: ml, datasets: [{{ label: '매출', data: mr, borderColor: '#1F4E79', tension: 0.2, fill: false }}] }},
  options: {{ plugins: {{ legend: {{ display: false }} }} }}
}});
new Chart(document.getElementById('donutC'), {{
  type: 'doughnut',
  data: {{
    labels: {json.dumps(cat_labels_d, ensure_ascii=False)},
    datasets: [{{ data: {json.dumps(cat_revs_d)}, backgroundColor: ['#1F4E79','#2E75B6','#9DC3E6','#BDD7EE','#E2EFDA'] }}]
  }},
  options: {{ plugins: {{ legend: {{ position: 'right' }} }} }}
}});
</script>
</body>
</html>
"""
    (OUT / "sales_dashboard.html").write_text(dash_html, encoding="utf-8")

    # ---------- 5. issue_report.txt ----------
    # 주의: 취소율이 평균의 1.5배 이상
    warn_thr = issue_rate_global * 1.5 if issue_rate_global else 0
    prod_lines = []
    for pname, (cc, rr) in sorted(
        prod_cr.items(), key=lambda x: -(x[1][0] + x[1][1])
    )[:15]:
        tot = cc + rr
        denom = sum(1 for r in rows if r["제품명"] == pname)
        ir = (cc + rr) / denom * 100 if denom else 0
        flag = " ← 주의" if ir >= warn_thr and tot > 0 else ""
        prod_lines.append(
            f"    - {pname}: 취소 {cc}건 / 반품 {rr}건 (이슈율 {ir:.1f}%){flag}"
        )

    ch_lines = []
    for ch in sorted(ch_cr.keys()):
        cc, rr = ch_cr[ch][0], ch_cr[ch][1]
        tot_ch = ch_tot[ch]
        ir = (cc + rr) / tot_ch * 100 if tot_ch else 0
        flag = " ← 주의" if ir >= warn_thr and (cc + rr) > 0 else ""
        ch_lines.append(
            f"    - {ch}: 취소 {cc}건 / 반품 {rr}건 (이슈율 {ir:.1f}%){flag}"
        )

    rep_lines = []
    rep_tot = defaultdict(int)
    for r in rows:
        rep_tot[r["영업담당자"]] += 1
    for rep in sorted(rep_cr.keys()):
        cc, rr = rep_cr[rep][0], rep_cr[rep][1]
        rt = rep_tot[rep]
        ir = (cc + rr) / rt * 100 if rt else 0
        flag = " ← 주의" if ir >= warn_thr and (cc + rr) > 0 else ""
        rep_lines.append(
            f"    - {rep}: 취소 {cc}건 / 반품 {rr}건 (이슈율 {ir:.1f}%){flag}"
        )

    txt = f"""========================================
  이상 패턴 탐지 리포트
  생성일: {REPORT_DATE}
  데이터: sales_marketing_raw_v2.csv ({n}건)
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
  기준: 매출액 {fmt_money(th)}원 이상
  해당 건수: {len([r for r in rows if r['_매출'] >= th])}건

"""
    for r in large_orders:
        txt += f"  - {r['주문번호']} | {r['고객사']} | {r['제품명']} | {fmt_money(r['_매출'])}원 | {r['_상태']}\n"

    txt += "\n[3] 할인율 vs 취소율 상관관계\n--------------------------------------------\n"
    for k in disc_keys:
        dc, tot = disc_cancel[k]
        cr = dc / tot * 100 if tot else 0
        label = f"{int(float(k)*100)}%" if k != "0.0" else "0%"
        msg = ""
        if cr > issue_rate_global * 2 and tot > 5:
            msg = "  ← 할인 구간 대비 취소 비중 높음"
        txt += f"  할인율 {label}: 취소율 {cr:.1f}% ({tot}건 중 {dc}건){msg}\n"

    txt += "\n[4] 기간별 이상 징후\n--------------------------------------------\n"
    spike_weeks = []
    for wk in sorted(week_issue.keys()):
        wi = week_issue[wk]
        if avg_week_issue and wi >= avg_week_issue * 2:
            spike_weeks.append((wk, wi, wi / avg_week_issue if avg_week_issue else 0))
    if spike_weeks:
        for wk, wi, mult in spike_weeks[:8]:
            txt += f"  - {wk}: 취소/반품 {wi}건 (주간 평균 대비 약 {mult:.1f}배)\n"
    else:
        txt += "  (주 단위 급증 구간 없음 — 평균 대비 2배 이상 주 없음)\n"

    warn_count = sum(1 for line in prod_lines if "주의" in line)
    txt += f"""
========================================
  요약: 총 {warn_count}건 이상의 '주의' 표기 항목 (제품 기준)
  긴급: 취소·반품이 집중된 제품·채널은 프로모션 조건과 품질 이슈를 점검할 것
========================================
"""
    (OUT / "issue_report.txt").write_text(txt, encoding="utf-8")

    print("OK:", [p.name for p in OUT.glob("*") if p.suffix in (".md", ".html", ".txt")])


if __name__ == "__main__":
    main()
