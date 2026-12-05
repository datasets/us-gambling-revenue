"""Mississippi: Mississippi Gaming Commission (MGC), monthly reports at
https://www.msgamingcommission.com/reports/monthly_reports

Verticals
  casino: "MONTHLY CASINO ADJUSTED GROSS GAMING REVENUE", all licensed casinos (Central / Coastal / Northern regions,
          "Totals" column), from the calendar-year PDF of the current year plus the 10-year history PDF.
          Mississippi has no racinos and no route gaming in these figures.
          SPORTS ARE INSIDE THIS TOTAL. The MGC does not say so on the page, so this is inferred, and the evidence is:
          (a) retail sportsbooks operate inside the licensed casinos, which are the only reporting units; (b) the
          regulator's slots win + tables hold reports (same months) fall short of the casino AGR total by about 3.0M in
          July 2018 (before sports) but by about 6.0M in July 2025, and by 8.6M in Oct 2026, a rise that matches the
          sports "Taxable Revenue" of 2.6M (Jul 2025) and 5.3M (Oct 2026). We therefore SUBTRACT statewide sports taxable
          revenue from the casino total in every month for which a sports file exists. Months without a sports file
          (Aug-Oct 2018, before the first published file; Mar 2021, Aug 2022, Oct 2024 where the file is missing) keep the
          unsubtracted AGR, and their source_measure says so; the error is about 1% of the month. April 2020 casino AGR
          is zero (casinos closed by order), so nothing to subtract.
  sports: retail sports wagering only (no online sports betting is licensed in Mississippi; mobile is only
          on-premises inside casinos and is not separated in the report). handle = "Write" (amount wagered),
          revenue = "Taxable Revenue". Sports files exist from Nov 2018 (Mississippi began sports betting in Aug 2018
          but the first three monthly files are not on the site). Files for Apr 2020 (casinos closed), Mar 2021, Aug 2022
          and Oct 2024 are not on the site either (Jan 2024 and Apr 2026 exist only as PDF and are parsed from the PDF). Months without a report are listed in KNOWN_GAPS and
          left out; Apr 2020 is emitted as 0.
  igaming: none (not legal in Mississippi).

Measure: casino "Adjusted Gross Gaming Revenue", sports "Taxable Revenue" (the regulator's own labels). The
reports do not say whether promotional play is deducted, so promos_deducted="unknown" for both. The casino PDF
footer: "ALL NUMBERS ARE SUBJECT TO AMENDMENT DUE TO ADJUSTMENTS MADE FOR PRIOR MONTHS": earlier months can be
restated; the history PDF is read first and the current-year PDF overrides it.

Files: the report names are MMYY_sports_wagering.xlsx under /files/monthly_reports/ (predictable; nonexistent names
return an HTML page with status 200, so fetch() checks the content type).

Terms: the site has no terms page; the footer of the index page reads "(c) Copyright 1998-2026 The Mississippi
Gaming Commission. All Rights Reserved." (archived as index.html).
"""
import datetime, glob, os, re, time
import openpyxl
from common import archive_dir, get, log, pdftext, row, money, MONTHS

MONTH_RE = r"(January|February|March|April|May|June|July|August|September|October|November|December)"
STATE = "MS"
BASE = "https://www.msgamingcommission.com"
INDEX = BASE + "/reports/monthly_reports"
SOURCES = [
    {"title": "Mississippi Gaming Commission, Monthly Reports (casino adjusted gross gaming revenue, sports wagering)",
     "path": INDEX},
]
FIRST_SPORTS = (2018, 11)

