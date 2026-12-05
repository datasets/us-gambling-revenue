"""North Carolina: North Carolina State Lottery Commission (ncgaming.gov/reports), monthly "Sports Betting Revenue Report" PDFs, one
cumulative PDF per fiscal year (July-June). Sports only (mobile/online wagering; North Carolina's casinos are tribal and report
nothing). Launched 11 Mar 2024, so history starts Mar 2024.

Figure: "Gross Wagering Revenue", defined in the report: "the total amount of sports wagers (including bonuses or promotional credits)
received by an interactive sports wagering operator, less the amounts paid as winnings before any deductions for expenses, fees or
taxes." Promotional wagers are counted as received, so nothing is deducted for promotions: promos_deducted="no". The FY2024 to FY2025
reports describe the same line as "total of amounts received ... from sports wagers ... less the amounts paid as winnings".
Handle: "Total Wagering Revenue" (paid wagers + promo wagers), which includes promotional credits; "Cancelled/Void Wagers" is reported
separately and not netted from it. Tax rate on this figure: 18% to FY2026, 23% from FY2027 (Jul 2026).
Notes: figures are preliminary ("as reported to the Commission ... could be adjusted"); fiscal-year totals "include operators'
year-end adjustments" so a later file replaces the earlier months of the same fiscal year; this module uses the latest file for each month.
"""
import os, re, time
from common import archive_dir, get, pdftext, money, row, fy_month, MONTHS

STATE = "NC"
BASE = "https://ncgaming.gov"
SOURCES = [{"title": "North Carolina State Lottery Commission, Sports Betting Revenue Reports", "path": BASE + "/reports/"}]

def fetch():
    html = get(BASE + "/reports/", dest="reports.html", state=STATE, expect="html").decode("utf8", "replace")
    urls = []
    for m in re.finditer(r'href="(https?://[^"]*NCSLC-[^"]*Revenue-Report[^"]*\.pdf)"', html, re.I):
        if m.group(1) not in urls:
            urls.append(m.group(1))
    assert urls, "no report links found"
    get(BASE + "/disclaimer/", dest="disclaimer.html", state=STATE)
    for u in urls:
        get(u, dest=os.path.basename(u), state=STATE, expect="pdf")
        time.sleep(1)

ROW = re.compile(r"^\s*(January|February|March|April|May|June|July|August|September|October|November|December)\d?\s+((?:\(?\$[\d,]+\)?\s*){7})\s*$")

def file_key(name):
    """Sort key = the report month in the file name (later file wins)."""
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)-(\d{4})", name)
    return (int(m.group(2)), MONTHS[m.group(1).lower()])

def read(path):
    text = pdftext(path)
    fy = int(re.search(r"Sports Betting Revenue Report \| FY (\d{4})", text).group(1))
    out = {}
    for ln in text.splitlines():
        m = ROW.match(ln)
        if m:
            v = [money(x) for x in re.findall(r"\(?\$[\d,]+\)?", m.group(2))]
            out[fy_month(fy, MONTHS[m.group(1).lower()])] = dict(zip(("paid", "promo", "total", "void", "winnings", "gross", "tax"), v))
    return out

def load():
    d = archive_dir(STATE)
    best = {}
    for f in sorted((f for f in os.listdir(d) if f.endswith(".pdf")), key=file_key):
        for m, v in read(os.path.join(d, f)).items():
            best[m] = (v, f)
    return best

def parse():
    return [row(STATE, m, "sports", v["gross"], "no", "Gross Wagering Revenue (wagers incl. promotional credits, less winnings)", f"nc/{f}", handle=v["total"])
            for m, (v, f) in sorted(load().items())]

def selfcheck():
    best = load()
    for m, (v, f) in best.items():
        # resettlements are footnoted (a few $1,000). Oct 2024 is a known inconsistency in the source: its printed Gross
        # Wagering Revenue (49,450,472, consistent with its tax proceeds at 18%) is $1,000,008 above total - void - winnings.
        if m != "2024-10":
            assert abs(v["total"] - v["void"] - v["winnings"] - v["gross"]) < 25000, (m, v)  # Feb 2025 differs by $19,946 in the source
    d = archive_dir(STATE)
    # printed fiscal-year totals
    fy26 = sum(v["gross"] for m, (v, f) in best.items() if "2025-07" <= m <= "2026-06")
    assert abs(fy26 - 794751177) < 1000, fy26
    fy25 = sum(v["gross"] for m, (v, f) in best.items() if "2024-07" <= m <= "2025-06")
    assert abs(fy25 - 647693535) < 1000, fy25
    fy24 = sum(v["gross"] for m, (v, f) in best.items() if "2024-03" <= m <= "2024-06")
    assert abs(fy24 - 275130495) < 1000, fy24
    assert best["2026-10"][0]["gross"] == 81494078
    print("NC selfcheck ok")

if __name__ == "__main__":
    selfcheck()
