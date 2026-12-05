"""Rhode Island: Rhode Island Lottery (rilot.com/en-us/about-us/financials.html), "Unaudited and Unadjusted" monthly
revenue PDFs by fiscal year (July-June), linked from the Lottery's financials page.

casino  = video lottery terminals (VLT) "NTI" (net terminal income = cash in less cash out) at Twin River (Lincoln, now
          Bally's Twin River) and Newport Grand / Tiverton (Newport Grand to 28 Aug 2018, Bally's Tiverton from 29 Aug 2018),
          "Combined" columns, PLUS "Total Net Table Games Revenue" at Twin River and Tiverton (Tiverton from Aug 2018;
          Newport Grand had none). Both are statewide: Rhode Island has only these casinos. Table games are not inside the
          VLT figure. Sports and iGaming are separate files. VLT footnote: "Financial information is reported on a cash in
          less cash out equals net terminal income (NTI) basis in accordance with RIGL 42-61." Whether free play is
          netted is not stated -> promos_deducted="unknown".
sports  = "Sports Book Revenue by Facility", "Combined" (Twin River + Tiverton retail, plus Online (Mobile) from
          Sep 2019 when it launched): Write (Accrual) = handle, Payout (Accrual); revenue = Book Revenue = Write - Payout.
          Footnote: "Book revenue is before any commissions, operating, or allocable expenses." Retail started 26 Nov 2018
          (Twin River) and 3 Dec 2018 (Tiverton). promos_deducted="unknown" (not stated).
igaming = "iGaming Revenue", "Combined" (iSlots + iTables) Net Gaming Revenue (NGR) = Wagers - Prizes; footnote:
          "Net Gaming Revenue (NGR) is before any commission, operating or allocable expenses." Launched March 2024.
          promos_deducted="unknown".
Months: all series are calendar months (fiscal-year files, Jul-Jun, label the months "Jul", ... or "Jul 26"). Months with
no activity before launch ("-") are not emitted.
History: Jan 2018 onward for casino (VLT and table games FY2018 file onward); earlier files exist (VLT back to FY1994) and
were not read. Files:  VLTDatabyFacilitybyMonth-<FY>.pdf (FY2018-FY2023), VLTDataFacilityMonthYear.pdf (FY2024),
VLTDatabyFacilitybyMonthFY<yy>.pdf (FY2025+); TableGamesSummaryFY<yy>.pdf (TableGamesWebsite2024.pdf is FY2024);
SportsBookSummaryFY<yy>.pdf (SportsbookWebsiteData06.2024.pdf is FY2024); iGamingWebsiteData*.
Figures are labelled "Unaudited and Unadjusted"; the Lottery posts a new version of the current FY file each month.
"""
import os, re, time
from common import archive_dir, get, log, money, row, pdftext, fy_month, month_num, is_open_fy

STATE = "RI"
INDEX = "https://www.rilot.com/en-us/about-us/financials.html"
BASE = "https://www.rilot.com"
SOURCES = [
    {"title": "Rhode Island Lottery, Financials (monthly VLT, table games, sportsbook and iGaming revenue)", "path": INDEX},
]
WANT = re.compile(r"/financial/(VLTDatabyFacilitybyMonth-20(1[89]|2[0-3])\.pdf|VLTDatabyFacilitybyMonthFY20\d\d\.pdf|VLTDataFacilityMonthYear\.pdf|"
                  r"TableGamesSummaryFY20(1[89]|2\d)\.pdf|TableGamesWebsite2024\.pdf|SportsBookSummaryFY20\d\d\.pdf|SportsbookSummaryFY20\d\d\.pdf|"
                  r"SportsbookWebsiteData[\d.]+\.pdf|iGamingWebsiteData(FY)?20\d\d\.pdf)", re.I)
FIRST_MONTH = "2018-01"

def _file_fy(name):
    """Fiscal year (end year) a file name refers to, or None when the name carries none (the old FY2024 file names)."""
    m = re.search(r"FY(20\d\d)|FY(\d\d)(?!\d)|(20\d\d)", name)
    if not m:
        return None
    return int(m.group(1) or m.group(3) or 2000 + int(m.group(2)))

