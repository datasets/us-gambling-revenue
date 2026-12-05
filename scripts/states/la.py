"""Louisiana: Louisiana State Police, Gaming Enforcement Division (gaming revenue reports), published on lsp.org.

Verticals
  casino: riverboat casinos (15 licensees, "AGR") + the one land-based casino (Harrah's / Caesars New Orleans,
          "GGR") + slots at the four racetrack racinos ("Total AGR", i.e. BEFORE the 18% support-contribution
          deduction, which is a statutory deduction for horsemen's purses, not a gaming cost). EXCLUDES video poker
          (truck stops, route gaming), daily fantasy sports and lottery. Casino totals in the LSP files contain no
          sports wagering (sports are reported in separate workbooks), so no subtraction is needed.
  sports: mobile (online) + retail sportsbooks, both from the Division's fiscal-year workbooks. The state's own
          figure is "Net Proceeds", which is AFTER the "Promo Deduct." column (promotional wagers are deductible in
          computing net proceeds and tax in Louisiana, see the workbook footnote). We add the promo deduction back:
          revenue = Net Proceeds - Promo Deduct. (the column is negative), promos_deducted="no". handle = "Wagers
          Written". Sports start with retail in Oct 2021 (Louisiana retail books opened that month) and mobile in
          Jan 2022. The first-launch rows (Oct 2021 .. Jan 2022) are small and partial months.
  igaming: none (online casino is not legal in Louisiana).

Measure: riverboat/racetrack "AGR" (adjusted gross receipts) and land-based "GGR" are the regulator's own labels.
The files do not say whether free-play/promotional credits are deducted, so casino rows are promos_deducted="unknown".

History: casino Jan 2018..latest (monthly workbooks, one per category; the archive page reaches back to 2002 but we
stop at 2018). March 2020 exists only as PDFs (casinos closed from 16 March 2020) and is parsed from those. The three
racetrack months Jul-Sep 2022 are missing from the site; they are read from the "same month prior year" column of the
Jul-Sep 2023 racetrack workbooks (same totals, one year later). Sports: Oct 2021..latest, from the latest FY workbook,
which carries every fiscal year since FY22 (a fiscal year runs July-June).

Known breaks / quirks
  - Months are taken from the position of the row in the FY sheet, not the date cell: the FY22 sheet has typed-over
    dates (e.g. '2022-01-22', '2021-08-01' for May 2022). Each sheet's monthly rows are checked to sum to its FY total.
  - Where the archive holds a '-revised' file (2019-04 riverboats, 2021-04..06 riverboats) the revised file is used.
  - Licensee names change (Eldorado -> Bally's Shreveport, Isle -> Golden Nugget etc.); we only sum totals.
  - Pre-promo sports revenue is derived (Net Proceeds minus the negative promo column), not a printed figure.

Terms: https://dps.louisiana.gov/terms.html (archived as terms.html); the quoted sentences are in the build report.
"""
import datetime, glob, os, re, time
import openpyxl
from common import archive_dir, get, log, pdftext, row, money, MONTHS

STATE = "LA"
BASE = "https://lsp.org"
INDEX = BASE + "/about/leadershipsections/bureau-of-investigation/gaming-enforcement-division/gaming-revenue-reports/"
ARCHIVE = INDEX + "gaming-revenue-reports-archive/"
SOURCES = [
    {"title": "Louisiana State Police, Gaming Enforcement Division: Gaming Revenue Reports", "path": INDEX},
    {"title": "Louisiana State Police, Gaming Revenue Reports archive", "path": ARCHIVE},
]
START = "2018-01"
SPORTS_FILE_RE = re.compile(r"fy(\d\d)_(mobile|retail)_sb_(\d{4})_(\d\d)\.xlsx$", re.I)

