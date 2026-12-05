"""Iowa: Iowa Racing and Gaming Commission (irgc.iowa.gov), monthly Gaming Revenue Reports (casinos and racinos) and
Sports Wagering Revenue Reports, published as fiscal-year PDF bundles (July-June) plus the current fiscal year's monthly PDFs.

Casino: "ADJUSTED GROSS REVENUE" in the Totals column of each month's report, i.e. slot revenue + table revenue summed over
all 19 licensed casinos, including the racino Prairie Meadows. Iowa has no separately reported poker or ETG line.
Sports wagering is reported in its own report and is not in the casino figure, so there is no double counting.
Sports: "SPORTS WAGERING NET RECEIPTS" (handle minus payouts), retail + internet, all licensees; handle from "SPORTS WAGERING HANDLE".
No igaming: Iowa does not license online casino games.

History: casino from FY2018 (Jul 2017); sports from Aug 2019 (launch). Older fiscal years exist (to FY1991) and were not parsed.
Promotions: the monthly reports carry no promotional-play line. The Commission's page says: "Pursuant to Iowa Code, starting with July 2026
reports, Adjusted Gross Revenue no longer includes promotional play receipts." So months up to Jun 2026 are labelled promos_deducted="no"
(promotional play receipts were inside AGR) and from Jul 2026 "yes": a series break (AGR fell in step with the rule, Jun 2026 138.6M to
Jul 2026 136.1M). Sports net receipts is handle minus payouts with no promotional deduction shown: "unknown".
Terms: iowa.gov/policies, "Privacy and Public Records": "all content posted to this site is public information and available to everyone."
Fiscal-year bundles are final (amended) figures; the latest FYTD/monthly files supersede the earlier monthly PDFs where both exist.
"""
import os, re
from common import archive_dir, get, pdftext, money, row, log, MONTHS
import time

STATE = "IA"
SOURCES = [
    {"title": "Iowa Racing and Gaming Commission, Gaming Revenue", "path": "https://irgc.iowa.gov/publications-reports/gaming-revenue"},
    {"title": "Iowa Racing and Gaming Commission, Sports Wagering Revenue", "path": "https://irgc.iowa.gov/publications-reports/sports-wagering-revenue"},
]
BASE = "https://irgc.iowa.gov"
PAGES = {
    "gaming-revenue.html": "/publications-reports/gaming-revenue",
    "archived-gaming-revenue.html": "/publications-reports/gaming-revenue/archived-gaming-revenue",
    "sports-wagering-revenue.html": "/publications-reports/sports-wagering-revenue",
    "archived-sports-revenue.html": "/publications-reports/sports-wagering-revenue/archived-sports-revenue",
}
MIN_FY = 2018

def links(html):
    out = []
    for m in re.finditer(r'<a[^>]*href="(/media/\d+/download\?inline)"[^>]*>(.*?)</a>', html, re.S):
        out.append((m.group(1), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()))
    return out

def wanted(title):
    """(kind, tag) for files we need, else None. Skips FYTD (duplicates of monthly) and amendments pages."""
    t = title
    m = re.match(r"Fiscal Year (\d{4}) (Gaming|Sports Wagering) Revenue", t)
    if m and int(m.group(1)) >= MIN_FY:
        return ("fy", m.group(1), "gaming" if m.group(2) == "Gaming" else "sports")
    m = re.match(r"(\w+) (\d{4}) (Gaming|Sports Wagering) Revenue$", t)
    if m and m.group(1).lower() in MONTHS:
        return ("month", f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}", "gaming" if m.group(3) == "Gaming" else "sports")
    return None

def fetch():
    for dest, path in PAGES.items():
        get(BASE + path, dest=dest, state=STATE, expect="html")
        time.sleep(1)
    d = archive_dir(STATE)
    for dest in PAGES:
        html = open(os.path.join(d, dest), encoding="utf8").read()
        for href, title in links(html):
            w = wanted(title)
            if not w:
                continue
            name = f"{w[2]}-{w[0]}-{w[1]}.pdf"
            if os.path.exists(os.path.join(d, name)):
                continue
            get(BASE + href, dest=name, state=STATE, expect="pdf")
            time.sleep(1)
    # terms: site copyright/terms are in the page footer of every page; keep one
    get(BASE + "/", dest="home.html", state=STATE)
    get("https://www.iowa.gov/policies", dest="policies.html", state=STATE)

