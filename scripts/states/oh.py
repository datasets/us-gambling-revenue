"""Ohio: Ohio Casino Control Commission (OCCC), monthly Casino Revenue Reports and Sports Gaming Revenue Reports (PDF on
dam.assets.ohio.gov). The Commission's index page (casinocontrol.ohio.gov/about/revenue-reports/...) returns 404 to the house
user agent, so the file URLs for past years were found through search-engine results and probing, and are fixed in FILES;
fetch() probes for the latest monthly report of the current and previous year (predictable unversioned names).

Casino: statewide "Total Revenue" = the four full casinos only (Jack Cleveland, Hollywood Columbus, Hard Rock Cincinnati,
Hollywood Toledo), i.e. table + slot revenue; the report's note 1: "Total Revenue is total gross casino revenue as defined at Ohio Rev.
Code §5753.01." The 2018 report calls the same figure "AGR ... the money received by the casino operator less winnings paid to patrons
and less promotional spend. R.C. §5753.01(D)." so promos_deducted="yes" for all casino months (the promotional credit redeemed is
reported separately and is not added back here). EXCLUDED: Ohio's seven racinos (VLTs), which are reported by the Ohio Lottery
Commission, not the OCCC; its monthly VLT net win was not found on a reachable page, so casino = 4 casinos only (about 40% of Ohio
land-based gaming). History: Jan 2018 onwards (calendar-year files; earlier years not fetched).

Sports (2023 file): the OCCC posts two versions of the December 2023 sports report; the one under "Full Year Revenue Reports/" (statewide
total 933,306,949, used here) is later than the root-level one (934,199,115); the 2023 casino file is also under that folder.
Sports: online (Type A) + retail (Type B) statewide, from the monthly sections of the calendar-year files. Revenue is reported as
gross receipts - winnings paid - voided wagers - promotional ("Promotional*", free-play credit); this module adds the promotional
amount back (revenue + promotional) to give a pre-promotion figure, promos_deducted="no"; handle = Total Gross Receipts. Since
Jan 2023 (launch). Note: this is not the number the Commission headlines or taxes ("Total Revenue" / "Taxable Revenue"), which is net
of promotions; that net figure is in source_measure's alternative and is the sum of revenue shown in the statewide table.
"""
import os, re, time
from common import archive_dir, get, pdftext, money, row, MONTHS

STATE = "OH"
B = "https://dam.assets.ohio.gov/image/upload/casinocontrol.ohio.gov/revenue-reports/"
SOURCES = [
    {"title": "Ohio Casino Control Commission, casino revenue report, January to October 2026",
     "path": "https://dam.assets.ohio.gov/image/upload/casinocontrol.ohio.gov/revenue-reports/2026/Casino/2026_Ohio_Casino_Monthly_Revenue_Report10.pdf"},
    {"title": "Ohio Casino Control Commission, sports gaming revenue report, January to October 2026",
     "path": "https://dam.assets.ohio.gov/image/upload/casinocontrol.ohio.gov/revenue-reports/2026/Sports/2026_Sports_Gaming_Revenue_Report10.pdf"},
]
# archive name -> URL (the latest file for each calendar year contains all of that year's months)
FILES = {
    "c2018.pdf": "December%202018%20Casino%20Revenue%20Report.pdf",
    "c2019.pdf": "December%202019%20Ohio%20Casino%20Revenue%20Report.pdf",
    "c2020.pdf": "December%202020%20Ohio%20Casino%20Revenue%20Report.pdf",
    "c2021.pdf": "December%202021%20Ohio%20Casino%20Revenue%20Report.pdf",
    "c2022.pdf": "December%202022%20Ohio%20Casino%20Revenue%20Report.pdf",
    "c2023.pdf": "Full%20Year%20Revenue%20Reports/December%202023%20Ohio%20Casino%20Revenue%20Report.pdf",
    "c2024.pdf": "2024/2024_Ohio_Casino_Monthly_Revenue_Report.pdf.pdf",
    "c2025.pdf": "2025/2025_Ohio_Casino_Monthly_Revenue_Report12.pdf",
    "c2026.pdf": "2026/Casino/2026_Ohio_Casino_Monthly_Revenue_Report10.pdf",
    "s2023.pdf": "Full%20Year%20Revenue%20Reports/December_2023_Sports_Gaming_Revenue_Report.pdf",
    "s2024.pdf": "2024/2024_Sports_Gaming_Revenue_Report.pdf.pdf",
    "s2025.pdf": "2025/Sports/2025_Sports_Gaming_Revenue_Report12.pdf",
    "s2026.pdf": "2026/Sports/2026_Sports_Gaming_Revenue_Report10.pdf",
}

def latest_in_year(year):
    """For the current and previous calendar year the CDN serves files without a version segment under predictable
    names, so probe for the latest monthly report (each holds all earlier months of its year)."""
    found = {}
    for kind, patterns in (("c", [f"{year}/Casino/{year}_Ohio_Casino_Monthly_Revenue_Report{{mm}}.pdf",
                                   f"{year}/{year}_Ohio_Casino_Monthly_Revenue_Report{{mm}}.pdf"]),
                           ("s", [f"{year}/Sports/{year}_Sports_Gaming_Revenue_Report{{mm}}.pdf"])):
        for mm in [f"{m:02d}" for m in range(12, 0, -1)]:
            hit = next((p.format(mm=mm) for p in patterns if _exists(B + p.format(mm=mm))), None)
            if hit:
                found[f"{kind}{year}.pdf"] = hit
                break
    return found