def classify(base):
    """(month 'YYYY-MM', category) for a casino-category file name, else None."""
    b = base.lower()
    m = re.match(r"(\d{4})-(\d\d)", b)
    if not m or any(x in b for x in ("video", "market", "dfs", "fy-vp", "_sb_", "sports", "fantasy")):
        return None
    if "riverboat" in b:
        cat = "riverboat"
    elif re.search(r"land-?based", b):
        cat = "land"
    elif re.search(r"race-?track|slots-at-track", b):
        cat = "racetrack"
    else:
        return None
    month = f"{m.group(1)}-{m.group(2)}"
    return (month, cat) if month >= START else None

def fetch():
    idx = get(INDEX, dest="index.html", state=STATE, expect="html").decode("utf8", "replace")
    time.sleep(1)
    arc = get(ARCHIVE, dest="index-archive.html", state=STATE, expect="html").decode("utf8", "replace")
    time.sleep(1)
    get("https://dps.louisiana.gov/terms.html", dest="terms.html", state=STATE, expect="html")
    links = sorted(set(re.findall(r'href="(/media/[^"]+\.(?:xlsx|pdf))"', idx + arc)))
    cands = {}
    for l in links:
        c = classify(l.rsplit("/", 1)[1])
        if c:
            cands.setdefault(c, []).append(l)
    wanted = []
    for key, ls in sorted(cands.items()):
        xl = [l for l in ls if l.endswith(".xlsx")]
        pool = xl or ls
        rev = [l for l in pool if "revised" in l]
        wanted.append((rev or pool)[0])
    # latest sports workbooks (mobile and retail): highest fiscal year then month
    best = {}
    for l in links:
        m = SPORTS_FILE_RE.search(l)
        if m:
            k = m.group(2).lower()
            v = (int(m.group(1)), int(m.group(3)), int(m.group(4)))
            if k not in best or v > best[k][0]:
                best[k] = (v, l)
    wanted += [l for _, l in best.values()]
    log(f"LA: {len(wanted)} files wanted")
    d = archive_dir(STATE)
    for l in wanted:
        dest = l.rsplit("/", 1)[1]
        if os.path.exists(os.path.join(d, dest)):
            continue
        get(BASE + l, dest=dest, state=STATE, expect="sheet" if l.endswith("xlsx") else "pdf")
        time.sleep(1)

# ---------------------------------------------------------------- parsing

def _nums(r):
    return [c for c in r if isinstance(c, (int, float)) and not isinstance(c, bool)]

