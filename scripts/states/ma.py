"""Massachusetts: Massachusetts Gaming Commission (MGC), revenue reports at
https://massgaming.com/regulations/revenue/ (current) and .../revenue-report-archives/ (2023 onward).

Verticals
  casino: the three licensed casinos, "Table & Slots GGR" (Encore Boston Harbor, MGM Springfield) and slot GGR
          (Plainridge Park Casino, slots only). Read from the three per-property "Tax Revenue" PDFs
          (Revenue-Encore-Boston-Harbor-<Month>-<Year>.pdf etc.), which list every month since opening:
          Plainridge from Jun 2015, MGM Springfield from Aug 2018 (opened 24 Aug), Encore from Jun 2019 (opened 23 Jun).
          The opening months are part-months. Table is "Table GGR", slots "Slot GGR"; the regulator's own glossary
          defines GGR as wagers less winnings paid. These files do not say whether free play is deducted, so
          promos_deducted="unknown". Sports wagering is reported separately (the casino table excludes it), so no
          subtraction is needed. Fantasy contests (DFS) are excluded.
  sports: retail (3 casinos) + online (Cat. 3 operators) combined, from the first page of each monthly combined
          "Revenue Report". revenue = "ACCRUAL WIN BY LICENSEE" (wagers settled less winnings, BEFORE promotional
          deductions; promos_deducted="no"). The report also gives "TAXABLE GAMING REVENUE" (after promotional
          deductions), which is lower (e.g. Oct 2026 accrual win 75.8M, taxable 73.6M); we do not use it.
          handle = "CURRENT & FUTURE WAGERS SETTLED". Coverage from Feb 2023 (the first report on the archive page;
          retail betting opened 31 Jan 2023, online 10 Mar 2023). The Jan 2023 report is not on the site.
  igaming: none (not legal in Massachusetts).

Known quirks
  - Online sports is N/A in the Feb 2023 report (before launch); retail alone is used.
  - File names in the archive are inconsistent (some carry no year); the month is read from the report's own title.
  - The casino history PDFs are cumulative and restated in place, so we always read the latest copy.
  - Casino months before Jan 2018 (Plainridge 2015-17) exist in the same PDF and are skipped.

Terms: massgaming.com has no terms page that we could find; the footer reads "(c)2026 Massachusetts Gaming
Commission. All rights reserved." (archived with the index page).
"""
import glob, os, re, time
from common import archive_dir, get, log, pdftext, row, money, MONTHS

STATE = "MA"
BASE = "https://massgaming.com"
INDEX = BASE + "/regulations/revenue/"
ARCHIVE = BASE + "/regulations/revenue/revenue-report-archives/"
SOURCES = [
    {"title": "Massachusetts Gaming Commission, Revenue Reports", "path": INDEX},
    {"title": "Massachusetts Gaming Commission, Revenue Report Archives", "path": ARCHIVE},
]
START = "2018-01"
PROPS = {"enc": "Encore Boston Harbor", "mgm": "MGM Springfield", "ppc": "Plainridge Park Casino"}
MONTH_RE = r"(January|February|March|April|May|June|July|August|September|October|November|December)"

def _is_monthly(name):
    n = name.lower()
    if any(x in n for x in ("sports-wagering", "cat.", "rhdf", "dfs", "quarterly", "revenue-encore", "revenue-mgm", "revenue-plainridge")):
        return False
    return "rev" in n and "report" in n or n.endswith("rev-report.pdf")

def fetch():
    idx = get(INDEX, dest="index.html", state=STATE, expect="html").decode("utf8", "replace")
    time.sleep(1)
    arc = get(ARCHIVE, dest="index-archive.html", state=STATE, expect="html").decode("utf8", "replace")
    time.sleep(1)
    links = sorted(set(re.findall(r'href="(https://massgaming\.com/wp-content/uploads/[^"]+\.pdf)"', idx + arc)))
    want = []
    for l in links:
        name = l.rsplit("/", 1)[1]
        if _is_monthly(name) or re.match(r"Revenue-(Encore-Boston-Harbor|MGM-Springfield|Plainridge-Park-Casino)-", name):
            want.append(l)
    log(f"MA: {len(want)} files wanted")
    d = archive_dir(STATE)
    for l in want:
        name = l.rsplit("/", 1)[1]
        if os.path.exists(os.path.join(d, name)):
            continue
        get(l, dest=name, state=STATE, expect="pdf")
        time.sleep(1)

# ---------------------------------------------------------------- parsing

def _dollars(line):
    return [money(x) for x in re.findall(r"\$[\d,]+\.\d\d", line)]

