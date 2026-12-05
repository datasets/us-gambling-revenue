"""Missouri: Missouri Gaming Commission (MGC) financial reports.

casino: "Summary of Riverboat Gaming Revenues" (Summary<MMYY>.xls/.xlsx), line "Current Month Adjusted Gross
  Revenue" in whole dollars: the 13 licensed casinos (slots, tables, poker). Missouri has no route/distributed gaming
  and no racinos. Sports wagering is a separate MGC report and is not in this figure. The MGC does not say on this
  report whether promotional play is deducted before "adjusted gross revenue", so promos_deducted = "unknown".
  (The Market Analysis workbook gives the same total in $000s; the Summary is used because it is in dollars.)
  Source: https://www.mgc.dps.mo.gov/Casino_Gaming/rb_financials/rb_Fin_main.html
sports: "Sports Wagering Revenue Detail Report" (SW Revenue Detail Report MMYY.xlsx), sheet "STATE TOTALS", retail +
  mobile licensees. Handle = "Gross Revenue" (total wagers). Revenue = "Total Adjusted Gross Revenue" with "Free Play"
  and "Cost of Promotional Merchandise and Services" added back (the regulator deducts both before AGR), so promos_deducted
  = "no". Other deductions (winnings paid out, voided wagers, federal excise tax, uncollectables) stay deducted. The
  "Less Negative AGR From Prior Month" carry-forward netting (which only reduces taxable revenue) is NOT applied.
  Sports wagering launched 1 Dec 2025. Source: https://www.mgc.dps.mo.gov/SportsWagering/sw_financials/rb_SWFin_main.html
History: casino from Jul 2017 (FY18), the oldest month on the page; sports from Dec 2025.
Known breaks: figures are marked "subject to change" and are used as first published (the files are overwritten on the
  site if revised, e.g. the March 2026 sports financials is labelled "revised").
Note the MGC folder names run a month ahead of the data month (e.g. folder 11_Nov holds October 2026).
"""
import os, re, time, urllib.parse
from common import archive_dir, get, row, log

STATE = "MO"
CASINO_INDEX = "https://www.mgc.dps.mo.gov/Casino_Gaming/rb_financials/rb_Fin_main.html"
SPORTS_INDEX = "https://www.mgc.dps.mo.gov/SportsWagering/sw_financials/rb_SWFin_main.html"
SOURCES = [
    {"title": "Missouri Gaming Commission, Riverboat Casino Financial Reports", "path": CASINO_INDEX},
    {"title": "Missouri Gaming Commission, Sports Wagering Financial Reports", "path": SPORTS_INDEX},
]

def _hrefs(html):
    return [h.replace("&amp;", "&") for h in re.findall(r'href="([^"]+)"', html)]

def fetch():
    d = archive_dir(STATE)
    html = get(CASINO_INDEX, dest="index-casino.html", state=STATE).decode("utf8", "replace")
    time.sleep(1)
    shtml = get(SPORTS_INDEX, dest="index-sports.html", state=STATE).decode("utf8", "replace")
    time.sleep(1)
    get("https://www.mgc.dps.mo.gov/bottom/PrivacyStmt.html", dest="terms-privacy.html", state=STATE)
    todo = []
    for h in _hrefs(html):
        m = re.search(r"/Summary(\d{2})(\d{2})\.(xlsx|xls)$", h)
        if m:
            todo.append((urllib.parse.urljoin(CASINO_INDEX, h), f"casino-Summary{m.group(1)}{m.group(2)}.{m.group(3)}"))
    for h in _hrefs(shtml):
        m = re.search(r"/SW Revenue Detail Report (\d{2})(\d{2})\.xlsx$", h)
        if m:
            todo.append((urllib.parse.urljoin(SPORTS_INDEX, urllib.parse.quote(h, safe="/:%")),
                         f"sports-detail{m.group(1)}{m.group(2)}.xlsx"))
    log("MO files:", len(todo))
    for url, dest in todo:
        if os.path.exists(os.path.join(d, dest)):
            continue
        get(url, dest=dest, state=STATE, expect="")
        time.sleep(1)

def _rows(path):
    if path.endswith(".xls"):
        import xlrd
        b = xlrd.open_workbook(path)
        for s in b.sheets():
            yield s.name, [s.row_values(i) for i in range(s.nrows)]
    else:
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        if not wb.worksheets:  # a few MGC workbooks have a broken workbook.xml that openpyxl cannot map to sheets
            yield from _raw_xlsx(path)
        for ws in wb.worksheets:
            yield ws.title, [list(r) for r in ws.iter_rows(values_only=True)]

