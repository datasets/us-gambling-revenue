"""New Jersey: Division of Gaming Enforcement (DGE), Office of the Attorney General. Monthly "DGE Announces <Month>
<Year> Gaming Revenue Results" press-release PDFs, whose "Revenue Statistics" table gives the month and the same month
a year earlier. (The DGE index pages on njoag.gov sit behind an Incapsula challenge and are not used; the PDFs are
fetched directly at nj.gov/oag/ge/docs/Financials/PressRelease{YYYY}/{MonthName}{YYYY}.pdf.)

Verticals
  casino  = "Casino Win" (slot machine win + table game win, the nine Atlantic City casino hotels; poker is in table
            game win). Online play is NOT in it. No sports is in it, so nothing to subtract.
  igaming = "Internet Gaming Win" (Other Authorized Games + Peer-to-Peer, casinos and their partner brands).
  sports  = "Sports Wagering Revenue"/"Sports Wagering Gross Revenue" (online sportsbook + retail/lounge, casinos and
            racetracks combined). handle = industry "Total Sports Wagering Handle" (retail + online, month) through
            June 2026; from July 2026 the press release no longer prints that table and handle is the monthly
            completed-events "Sports Wagering Handle" total. Break: the earlier handle includes wagers on future events
            ("Industry Handle includes wagers on future events and will differ from Completed Events Handle").

Measure: DGE's "win" / "gross revenue" before tax. Promotions: the press release states only that "Casino Gross
Revenue Tax includes the tax impact of promotional gaming credits" and "Total Gross Revenue Taxes includes the tax
impact of eligible promotional gaming credits", i.e. the win figures are before promotional credits and promotions only
enter the tax calculation. So casino is promos_deducted="no"; for igaming and sports the press release is silent on
whether the headline figure is net of promotions, so they are "unknown" (conservative).

History: monthly PDFs Jan 2018 .. Oct 2026. Releases up to Dec 2020 sit in folders named PressRel{YYYY}, from 2021
in PressRelease{YYYY}. Each release also prints the same month a year earlier; the prior-year column is used only for
months with no release of their own (none are needed now that every month from Jan 2018 has a release; 2017
prior-year figures are dropped), and the month's own release wins (DGE restates: Jan 2020 is $300.7M in its own release,
$300.5M as the prior-year column in Jan 2021). Sports wagering began June 2018, so sports rows
start 2018-06 (no sports rows before: absence, not zero). iGaming began Nov 2013; it is covered from 2018-01.
Figures are unaudited and subject to adjustment ("Sports wagering statistical information is unaudited and subject to
adjustment").
"""
import datetime, os, re, time
from common import archive_dir, get, row, pdftext, money, MONTHS
STATE = "NJ"
SOURCES = [
    {"title": "New Jersey Division of Gaming Enforcement, monthly gaming revenue press releases and statistics, one PDF per month (nj.gov); October 2026 shown",
     "path": "https://www.nj.gov/oag/ge/docs/Financials/PressRelease2026/October2026.pdf"},
]
BASE = "https://www.nj.gov/oag/ge/docs/Financials/PressRelease{y}/{m}{y}.pdf"
BASE_OLD = "https://www.nj.gov/oag/ge/docs/Financials/PressRel{y}/{m}{y}.pdf"   # folder name used up to 2020
NAMES = list(MONTHS)

def months(first=(2018, 1), last=None):
    """Every month from Jan 2018 to the current month (from the clock; a month not yet published just 404s and is skipped)."""
    if last is None:
        t = datetime.date.today()
        last = (t.year, t.month)
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)

def fetch():
    d = archive_dir(STATE)
    for y, m in months():
        name = f"{NAMES[m-1].capitalize()}{y}.pdf"
        if os.path.exists(os.path.join(d, name)):
            continue
        try:
            get((BASE_OLD if y <= 2020 else BASE).format(y=y, m=NAMES[m-1].capitalize()), dest=name, state=STATE, expect="pdf")
        except SystemExit as e:
            if "404" in str(e):
                continue   # month not published yet
            raise
        time.sleep(1)

NUM = r"(\(?-?[\d,]+\)?|-)"
def _pair(text, label_re):
    m = re.search(r"^\s*" + label_re + r"\s+\$?\s*" + NUM + r"\s+\$?\s*" + NUM, text, flags=re.M)
    if not m:
        raise ValueError(f"line not found: {label_re}")
    return money(m.group(1)) or 0.0, money(m.group(2)) or 0.0

def _month_handle_new(text):
    # newer layout: first "SPORTS WAGERING WIN ... HANDLE" block is the month; Total row: win, win-py, %, handle, handle-py
    blk = text.split("SPORTS WAGERING HANDLE", 1)[1]
    m = re.search(r"Total:\s+\$\s*([\d,]+)\s+\$\s*([\d,]+)\s+\(?[\d.]+\)?\s+\$\s*([\d,]+)\s+\$\s*([\d,]+)", blk)
    return money(m.group(3))