def fetch():
    h = get(INDEX, dest="financials.html", state=STATE).decode("utf8", "replace")
    links = sorted(set(re.findall(r'href="([^"]*/ilottery/pdfs/financial/[^"]+\.pdf)"', h)))
    n = 0
    for l in links:
        if not WANT.search(l):
            continue
        dest = os.path.basename(l)
        fy = _file_fy(dest)
        # the Lottery re-posts the current fiscal year's files each month (and amends the previous year's), so those are
        # re-downloaded every run; files of closed years are kept once archived
        if not os.path.exists(os.path.join(archive_dir(STATE), dest)) or (fy is not None and is_open_fy(fy)):
            get(BASE + l, dest=dest, state=STATE, expect="pdf")
            time.sleep(1)
        n += 1
    log(n, "RI files")
    get(BASE + "/en-us/about-us/terms-and-conditions.html", dest="terms-and-conditions.html", state=STATE)

def files(prefix_re):
    return sorted(f for f in os.listdir(archive_dir(STATE)) if re.match(prefix_re, f))

MONTHLBL = r"(Jul|Aug|Sept?|Oct|Nov|Dec|Jan|Feb|Mar|Apr|May|Jun)"
LINE = re.compile(r"(?:^|\s)" + MONTHLBL + r"(?:\s(\d\d))?(?=\s+[$\d(\-])")

def num(tok):
    tok = tok.strip().replace("$", "")
    if tok in ("", "-"):
        return None
    return money(tok.replace("%", "")) if not tok.endswith("%") else ("pct", tok)

def month_rows(path):
    """[(month, [values after the LAST month label on the line])]: the rightmost block of each table is 'Combined'."""
    t = pdftext(os.path.join(archive_dir(STATE), path))
    fy = int(re.search(r"(?:Year Ending June 30,|FY)\s*(20\d\d)", t).group(1))
    out = []
    for line in t.splitlines():
        ms = list(LINE.finditer(line))
        if not ms:
            continue
        m = ms[-1]
        yy = m.group(2)
        mon = month_num(m.group(1))
        month = f"{2000 + int(yy)}-{mon:02d}" if yy else fy_month(fy, mon)
        if re.search(r"[A-Za-z]", line[m.end():]):      # footnote text, not a data row
            continue
        vals = [num(x) for x in re.split(r"\s+", line[m.end():].strip()) if x not in ("$", "")]
        out.append((month, vals))
    return out

def vlt():
    out = {}
    for f in files(r"VLTData(byFacilitybyMonth|Facility).*\.pdf"):
        for month, v in month_rows(f):
            if month >= FIRST_MONTH and v and v[0] is not None:
                out[month] = (v[2], f)        # cash in, cash out, NTI
            elif month in ("2020-04", "2020-05"):
                out[month] = (0.0, f)         # "-": casinos closed 14 Mar - 8 Jun 2020 (file footnote)
    return out

def table_games():
    """Combined 'Total Net Table Games Revenue' (or Twin River + Tiverton where the file has no Combined section)."""
    out = {}
    for f in files(r"TableGames.*\.pdf"):
        t = pdftext(os.path.join(archive_dir(STATE), f))
        fy = int(re.search(r"(?:Year Ending June 30,|FY)\s*(20\d\d)", t).group(1))
        sections, cur = {}, None
        if fy == 2018:   # old single-casino layout: "January, 2018   $12,804,130 ..." (Twin River only; Tiverton opened Aug 2018)
            for line in t.splitlines():
                m = re.match(r"\s*(January|February|March|April|May|June|July|August|September|October|November|December), (20\d\d)\s+\$?([\d,]+)", line)
                if m and f"{m.group(2)}-{month_num(m.group(1)):02d}" >= FIRST_MONTH:
                    out[f"{m.group(2)}-{month_num(m.group(1)):02d}"] = (money(m.group(3)), f)
            continue
        for line in t.splitlines():
            s = line.strip()
            if s in ("Twin River", "Tiverton Casino", "Combined"):
                cur = sections.setdefault(s, {})
                continue
            m = re.match(r"(Jul|Aug|Sept?|Oct|Nov|Dec|Jan|Feb|Mar|Apr|May|Jun)\s+[$\d(\-]", s)
            if m and cur is not None:
                first = re.split(r"\s+", s[m.end() - 1:].replace("$", " ").strip())[0]
                cur[fy_month(fy, month_num(m.group(1)))] = num(first) or 0.0
        if "Combined" in sections:
            vals = sections["Combined"]
        else:
            vals = {}
            for sec in ("Twin River", "Tiverton Casino"):
                for mth, v in sections.get(sec, {}).items():
                    vals[mth] = vals.get(mth, 0) + v
        for mth, v in vals.items():
            if mth >= FIRST_MONTH:
                out[mth] = (v, f)
    return out