def _property_months(path, kind):
    """{ 'YYYY-MM': total GGR } from a per-property history table."""
    out, year = {}, None
    for line in pdftext(path).splitlines():
        s = line.strip()
        m = re.match(MONTH_RE + r"\b([^$]*)\$", s)
        if not m:
            continue
        mon = MONTHS[m.group(1).lower()]
        years = re.findall(r"\b(20\d\d)\b", m.group(2))
        if years:
            year = int(years[-1])
        assert year, s
        d = _dollars(s)
        val = d[3] if kind in ("enc", "mgm") else d[1]    # enc/mgm: coin in, slot GGR, table GGR, total, tax; ppc: coin in, slot GGR, ...
        key = f"{year}-{mon:02d}"
        assert key not in out, (path, key)
        out[key] = val
    return out

def _prop_file(kind):
    pat = {"enc": "Revenue-Encore-Boston-Harbor-*.pdf", "mgm": "Revenue-MGM-Springfield-*.pdf",
           "ppc": "Revenue-Plainridge-Park-Casino-*.pdf"}[kind]
    fs = glob.glob(os.path.join(archive_dir(STATE), pat))
    assert fs, kind
    def when(p):   # newest report month by the month and year in the name (an alphabetical sort puts October after November)
        m = re.search(MONTH_RE + r"-(\d{4})", os.path.basename(p))
        return (int(m.group(2)), MONTHS[m.group(1).lower()])
    return max(fs, key=when)

def _monthly_reports():
    """{ 'YYYY-MM': (path, first-page text) } for the combined monthly reports; month read from the title."""
    out = {}
    for p in sorted(glob.glob(os.path.join(archive_dir(STATE), "*.pdf"))):
        if os.path.basename(p).startswith("Revenue-") or not _is_monthly(os.path.basename(p)):
            continue
        first = pdftext(p).split("\f")[0]
        t = re.search(MONTH_RE.upper() + r"\s+(\d{4})\s+REVENUE REPORT", first)
        assert t, p
        key = f"{t.group(2)}-{MONTHS[t.group(1).lower()]:02d}"
        assert key not in out, (key, p, out[key][0])
        out[key] = (p, first)
    return out

def _sports_total(first, path):
    lines = first.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("CASINO WAGERING"):
            break
    for line in reversed(lines[:i]):
        if line.strip().startswith("TOTAL"):
            d = _dollars(line)
            assert len(d) == 4, (path, line)       # wagers settled, accrual win, taxable revenue, tax
            return d
    raise AssertionError(path)

def parse():
    out = []
    series = {k: _property_months(_prop_file(k), k) for k in PROPS}
    months = sorted({m for s in series.values() for m in s if m >= START})
    for m in months:
        tot = sum(s[m] for s in series.values() if m in s)
        files = "; ".join("ma/" + os.path.basename(_prop_file(k)) for k in PROPS if m in series[k])
        out.append(row(STATE, m, "casino", tot, "unknown", "Table & Slots GGR (Encore, MGM) + Slot GGR (Plainridge)", files))
    for m, (p, first) in sorted(_monthly_reports().items()):
        wagers, accrual, taxable, tax = _sports_total(first, p)
        out.append(row(STATE, m, "sports", accrual, "no", "Accrual Win by Licensee (before promotional deductions)",
                       "ma/" + os.path.basename(p), handle=wagers))
    return out

def selfcheck():
    series = {k: _property_months(_prop_file(k), k) for k in PROPS}
    reports = _monthly_reports()
    # casino: the property tables must reproduce the casino TOTAL printed on page 1 of each monthly report
    checked, restated = 0, []
    for m, (p, first) in reports.items():
        lines = first.splitlines()
        j = next(i for i, l in enumerate(lines) if l.startswith("CASINO WAGERING"))
        tl = next(l for l in lines[j:] if l.strip().startswith("TOTAL"))
        printed = _dollars(tl)[2]
        got = sum(s[m] for s in series.values() if m in s)
        checked += 1
        if abs(got - printed) >= 1:     # later restatement of the month in the property history tables
            assert abs(got - printed) / printed < 0.05, (m, got, printed)
            restated.append((m, round(got - printed)))
    assert len(restated) <= checked * 0.2, restated
    log(f"MA selfcheck: property tables reproduce the casino total printed in {checked - len(restated)} of {checked} monthly "
        f"reports to the cent; later restatements (<5%): {restated}")
    # explicit anchors read from the Oct 2026 report
    assert abs(sum(s["2026-10"] for s in series.values()) - 90289333.42) < 0.01
    wag, acc, tax, _ = _sports_total(reports["2026-10"][1], reports["2026-10"][0])
    assert abs(acc - 75782280.33) < 0.01 and abs(wag - 874058036.94) < 0.01
    log("MA selfcheck Oct 2026: casino 90,289,333.42; sports accrual win 75,782,280.33, wagers 874,058,036.94")

if __name__ == "__main__":
    selfcheck()
