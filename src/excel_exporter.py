"""Write the six-sheet workbook, then reopen and validate it."""
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import config
from src.data_cleaner import ALL_COLUMNS, COLUMNS, OTHER

FULL = "All Companies"

# Excel allows 31 characters per sheet name; "Bangalore — Prospective Companies" is 33, so it is shortened.
SHEETS = ["Indore Companies", "Bangalore Companies", "Indore — Prospective Companies",
          "Bangalore — Prospective Cos.", "Salary Verification", "Research Summary"]
WIDTH = {"Company name": 27, "City": 12, "Website": 30, "LinkedIn company URL": 34, "Startup/company category": 24, "Description": 48,
         "Relevant technical domain": 28, "HR email": 31, "Email category": 18, "Email verification status": 36, "Email source URL": 34,
         "Careers page URL": 34, "Relevant job title": 32, "Job description/summary": 52, "Required skills": 40, "Experience requirement": 22,
         "Salary range (LPA)": 26, "Employment type": 17, "Paid/unpaid status": 24, "Job application URL": 40, "Date published": 15,
         "Date researched": 15, "Resume match score": 13, "Reason resume matches": 60, OTHER: 34, "Hiring status": 32}
fill = lambda c: PatternFill("solid", start_color=c, end_color=c)
HEAD, ALT, MAIL, PAY = fill("1F3864"), fill("F3F6FB"), fill("FFF2CC"), fill("E2EFDA")
LINE = Border(*[Side(style="thin", color="D9D9D9")] * 4)
FONT = "Calibri"


def _safe(v):
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@" else v      # never let scraped text become a formula