def fetch():
    idx = get(INDEX, dest="index.html", state=STATE, expect="html").decode("utf8", "replace")
    time.sleep(1)
    cur = re.search(r'/images/uploads/(\d{4}_revenue\.pdf)', idx)
    assert cur, "current revenue pdf link not found"
    # The index links "MMYY_revenue.pdf" (year to date, name changes every month). Keep it as casino-<year>.pdf, the year
    # read from its own content, so the old year's file survives the January rollover when the link moves to the new year.
    get(f"{BASE}/images/uploads/{cur.group(1)}", dest="casino-new.pdf", state=STATE, expect="pdf")
    new = os.path.join(archive_dir(STATE), "casino-new.pdf")
    years = [int(m.group(2)) for m in (LINE.match(l.strip()) for l in pdftext(new).splitlines()) if m]
    assert years, "no month rows in the current revenue pdf"
    os.replace(new, os.path.join(archive_dir(STATE), f"casino-{max(years)}.pdf"))
    time.sleep(1)
    get(f"{BASE}/images/uploads/revenue_previous_history.pdf", dest="casino-history.pdf", state=STATE, expect="pdf")
    time.sleep(1)
    links = re.findall(r'/files/monthly_reports/(\d\d)(\d\d)_sports_wagering\.(?:xlsx|pdf)', idx)
    assert links, "current sports file link not found"
    ly, lm = max((2000 + int(yy), int(mm)) for mm, yy in links)   # newest month linked on the index
    y, m = FIRST_SPORTS
    d = archive_dir(STATE)
    while (y, m) <= (ly, lm):
        name = f"{m:02d}{y % 100:02d}_sports_wagering.xlsx"
        pdf = name[:-5] + ".pdf"
        if not (os.path.exists(os.path.join(d, name)) or os.path.exists(os.path.join(d, pdf))):
            try:
                get(f"{BASE}/files/monthly_reports/{name}", dest=name, state=STATE, expect="sheet")
            except SystemExit:
                time.sleep(1)
                try:        # a few months are published as PDF only
                    get(f"{BASE}/files/monthly_reports/{pdf}", dest=pdf, state=STATE, expect="pdf")
                except SystemExit as e:
                    log(f"MS: no sports file for {y}-{m:02d} ({e})")
            time.sleep(1)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)

# ---------------------------------------------------------------- parsing

LINE = re.compile(r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\s+"
                  r"\$([\d,.]+)\s+\$([\d,.]+)\s+\$([\d,.]+)\s+\$([\d,.]+)\s*$")
TOTAL = re.compile(r"^TOTAL\s+\$([\d,.]+)\s+\$([\d,.]+)\s+\$([\d,.]+)\s+\$([\d,.]+)\s*$")

def _casino_months():
    """{ 'YYYY-MM': (statewide total, file) } from the history PDF, overridden by the current-year PDF; plus the
    printed yearly TOTAL rows {year: total} for the self-check."""
    d = archive_dir(STATE)
    months, totals = {}, {}
    yearly = sorted(f for f in os.listdir(d) if re.fullmatch(r"casino-\d{4}\.pdf", f))
    for f in ["casino-history.pdf"] + yearly:   # history first; each later year file overrides
        year = None
        fm = {}
        for line in pdftext(os.path.join(d, f)).splitlines():
            s = line.strip()
            m = LINE.match(s)
            if m:
                year = int(m.group(2))
                reg = [money(m.group(i)) for i in (3, 4, 5)]
                tot = money(m.group(6))
                assert abs(sum(reg) - tot) < 0.05, (s, sum(reg), tot)
                fm[f"{year}-{MONTHS[m.group(1).lower()]:02d}"] = (tot, f)
                continue
            t = TOTAL.match(s)
            if t and year:
                totals[year] = (money(t.group(4)), f)
        if f != "casino-history.pdf" and fm:
            # months not yet reported are printed as $0.00 in a year's PDF: drop the trailing zero months of its year
            top = max(k[:4] for k in fm)
            last_nonzero = max((k for k, (v, _) in fm.items() if k[:4] == top and v > 0), default=top + "-00")
            fm = {k: v for k, v in fm.items() if not (k[:4] == top and k > last_nonzero)}
        months.update(fm)
    return months, totals

def _sports_files():
    out = {}
    for p in sorted(glob.glob(os.path.join(archive_dir(STATE), "[0-9][0-9][0-9][0-9]_sports_wagering.*"))):
        b = os.path.basename(p)
        if b.endswith((".xlsx", ".pdf")):
            out[f"{2000 + int(b[2:4])}-{b[:2]}"] = p
    return out

def _sports_month_pdf(path, month):
    write = tax = 0.0
    state = None
    txt = pdftext(path)
    for t in re.finditer(MONTH_RE + r"\s+(\d{4})", txt):
        assert f"{t.group(2)}-{MONTHS[t.group(1).lower()]:02d}" == month, (path, t.group(0))
        break
    for line in txt.splitlines():
        s = line.strip().lower()
        d = [money(x) for x in re.findall(r"\(?\$[\d,]+\.\d\d\)?", line)]
        d = [-abs(v) if "(" in x else v for v, x in zip(d, re.findall(r"\(?\$[\d,]+\.\d\d\)?", line))]
        if s.startswith("overall for region"):
            write += d[0]
            tax += d[1]
        if s.startswith("overall for state"):
            state = (d[0], d[1])
    assert state and abs(state[0] - write) < 1 and abs(state[1] - tax) < 1, (path, state, write, tax)
    return write, tax