def read_release(path):
    """-> (month 'YYYY-MM' of the release, {vertical: (current, prior-year)}, handle, handle_label)"""
    text = pdftext(path)
    name = os.path.basename(path)[:-4]
    mn = re.fullmatch(r"([A-Za-z]+)(\d{4})", name)
    y, m = int(mn.group(2)), MONTHS[mn.group(1).lower()]
    vals = {
        "casino": _pair(text, r"Casino Win"),
        "igaming": _pair(text, r"Internet Gaming Win"),
    }
    try:
        vals["sports"] = _pair(text, r"Sports Wagering (?:Gross )?Revenue")
    except ValueError:
        pass                                  # releases before June 2018 have no sports line
    handle, hl = None, None
    h = None
    sec = re.search(r"Total (?:Sports Wagering )?Handle Statistics", text)
    if sec:
        # first figure on the Total line; January 2026 prints only the month, with no year-to-date column beside it
        h = re.search(r"Total(?: Sports Wagering Handle| Handle|:)[ \t]+\$?[ \t]*([\d,]{6,})", text[sec.end():sec.end() + 1500])
    if h:
        handle, hl = money(h.group(1)), "Total Sports Wagering Handle (industry, incl. wagers on future events)"
    elif "SPORTS WAGERING HANDLE" in text:
        handle, hl = _month_handle_new(text), "Sports Wagering Handle (completed events)"
    return f"{y}-{m:02d}", vals, handle, hl

LABELS = {"casino": "Casino Win", "igaming": "Internet Gaming Win", "sports": "Sports Wagering Revenue"}

def parse():
    d = archive_dir(STATE)
    own, prior = {}, {}
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".pdf"):
            continue
        mo, vals, handle, hl = read_release(os.path.join(d, fn))
        y, m = map(int, mo.split("-"))
        for v, (cur, pri) in vals.items():
            own[(mo, v)] = (cur, f"nj/{fn}", handle if v == "sports" else None, hl)
            prior[(f"{y-1}-{m:02d}", v)] = (pri, f"nj/{fn}", None, None)
    out = []
    for k, (rev, src, handle, hl) in sorted({**prior, **own}.items()):
        mo, v = k
        if mo < "2018-01":
            continue                          # 2017 exists only as prior-year columns of the 2018 releases; not used
        if v == "sports" and mo < "2018-06":
            continue                          # NJ sports wagering began June 2018 (earlier prior-year zeros are absence)
        label = LABELS[v] + (f"; handle: {hl}" if v == "sports" and hl else "")
        out.append(row(STATE, mo, v, rev, "no" if v == "casino" else "unknown", label, src, handle=handle))
    return out

def selfcheck():
    d = archive_dir(STATE)
    rows = {(r["month"], r["vertical"]): r for r in parse()}
    # October 2026 press release text: Casino Win $245.9 million, Internet Gaming Win $287.4 million,
    # Sports Wagering Gross Revenue $116.3 million, Total Gaming Revenue $649.5 million
    tot = sum(rows[("2026-10", v)]["revenue"] for v in ("casino", "igaming", "sports"))
    assert abs(tot - 649_547_818) <= 1, tot
    assert round(rows[("2026-10", "casino")]["revenue"] / 1e6, 1) == 245.9
    assert round(rows[("2026-10", "igaming")]["revenue"] / 1e6, 1) == 287.4
    assert round(rows[("2026-10", "sports")]["revenue"] / 1e6, 1) == 116.3
    # Year-to-date Casino Win printed in the Oct 2026 release: $2,484,173,017 (Jan..Oct 2026 sum of monthly releases)
    ytd = sum(rows[(f"2026-{m:02d}", "casino")]["revenue"] for m in range(1, 11))
    assert abs(ytd - 2_484_173_017) / ytd < 0.003, ytd   # tolerance: DGE amends earlier months
    # Jan 2020 own release: total gaming revenue ~ $300.7M (Jan 2021 prior-year column says $300.5M after restatement)
    t20 = sum(rows[("2020-01", v)]["revenue"] for v in ("casino", "igaming", "sports"))
    assert abs(t20 / 1e6 - 300.6) < 0.2, t20
    # Dec 2018 own release: Sports Wagering Gross Revenue $20.8 million; sports starts 2018-06
    assert round(rows[("2018-12", "sports")]["revenue"] / 1e6, 1) == 20.8 and ("2018-05", "sports") not in rows
    # January 2026 handle: February's year-to-date handle less February's month
    assert rows[("2026-01", "sports")]["handle"] == 1_880_826_799 - 846_392_452
    print("NJ selfcheck ok")

if __name__ == "__main__":
    import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    selfcheck()
