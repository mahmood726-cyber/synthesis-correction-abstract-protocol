"""Copy the filled Excel answers into results/human_check.csv, then run the frozen scorer (src/score_check.py)
and the added scorer (code/score_amendment1.py)."""
import csv, pathlib, subprocess, sys
from openpyxl import load_workbook

S = pathlib.Path(__file__).resolve().parent.parent
ws = load_workbook(S / "human_check" / "check_sheet.xlsx", data_only=True).active
head = [c.value for c in ws[1]]
filled = {str(r[0]): dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True)}
target = S / "results" / "human_check.csv"
rows = list(csv.DictReader(open(target, encoding="utf-8", newline="")))
answers = [c for c in rows[0] if "(" in c]
empty = [r["row"] for r in rows if any(not filled[r["row"]][c] for c in answers)]
if empty:
    raise SystemExit(f"unfilled rows: {', '.join(empty)}")
for r in rows:
    for c in answers:
        r[c] = filled[r["row"]][c]
with open(target, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
subprocess.run([sys.executable, "-X", "utf8", str(S / "src" / "score_check.py")], check=True)
# added scoring, AMENDMENT_1.md (the frozen scorer above is unchanged)
subprocess.run([sys.executable, "-X", "utf8", str(S / "code" / "score_amendment1.py")], check=True)