def _sports_month(path, month):
    if path.endswith(".pdf"):
        return _sports_month_pdf(path, month)
    wb = openpyxl.load_workbook(path, data_only=True)
    write = tax = 0.0
    state = None
    for ws in wb.worksheets:
        rows = [[c for c in r if c is not None] for r in ws.iter_rows(values_only=True)]
        ttl = next(r[0] for r in rows if r and (isinstance(r[0], datetime.datetime)
                                                or re.fullmatch(r"[A-Za-z]+ \d{4}", str(r[0]).strip())))
        if isinstance(ttl, datetime.datetime):
            assert f"{ttl.year}-{ttl.month:02d}" == month, (path, ttl)
        else:
            mon, yr = ttl.split()
            assert f"{yr}-{MONTHS[mon.lower()]:02d}" == month, (path, ttl)
        for r in rows:
            if r and isinstance(r[0], str) and r[0].strip().lower() == "overall for region":
                write += r[1]
                tax += r[2]
            if r and isinstance(r[0], str) and r[0].strip().lower() == "overall for state":
                state = (r[1], r[2])
    assert state and abs(state[0] - write) < 1 and abs(state[1] - tax) < 1, (path, state, write, tax)
    return write, tax

def _all_sports():
    return {m: _sports_month(p, m) + (os.path.basename(p),) for m, p in _sports_files().items()}

# Sports months with no report on the regulator's site (2020-04, casinos closed, is emitted as 0 instead).
KNOWN_GAPS = {"sports": ["2021-03", "2022-08", "2024-10"]}

def parse():
    months, _ = _casino_months()
    sports = _all_sports()
    out = []
    for m in sorted(months):
        if m < "2018-01":
            continue
        agr, f = months[m]
        if m in sports:
            rev = agr - sports[m][1]
            meas = "Adjusted Gross Gaming Revenue (casinos) less sports Taxable Revenue (sports are included in the casino total)"
            src = f"ms/{f}; ms/{sports[m][2]}"
        else:
            rev = agr
            if agr == 0:
                meas = "Adjusted Gross Gaming Revenue (casinos closed by order, no sports)"
            else:
                meas = "Adjusted Gross Gaming Revenue (casinos; includes sports, sports file not available for this month)"
            src = f"ms/{f}"
        out.append(row(STATE, m, "casino", rev, "unknown", meas, src))
    for m in sorted(sports):
        write, tax, f = sports[m]
        out.append(row(STATE, m, "sports", tax, "unknown", "Taxable Revenue (retail sports wagering)", f"ms/{f}", handle=write))
    if "2020-04" not in sports and months.get("2020-04", (None,))[0] == 0:
        out.append(row(STATE, "2020-04", "sports", 0, "unknown", "Taxable Revenue (casinos closed by order)", f"ms/{months['2020-04'][1]}", handle=0))
    return out

def selfcheck():
    months, totals = _casino_months()
    # 1. our monthly sums against the yearly TOTAL rows printed in the PDFs (full years and current year to date)
    for year in (2018, 2019, 2022, 2025, 2026):
        got = sum(v for k, (v, _) in months.items() if k.startswith(str(year)))
        printed = totals[year][0]
        assert abs(got - printed) < 1, (year, got, printed)
        log(f"MS selfcheck {year}: sum of months {got:,.2f} == printed TOTAL {printed:,.2f}")
    # 2. sports: regions sum to the printed 'Overall for State' (asserted in _sports_month); latest month statewide
    sp = _all_sports()
    latest = max(sp)
    assert latest >= "2026-10" and abs(sp["2026-10"][1] - 5251528.78) < 1 and abs(sp["2026-10"][0] - 36191685.65) < 1
    log(f"MS selfcheck sports 2026-10: write {sp['2026-10'][0]:,.2f}, taxable revenue {sp['2026-10'][1]:,.2f} == printed state totals")
    rows = parse()
    assert rows

if __name__ == "__main__":
    selfcheck()
