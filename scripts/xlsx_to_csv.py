"""xlsx 파일을 CSV(UTF-8)로 변환한다."""

import csv
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "openpyxl"])
    from openpyxl import load_workbook

DATA_DIR = Path(__file__).parent.parent / "data"
XLSX_PATH = DATA_DIR / "sales_marketing_raw_v2.xlsx"
CSV_PATH = DATA_DIR / "sales_marketing_raw_v2.csv"

wb = load_workbook(XLSX_PATH, read_only=True, data_only=True)
ws = wb.active

with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    for row in ws.iter_rows(values_only=True):
        writer.writerow(row)

wb.close()
print(f"변환 완료: {XLSX_PATH.name} → {CSV_PATH.name}")
print(f"시트: {ws.title}, 행 수: {ws.max_row}, 열 수: {ws.max_column}")
