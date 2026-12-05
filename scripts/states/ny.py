"""New York: New York State Gaming Commission (gaming.ny.gov/revenue-reports). Fiscal year Apr-Mar; the
statewide workbooks hold one sheet per fiscal year and monthly rows, so the whole history is machine-readable.

Verticals
- casino: four upstate commercial casinos (Rivers, Tioga Downs, del Lago, Resorts World Catskills; statewide
  workbook "Statewide Commercial Gaming Results") PLUS the Lottery's video lottery / video gaming machine
  facilities (racinos: Resorts World NYC, Empire City, Resorts World Hudson Valley, Saratoga, Finger Lakes,
  Batavia, Vernon Downs, Hamburg, Nassau OTB etc.; workbook "Statewide Video Gaming Totals"). Tribal casinos
  (Seneca, Oneida, Mohawk) are not in either file. Commercial casino = slot/ETG + table game + poker table
  revenue. Retail sports at the commercial casinos is reported in the same workbook and is moved to the sports
  vertical, so it is not in casino.
- sports: statewide mobile sports wagering (from Jan 2022) plus retail sports wagering at the commercial
  casinos (from mid 2019), handle and GGR summed. Reported on a cash basis (see the report's note 5).
- igaming: none (online casino is not legal in New York).

Measure (promos_deducted)
- Commercial slots: sheet reports "Slot & ETG GGR" = Credits Played - Credits Won - Promotional Slot Gaming
  Credits. Tables: "Table Game GGR" is after "Promotional Table Game Credits". We add the promotional credits
  back (GGR + promotional credits) so casino revenue is before promo deductions. Poker has no promo column.
- VLT/VGM: "Net Win" = Credits Played - Credits Won - Free Play Allowance (verified on the FY25/26 rows).
  Report definition of Free Play Allowance: "The amount of promotional free play included in Credits Played that is
  subsidized by the State through a reduction to Net Win." We use Credits Played - Credits Won (before free play).
- Sports: "Sports Wagering GGR" / "Mobile Sports Wagering GGR"; the reports show no promotional-credit column and
  NY taxes wagers less payouts without a free-bet deduction, so promos_deducted="no". (Inferred from the layout
  and NY law, not stated in the workbook.)
  source_measure labels state which components were added.

History: casino from Jan 2018 (earlier months exist in the files back to FY2016-17 commercial / FY2003-04 VGM and
are skipped by START); sports from the first month with data. Breaks: COVID closures Mar-Aug 2020; the sports
sheet's early retail figures can be negative in a month (cash basis). Skipped: per-property workbooks (not needed,
statewide files give the totals).
Terms (archive/ny/disclaimer.html, https://gaming.ny.gov/disclaimer): see the build report; the page is a general
website disclaimer."""
import datetime, os, re
from collections import defaultdict
import openpyxl, xlrd
from common import archive_dir, get, row, log
import time

STATE = "NY"
SOURCES = [
    {"title": "NY State Gaming Commission, Revenue Reports", "path": "https://gaming.ny.gov/revenue-reports"},
    {"title": "NY State Gaming Commission, Statewide Commercial Gaming Results (monthly)",
     "path": "https://gaming.ny.gov/statewide-commercial-casino-monthly-report-excel"},
    {"title": "NY State Gaming Commission, Total Mobile Sports Wagering GGR (monthly)",
     "path": "https://gaming.ny.gov/statewide-sports-wagering-monthly-report-excel"},
    {"title": "NY State Gaming Commission, Statewide Video Gaming Totals (monthly)",
     "path": "https://gaming.ny.gov/statewide-video-gaming-monthly-report-excel"},
]
START = "2018-01"
FILES = {
    "commercial": ("statewide-commercial-casino-monthly-report-excel", "xlsx"),
    "sports": ("statewide-sports-wagering-monthly-report-excel", "xlsx"),
    "vgm": ("statewide-video-gaming-monthly-report-excel", "xls"),
}

