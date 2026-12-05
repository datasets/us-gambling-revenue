"""Nevada: Gaming Control Board (NGCB), "Monthly Revenue Report" (Gaming Revenue Report, Form NGC-31 summary), one text
PDF per month, linked from https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/ (the old
/about/gaming-revenue/information/ address redirects there). The module scrapes the index for the links (URL patterns
vary) and keeps the index HTML in archive/nv/index.html. Files are saved as archive/nv/YYYY-MM.pdf.

Table used: "Statewide - All Nonrestricted Locations", current month, win amounts in thousands of dollars. Restricted
licensees (bars, taverns, small slot routes) are not in the report; online poker is negligible and ignored; Nevada has
no iGaming.
  casino  = Total Gaming (all table, counter and card games plus slot machines) minus Race Book minus Sports Pool.
            Race book is excluded entirely (racing is not a casino game) and sports pool is shown as sports, so
            nothing is double counted. Keno, bingo, card games (poker) and slots are in casino.
  sports  = "Sports Pool" win (football, basketball, baseball, hockey, parlay cards, other; includes mobile sports).
            No handle: the report gives only win percent (hold), not handle, and deriving handle from a rounded hold
            would not be a regulator figure, so handle is left empty.
  igaming = none.
Measure: "Win Amount" (gaming win) as reported on NGC-31; Nevada reports win, not net of free play or promotional
credits (the report's introduction notes the "Win Percent" for games "has been adjusted for effects of credit play" and
the slot win percent is "reported win amount divided by the total dollar amount played"; there is no promo deduction
line), so promos_deducted="no" (the PDF does not spell out promos in so many words; judged from the line items).
Revisions: each month's figure is taken from that month's own first-release report; the report warns "The data
provided is subject to change due to late filings of reports, audits, and other adjustments occurring subsequent to the
release date of this publication". Later reports' three- and twelve-month columns carry the revised numbers, so the
monthly rows can differ slightly (typically well under 1%) from the latest revised data.
History: Jan 2018 .. Oct 2026 (index goes back to 2004; earlier files not fetched, in the same text layout from
2005 onwards but not needed). Jan-Apr 2018 are in an older fixed-width layout (pipe-separated columns), handled below.
April and May 2020 are scanned images (no text layer, 20 MB each), so those two months are DERIVED from the regulator's
own three-month columns in later reports: May = (May+Jun+Jul from the July 2020 report) - Jun - Jul; Apr = (Apr+May+Jun
from the June 2020 report) - May - Jun (rows marked "derived" in source_measure).
"""
import os, re, time
from common import archive_dir, get, row, pdftext, month_num, money
STATE = "NV"
SOURCES = [
    {"title": "Nevada Gaming Control Board, Gaming Revenue Information (monthly revenue reports)",
     "path": "https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/"},
]
INDEX = "https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/"
FIRST = "2018-01"

def month_of(fname):
    f = fname.lower()
    m = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)-(20\d\d)", f) \
        or re.search(r"(20\d\d)(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)-gri", f)
    if not m:
        return None
    a, b = m.groups()
    name, year = (a, b) if a.isalpha() else (b, a)
    f2 = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)-(20\d\d)", f)
    return f"{int(year)}-{month_num(name):02d}"

def index_links():
    html = open(os.path.join(archive_dir(STATE), "index.html"), encoding="utf8", errors="replace").read()
    out = {}
    for href in re.findall(r'href="([^"]+\.pdf)"', html, flags=re.I):
        mo = month_of(href.rsplit("/", 1)[-1])
        if mo and ("revenue" in href.lower() or "gri" in href.lower()):
            out.setdefault(mo, href)
    return out

def fetch():
    get(INDEX, dest="index.html", state=STATE, expect="html")
    get("https://www.gaming.nv.gov/about-us/disclaimer-privacy-policy/", dest="disclaimer.html", state=STATE, expect="html")
    time.sleep(1)
    d = archive_dir(STATE)
    for mo, href in sorted(index_links().items()):
        if mo < FIRST:
            continue
        name = f"{mo}.pdf"
        if os.path.exists(os.path.join(d, name)):
            continue
        url = href if href.startswith("http") else "https://www.gaming.nv.gov" + href
        get(url, dest=name, state=STATE, expect="pdf")
        time.sleep(1)

NUMTOK = re.compile(r"\(?-?[\d,]+(?:\.\d+)?\)?")

def _tokens(seg):
    out = []
    for t in NUMTOK.findall(seg):
        out.append(money(t.replace(",", "")) if False else _num(t))
    return out

def _num(t):
    neg = t.startswith("(") or t.startswith("-")
    v = float(t.strip("()-").replace(",", ""))
    return -v if neg else v

def _first_table(text):
    """Text of the statewide all-nonrestricted table (first one in the report body)."""
    if "Current Month -" in text:                              # 2019+ layout
        i = text.index("Current Month -")
        j = text.index("Statewide - $1,000,000", i)
        return text[i:j], "new"
    if "CURRENT MONTH SUMMARY" in text:                        # 2018 early layout
        i = text.index("CURRENT MONTH SUMMARY")
        j = text.index("CURRENT MONTH SUMMARY", i + 10)
        return text[i:j], "old"
    # Jun/Jul 2025 files (re-exported, header is an image): the statewide table is first in the file
    i = text.index("Race Book (1)")
    j = text.index("Total Gaming", i)
    return text[i:j + 200], "new"

