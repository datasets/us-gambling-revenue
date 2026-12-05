"""Illinois: Illinois Gaming Board (IGB), monthly revenue reports.

casino: land-based casinos (riverboat/land casinos plus the Fairmount Park racino casino), table games + electronic
  gaming devices (EGDs). Excludes video gaming terminals (route gaming, separate IGB report), sports wagering (separate
  report, below) and lottery. Measure: "Adjusted Gross Receipts (AGR)", the IGB's own label ("Total AGR" = Table Game AGR
  + EGD AGR in the Casino Summary CSV; "Totals" row in the older monthly PDF). The IGB does not say whether free play is
  deducted, so promos_deducted = "unknown".
  Sources: Jul 2020 onwards from the online Casino Summary report (https://igbapps.illinois.gov/CasinoReports_AEM.aspx,
  one CSV per month, downloaded by scripting the ASP.NET form post); Jan 2018 - Mar 2020 from the "Archived Reports"
  monthly PDFs listed on https://igb.illinois.gov/casino-gambling/casino-reports.html ("Monthly Riverboat Casino
  Report", Totals line).
  Apr-Jun 2020: the page states "Due to the COVID-19 crisis, casino operations were suspended from March 16, 2020 - June
  30, 2020." The IGB published no reports for those months; they are written as zero rows (source_file is the casino
  reports page holding that sentence), so the series has no gap. March 2020 is a part month.
sports: online + in-person sports wagering, all licensees, from the IGB "Completed Events" (accrual) reports at
  https://igbapps.illinois.gov/SportsReports_AEM.aspx: handle = sum of Tier 1 + Tier 2 Handle, revenue = handle minus
  payouts ("Detail Report"), summed over licensees, sport levels and in-person/online. The same month's "Tax
  Summary Report" gives a "State AGR" that is NOT the same: for licensees without online wagering the two agree to the
  cent, but for the online operators State AGR is usually 2-8% higher (reasons not stated by the IGB; adjustments)
  and Jun 2024 is 33% higher (Par-A-Dice, +$18.9m). The Detail figure is used because it is a clean monthly
  handle-minus-payout series; State AGR (tax basis) is archived beside it (sports-tax-YYYY-MM.csv) and can be
  swapped in. Whether promotional bets are deducted from handle or payouts is not stated, so promos_deducted = "unknown". The "Completed Events" basis counts wagers on events completed
  in the month (the IGB's tax basis), not wagers placed in the month. Sports wagering launched in Mar 2020.
igaming: Illinois has no online casino.
Known breaks: casino Apr-Jun 2020 closure (above); in the sports series the IGB reports Cook County and wager taxes
  separately, which are not revenue and are ignored. Reports are used as first retrieved (the IGB says CSVs agree with
  its data; it is not accountable for changes made by users).
"""
import csv, io, json, os, re, time, urllib.parse
from common import archive_dir, get, row, log, pdftext, money

STATE = "IL"
CASINO_APP = "https://igbapps.illinois.gov/CasinoReports_AEM.aspx"
SPORTS_APP = "https://igbapps.illinois.gov/SportsReports_AEM.aspx"
CASINO_PAGE = "https://igb.illinois.gov/casino-gambling/casino-reports.html"
ARCHIVE_JSON = ("https://igb.illinois.gov/content/soi/igb/en/casino-gambling/casino-reports/jcr:content/responsivegrid/"
                "container/container_293684588/container/container_copy/container_1711859025/"
                "data_table_assets.datatableassets.json")
SOURCES = [
    {"title": "Illinois Gaming Board, Casino Reports (online report form)", "path": CASINO_APP},
    {"title": "Illinois Gaming Board, Sports Wagering Reports (online report form)", "path": SPORTS_APP},
    {"title": "Illinois Gaming Board, Casino Reports and archived monthly PDFs", "path": CASINO_PAGE},
]
MONTHNAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]

def _next(y, m):
    return (y + 1, 1) if m == 12 else (y, m + 1)