def _rows(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    return [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]

def _check_month(rows, month, path):
    for r in rows[:6]:
        for c in r:
            if isinstance(c, str):
                m = re.search(r"([A-Za-z]+)\s+(\d{4})\s*$", c.strip())
                if c.strip().upper().startswith(tuple(x.upper() for x in MONTHS)) and m:
                    got = f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
                    assert got == month, (path, got, month)
                    return
    raise AssertionError(f"no month header in {path}")

def _monthly_total(rows, cat):
    """Statewide month total of the AGR/GGR column from the first (monthly) block of a casino-category sheet."""
    if cat == "land":
        tot, seen = 0.0, False
        for r in rows:
            first = next((c for c in r if c is not None), None)
            if isinstance(first, str) and first.strip().upper().startswith("LOUISIANA STATE POLICE") and seen:
                break
            if isinstance(first, str) and isinstance(r[1] if len(r) > 1 else None, datetime.datetime):
                n = _nums(r)           # [gaming days, admissions, GGR, fees, last month, prior year]
                tot += n[2]
                seen = True
        assert seen
        return tot
    label = "riverboat total" if cat == "riverboat" else "totals"
    for r in rows:
        first = next((c for c in r if c is not None), None)
        if isinstance(first, str) and first.strip().lower() == label:
            return _nums(r)[1]        # [admissions, AGR, ...]
    raise AssertionError(f"no {label} row")

def _prior_year_racetrack(rows):
    """Racetrack statewide total for the same month a year earlier, from the comparison block."""
    after = False
    for r in rows:
        first = next((c for c in r if c is not None), None)
        if isinstance(first, str) and first.strip().upper() == "PREVIOUS MONTH":
            after = True
        if after and isinstance(first, (int, float)):
            n = _nums(r)
            if len(n) >= 6:
                return n[4]           # [this month, prev month, diff, %, same month prior year, ...]
    raise AssertionError("no comparison total")

def _pdf_total(path, cat):
    txt = pdftext(path)
    for line in txt.splitlines():
        s = line.strip().lower()
        if cat == "riverboat" and s.startswith("riverboat total"):
            return money(re.findall(r"\$([\d,]+(?:\.\d\d)?)", line)[0])
        if cat == "racetrack" and s.startswith("totals"):
            return money(re.findall(r"\$([\d,]+(?:\.\d\d)?)", line)[0])
    if cat == "land":
        for line in txt.splitlines():
            if re.search(r"harrah|caesars", line, re.I) and re.search(r"\$[\d,]+", line):
                return money(re.findall(r"\$([\d,]+(?:\.\d\d)?)", line)[0])
    raise AssertionError(f"cannot read {path}")

def _casino_files():
    out = {}
    for p in sorted(glob.glob(os.path.join(archive_dir(STATE), "*"))):
        base = os.path.basename(p)
        c = classify(base)
        if not c or not base.lower().endswith((".xlsx", ".pdf")):
            continue
        prev = out.get(c)
        if prev and (prev.endswith(".xlsx") and not p.endswith(".xlsx")):
            continue
        if prev and prev.endswith(".xlsx") and p.endswith(".xlsx") and "revised" not in p and "revised" in prev:
            continue
        out[c] = p
    return out

LABELS = {"riverboat": "AGR (riverboat total)", "land": "GGR (land-based casino)", "racetrack": "Total AGR (slots at racetracks, before support deduction)"}

def _casino_rows():
    files = _casino_files()
    by = {}   # (month, cat) -> (value, file, measure)
    for (month, cat), p in files.items():
        if p.endswith(".xlsx"):
            rows = _rows(p)
            _check_month(rows, month, p)
            v = _monthly_total(rows, cat)
        else:
            v = _pdf_total(p, cat)
        by[(month, cat)] = (v, os.path.basename(p))
    # racetrack Jul-Sep 2022: not on the site; read the prior-year column of the 2023 workbooks
    for m in ("07", "08", "09"):
        if ("2022-" + m, "racetrack") not in by:
            p = files[("2023-" + m, "racetrack")]
            by[("2022-" + m, "racetrack")] = (_prior_year_racetrack(_rows(p)), os.path.basename(p))
    # a newest month can appear for some categories before the others: only months with all three are emitted
    months = sorted(m for m in {k[0] for k in by} if all((m, c) in by for c in ("riverboat", "land", "racetrack")))
    out = []
    for m in months:
        tot, srcs = 0.0, []
        for cat in ("riverboat", "land", "racetrack"):
            v, f = by[(m, cat)]
            tot += v
            srcs.append(f)
        out.append(row(STATE, m, "casino", tot, "unknown",
                       "AGR riverboats + GGR land-based + Total AGR racetrack slots (before support deduction)",
                       "la/" + "; la/".join(srcs)))
    return out, by

SPORT_SHEET_MONTHS = ["07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06"]

def _sports_rows():
    d = archive_dir(STATE)
    per = {}   # month -> [handle, net, promo]
    srcs = {}
    for kind in ("mobile", "retail"):
        paths = [p for p in glob.glob(os.path.join(d, f"fy*_{kind}_sb_*.xlsx"))]
        assert paths, f"no {kind} sports workbook"
        path = sorted(paths)[-1]
        wb = openpyxl.load_workbook(path, data_only=True)
        for name in wb.sheetnames:
            m = re.fullmatch(r"FY(\d\d)", name)
            if not m:
                continue
            fy_end = 2000 + int(m.group(1))
            ws = wb[name]
            rows = list(ws.iter_rows(min_row=2, max_row=14, values_only=True))
            assert len(rows) == 13
            sums = [0.0, 0.0, 0.0]
            for i in range(12):
                r = rows[i]            # columns: A date, B wagers vs PY, C wagers, D promo, E net proceeds
                wag, promo, net = (r[2], r[3], r[4])
                if not isinstance(wag, (int, float)) or (wag == 0 and not net):
                    continue
                mm = SPORT_SHEET_MONTHS[i]
                year = fy_end - 1 if int(mm) >= 7 else fy_end
                key = f"{year}-{mm}"
                acc = per.setdefault(key, [0.0, 0.0, 0.0])
                acc[0] += wag
                acc[1] += net
                acc[2] += promo or 0.0
                sums[0] += wag; sums[1] += net; sums[2] += promo or 0.0
                srcs.setdefault(key, set()).add(f"{os.path.basename(path)}#{name}")
            tot = rows[12]
            assert abs(sums[0] - tot[2]) < 1 and abs(sums[1] - tot[4]) < 1, (path, name, sums, tot[2], tot[4])
    out = []
    for key in sorted(per):
        wag, net, promo = per[key]
        out.append(row(STATE, key, "sports", net - promo, "no",
                       "Net Proceeds plus Promo Deduct. added back (state's Net Proceeds is after promo deduction)",
                       "la/" + "; la/".join(sorted(srcs[key])), handle=wag))
    return out

def parse():
    casino, _ = _casino_rows()
    return casino + _sports_rows()

def selfcheck():
    """Compare our monthly sums with fiscal-year-to-date totals printed in the latest workbooks."""
    d = archive_dir(STATE)
    casino, by = _casino_rows()
    cm = {r["month"]: r for r in casino}
    files = _casino_files()
    latest = max(m for m, _ in files if all((m, c) in files for c in ("riverboat", "land", "racetrack")))
    fy_start = f"{int(latest[:4]) - (0 if int(latest[5:]) >= 7 else 1)}-07"
    months = [m for m in sorted(cm) if fy_start <= m <= latest]
    # 1. FYTD totals printed in the latest riverboat / land-based / racetrack files
    for cat, label in (("riverboat", "riverboat total"), ("land", None), ("racetrack", "totals")):
        rows = _rows(files[(latest, cat)])
        printed = None
        for i, r in enumerate(rows):
            first = next((c for c in r if c is not None), None)
            if isinstance(first, str) and "FISCAL YEAR-TO-DATE" in first.upper():
                for r2 in rows[i:]:
                    f2 = next((c for c in r2 if c is not None), None)
                    if cat == "land" and isinstance(f2, str) and isinstance(r2[1] if len(r2) > 1 else None, datetime.datetime):
                        printed = _nums(r2)[1]          # [admissions, GGR, fee]
                        break
                    if label and isinstance(f2, str) and f2.strip().lower() == label:
                        printed = _nums(r2)[1]
                        break
                break
        got = sum(by[(m, cat)][0] for m in months)
        assert printed and abs(got - printed) < 2, (cat, latest, got, printed)
        log(f"LA selfcheck {cat}: sum {fy_start}..{latest} = {got:,.2f} == printed FYTD {printed:,.2f}")
    # 2. a prior-year column: Oct 2025 racetrack total printed in the Oct 2026 file
    p26 = _prior_year_racetrack(_rows(files[(latest, "racetrack")]))
    prev = f"{int(latest[:4]) - 1}{latest[4:]}"
    assert abs(by[(prev, "racetrack")][0] - p26) < 2, (by[(prev, "racetrack")][0], p26)
    log(f"LA selfcheck racetrack {prev} = {p26:,.2f} matches prior-year column")
    # 3. sports: FY totals are asserted inside _sports_rows (monthly rows sum to each sheet's FY total)
    sp = _sports_rows()
    assert sp
    log("LA selfcheck sports: each FY sheet's months sum to its printed FY total (asserted at parse)")

if __name__ == "__main__":
    selfcheck()
