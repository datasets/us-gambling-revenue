"""Pennsylvania: Pennsylvania Gaming Control Board (gamingcontrolboard.pa.gov/news-and-transparency/revenue).
Fiscal year Jul-Jun. The revenue page has a fiscal-year dropdown; each year is served at
INDEX?field_gaming_revenue_fiscal_year_target_id=<id> with one Excel file per game type (the ids are scraped from the page's dropdown; FY_IDS is the seed).
fetch() scrapes each year's page for its .xlsx links.

Verticals (statewide GRAND TOTAL / TOTAL blocks of each workbook, i.e. the sum of all licensed casinos)
- casino = slot machine "Gross Terminal Revenue" + table games "Gross Revenue" (banking, non-banking/poker rake,
  electronic and hybrid tables, all in the file's "Total Table Games"). Truck-stop video gaming terminals (VGT) and
  fantasy contests are not fetched. Retail sports at casinos is reported in the sports workbook only, so there is no
  double count. Mini-casino (Category 4) sites are included as the PGCB includes them in the totals.
- sports = "Total Sports Wagering" (retail + online): handle and "Revenue".
- igaming = interactive slots "Gross Revenue" + interactive banking tables "Gross Revenue" + interactive poker
  "Revenue (Rake & Tournament Fees)".

Measure (promos_deducted)
- Slots: "Gross Terminal Revenue" is wagers less payouts less internal promotional plays (verified on the Total row:
  Wagers - Payouts - Promotional Plays (Internal) = GTR). We add back the internal promotional plays so casino
  revenue is before promos. External promotional plays are recorded as both wager and payout and net to zero in
  GTR, so nothing is added for them (tiny: about 0.03% of GTR). Tables: no promotional-credit line, revenue as reported.
- Sports: the "Revenue" row of the Total Sports Wagering block, which equals "Gross Revenue (Taxable)" +
  "Promotional Credits" (checked in selfcheck, within 0.1%; Dec 2019 and Sep 2020 differ by 11,000 and 1,200 dollars in
  the file itself). The Revenue row prints 0 for Nov 2018-May 2019 (retail only, no promos); those months use
  Gross Revenue (Taxable) + Promotional Credits. Retail sports has no promo credits.
- iGaming: the workbooks give only "Gross Revenue", with no promo line. Wagers Received - Amount Won exceeds Gross
  Revenue by several percent for slots, which suggests promotional play is deducted, but the file does not say
  so: promos_deducted="unknown".

History: tables/slots from Jul 2017 (FY2017/18; FY2016/17 not fetched) but rows start 2018-01 (START); sports from
Nov 2018 (launched Nov 2018); iGaming from Jul 2019 (launched Jul 2019; first month figures are small).
Skipped: casino/slots/tables before 2018, per-property detail, VGT, fantasy contests.
Known quirks: the FY2017/18 and FY2018/19 slot workbooks are one file with 40 junk weekly sheets (2006-07 data)
plus a "FY xx-xx" monthly sheet; the parser picks sheets that have a month header row. Amended returns can
revise published figures (table-games footnote 1)."""
import datetime, os, re, time, urllib.parse
import openpyxl
from common import archive_dir, get, row, log, MONTHS, current_fy, is_open_fy

STATE = "PA"
SOURCES = [
    {"title": "Pennsylvania Gaming Control Board, Revenue (monthly reports by game type and fiscal year)",
     "path": "https://gamingcontrolboard.pa.gov/news-and-transparency/revenue"},
]
START = "2018-01"
INDEX = "https://gamingcontrolboard.pa.gov/news-and-transparency/revenue"
FY_IDS = {2018: 117, 2019: 116, 2020: 114, 2021: 110, 2022: 49, 2023: 50, 2024: 115, 2025: 252, 2026: 285, 2027: 292}  # FY end year -> dropdown id
KINDS = (("slot", "slots"), ("table", "tables"), ("sport", "sports"), ("interactive", "igaming"))

def fy_ids(html):
    """{fiscal-year end year: dropdown id} scraped from the index page's 'SELECT YEAR' dropdown (<option value="292">FY 2026/2027).
    FY_IDS is only the fallback/seed, so a new fiscal year's id is picked up at rollover without an edit."""
    ids = dict(FY_IDS)
    for ident, y2 in re.findall(r'<option\s+value="(\d+)"[^>]*>\s*FY\s+\d{4}/(\d{4})', html):
        ids[int(y2)] = int(ident)
    return ids