def _report_month(tbl, kind):
    m = re.search(r"Current Month - ([A-Za-z]+)-(\d{4})", tbl) or re.search(r"CURRENT MONTH SUMMARY - ([A-Z]+), (\d{4})", tbl)
    if not m:
        return None
    return f"{int(m.group(2))}-{month_num(m.group(1)):02d}"

def read_report(path):
    """-> (month, {'total','race','sports'} each = (current, three_month, twelve_month) in $ thousands)"""
    tbl, kind = _first_table(pdftext(path))
    lines = tbl.splitlines()
    def find(pat):
        for ln in lines:
            if re.match(pat, ln.strip(), flags=re.I):
                return ln
        raise ValueError(f"{path}: no line {pat}")
    out = {}
    for key, pat in (("race", r"Race Book \(1\)"), ("sports", r"Sports Pool \(2\)"), ("total", r"Total Gaming( Win)?\b")):
        ln = find(pat)
        if kind == "old":
            segs = ln.split("|")[1:4]
            toks = [_tokens(sg) for sg in segs]
            idx = 2 if key != "total" else 0
            out[key] = tuple(t[idx] for t in toks)
        else:
            rest = re.sub(r"^\s*(Race Book \(1\)|Sports Pool \(2\)|Total Gaming)\s*", "", ln, flags=re.I)
            t = _tokens(rest)
            out[key] = (t[2], t[7], t[12]) if key != "total" else (t[0], t[2], t[4])
    return _report_month(tbl, kind), out

LABEL = "Statewide nonrestricted gaming win ($000 in source)"

def parse():
    d = archive_dir(STATE)
    data = {}
    for fn in sorted(os.listdir(d)):
        if not re.fullmatch(r"\d{4}-\d{2}\.pdf", fn):
            continue
        try:
            mo, v = read_report(os.path.join(d, fn))
        except Exception as e:
            if fn[:7] in ("2020-04", "2020-05"):
                continue            # image-only scans, derived below
            raise
        assert mo in (None, fn[:7]), (fn, mo)
        mo = fn[:7]
        data[mo] = (v, f"nv/{fn}", False)
    # derive the two image-only months from the three-month columns of later reports
    def three(mo, key): return data[mo][0][key][1]
    derived = {}
    for key in ("total", "race", "sports"):
        may = three("2020-07", key) - data["2020-06"][0][key][0] - data["2020-07"][0][key][0]
        apr = three("2020-06", key) - may - data["2020-06"][0][key][0]
        derived.setdefault("2020-05", {})[key] = may
        derived.setdefault("2020-04", {})[key] = apr
    for mo, kv in derived.items():
        data[mo] = ({k: (x, None, None) for k, x in kv.items()}, "nv/2020-06.pdf+2020-07.pdf (three-month columns)", True)
    out = []
    for mo in sorted(data):
        v, src, der = data[mo]
        total, race, sports = (v[k][0] * 1000 for k in ("total", "race", "sports"))
        tag = "; derived from three-month columns of later reports" if der else ""
        out.append(row(STATE, mo, "casino", total - race - sports, "no",
                       "Total Gaming win less Race Book and Sports Pool, " + LABEL + tag, src))
        out.append(row(STATE, mo, "sports", sports, "no", "Sports Pool win, " + LABEL + tag, src))
    return out

def selfcheck():
    d = archive_dir(STATE)
    rows = parse()
    by = {(r["month"], r["vertical"]): r["revenue"] for r in rows}
    latest_mo, latest = read_report(os.path.join(d, "2026-10.pdf"))
    assert latest_mo == "2026-10"
    # total gaming win for Oct 2026 as printed on page 1: 1,397,650 ($000); Race Book 2,650; Sports Pool 77,815
    assert latest["total"][0] == 1_397_650 and latest["race"][0] == 2_650 and latest["sports"][0] == 77_815, latest
    assert by[("2026-10", "casino")] == (1_397_650 - 2_650 - 77_815) * 1000
    assert by[("2026-10", "sports")] == 77_815_000
    # the same report's three-month and twelve-month Sports Pool columns (Aug-Oct 2026: 164,463; Nov 2025-Oct 2026: 621,587)
    months3 = ["2026-08", "2026-09", "2026-10"]
    s3 = sum(by[(m, "sports")] for m in months3) / 1000
    assert abs(s3 - 164_463) / 164_463 < 0.01, s3
    months12 = [f"2025-{m:02d}" for m in (11, 12)] + [f"2026-{m:02d}" for m in range(1, 11)]
    s12 = sum(by[(m, "sports")] for m in months12) / 1000
    assert abs(s12 - 621_587) / 621_587 < 0.01, s12
    # total gaming twelve months = 16,158,392 ($000)
    t12 = sum(by[(m, "casino")] + by[(m, "sports")] for m in months12) / 1000     # excludes race book
    assert t12 < 16_158_392 and t12 > 16_158_392 - 2 * 27_493 - 20_000, t12        # race book 12m = 27,493
    print("NV selfcheck ok")

if __name__ == "__main__":
    import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    selfcheck()