def fetch():
    get("https://gaming.ny.gov/revenue-reports", dest="index.html", state=STATE)
    time.sleep(1)
    get("https://gaming.ny.gov/disclaimer", dest="disclaimer.html", state=STATE)
    for slug, ext in FILES.values():
        time.sleep(1)
        get(f"https://gaming.ny.gov/{slug}", dest=f"{slug}.{ext}", state=STATE,
            expect="sheet" if ext == "xlsx" else "excel")

def _month(v):
    if isinstance(v, datetime.datetime):
        return f"{v.year}-{v.month:02d}"
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}", v.strip()):
        return v.strip()
    if isinstance(v, (int, float)) and v > 30000:  # Excel serial (xls)
        d = xlrd.xldate_as_datetime(v, 0)
        return f"{d.year}-{d.month:02d}"
    return None

def _num(v):
    return float(v) if isinstance(v, (int, float)) else None

def _labels(ws, hdr):
    labs = {}
    for c in range(1, ws.max_column + 1):
        t = " ".join(re.sub(r"\s+", " ", str(ws.cell(r, c).value)).strip()
                     for r in range(hdr - 3, hdr + 1) if ws.cell(r, c).value not in (None, " "))
        if t:
            labs[c] = t
    return labs

def _col(labs, pat):
    hit = [c for c, t in labs.items() if re.search(pat, t)]
    return hit[0] if hit else None

def _sheet_rows(ws):
    """(month, ws row) for the monthly rows of a sheet whose first column holds the month."""
    for r in range(1, ws.max_row + 1):
        m = _month(ws.cell(r, 1).value)
        if m:
            yield m, r

def commercial():
    """{month: dict(slots, slots_promo, tables, tables_promo, poker, sports_ggr, sports_handle, total)} (dollars)."""
    wb = openpyxl.load_workbook(os.path.join(archive_dir(STATE), "statewide-commercial-casino-monthly-report-excel.xlsx"),
                                data_only=True)
    out = {}
    for ws in wb:
        hdr = next(r for r in range(8, 20) if ws.cell(r, 1).value == "Month")
        labs = _labels(ws, hdr)
        cols = {
            "slots": _col(labs, r"Slot & ETG GGR"), "slots_promo": _col(labs, r"Promotional Slot"),
            "tables": _col(labs, r"Table Game GGR"), "tables_promo": _col(labs, r"Promotional Table"),
            "poker": _col(labs, r"Poker Table GGR"), "sports_ggr": _col(labs, r"Sports Wagering GGR|^Sports Wagering$"),
            "sports_handle": _col(labs, r"Sports Wagering Handle"), "total": _col(labs, r"Total GGR"),
        }
        assert all(cols[k] for k in ("slots", "slots_promo", "tables", "tables_promo", "poker", "total")), (ws.title, cols)
        for m, r in _sheet_rows(ws):
            d = {k: (_num(ws.cell(r, c).value) if c else None) for k, c in cols.items()}
            d["_sheet"] = ws.title
            if d["slots"] is None and d["tables"] is None:
                # blank row: COVID closure (Apr-Aug 2020, the VGM sheet shows 0 for the same months) or not yet reported
                d = {k: 0.0 for k in d if k != "_sheet"}; d["_sheet"] = ws.title; d["_blank"] = True
            assert m not in out, m
            out[m] = d
    return out

def mobile():
    wb = openpyxl.load_workbook(os.path.join(archive_dir(STATE), "statewide-sports-wagering-monthly-report-excel.xlsx"),
                                data_only=True)
    out = {}
    for ws in wb:
        hdr = next(r for r in range(8, 20) if ws.cell(r, 1).value == "Month")
        labs = _labels(ws, hdr)
        ch, cg = _col(labs, r"Handle"), _col(labs, r"Wagering GGR|\bGGR$")
        assert ch and cg, (ws.title, labs)
        for m, r in _sheet_rows(ws):
            g, h = _num(ws.cell(r, cg).value), _num(ws.cell(r, ch).value)
            if g is None:
                continue
            assert m not in out, m
            out[m] = (g, h or 0.0, ws.title)
    return out