def fetch():
    html = get(INDEX, dest="index.html", state=STATE).decode("utf8", "replace")
    ids = {fy: i for fy, i in fy_ids(html).items() if fy >= 2018}
    d = archive_dir(STATE)
    for fy, ident in sorted(ids.items()):
        if not is_open_fy(fy) and any(f.startswith(f"fy{fy}-") and f.endswith(".xlsx") for f in os.listdir(d)):
            continue   # closed fiscal year already archived; the current and previous year are re-fetched (amended returns)
        time.sleep(1)
        html = get(f"{INDEX}?field_gaming_revenue_fiscal_year_target_id={ident}", dest=f"fy{fy}-index.html", state=STATE).decode("utf8", "replace")
        seen = set()
        for href in re.findall(r'href="(/sites/default/files/[^"]+\.xlsx)"', html):
            low = urllib.parse.unquote(href).lower()
            kind = next((k for pat, k in KINDS if pat in low), None)
            if kind is None or kind in seen:
                continue  # VGT (truck-stop) and fantasy contests are excluded
            seen.add(kind)
            time.sleep(1)
            get("https://gamingcontrolboard.pa.gov" + href, dest=f"fy{fy}-{kind}.xlsx", state=STATE, expect="sheet")


MONTH_RE = re.compile(r"^(" + "|".join(m.capitalize() for m in MONTHS) + r")\s+(\d{4})$")

def _blocks(ws):
    """(month columns {col: 'YYYY-MM'}, {block name: first row}) for a sheet with a month header row, else None."""
    cols = {}
    for r in range(1, 9):
        found = {}
        for c in range(2, ws.max_column + 1):
            v = ws.cell(r, c).value
            if isinstance(v, datetime.datetime):
                found[c] = f"{v.year}-{v.month:02d}"
            elif isinstance(v, str) and MONTH_RE.match(v.strip()):
                mo, yr = MONTH_RE.match(v.strip()).groups()
                found[c] = f"{yr}-{MONTHS[mo.lower()]:02d}"
        if len(found) >= 3:
            cols = found
            break
    if not cols:
        return None
    total = [r for r in range(1, ws.max_row + 1)
             if re.fullmatch(r"(grand\s+)?total", str(ws.cell(r, 1).value or "").strip(), re.I)]
    return (cols, total[-1]) if total else None

def _norm(v):
    return re.sub(r"[\s\d]+$", "", str(v or "").replace("\xa0", " ")).strip().lower()

def _series(ws, cols, start_row, label, after=None, stop=None):
    """{month: value} for the first row at/after start_row (and after the row labelled `after`) whose label matches."""
    r = start_row
    if after:
        while _norm(ws.cell(r, 1).value) != after.lower():
            r += 1
            assert r < ws.max_row, (ws.title, after)
    while _norm(ws.cell(r, 1).value) != label.lower():
        r += 1
        assert r < ws.max_row and r < start_row + 60, (ws.title, label)
    out = {}
    for c, m in cols.items():
        v = ws.cell(r, c).value
        if isinstance(v, (int, float)):
            out[m] = float(v)
    return out

def _monthly_sheets(kind):
    """Yield (relative path, worksheet, cols, total row) for every sheet with a month header in each fy*-<kind>.xlsx."""
    for fy in sorted(int(m.group(1)) for f in os.listdir(archive_dir(STATE)) if (m := re.fullmatch(r"fy(\d{4})-" + kind + r"\.xlsx", f))):
        path = os.path.join(archive_dir(STATE), f"fy{fy}-{kind}.xlsx")
        wb = openpyxl.load_workbook(path, data_only=True)
        for ws in wb.worksheets:
            if ws.title.lower().startswith(("footnote", "weekly", "annual")) or re.match(r"^[A-Za-z]+ ?\d+$", ws.title):
                continue
            b = _blocks(ws)
            if b:
                yield f"pa/fy{fy}-{kind}.xlsx", ws, b[0], b[1]

def _collect(kind, fields):
    """{month: ({field: value}, source_file)}; later fiscal-year files overwrite earlier ones (revisions)."""
    out = {}
    for rel, ws, cols, tot in _monthly_sheets(kind):
        data = {name: fn(ws, cols, tot) for name, fn in fields.items()}
        for m in data[next(iter(fields))]:
            if all(m in d for d in data.values()):
                out[m] = ({k: d[m] for k, d in data.items()}, rel)
    return out

def slots():
    return _collect("slots", {
        "gtr": lambda ws, cols, t: _series(ws, cols, t, "Gross Terminal Revenue"),
        "promo": lambda ws, cols, t: _series(ws, cols, t, "Promotional Plays (Internal)"),
        "wagers": lambda ws, cols, t: _series(ws, cols, t, "Wagers"),
        "payouts": lambda ws, cols, t: _series(ws, cols, t, "Payouts"),
    })

def tables():
    return _collect("tables", {"gross": lambda ws, cols, t: _series(ws, cols, t, "Gross Revenue")})

def sports():
    return _collect("sports", {
        "handle": lambda ws, cols, t: _series(ws, cols, t, "Handle*"),
        "revenue": lambda ws, cols, t: _series(ws, cols, t, "Revenue"),
        "promo": lambda ws, cols, t: _series(ws, cols, t, "Promotional Credits"),
        "taxable": lambda ws, cols, t: _series(ws, cols, t, "Gross Revenue (Taxable)"),
    })

