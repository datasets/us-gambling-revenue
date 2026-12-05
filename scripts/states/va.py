"""Virginia: Virginia Lottery's monthly "Sports Betting Report" to the Governor and General Assembly (Code of Virginia 58.1-4031),
published on the General Assembly's Reports site (rga.lis.virginia.gov/Published/<year>/RD<n>/PDF). The RD numbers are not
predictable, so fetch() enumerates them through the site's own listing endpoint /LoadDataTableData (the JSON that feeds its report
table), filtered to author "Virginia Lottery" and titles ending "Sports Betting Report". Sports only; launched 21 Jan 2021.

Figure: "Total, Virginia Adjusted Gross Revenues" = total wagers - winnings (cash; and noncash winnings from "eligible promotions"
during an operator's first twelve months) - void and cancelled wagers - federal excise taxes - adjustments. This module adds back the
"Noncash Winnings (eligible promotions)" line so the figure is before promotional deductions (promos_deducted="no"); federal excise tax
(about 0.25% of handle) and adjustments remain deducted. Early reports (Jan 2021 to Jun 2022) have a single line "Cash and noncash winnings" with no split, so promotions cannot be added back there;
those months are reported as printed and labelled promos_deducted="yes" (Jan 2021 is negative, -3.2M, because of heavy launch promotions). Handle = "Total wagers".
Casino: NOT included. The Virginia Lottery's monthly casino results (Hard Rock Bristol, Caesars Danville, Rivers Portsmouth, later
Norfolk and Petersburg) are posted only as news releases under valottery.com "Winners & News"; no machine-listable index was found,
so none was fetched.
Terms: no reuse terms or copyright statement found for the reports (lis.virginia.gov footer: "Copyright Commonwealth of Virginia, 2026. All rights reserved.").
"""
import datetime, json, os, re, time, urllib.parse
from common import archive_dir, get, pdftext, money, row, MONTHS, is_open_fy

STATE = "VA"
BASE = "https://rga.lis.virginia.gov"
SOURCES = [{"title": "Virginia Lottery, Sports Betting Reports (Reports to the General Assembly)",
            "path": BASE + "/Published/2026/RD532"}]

def listing(year):
    q = urllib.parse.urlencode({"fReportType": "Published", "fYear": year, "fAuthor": "Virginia Lottery", "fDocType": "",
                                "draw": 1, "start": 0, "length": 200})
    body = get(f"{BASE}/LoadDataTableData?{q}", dest=f"listing-{year}.json", state=STATE, expect="json")
    return json.loads(body)["data"]

def fetch():
    for year in range(2021, datetime.date.today().year + 1):
        if not is_open_fy(year, 1) and os.path.exists(os.path.join(archive_dir(STATE), f"listing-{year}.json")):
            continue   # closed year already listed and downloaded
        for r in listing(year):
            m = re.match(r"(?:Virginia Lottery )?(\w+) (\d{4}) Sports Betting Report$", r["Title"])
            if not m or m.group(1).lower() not in MONTHS:
                continue
            name = f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}.pdf"
            if not os.path.exists(os.path.join(archive_dir(STATE), name)):
                get(f"{BASE}/Published/{year}/{r['ReportNum']}/PDF", dest=name, state=STATE, expect="pdf")
                time.sleep(1)
        time.sleep(1)

def amt(ln):
    v = re.findall(r"\(?\$?\d[\d,]*(?:\.\d\d)?\)?", ln)
    return money(v[0]) if v else None

def read(path):
    out = {}
    text = pdftext(path)
    i = text.find("aggregate numbers")
    assert i >= 0, path
    lines = text[i:i + 2500].splitlines()
    for j, ln in enumerate(lines):
        s = ln.strip()
        for key, label in (("wagers", "Total wagers"), ("winnings", "Winnings"), ("winnings", "Cash and noncash winnings"),
                           ("noncash", "Noncash Winnings"), ("void", "Void and Cancelled"), ("excise", "Federal excise"),
                           ("adj", "Adjustments"), ("agr", "Total, Virginia Adjusted Gross")):
            if s.startswith(label) and key not in out:
                a = amt(ln)
                if a is None and j + 1 < len(lines):  # label wrapped onto two lines in some reports
                    a = amt(lines[j + 1])
                out[key] = a
    out["split"] = "noncash" in out  # reports before about Jan 2022 give one "Cash and noncash winnings" line
    out.setdefault("noncash", 0.0)
    return out

def parse():
    d = archive_dir(STATE)
    out = []
    for f in sorted(os.listdir(d)):
        if re.fullmatch(r"\d{4}-\d\d\.pdf", f):
            v = read(os.path.join(d, f))
            if v["split"]:
                out.append(row(STATE, f[:7], "sports", v["agr"] - v["noncash"], "no",
                               "Total, Virginia Adjusted Gross Revenues plus noncash winnings (eligible promotions)", f"va/{f}", handle=v["wagers"]))
            else:  # winnings line combines cash and noncash (promotional) winnings: promotions are deducted and cannot be added back
                out.append(row(STATE, f[:7], "sports", v["agr"], "yes",
                               "Total, Virginia Adjusted Gross Revenues (winnings incl. noncash/promotional)", f"va/{f}", handle=v["wagers"]))
    return out

def selfcheck():
    d = archive_dir(STATE)
    for f in sorted(os.listdir(d)):
        if re.fullmatch(r"\d{4}-\d\d\.pdf", f):
            v = read(os.path.join(d, f))
            calc = v["wagers"] + v["winnings"] + v["noncash"] + v["void"] + v["excise"] + v["adj"]  # deductions printed negative
            assert abs(calc - v["agr"]) < 2, (f, v, calc)
    v = read(os.path.join(d, "2026-07.pdf"))
    assert round(v["agr"], 2) == 55389968.47 and round(v["wagers"], 2) == 609159469.62
    # Mar 2023 FY23 YTD printed 364,777,475.13: sum Jul 2022..Mar 2023 AGR
    ytd = sum(read(os.path.join(d, f"{y}-{m:02d}.pdf"))["agr"] for y, m in [(2022, m) for m in range(7, 13)] + [(2023, m) for m in (1, 2, 3)])
    assert abs(ytd - 364777475.13) < 5, ytd
    # FY26 total wagers printed in the June 2026 report: 7,737,830,047
    fy = sum(read(os.path.join(d, f"{y}-{m:02d}.pdf"))["wagers"] for y, m in [(2025, m) for m in range(7, 13)] + [(2026, m) for m in range(1, 7)])
    assert abs(fy - 7737830047) < 5, fy
    print("VA selfcheck ok")

if __name__ == "__main__":
    selfcheck()