def vgm():
    wb = xlrd.open_workbook(os.path.join(archive_dir(STATE), "statewide-video-gaming-monthly-report-excel.xls"))
    out = {}
    for ws in wb.sheets():
        for i in range(ws.nrows):
            v = ws.row_values(i)
            m = _month(v[0])
            if m and isinstance(v[1], float) and isinstance(v[3], float):
                assert m not in out, m
                out[m] = dict(played=v[1], free=v[2], won=v[3], net=v[4], _sheet=ws.name)
    return out

def parse():
    out = []
    com, mob, vg = commercial(), mobile(), vgm()
    last = max(m for m, v in vg.items() if v["played"] > 0)
    for m in sorted(set(com) | set(vg)):
        if m < START or m > last:
            continue
        if m not in com or m not in vg:
            log(f"NY {m}: casino component missing (commercial {m in com}, vgm {m in vg})")
            continue
        if com[m].get("_blank") and vg[m]["played"] > 0:
            raise SystemExit(f"NY {m}: commercial row blank but VGM open")
        c, v = com[m], vg[m]
        rev = (c["slots"] + c["slots_promo"] + c["tables"] + c["tables_promo"] + (c["poker"] or 0.0)
               + (v["played"] - v["won"]))
        out.append(row(STATE, m, "casino", rev, "no",
                       "Commercial casinos: Slot & ETG GGR + Table Game GGR + Poker Table GGR, plus promotional credits; "
                       "VLT/VGM: Credits Played less Credits Won (before Free Play Allowance)",
                       "ny/statewide-commercial-casino-monthly-report-excel.xlsx + ny/statewide-video-gaming-monthly-report-excel.xls"))
    for m in sorted(set(com) | set(mob)):
        if m < START or m > last:
            continue
        ggr = hand = 0.0
        files, any_ = [], False
        if m in mob:
            ggr += mob[m][0]; hand += mob[m][1]; any_ = True
            files.append("ny/statewide-sports-wagering-monthly-report-excel.xlsx")
        if m in com and (com[m]["sports_ggr"] or com[m]["sports_handle"] or (com[m].get("_blank") and m > "2019-07")):
            ggr += com[m]["sports_ggr"]; hand += com[m]["sports_handle"] or 0.0; any_ = True
            files.append("ny/statewide-commercial-casino-monthly-report-excel.xlsx")
        if any_:
            out.append(row(STATE, m, "sports", ggr, "no",
                           "Sports Wagering GGR (retail at commercial casinos + Mobile Sports Wagering GGR)",
                           " + ".join(files), handle=hand))
    return out

def selfcheck():
    com, mob, vg = commercial(), mobile(), vgm()
    # 1. every month: components (GGR after promos + sports) equal the sheet's own Total GGR
    for m, c in com.items():
        if m >= "2018-04" and not c.get("_blank"):
            parts = c["slots"] + c["tables"] + (c["poker"] or 0) + (c["sports_ggr"] or 0)
            assert abs(parts - c["total"]) <= 2, (m, parts, c["total"])
    # 2. fiscal-year totals printed in the Total rows (FY 2025/26)
    wbc = openpyxl.load_workbook(os.path.join(archive_dir(STATE), "statewide-commercial-casino-monthly-report-excel.xlsx"), data_only=True)
    ws = wbc["FY 25-26"]
    tot = next(r for r in range(1, 40) if ws.cell(r, 1).value == "Total")
    labs = _labels(ws, 14)
    ggr_total = ws.cell(tot, _col(labs, r"Total GGR")).value
    fy = [f"{y}-{mm:02d}" for y, mm in [(2025, m) for m in range(4, 13)] + [(2026, m) for m in range(1, 4)]]
    assert abs(sum(com[m]["slots"] + com[m]["tables"] + com[m]["poker"] + com[m]["sports_ggr"] for m in fy) - ggr_total) <= 5
    assert abs(ggr_total - 697317197) <= 5  # printed FY25/26 statewide total GGR
    assert abs(sum(vg[m]["net"] for m in fy) - 2485646072.37) < 1  # VGM Total row, FY25/26
    assert abs(sum(mob[m][0] for m in fy) - 2598374856) <= 5  # mobile sports FY25/26 Total row
    assert abs(sum(mob[m][1] for m in fy) - 26158369010) <= 5
    log("NY selfcheck ok")

if __name__ == "__main__":
    selfcheck()
