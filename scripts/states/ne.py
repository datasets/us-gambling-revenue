"""Nebraska: Nebraska Racing and Gaming Commission, "State Gaming Tax Revenue Reporting" (nrgc.nebraska.gov/gaming/reports), one PDF
per calendar year titled "<year> Gaming Tax Revenue Breakdown". Each month has a page per licensed casino and a "TOTAL OF ALL
LOCATIONS" block; this module reads the statewide block ("Month to Date" column). The page's other PDFs ("Gaming Tax Received") are tax
receipts, not revenue, and are not used.

Casino: "Slots - Electronic Gaming Devices (EGD)" + "Electronic Table Games (ETG)" + "Poker" (when present) + "Table Games".
Sports: "Sports Betting" line (retail at the casinos; Nebraska has no online sportsbooks). Sports is a separate line inside
"Total Gross Gaming Revenue", so the casino vertical excludes it. No handle is reported.
Measure: the report's "Total Gross Gaming Revenue" lines (taxed at 20%). The reports say nothing about promotional credits:
promos_deducted="unknown". Racetracks' simulcast/HHR (historical horse racing) is not in these reports.
History: Sep 2022 (first casino, Harrah's Columbus racino / WarHorse Lincoln phase-in) to the latest posted month; sports from Jun 2023
when the first sportsbook line appears (see data). Omaha (WarHorse Casino Omaha) joins in Dec 2023, Lake Mac in 2026.
The latest month's file is replaced in place by the Commission as months are added (file suffix _N changes), so fetch() rescrapes the page.
"""
import os, re, time
from common import archive_dir, get, pdftext, money, row, MONTHS, current_fy, is_open_fy

STATE = "NE"
BASE = "https://nrgc.nebraska.gov"
SOURCES = [{"title": "Nebraska Racing and Gaming Commission, Gaming Reports", "path": BASE + "/gaming/reports"}]

def fetch():
    html = get(BASE + "/gaming/reports", dest="reports.html", state=STATE, expect="html").decode("utf8", "replace")
    got = 0
    for m in re.finditer(r'<a[^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a>', html, re.S | re.I):
        title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
        y = re.match(r"(\d{4}) Gaming Tax Revenue Breakdown", title)
        if y and int(y.group(1)) >= 2022:
            got += 1
            dest = f"breakdown-{y.group(1)}.pdf"
            if os.path.exists(os.path.join(archive_dir(STATE), dest)) and not is_open_fy(int(y.group(1)), 1):
                continue   # closed calendar year already archived; this and last year are re-fetched (file suffix _N changes)
            href = m.group(1).replace(" ", "%20")
            get(BASE + href, dest=dest, state=STATE, expect="pdf")
            time.sleep(1)
    assert got >= 5, got

def month_of(s):
    m = re.search(r"Month of\s+([A-Za-z]+)[\s-]+(\d{2,4})", s)
    mon = MONTHS[next(k for k in MONTHS if k.startswith(m.group(1).lower()[:3]))]
    y = int(m.group(2))
    return (2000 + y if y < 100 else y), mon

def num(s):
    s = s.strip()
    return money(s)

def blocks(path):
    """{(year, month): {label: monthly figure}} from the TOTAL OF ALL LOCATIONS blocks."""
    out, cur, inblk = {}, None, None
    for ln in pdftext(path).splitlines():
        if "Month of" in ln:
            cur = month_of(ln)
            continue
        if "TOTAL OF ALL LOCATIONS" in ln:
            inblk = out.setdefault(cur, {})
            continue
        if inblk is None:
            continue
        m = re.match(r"^\s*(Slots - Electronic Gaming Devices \(EGD\)|Electronic Table Games \(ETG\)|Poker|Table Games|Sports Betting|Total Gross Gaming Revenue)\s+(\(?[\d,]+\.\d\d\)?)\s+(\(?[\d,]+\.\d\d\)?)", ln)
        if m:
            inblk[m.group(1)] = num(m.group(2))
            if m.group(1) == "Total Gross Gaming Revenue":
                inblk = None
    return out

def parse():
    d = archive_dir(STATE)
    allm = {}
    for f in sorted(os.listdir(d)):
        if f.startswith("breakdown-") and f.endswith(".pdf"):
            for k, v in blocks(os.path.join(d, f)).items():
                allm[k] = (v, f)  # later (more recent) year files override
    out = []
    for (y, mo), (v, f) in sorted(allm.items()):
        parts = [v.get(k, 0.0) for k in ("Slots - Electronic Gaming Devices (EGD)", "Electronic Table Games (ETG)", "Poker", "Table Games")]
        sports = v.get("Sports Betting", 0.0)
        total = v["Total Gross Gaming Revenue"]
        assert abs(sum(parts) + sports - total) < 2, (y, mo, v)
        month = f"{y}-{mo:02d}"
        out.append(row(STATE, month, "casino", sum(parts), "unknown", "Total Gross Gaming Revenue less Sports Betting (EGD + ETG + poker + table games)", f"ne/{f}"))
        if sports or month >= "2023-06":
            out.append(row(STATE, month, "sports", sports, "unknown", "Sports Betting (gross gaming revenue)", f"ne/{f}"))
    return out

def selfcheck():
    d = archive_dir(STATE)
    b = blocks(os.path.join(d, "breakdown-2026.pdf"))
    s = b[(2026, 9)]
    assert round(s["Total Gross Gaming Revenue"], 2) == 25861633.80
    assert round(s["Sports Betting"], 2) == 700052.43
    # the Sep 2026 location totals (Lincoln + Grand Island + Columbus + Omaha + Lake Mac) must equal the all-locations total
    loc = 7223984.85 + 5227166.21 + 1890932.82 + 10196380.93 + 1323168.99
    assert abs(loc - s["Total Gross Gaming Revenue"]) < 1, loc
    # CYTD column printed for 2023 December block (89,067,391.41 is the "Fiscal YTD" printed for Dec 2023)
    rows = [r for r in parse() if r["vertical"] in ("casino", "sports") and r["month"].startswith("2023")]
    assert abs(sum(r["revenue"] for r in rows) - 89067391) < 5000, sum(r["revenue"] for r in rows)  # months sum $1,907 above the printed YTD (later adjustments)
    print("NE selfcheck ok")

if __name__ == "__main__":
    selfcheck()
