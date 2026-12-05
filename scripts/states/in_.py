"""Indiana: Indiana Gaming Commission (IGC) monthly revenue reports, https://www.in.gov/igc/publications/monthly-revenue
(current year) and the year pages under /igc/publications/archived-monthly-revenue-reports/.

(File is in_.py because `in` is a Python keyword; STATE is "IN".)

casino: the TOTAL row of the report's "WAGERING TAX" block: Table Win + EGD/Slot Win, summed over all 13 or so
  licensed casinos and racinos (Hoosier Park, Indiana Grand/Horseshoe Indianapolis racinos included). This equals the
  report's "Win" total, i.e. gaming win BEFORE free play ("Free Play" is deducted separately to reach "Taxable AGR")
  and before the 12% racino deduction. promos_deducted = "no". Sports wagering is reported separately and is not in it.
  Indiana has no route/distributed gaming. source_measure "Table Win + EGD/Slot Win (Win, before Free Play)".
  Report wording: "Summary of Wagering and Supplemental Tax"; footnote "* Includes uncollectibles, chip float, loss
  carryover, unclaimed jackpots, and miscellaneous revenue adjustments. For racinos only, an additional 12% is
  deducted from win for purposes of calculating taxable AGR."
sports: sheet "7 SW Tax Summary" (2019-2026 xlsx), TOTAL row: Handle and Taxable AGR (retail + online, all
  licensees). Source note: "Sports Wagering Adjusted Gross Revenue reflects the Handle (wagers) less the payouts on
  winning wagers made during the reporting month and adjustments made." Whether promotional bets are deducted is not
  stated, so promos_deducted = "unknown". Handle is the TOTAL row of the same table.
igaming: Indiana does not license online casino games.
History: casino Jan 2018 onwards (PDF Jan 2018 - Jun 2019, XLSX from Jul 2019); sports Sep 2019 onwards (launch).
  Earlier years (back to 2004) are on the archive pages and are not fetched.
Known breaks: casino Win is pre-free-play throughout. Sports measure is the taxable AGR (after "Adjustments", which
  are small). The IGC publishes a corrections.pdf; reports are used as published (restated figures are not applied).
"""
import datetime, os, re
from common import archive_dir, get, money, pdftext, row, log
import time

STATE = "IN"
BASE = "https://www.in.gov"
SOURCES = [
    {"title": "Indiana Gaming Commission, Monthly Revenue Reports", "path": f"{BASE}/igc/publications/monthly-revenue"},
    {"title": "Indiana Gaming Commission, Archived Monthly Revenue Reports",
     "path": f"{BASE}/igc/publications/archived-monthly-revenue-reports/"},
]
HUB = "/igc/publications/archived-monthly-revenue-reports"
INDEXES = ["/igc/publications/monthly-revenue",
           "/igc/publications/archived-monthly-revenue-reports/igc-monthly-revenue-reports-2025"] + [
    f"/igc/publications/archived-monthly-revenue-reports/archived-monthly-revenue-reports-{y}"
    for y in range(2024, 2017, -1)]   # fallback; fetch() adds every year page linked from the archive hub
FIRST = "2018-01"

def fetch():
    d = archive_dir(STATE)
    links = {}
    # the archive hub lists one page per year (names are not uniform), so a new year's page is found at rollover
    hub = get(BASE + HUB, dest="index-archive-hub.html", state=STATE).decode("utf8", "replace")
    time.sleep(1)
    found = re.findall(r'href="(/igc/publications/archived-monthly-revenue-reports/[^"]*?-(20\d\d))"', hub)
    indexes = list(dict.fromkeys(INDEXES + [p for p, y in sorted(found, key=lambda x: x[1], reverse=True) if y >= FIRST[:4]]))
    this_year = datetime.date.today().year
    for path in indexes:
        dest = f"index-{path.rsplit('/', 1)[-1]}.html"
        ym = re.search(r"-(20\d\d)$", path)
        if ym and int(ym.group(1)) < this_year - 1 and os.path.exists(os.path.join(d, dest)):
            html = open(os.path.join(d, dest), encoding="utf8", errors="replace").read()   # closed year: reuse saved page
        else:
            html = get(BASE + path, dest=dest, state=STATE).decode("utf8", "replace")
            time.sleep(1)
        for href in re.findall(r'href="([^"]*?(\d{4}-\d{2})-Revenue\.(xlsx|pdf)[^"]*)"', html):
            url, ym, ext = href
            if ym >= FIRST:
                url = url if url.startswith("http") else BASE + url
                links.setdefault(ym, {})[ext] = url.replace("&amp;", "&")
    # the terms page
    get(BASE + "/core/policies.html", dest="terms-policies.html", state=STATE)
    for ym in sorted(links):
        ext = "xlsx" if "xlsx" in links[ym] else "pdf"
        dest = f"{ym}-Revenue.{ext}"
        if os.path.exists(os.path.join(d, dest)):
            continue
        get(links[ym][ext], dest=dest, state=STATE, expect="sheet" if ext == "xlsx" else "pdf")
        time.sleep(1)
    log("IN files:", len(links), "months")