HDR = re.compile(r"(GAMING|SPORTS WAGERING) REVENUE REPORT\s*-+\s*([A-Z]+) (\d{4})")

def last_money(line):
    vals = re.findall(r"\(?\$[\d,]+(?:\.\d+)?\)?", line)
    return money(vals[-1]) if vals else None

def sections(text):
    """Yield (kind, month 'YYYY-MM' or None for FYTD/FY, totals dict) from a PDF text; first Totals-page value per label."""
    cur = None
    for page in text.split("\f"):
        lines = page.splitlines()
        h = None
        for ln in lines[:4]:
            h = HDR.search(ln.upper())
            if h:
                break
        if not h:
            continue
        mon = h.group(2).lower()
        if mon not in MONTHS:
            continue
        month = f"{h.group(3)}-{MONTHS[mon]:02d}"
        if not any(re.search(r"\bTOTALS\b", ln, re.I) and "$" not in ln for ln in lines):
            continue
        yield h.group(1), month, lines

def parse_gaming(path):
    res = {}
    for kind, month, lines in sections(pdftext(path)):
        if kind != "GAMING":
            continue
        d = {}
        for ln in lines:
            s = ln.strip().upper()
            for key, label in (("agr", "ADJUSTED GROSS REVENUE"), ("table", "TABLE REVENUE"), ("slot", "SLOT REVENUE")):
                if s.startswith(label) and not s.startswith(label + " PERC") and key not in d:
                    d[key] = last_money(ln)
        if "agr" in d:
            res[month] = d
    return res

def parse_sports(path):
    res = {}
    for kind, month, lines in sections(pdftext(path)):
        if kind != "SPORTS WAGERING":
            continue
        d = {}
        for ln in lines:
            s = ln.strip().upper()
            for key, label in (("net", "SPORTS WAGERING NET RECEIPTS"), ("handle", "SPORTS WAGERING HANDLE")):
                if s.startswith(label):
                    d[key] = last_money(ln)  # last block on the page holds the Totals column
        if "net" in d:
            res[month] = d
    return res

def load():
    d = archive_dir(STATE)
    gaming, sports = {}, {}
    files = sorted(os.listdir(d))
    # fiscal-year bundles first, then monthly files override (more recent publication of the same month)
    order = [f for f in files if "-fy-" in f] + [f for f in files if "-month-" in f]
    for f in order:
        if not f.endswith(".pdf"):
            continue
        if f.startswith("gaming"):
            for m, v in parse_gaming(os.path.join(d, f)).items():
                gaming[m] = (v, f)
        elif f.startswith("sports"):
            for m, v in parse_sports(os.path.join(d, f)).items():
                sports[m] = (v, f)
    return gaming, sports

def parse():
    gaming, sports = load()
    out = []
    for m in sorted(gaming):
        v, f = gaming[m]
        out.append(row(STATE, m, "casino", v["agr"], "yes" if m >= "2026-07" else "no", "Adjusted Gross Revenue (slot + table)", f"ia/{f}"))
    for m in sorted(sports):
        v, f = sports[m]
        out.append(row(STATE, m, "sports", v["net"], "unknown", "Sports Wagering Net Receipts (handle less payouts)", f"ia/{f}", handle=v.get("handle")))
    return out

def selfcheck():
    gaming, sports = load()
    for m, (v, f) in gaming.items():
        if m >= "2026-07":
            assert abs(v["agr"] - (v["table"] + v["slot"])) < 2, (m, v)
    # October 2026 Totals column as printed in the report
    assert round(gaming["2026-10"][0]["agr"]) == 132633786
    assert round(sports["2026-10"][0]["net"]) == 28183848
    # FYTD 2025 Totals page prints $1,678,703,169
    fy25 = sum(gaming[m][0]["agr"] for m in gaming if "2024-07" <= m <= "2025-06")
    assert abs(fy25 - 1678703169) < 500, fy25  # months sum to $160 above the FYTD page (rounding/amendments)
    # FY2025 sports total printed on the FYTD page
    s25 = sum(sports[m][0]["net"] for m in sports if "2024-07" <= m <= "2025-06")
    assert abs(s25 - 240134289.25) < 12, s25
    print("IA selfcheck ok")

if __name__ == "__main__":
    selfcheck()