def igaming():
    return _collect("igaming", {
        "slots": lambda ws, cols, t: _series(ws, cols, t, "Gross Revenue"),
        "tables": lambda ws, cols, t: _series(ws, cols, t, "Gross Revenue", after="Banking Tables"),
        "poker": lambda ws, cols, t: _series(ws, cols, t, "Revenue (Rake & Tournament Fees)"),
    })

def parse():
    out = []
    sl, tb, sp, ig = slots(), tables(), sports(), igaming()
    for m in sorted(set(sl) & set(tb)):
        if m < START:
            continue
        rev = sl[m][0]["gtr"] + sl[m][0]["promo"] + tb[m][0]["gross"]
        out.append(row(STATE, m, "casino", rev, "no",
                       "Slots: Gross Terminal Revenue + Promotional Plays (Internal); Tables: Total Table Games Gross Revenue",
                       f"{sl[m][1]} + {tb[m][1]}"))
    for m in sorted(sp):
        d, rel = sp[m]
        out.append(row(STATE, m, "sports", d["revenue"] or d["taxable"] + d["promo"], "no",
                       "Total Sports Wagering Revenue (before Promotional Credits; = Gross Revenue (Taxable) + Promotional Credits)", rel, handle=d["handle"]))
    for m in sorted(ig):
        d, rel = ig[m]
        out.append(row(STATE, m, "igaming", d["slots"] + d["tables"] + d["poker"], "unknown",
                       "Interactive Gross Revenue (slots + banking tables) + poker Revenue (Rake & Tournament Fees)", rel))
    # the current fiscal-year files carry zero-filled future months: trim each vertical after its last non-zero month
    keep = []
    for v in ("casino", "sports", "igaming"):
        rows = [r for r in out if r["vertical"] == v]
        nz = [r["month"] for r in rows if r["revenue"] != 0]
        keep += [r for r in rows if r["month"] <= max(nz)]
    return keep


def _fy_total(kind, fy, label, after=None):
    """The fiscal-year total the workbook itself prints (FYTD / 'FY ... Total' column) for a Total-block row."""
    for rel, ws, cols, tot in _monthly_sheets(kind):
        if rel != f"pa/fy{fy}-{kind}.xlsx":
            continue
        hdr = next(r for r in range(1, 9) if any(isinstance(ws.cell(r, c).value, str) and
                   re.search(r"fytd|fy \d{4}/\d{4} total", ws.cell(r, c).value, re.I) for c in range(2, ws.max_column + 1)))
        c = next(c for c in range(2, ws.max_column + 1) if isinstance(ws.cell(hdr, c).value, str)
                 and re.search(r"fytd|fy \d{4}/\d{4} total", ws.cell(hdr, c).value, re.I))
        r = tot
        if after:
            while _norm(ws.cell(r, 1).value) != after.lower():
                r += 1
        while _norm(ws.cell(r, 1).value) != label.lower():
            r += 1
        return float(ws.cell(r, c).value)

def selfcheck():
    sl, tb, sp, ig = slots(), tables(), sports(), igaming()
    fy25 = [f"2024-{m:02d}" for m in range(7, 13)] + [f"2025-{m:02d}" for m in range(1, 7)]
    def close(a, b, tol=2):
        assert abs(a - b) <= tol, (a, b)
    # the workbooks print their own fiscal-year totals; the monthly figures we read must add up to them
    close(sum(sl[m][0]["gtr"] for m in fy25), _fy_total("slots", 2025, "Gross Terminal Revenue"))
    close(sum(sl[m][0]["promo"] for m in fy25), _fy_total("slots", 2025, "Promotional Plays (Internal)"))
    close(sum(tb[m][0]["gross"] for m in fy25), _fy_total("tables", 2025, "Gross Revenue"))
    close(sum(sp[m][0]["revenue"] for m in fy25), _fy_total("sports", 2025, "Revenue"))
    close(sum(sp[m][0]["handle"] for m in fy25), _fy_total("sports", 2025, "Handle*"))
    close(sum(ig[m][0]["slots"] for m in fy25), _fy_total("igaming", 2025, "Gross Revenue"))
    # the Total block's own arithmetic for the latest slot month: Wagers - Payouts - Promo(internal) = GTR
    for m, (d, _) in sl.items():
        if m >= "2018-01":
            close(d["wagers"] - d["payouts"] - d["promo"], d["gtr"], tol=max(5, 0.0005 * d["gtr"]))
    # sports: Revenue - Promotional Credits = Gross Revenue (Taxable)
    for m, (d, _) in sp.items():
        if d["revenue"]:  # Nov 2018-May 2019 print 0 in the Revenue row (retail only, no promos); parse() uses taxable + promo
            close(d["revenue"] - d["promo"], d["taxable"], tol=0.001 * d["revenue"])
    log("PA selfcheck ok")

if __name__ == "__main__":
    selfcheck()