def _nums(cells):
    out = []
    for c in cells:
        if c is None or (isinstance(c, str) and not c.strip()):
            continue
        try:
            v = money(c)
        except ValueError:
            continue
        if v is not None:
            out.append(v)
    return out

def _xlsx_rows(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    for ws in wb.worksheets:
        yield ws.title, [list(r) for r in ws.iter_rows(values_only=True)]

def _casino_from_rows(rows, label):
    """TOTAL row after the 'WAGERING TAX' header: [tables, table win, EGDs, EGD win, AGR]; also the Win total."""
    win_total = None
    for i, r in enumerate(rows):
        first = str(r[0] or r[1] if len(r) > 1 else r[0] or "").strip() if r else ""
        cells = [c for c in r if c is not None and str(c).strip() != ""]
        if cells and str(cells[0]).strip() == "WAGERING TAX":
            for r2 in rows[i + 1:]:
                c2 = [c for c in r2 if c is not None and str(c).strip() != ""]
                if c2 and str(c2[0]).strip() == "TOTAL":
                    n = _nums(c2[1:])
                    return n[1] + n[3], n
    return None, None

def _parse_xlsx(path):
    casino = sports = None
    for title, rows in _xlsx_rows(path):
        if casino is None:
            casino, n = _casino_from_rows(rows, title)
        for i, r in enumerate(rows):
            cells = [c for c in r if c is not None and str(c).strip() != ""]
            if cells and str(cells[0]).strip().upper() == "SPORTS WAGERING AGR" and sports is None:
                for r2 in rows[i + 1:]:
                    c2 = [c for c in r2 if c is not None and str(c).strip() != ""]
                    if c2 and str(c2[0]).strip() == "TOTAL":
                        n = _nums(c2[1:])
                        sports = (n[1], n[0])  # (taxable AGR, handle)
                        break
    return casino, sports

def _parse_pdf(path):
    text = pdftext(path)
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if ln.strip().startswith("WAGERING TAX"):
            for l2 in lines[i + 1:]:
                if l2.strip().startswith("TOTAL"):
                    n = [money(x) for x in re.findall(r"\$?-?[\d,]+(?:\.\d+)?", l2[5:])]
                    n = [x for x in n if x is not None]
                    return n[1] + n[3], None
    return None, None

def parse():
    d = archive_dir(STATE)
    out = []
    for f in sorted(os.listdir(d)):
        m = re.fullmatch(r"(\d{4}-\d{2})-Revenue\.(xlsx|pdf)", f)
        if not m:
            continue
        ym, ext = m.groups()
        casino, sports = (_parse_xlsx if ext == "xlsx" else _parse_pdf)(os.path.join(d, f))
        if casino is None:
            raise SystemExit(f"IN: no casino total in {f}")
        out.append(row(STATE, ym, "casino", casino, "no", "Table Win + EGD/Slot Win (Win, before Free Play)", f"in/{f}"))
        if sports is not None:
            out.append(row(STATE, ym, "sports", sports[0], "unknown", "Sports Wagering Taxable AGR",
                           f"in/{f}", handle=sports[1]))
        elif ym >= "2019-09":
            raise SystemExit(f"IN: no sports total in {f}")
    return out

def selfcheck():
    """Figures printed in the reports themselves (all from the IGC files in archive/in/)."""
    rows = {(r["month"], r["vertical"]): r for r in parse()}
    # Oct 2026 report, sheet 1: TOTAL Win 208,992,894.45 (= table 33,126,264.22 + EGD 175,866,630.23)
    assert abs(rows[("2026-10", "casino")]["revenue"] - 208992894) <= 1
    # Oct 2026 report, sheet 7: sports TOTAL handle 589,760,436 and taxable AGR 64,110,334
    assert abs(rows[("2026-10", "sports")]["handle"] - 589760436) <= 1
    assert abs(rows[("2026-10", "sports")]["revenue"] - 64110334) <= 1
    # Jan 2019 PDF: TOTAL Win $158,866,353
    assert rows[("2019-01", "casino")]["revenue"] == 158866353
    # Jul 2019 xlsx: TOTAL Win 185,858,261
    assert abs(rows[("2019-07", "casino")]["revenue"] - 185858261) <= 2
    print("IN selfcheck ok")

if __name__ == "__main__":
    selfcheck()