def _form(html):
    return {k: re.search(r'id="%s" value="([^"]*)"' % k, html).group(1)
            for k in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION")}

def _range(html):
    m = re.search(r"Earliest revenue data was reported for\s*(?:<[^>]*>\s*)*([A-Za-z]+) (\d{4})", html)
    n = re.search(r"Most recent revenue data was reported for\s*(?:<[^>]*>\s*)*([A-Za-z]+) (\d{4})", html)
    return (int(m.group(2)), MONTHNAMES.index(m.group(1)) + 1), (int(n.group(2)), MONTHNAMES.index(n.group(1)) + 1)

def _selected(html):
    """(year, month) preselected in the form's end-month/end-year drop-downs (the latest month with data)."""
    mon = re.search(r'name="SearchEndMonth".*?<option selected="selected" value="([A-Za-z]+)"', html, re.S).group(1)
    yr = re.search(r'name="SearchEndYear".*?<option selected="selected" value="(\d{4})"', html, re.S).group(1)
    return int(yr), MONTHNAMES.index(mon) + 1

def _post(app, state_fields, extra, dest):
    f = dict(state_fields)
    f.update(extra)
    f.update({"ViewType": "ViewCSV", "ButtonSearch.x": "5", "ButtonSearch.y": "5"})
    get(app, dest=dest, state=STATE, data=urllib.parse.urlencode(f).encode(), expect="csv",
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    time.sleep(1)

def fetch():
    d = archive_dir(STATE)
    chtml = get(CASINO_APP, dest="form-casino.html", state=STATE).decode("utf8", "replace")
    time.sleep(1)
    shtml = get(SPORTS_APP, dest="form-sports.html", state=STATE).decode("utf8", "replace")
    time.sleep(1)
    get(CASINO_PAGE, dest="casino-reports-page.html", state=STATE)
    arch = get(ARCHIVE_JSON, dest="casino-archive-list.json", state=STATE, expect="json")
    cf, sf = _form(chtml), _form(shtml)
    # casino: online CSVs one month at a time (a range would be summed over the range)
    (y, m), (ly, lm) = _range(chtml)
    while (y, m) <= (ly, lm):
        dest = f"casino-{y}-{m:02d}.csv"
        if not os.path.exists(os.path.join(d, dest)):
            _post(CASINO_APP, cf, {"CasinoReportTypes": "Casino Summary", "SearchStartMonth": MONTHNAMES[m - 1],
                                   "SearchStartYear": str(y), "SearchEndMonth": MONTHNAMES[m - 1],
                                   "SearchEndYear": str(y)}, dest)
        y, m = _next(y, m)
    # one range request, kept as a cross-check for selfcheck(): the IGB sums the range itself
    if not os.path.exists(os.path.join(d, "range-check-2025-01_2026-10.csv")):
        _post(CASINO_APP, cf, {"CasinoReportTypes": "Casino Summary", "SearchStartMonth": "January",
                               "SearchStartYear": "2025", "SearchEndMonth": "October", "SearchEndYear": "2026"},
              "range-check-2025-01_2026-10.csv")
    # casino: archived PDFs Jan 2018 .. Mar 2020
    for title, link in sorted((x[0][0], x[0][1]) for x in json.loads(arch)["data"]):
        mm = re.search(r"/(\d{4})(\d{2})-casino-report\.pdf$", link)
        if mm and "201801" <= mm.group(1) + mm.group(2) <= "202003":
            dest = f"casino-archive-{mm.group(1)}-{mm.group(2)}.pdf"
            if not os.path.exists(os.path.join(d, dest)):
                get("https://igb.illinois.gov" + link, dest=dest, state=STATE, expect="pdf")
                time.sleep(1)
    # sports: accrual ("Completed Events") detail and tax summary, one month at a time
    (y, m), (ly, lm) = (2020, 3), _selected(shtml)  # sports launched Mar 2020; the form defaults to the latest month
    while (y, m) <= (ly, lm):
        for kind, rep in (("detail", "Detail Report"), ("tax", "Tax Summary Report")):
            dest = f"sports-{kind}-{y}-{m:02d}.csv"
            if not os.path.exists(os.path.join(d, dest)):
                _post(SPORTS_APP, sf, {"SearchType": "TypeAccrual", "SearchAccrual": rep,
                                       "SearchStartMonth": MONTHNAMES[m - 1], "SearchStartYear": str(y),
                                       "SearchEndMonth": MONTHNAMES[m - 1], "SearchEndYear": str(y)}, dest)
        y, m = _next(y, m)

def _csv_rows(path):
    with open(path, encoding="latin1", newline="") as f:
        return [r for r in csv.reader(f) if r]

def _fnum(x):
    return float(x) if x.strip() else 0.0

def _parse_casino_csv(path):
    rows = _csv_rows(path)
    h = next(i for i, r in enumerate(rows) if r[0] == "Casino")
    col = rows[h].index("Total AGR")
    tot = 0.0
    for r in rows[h + 1:]:
        if r[0].strip().lower().startswith("total"):
            continue
        tot += _fnum(r[col])
    return tot

def _parse_casino_pdf(path):
    for ln in pdftext(path).splitlines():
        if ln.strip().startswith("Totals"):
            return money(re.findall(r"\$\s*([\d,]+)", ln)[0])
    raise SystemExit(f"IL: no Totals line in {path}")

def _parse_sports(detail, tax):
    rows = _csv_rows(detail)
    h = next(i for i, r in enumerate(rows) if r[0] == "Sport Level")
    handle = payout = 0.0
    loc = ("In-Person Wagering", "Online Wagering")
    for r in rows[h + 1:]:
        if r[0] in loc:
            n = r[2:8]
        elif len(r) > 1 and r[1] in loc:
            n = r[3:9]
        else:
            continue
        handle += _fnum(n[1]) + _fnum(n[4])
        payout += _fnum(n[2]) + _fnum(n[5])
    trows = _csv_rows(tax)
    th = next(i for i, r in enumerate(trows) if r[0] == "Location Type")
    state_agr = sum(_fnum(r[2]) for r in trows[th + 1:] if r[0] == "Total")
    return handle, handle - payout, state_agr

def parse():
    d = archive_dir(STATE)
    out = []
    names = sorted(os.listdir(d))
    for f in names:
        m = re.fullmatch(r"casino-(\d{4}-\d{2})\.csv", f)
        if m:
            out.append(row(STATE, m.group(1), "casino", _parse_casino_csv(os.path.join(d, f)), "unknown",
                           "Total AGR (Table Game AGR + EGD AGR)", f"il/{f}"))
        m = re.fullmatch(r"casino-archive-(\d{4}-\d{2})\.pdf", f)
        if m:
            out.append(row(STATE, m.group(1), "casino", _parse_casino_pdf(os.path.join(d, f)), "unknown",
                           "Adjusted Gross Receipts (AGR), Totals", f"il/{f}"))
        m = re.fullmatch(r"sports-detail-(\d{4}-\d{2})\.csv", f)
        if m:
            handle, rev, state_agr = _parse_sports(os.path.join(d, f), os.path.join(d, f"sports-tax-{m.group(1)}.csv"))
            out.append(row(STATE, m.group(1), "sports", rev, "unknown",
                           "Handle minus payouts (Completed Events Detail Report)", f"il/{f}", handle=handle))
    have = {r["month"] for r in out if r["vertical"] == "casino"}
    for mo in ("2020-04", "2020-05", "2020-06"):
        if mo not in have:
            out.append(row(STATE, mo, "casino", 0, "unknown",
                           "No report: casino operations suspended Mar 16 - Jun 30, 2020", "il/casino-reports-page.html"))
    return out

def selfcheck():
    rows = {(r["month"], r["vertical"]): r for r in parse()}
    # Jan 2018 archived PDF prints Totals AGR $105,176,558
    assert rows[("2018-01", "casino")]["revenue"] == 105176558
    # Jan 2025 - Oct 2026 range report (one request for the whole range) prints per-casino Total AGR; its sum must
    # equal the sum of the 22 single-month CSVs.  See archive/il/range-check-2025-01_2026-10.csv
    p = os.path.join(archive_dir(STATE), "range-check-2025-01_2026-10.csv")
    if os.path.exists(p):
        tot = _parse_casino_csv(p)
        s = sum(rows[(f"{y}-{m:02d}", "casino")]["revenue"] for y in (2025, 2026) for m in range(1, 13) if (y, m) <= (2026, 10))
        assert abs(tot - s) <= 25, (tot, s)
    # Sept 2026 Completed Events Tax Summary prints State AGR 3,622,038.40 for 815 Entertainment (no online mix); the
    # Detail Report for the same licensee gives handle minus payouts = the same figure.
    d = archive_dir(STATE)
    det = _csv_rows(os.path.join(d, "sports-detail-2026-09.csv"))
    h = next(i for i, r in enumerate(det) if r[0] == "Sport Level")
    loc = ("In-Person Wagering", "Online Wagering")
    v = 0.0
    for r in det[h + 1:]:
        if r[0] in loc and r[1] == "815 Entertainment":
            v += _fnum(r[3]) + _fnum(r[6]) - _fnum(r[4]) - _fnum(r[7])
        elif len(r) > 2 and r[1] in loc and r[2] == "815 Entertainment":
            v += _fnum(r[4]) + _fnum(r[7]) - _fnum(r[5]) - _fnum(r[8])
    assert abs(v - 3622038.40) < 1, v
    assert rows[("2026-09", "sports")]["revenue"] > 100e6
    print("IL selfcheck ok")

if __name__ == "__main__":
    selfcheck()