def _raw_xlsx(path):
    """Minimal reader (sheet1.xml + sharedStrings) for workbooks openpyxl cannot read, e.g. the ISO 'strict' OOXML
    namespace used by the Jan 2022 Summary."""
    import zipfile, xml.etree.ElementTree as ET
    z = zipfile.ZipFile(path)
    def local(el):
        return el.tag.rsplit("}", 1)[-1]
    sst = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
            sst.append("".join(t.text or "" for t in si.iter() if local(t) == "t"))
    rows = []
    for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter():
        if local(r) != "row":
            continue
        vals = []
        for c in r:
            v = next((x for x in c if local(x) == "v"), None)
            if v is None or v.text is None:
                continue
            vals.append(sst[int(v.text)] if c.get("t") == "s" else float(v.text))
        rows.append(vals)
    yield "Sheet1", rows

def _text_cells(rows):
    return [[c for c in r if c is not None and c != ""] for r in rows if r]

def _month_from(rows, pat):
    for cells in _text_cells(rows):
        if cells and isinstance(cells[0], str):
            m = re.search(pat, cells[0], re.I)
            if m:
                mon = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
                       "oct": 10, "nov": 11, "dec": 12}[m.group(1)[:3].lower()]
                return f"{m.group(2)}-{mon:02d}"
    raise SystemExit("MO: no month title")

def _parse_casino(path, f):
    for title, rows in _rows(path):
        cells = _text_cells(rows)
        month = _month_from(rows, r"Month Ended\s+([A-Za-z]+)\s+\d+,\s+(\d{4})")
        for c in cells:
            if c and isinstance(c[0], str) and c[0].strip() == "Current Month Adjusted Gross Revenue":
                return month, float(c[1])
        break
    raise SystemExit(f"MO: no AGR line in {f}")

def _parse_sports(path, f):
    for title, rows in _rows(path):
        if title.strip().upper() != "STATE TOTALS":
            continue
        month = _month_from(rows, r"MONTH ENDED:\s+([A-Za-z]+)\s+(\d{4})")
        v = {}
        for c in _text_cells(rows):
            if len(c) >= 2 and isinstance(c[0], str) and isinstance(c[1], (int, float)):
                v[c[0].strip().upper()] = float(c[1])
        agr = v["TOTAL ADJUSTED GROSS REVENUE"]
        free = v["FREE PLAY"]
        promo = v.get("COST OF PROMOTIONAL MERCHANDISE AND SERVICES", 0)
        return month, agr + free + promo, v["TOTAL GROSS REVENUE"]
    raise SystemExit(f"MO: no STATE TOTALS sheet in {f}")

def parse():
    d = archive_dir(STATE)
    out = []
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        m = re.fullmatch(r"casino-Summary(\d{2})(\d{2})\.(xls|xlsx)", f)
        if m:
            month, agr = _parse_casino(p, f)
            assert month == f"20{m.group(2)}-{m.group(1)}", (f, month)
            out.append(row(STATE, month, "casino", agr, "unknown", "Current Month Adjusted Gross Revenue", f"mo/{f}"))
        m = re.fullmatch(r"sports-detail(\d{2})(\d{2})\.xlsx", f)
        if m:
            month, rev, handle = _parse_sports(p, f)
            assert month == f"20{m.group(2)}-{m.group(1)}", (f, month)
            out.append(row(STATE, month, "sports", rev, "no",
                           "Total Adjusted Gross Revenue + Free Play + Cost of Promotional Merchandise and Services",
                           f"mo/{f}", handle=handle))
    return out

def selfcheck():
    rows = {(r["month"], r["vertical"]): r for r in parse()}
    # Oct 2026 Summary: Current Month AGR 172,862,050.91 (the Market Analysis workbook prints Total Statewide 172,862.2 in $000s)
    assert abs(rows[("2026-10", "casino")]["revenue"] - 172862051) <= 1
    # Oct 2026 Summary also prints prior-year (Oct 2025) AGR 164,866,955 and fiscal YTD (Jul-Oct 2026) 686,057,602.63;
    # our first-published Oct 2025 and Jul-Oct 2026 figures differ slightly because the MGC revises ("subject to change")
    assert abs(rows[("2025-10", "casino")]["revenue"] - 164866955) <= 0.0005 * 164866955
    fytd = sum(rows[(f"2026-{m:02d}", "casino")]["revenue"] for m in (7, 8, 9, 10))
    assert abs(fytd - 686057603) <= 0.0005 * 686057603, fytd
    # Oct 2026 sports: state total gross revenue (handle) 362,881,999.47; AGR 27,219,706.54 + free play 11,320,514.21
    s = rows[("2026-10", "sports")]
    assert abs(s["handle"] - 362881999) <= 1
    assert abs(s["revenue"] - (27219706.54 + 11320514.21)) <= 1
    print("MO selfcheck ok")

if __name__ == "__main__":
    selfcheck()