def data_sheet(ws, rows, columns=COLUMNS, height=78):
    ws.append(columns)
    for r in rows:
        ws.append([_safe(r[c]) if r[c] is not None else "Not scored" for c in columns])
    for c, name in enumerate(columns, 1):
        ws.column_dimensions[get_column_letter(c)].width = WIDTH[name]
        h = ws.cell(1, c)
        h.font, h.fill, h.border = Font(name=FONT, bold=True, color="FFFFFF", size=11), HEAD, LINE
        h.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        for i in range(2, len(rows) + 2):
            cell = ws.cell(i, c)
            v = str(cell.value)
            cell.font, cell.border = Font(name=FONT, size=10), LINE
            cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if name == "Resume match score" else None)
            if i % 2:
                cell.fill = ALT
            if v.startswith("http"):
                cell.hyperlink, cell.font = v, Font(name=FONT, size=10, color="0563C1", underline="single")
            if name == "HR email" and "@" in v:
                cell.fill, cell.hyperlink = MAIL, "mailto:" + v
                cell.font = Font(name=FONT, size=10, bold=True, color="0563C1", underline="single")
            if name == "Salary range (LPA)" and v[:1].isdigit():
                cell.fill, cell.font = PAY, Font(name=FONT, size=10, bold=True, color="375623")
    ws.row_dimensions[1].height = 34
    for i in range(2, len(rows) + 2):
        ws.row_dimensions[i].height = height
    last = get_column_letter(len(columns))
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{last}{len(rows) + 1}"
    s = get_column_letter(columns.index("Resume match score") + 1)
    rng = f"{s}2:{s}{max(2, len(rows) + 1)}"
    for lo, hi, colour in ((85, 100, "63BE7B"), (70, 84, "A9D08E"), (50, 69, "FFE699")):
        ws.conditional_formatting.add(rng, CellIsRule(operator="between", formula=[str(lo), str(hi)], fill=fill(colour)))
    ws.sheet_view.zoomScale = 90
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def summary_sheet(ws, metrics, notes):
    ws.append(["Metric", "Value"])
    for m in metrics:
        ws.append(list(m))
    end = ws.max_row
    ws.append([])
    ws.append(["How to read this workbook"])
    first = ws.max_row
    for n in notes:
        ws.append([n])
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 100, 14
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=2):
        for c in row:
            c.font = Font(name=FONT, size=11, bold=c.row == first)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row <= end:
                c.border = LINE
                if c.row > 1 and c.row % 2:
                    c.fill = ALT
    for c in ws[1]:
        c.font, c.fill = Font(name=FONT, bold=True, color="FFFFFF", size=11), HEAD
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:B{end}"
    for i in range(1, ws.max_row + 1):
        ws.row_dimensions[i].height = 32 if len(str(ws.cell(i, 1).value or "")) > 95 else 18
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def export(everyone, groups, metrics, notes, path=config.WORKBOOK):
    wb = Workbook()
    wb.remove(wb.active)
    data_sheet(wb.create_sheet(FULL), sorted(everyone, key=lambda r: ("@" not in r["HR email"], r["City"] != "Indore", r["Company name"].lower())), ALL_COLUMNS, 44)
    for name in SHEETS[:-1]:
        data_sheet(wb.create_sheet(name), groups[name])
    summary_sheet(wb.create_sheet(SHEETS[-1]), metrics, notes)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def validate(path=config.WORKBOOK):
    """Reopen the saved file and return a list of problems (empty means every check passed)."""
    wb, bad = load_workbook(path), []
    if wb.sheetnames != [FULL] + SHEETS:
        bad.append(f"sheet order {wb.sheetnames}")
    bad += [f"sheet name over 31 characters: {s}" for s in wb.sheetnames if len(s) > 31]
    everyone = pd.read_excel(path, sheet_name=FULL)
    df = pd.concat(pd.read_excel(path, sheet_name=SHEETS[:-1]))
    for col in ("Company name", "Website", "HR email"):
        vals = df[col].str.lower().str.rstrip("/")
        bad += [f"duplicate {col}: {v}" for v in vals[vals.duplicated() & (vals != "not found")]]
        full = everyone[col].str.lower().str.rstrip("/")
        bad += [f"All Companies, duplicate {col}: {v}" for v in full[full.duplicated() & (full != "not found")]]
        bad += [f"missing from All Companies: {v}" for v in set(vals) - set(full)]
    ix = {c: i for i, c in enumerate(COLUMNS)}
    for s in SHEETS[:-1]:
        ws = wb[s]
        if [c.value for c in ws[1]] != COLUMNS:
            bad.append(s + ": header mismatch")
        if ws.merged_cells.ranges:
            bad.append(s + ": merged cells")
        if ws.freeze_panes != "B2" or ws.auto_filter.ref != f"A1:{get_column_letter(len(COLUMNS))}{ws.max_row}":
            bad.append(s + ": freeze pane or filter")
        for row in ws.iter_rows(min_row=2):
            v = [c.value for c in row]
            who = f"{s} / {v[0]}"
            if any(x in (None, "") for x in v):
                bad.append(who + ": empty cell")
            e = str(v[ix["HR email"]])
            if "@" in e:
                if not str(v[ix["Email source URL"]]).startswith("http"):
                    bad.append(who + ": email without source")
            for c in row:
                if str(c.value).startswith("http") and not (c.hyperlink and c.hyperlink.target == c.value):
                    bad.append(f"{who}: broken hyperlink {c.coordinate}")
            city = v[ix["City"]]
            if s != "Salary Verification" and not s.startswith(city):
                bad.append(who + ": wrong city sheet")
            sc = v[ix["Resume match score"]]
            if "Prospective" in s and (v[ix["Relevant job title"]] != "No verified matching opening" or v[ix["Job application URL"]] != "Not Found"):
                bad.append(who + ": prospective shown as hiring")
            if s in SHEETS[:2] and not (isinstance(sc, int) and sc >= 50 and str(v[ix["Salary range (LPA)"]])[0].isdigit()):
                bad.append(who + ": main sheet needs stated pay and a score of 50+")
    return bad