def _exists(url):
    import urllib.request, urllib.error
    from common import UA
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status == 200 and "pdf" in r.headers.get("content-type", "")
    except urllib.error.URLError:
        return False

def fetch():
    import datetime
    files = dict(FILES)
    this_year = datetime.date.today().year
    for y in (this_year - 1, this_year):
        files.update(latest_in_year(y))
    for name, url in files.items():
        get(B + url, dest=name, state=STATE, expect="pdf")
        time.sleep(1)
    # no copyright/terms page for casinocontrol.ohio.gov was reachable (ohio.gov policy pages 404 to the house UA)

MROW = re.compile(r"^\s*(January|February|March|April|May|June|July|August|September|October|November|December)\s+\$?\(?([\d,]+)", re.I)

def casino_year(path):
    """{month_number: total revenue} for the statewide table of a calendar-year casino file, plus the printed total."""
    text = pdftext(path)
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if re.search(r"STATEWIDE CASINO REVENUE", ln, re.I) or ln.strip().lower() == "statewide totals":
            start = i
            if ln.strip().lower() == "statewide totals":  # 2018 layout: the table starts above this label
                while start > 0 and not re.match(r"^\s*Month\s+AGR", lines[start]):
                    start -= 1
            break
    assert start is not None, path
    out, total = {}, None
    for ln in lines[start + 1:]:
        m = MROW.match(ln)
        if m:
            out[MONTHS[m.group(1).lower()]] = money(m.group(2))
        elif re.match(r"^\s*(YTD )?Total\b", ln):
            total = money(re.findall(r"\$?([\d,]{5,})", ln)[0])
            break
    return out, total

def num(tok):
    tok = tok.strip()
    if tok in ("-", ""):
        return 0.0
    return money(tok)

def sports_year(path):
    """{month: dict(gross, winnings, voided, promo, revenue, taxable) for online and retail subtotals} from monthly sections,
    plus the statewide table's monthly Total Revenue."""
    text = pdftext(path)
    res, state_tab = {}, {}
    cur = None
    for ln in text.splitlines():
        h = re.match(r"^\s*([A-Z]+) (\d{4}) OHIO SPORTS GAMING REVENUE", ln)
        if h and h.group(1).lower() in MONTHS:
            cur = MONTHS[h.group(1).lower()]
            res.setdefault(cur, {})
            continue
        m = re.match(r"^\s*Subtotal Type ([AB]) (Online|Retail)\s+(.*)$", ln)
        if m and cur:
            toks = re.findall(r"\([\d,]+\)|[\d,]+|-", m.group(3))
            assert len(toks) == 6, (path, cur, ln)
            vals = [num(t) for t in toks]
            res[cur][m.group(2).lower()] = dict(zip(("gross", "winnings", "voided", "promo", "revenue", "taxable"), vals))
        m = re.match(r"^\s*(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\(?[\d,]+\)?)\s+(\(?[\d,]+\)?)\s+(\(?[\d,]+\)?)\s+(\(?[\d,]+\)?)\s*$", ln)
        if m and cur is None:
            state_tab[MONTHS[m.group(1).lower()]] = num(m.group(4))
    return res, state_tab

def parse():
    d = archive_dir(STATE)
    out = []
    for name in sorted(f for f in os.listdir(d) if re.fullmatch(r"[cs]\d{4}\.pdf", f)):
        year = int(re.search(r"(\d{4})", name).group(1))
        p = os.path.join(d, name)
        if name.startswith("c"):
            months, total = casino_year(p)
            for mn, v in sorted(months.items()):
                out.append(row(STATE, f"{year}-{mn:02d}", "casino", v, "yes",
                               "Total Revenue (gross casino revenue, ORC 5753.01; four casinos, excludes racinos)" if year > 2018 else
                               "AGR (adjusted gross casino revenue, ORC 5753.01(D); four casinos, excludes racinos)", f"oh/{name}"))
        else:
            res, _ = sports_year(p)
            for mn, v in sorted(res.items()):
                if "online" not in v:
                    continue
                parts = [v[k] for k in ("online", "retail") if k in v]
                rev = sum(x["revenue"] + x["promo"] for x in parts)
                handle = sum(x["gross"] for x in parts)
                out.append(row(STATE, f"{year}-{mn:02d}", "sports", rev, "no",
                               "Revenue + Promotional (gross receipts - winnings - voided wagers; online + retail)", f"oh/{name}", handle=handle))
    return out

def selfcheck():
    d = archive_dir(STATE)
    for name, printed in (("c2018.pdf", 837482101), ("c2023.pdf", 1014935705), ("c2026.pdf", 902226810)):
        months, total = casino_year(os.path.join(d, name))
        assert total == printed, (name, total)
        assert abs(sum(months.values()) - printed) < 12, (name, sum(months.values()))
    # sports statewide table (net of promotions) must equal online + retail subtotal revenue in each month section
    for name, printed in (("s2023.pdf", 933306949), ("s2025.pdf", 1039676865), ("s2026.pdf", 815538944)):
        res, tab = sports_year(os.path.join(d, name))
        tot = 0
        for mn, v in res.items():
            net = sum(v[k]["revenue"] for k in ("online", "retail") if k in v)
            if "online" in v:
                assert abs(net - tab[mn]) < 3, (name, mn, net, tab[mn])
                tot += net
        assert abs(tot - printed) < 12, (name, tot)
    print("OH selfcheck ok")

if __name__ == "__main__":
    selfcheck()
