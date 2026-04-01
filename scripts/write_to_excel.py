"""JSON 데이터를 읽어 기존 xlsx 파일에 기록한다."""

import json
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "openpyxl"])
    from openpyxl import load_workbook

DATA_DIR = Path(__file__).parent.parent / "data"
JSON_PATH = DATA_DIR / "sales_data.json"
XLSX_PATH = DATA_DIR / "sales_marketing_raw.xlsx"

with open(JSON_PATH, encoding="utf-8") as f:
    rows = json.load(f)

wb = load_workbook(XLSX_PATH)
ws = wb.active
ws.title = "영업마케팅_raw"

for row in rows:
    ws.append(row)

wb.save(XLSX_PATH)
print(f"Wrote {len(rows) - 1} data rows + 1 header to {XLSX_PATH}")
print(f"Sheet: {ws.title}, Dimensions: {ws.dimensions}")