def sports():
    out = {}
    for f in files(r"Sports[Bb]ook.*\.pdf"):
        for month, v in month_rows(f):
            if v and v[0] is not None and v[1] is not None:
                out[month] = (v[0] - v[1], v[0], f, v[2])       # write, payout, book revenue
    return out

def igaming():
    out = {}
    for f in files(r"iGaming.*\.pdf"):
        for month, v in month_rows(f):
            if v and v[0] is not None and v[1] is not None:
                out[month] = (v[2], f, v[0], v[1])
    return out

def parse():
    out = []
    v, tg = vlt(), table_games()
    for m in sorted(v):
        assert m in tg, f"no table games for {m}"
        out.append(row(STATE, m, "casino", v[m][0] + tg[m][0], "unknown",
                       "VLT Net Terminal Income (cash in less cash out) + Total Net Table Games Revenue",
                       f"ri/{v[m][1]}; ri/{tg[m][1]}"))
    for m, (rev, write, f, book) in sorted(sports().items()):
        if write == 0 and rev == 0:
            continue
        assert abs(rev - book) <= 2, (m, rev, book)
        out.append(row(STATE, m, "sports", rev, "unknown", "Book Revenue (Write less Payout, accrual; before commissions and expenses)",
                       "ri/" + f, handle=write))
    for m, (ngr, f, wag, pri) in sorted(igaming().items()):
        if wag == 0 and ngr == 0:
            continue
        assert abs(wag - pri - ngr) <= 2, (m, wag, pri, ngr)
        out.append(row(STATE, m, "igaming", ngr, "unknown", "Net Gaming Revenue (Wagers less Prizes, accrual; before commissions and expenses)",
                       "ri/" + f))
    return out

def _last_total(f, nth=-1):
    """Values after the last 'Total' label on the nth 'Total' line of a file (the Combined block when there is one)."""
    t = pdftext(os.path.join(archive_dir(STATE), f))
    lines = [l for l in t.splitlines() if re.search(r"(?:^|\s)Total\s+\$?\s*[\d(]", l) and not re.search(r"[A-Za-z]{2}.*[A-Za-z]{2}", l.replace("Total", ""))]
    l = lines[nth]
    i = [m.end() for m in re.finditer(r"(?:^|\s)Total", l)][-1]
    return [num(x) for x in l[i:].split() if x != "$"]

def selfcheck():
    """Monthly figures must sum to the 'Total' rows printed at the foot of the same fiscal-year files."""
    rows = parse()
    def fy(vertical, first, last, field="revenue"):
        return sum(r[field] for r in rows if r["vertical"] == vertical and first <= r["month"] <= last)
    # FY2025 (Jul 2024 - Jun 2025): VLT combined NTI + combined table games revenue
    vlt_fy = _last_total("VLTDatabyFacilitybyMonthFY2025.pdf")[2]
    tg_fy = _last_total("TableGamesSummaryFY2025.pdf", nth=-1)[0]      # Combined block is the last 'Total' line
    assert abs(fy("casino", "2024-07", "2025-06") - (vlt_fy + tg_fy)) <= 12, (fy("casino", "2024-07", "2025-06"), vlt_fy, tg_fy)
    # FY2024 sportsbook: Combined Book Revenue total $38,580,989, Write total $458,813,889 (printed in the file)
    sp = _last_total("SportsbookWebsiteData06.2024.pdf")
    assert sp[2] == 38580989 and sp[0] == 458813889, sp
    assert abs(fy("sports", "2023-07", "2024-06") - 38580989) <= 12
    assert abs(fy("sports", "2023-07", "2024-06", "handle") - 458813889) <= 12
    # FY2026 iGaming: Combined NGR total printed in the file
    ig = _last_total("iGamingWebsiteDataFY2026.pdf")
    assert abs(fy("igaming", "2025-07", "2026-06") - ig[2]) <= 12, (ig, fy("igaming", "2025-07", "2026-06"))
    print("RI selfcheck ok", vlt_fy, tg_fy, sp[2], ig[2])

if __name__ == "__main__":
    selfcheck()
