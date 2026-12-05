"""Delaware: Delaware Lottery (with the Division of Gaming Enforcement), monthly "Net Proceeds" pages for the three
racinos (Delaware Park, Bally's Dover, Harrington), the sports lottery retailers and the iGaming platforms. HTML tables,
one page per calendar year to 2022 and one page per fiscal year (July-June) from FY2023 (iGaming: from FY2024).

Verticals
  casino  = video lottery (racino slots) "Net Proceeds" + table games (incl. poker) "Net Proceeds", both amount played
            minus amount won. Distributed route gaming does not exist in Delaware. Sports is not part of either figure.
  sports  = sportsbooks at the three racinos + sports lottery retailers. Revenue = Amount Played (Sports Sales) minus
            Amount Won, i.e. gross, BEFORE the central-system vendor fee that the Lottery deducts to get its own
            "Net Proceeds" figure (net = played - won - vendor fees; checked on Jan 2019). Handle = Amount Played / Sports
            Sales. Amount Won is printed only in the Total column, so this is computed at state level only. The footnote on
            the sportsbook pages says "Amount Played includes wagers on future events; Amount Won: liability on completed
            events only", so single months can be distorted by timing; summed over a year the figure is sound.
            Earliest page used: 2018 (full-scale sports betting started 5-6 June 2018; the Jan-May 2018 rows are
            parlay-card and retailer-lottery only, if present).
  igaming = online table games, video (slots) and poker, "Net Gaming Revenue". Up to 2023 (page "<year> Net Proceeds"):
            amount played minus amount won, no promotion line, promos_deducted="unknown". From FY2024 (Jul 2023) the page
            shows bets, a "Promo/Adj Deduction", wins and "Total Net Gaming Revenue" -> promos_deducted="yes".
            Where both old- and new-format pages cover a month (Jul-Dec 2023) the fiscal-year page is used.

Month mapping. Several Delaware series are by 4/4/5-week accounting period, not calendar month (table games, sports,
and the video-lottery pages up to FY2026). Each period is assigned to the calendar month in which it ENDS (the "Month
Ending" date on the page, or the second date of "07/01/24 - 07/28/24"); each series has exactly one period ending in each
calendar month, so there are no gaps or duplicates (build.py checks this). Casino therefore adds video lottery and table
games periods that end in the same calendar month, which are not always the same calendar days. Video lottery and
iGaming FY2027 pages are by calendar month (JULY...).

Measure: no promotion or free-play adjustments are mentioned on the video lottery, table game or sportsbook pages
(promos_deducted="unknown").
Page-format changes handled: calendar-year pages (2018-2022); fiscal-year pages with dates (FY2023-26) and with period
ranges (FY2025+); FY2027 month-name pages.
"""
import os, re, time
from common import archive_dir, get, log, money, row, month_num, fy_month, current_fy, is_open_fy

STATE = "DE"
D = "https://www.delottery.com"
SOURCES = [
    {"title": "Delaware Lottery, Video Lottery Monthly Net Proceeds", "path": D + "/More/Video-Lottery/Monthly-Net-Proceeds"},
    {"title": "Delaware Lottery, Table Games Monthly Proceeds and Distribution", "path": D + "/More/Table-Games/Revenue-Distribution"},
    {"title": "Delaware Lottery, Sports Lottery Monthly Net Proceeds", "path": D + "/Sports-Lottery/Monthly-Net-Proceeds"},
    {"title": "Delaware Lottery, iGaming Monthly Net Proceeds", "path": D + "/More/iGaming/Monthly-Net-Proceeds"},
]
FIRST_YEAR = 2018

def pages():
    """(local name, path, fiscal year or None for calendar-year pages) for every page fetched. The fiscal-year range runs to
    the current fiscal year (from the clock), so a new year's pages are picked up at rollover."""
    cur = current_fy(7)
    out = []
    for y in range(FIRST_YEAR, 2023):
        out += [(f"vl-{y}", f"/More/Video-Lottery/Monthly-Net-Proceeds/Monthly-Proceeds-And-Track-Data/{y}", None),
                (f"tg-{y}", f"/More/Table-Games/Revenue-Distribution/Monthly-Data-Summary/{y}", None),
                (f"sb-{y}", f"/Sports-Lottery/Sportsbooks/Track-Data/{y}", None),
                (f"sr-{y}", f"/Sports-Lottery/Retailers/Data/{y}", None)]
    for y in range(FIRST_YEAR, 2024):
        out.append((f"ig-{y}", f"/More/iGaming/Monthly-Net-Proceeds/Monthly-Distribution-Of-Proceeds/{y}", None))
    for y in range(2023, cur + 1):
        out += [(f"vl-fy{y}", f"/More/Video-Lottery/Monthly-Net-Proceeds/Monthly-Proceeds-And-Distribution-Financial-Year/{y}", y),
                (f"tg-fy{y}", f"/More/Table-Games/Revenue-Distribution/Monthly-Proceeds-And-Distribution-Financial-Year/{y}", y),
                (f"sb-fy{y}", f"/Sports-Lottery/Sportsbooks/Monthly-Proceeds-And-Distribution-Financial-Year/{y}", y)]
    for y in range(2024, cur + 1):
        out.append((f"ig-fy{y}", f"/More/iGaming/Revenue-Distribution/Monthly-Proceeds-And-Distribution-Financial-Year/{y}", y))
    return out

def fetch():
    idx = [("index-vl", "/More/Video-Lottery/Monthly-Net-Proceeds"), ("index-ig", "/More/iGaming/Monthly-Net-Proceeds"),
           ("index-tg", "/More/Table-Games/Revenue-Distribution"), ("index-sports", "/Sports-Lottery/Monthly-Net-Proceeds"),
           ("terms-privacy", "/Privacy-Policy"), ("terms", "/Terms-Of-Use")]
    d = archive_dir(STATE)
    cur = current_fy(7)
    for name, path, fy in [(n, p, None) for n, p in idx] + pages():
        have = os.path.exists(os.path.join(d, name + ".html"))
        if have and not name.startswith(("index", "terms")) and (fy is None or not is_open_fy(fy)):
            continue   # closed period (calendar-year pages to 2022, fiscal years before the previous one): already archived
        try:
            get(D + path, dest=name + ".html", state=STATE)
        except SystemExit as e:
            if name.startswith("terms"):
                log("no page", path)
            elif fy == cur and not have and "404" in str(e):
                log("DE: page for the new fiscal year not published yet:", path)   # normal just after rollover
            else:
                raise
        time.sleep(1)

def fy_years(prefix):
    """Fiscal years that have an archived page '<prefix>-fyYYYY.html' (parse reads the archive, not a fixed range)."""
    return sorted(int(m.group(1)) for f in os.listdir(archive_dir(STATE)) if (m := re.fullmatch(prefix + r"-fy(\d{4})\.html", f)))

# ---------------------------------------------------------------- parsing helpers
def tokens(name):
    h = open(os.path.join(archive_dir(STATE), name + ".html"), encoding="utf8", errors="replace").read()
    h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    h = re.sub(r"<[^>]+>", "|", h)
    h = h.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'")
    t = [x.strip() for x in re.sub(r"\s+", " ", h).split("|")]
    return [x for x in t if x]

DATE = re.compile(r"^(?:\d\d/\d\d/\d\d\s*-\s*)?(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})\s*$")
MONTHNAME = re.compile(r"^(JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)(?:[- ,]+((?:20)?\d\d))?$", re.I)
STOP = re.compile(r"^(Fiscal Year Totals?|Total FY.*|Calendar \d{4}|Back to Top|Total (?:Fiscal|Year).*|Year to Date.*)$", re.I)

def blocks(toks):
    """Split a flattened table into (period_marker_match, {LABEL: [list of value lists]}) blocks. A block starts at a
    date (end date) or month-name token and holds label -> following numeric cells until the next label."""
    out, cur, lab = [], None, None
    for t in toks:
        m = DATE.match(t)
        mn = MONTHNAME.match(t)
        if m and cur is not None and DATE.match(cur["marker"]) and date_key(t) < date_key(cur["marker"]):
            continue   # "Full Scale Sports Betting started 6/5/18" footnote inside a block, not a new period
        if m or mn:
            cur = {"marker": t, "vals": {}}
            out.append(cur)
            lab = None
            continue
        if STOP.match(t):
            cur = None
            continue
        if cur is None:
            continue
        if re.fullmatch(r"[-($]*[\d,.]+\)?%?", t) or re.fullmatch(r"-?\$?[\d,.]+", t) or t == "0":
            if lab is not None:
                cur["vals"][lab][-1].append(t)
        else:
            lab = re.sub(r"[*\s]+$", "", t.upper())
            lab = re.sub(r"\s+", " ", lab)
            cur["vals"].setdefault(lab, []).append([])
    return out

def date_key(marker):
    m = DATE.match(marker)
    y = int(m.group(3))
    return (y + 2000 if y < 100 else y, int(m.group(1)), int(m.group(2)))

def end_month(marker, fy=None):
    m = DATE.match(marker)
    if m:
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        return f"{y}-{mo:02d}"
    mn = MONTHNAME.match(marker)
    if mn.group(2):   # "JULY-23" or "July 2024": the year is on the page
        y = int(mn.group(2))
        return f"{y + 2000 if y < 100 else y}-{month_num(mn.group(1)):02d}"
    return fy_month(fy, month_num(marker))

def first(b, label_prefix, which=0):
    """Value lists whose label starts with label_prefix -> the which-th occurrence, as floats (percent cells dropped)."""
    for lab, lists in b["vals"].items():
        if lab.startswith(label_prefix):
            vals = [money(v) for v in lists[which] if not v.endswith("%")]
            return vals
    return None

def total(b, prefix, which=0):
    v = first(b, prefix, which)
    return None if not v else v[-1]

def period_rows(name, fy=None):
    out, seen = [], set()
    for b in blocks(tokens(name)):
        # drop marker-only blocks (a period repeated in a page template or footnote); first block per month wins
        if not any(c for ls in b["vals"].values() for v in ls for c in v if not c.endswith("%")):
            continue
        m = end_month(b["marker"], fy)
        if m in seen:
            continue
        seen.add(m)
        out.append((m, b))
    return out

def sum_months(pairs):
    out = {}
    for m, v in pairs:
        out[m] = out.get(m, 0) + v
    return out

# ---------------------------------------------------------------- verticals
def video_lottery():
    """{month: (net proceeds, source file)}"""
    out = {}
    for y in range(FIRST_YEAR, 2023):
        for m, b in period_rows(f"vl-{y}"):
            out[m] = (total(b, "NET PROCEEDS"), f"de/vl-{y}.html")
    for y in fy_years("vl"):
        for m, b in period_rows(f"vl-fy{y}", fy=y):
            out[m] = (total(b, "NET PROCEEDS"), f"de/vl-fy{y}.html")
    return out

def table_games():
    out = {}
    for y in range(FIRST_YEAR, 2023):
        for m, b in period_rows(f"tg-{y}"):
            out[m] = (total(b, "NET PROCEEDS"), f"de/tg-{y}.html")
    for y in fy_years("tg"):
        for m, b in period_rows(f"tg-fy{y}", fy=y):
            out[m] = (total(b, "NET PROCEEDS"), f"de/tg-fy{y}.html")
    return out

def sports():
    """{month: (revenue, handle, source)} summing sportsbooks and retailers."""
    sb, rt = {}, {}
    for y in range(FIRST_YEAR, 2023):
        for m, b in period_rows(f"sb-{y}"):
            sb[m] = (total(b, "AMOUNT PLAYED"), total(b, "AMOUNT WON"), f"de/sb-{y}.html")
        for m, b in period_rows(f"sr-{y}"):
            rt[m] = (total(b, "AMOUNT PLAYED"), total(b, "AMOUNT WON"), f"de/sr-{y}.html")
    out = {}
    for m in set(sb) | set(rt):
        p = (sb.get(m) or (0, 0, ""))[0] + (rt.get(m) or (0, 0, ""))[0]
        w = (sb.get(m) or (0, 0, ""))[1] + (rt.get(m) or (0, 0, ""))[1]
        out[m] = (p - w, p, (sb.get(m) or rt.get(m))[2])
    for y in fy_years("sb"):
        for m, b in period_rows(f"sb-fy{y}", fy=y):
            p, w = total(b, "SPORTS SALES"), total(b, "AMOUNT WON")
            out[m] = (p - w, p, f"de/sb-fy{y}.html")
    return out

def igaming():
    """{month: (net gaming revenue, promos_deducted, source)}"""
    out = {}
    for y in range(FIRST_YEAR, 2024):
        toks = tokens(f"ig-{y}")
        # one block per month: "<Month>, <year>" ... the grand-total row is the unlabelled row after "Poker Rake & Fee"
        starts = [i for i, t in enumerate(toks) if re.fullmatch(r"(January|February|March|April|May|June|July|August|September|October|November|December), \d{4}", t)]
        for k, i in enumerate(starts):
            seg = toks[i: starts[k + 1] if k + 1 < len(starts) else len(toks)]
            mon = month_num(seg[0].split(",")[0]); yr = int(seg[0].split(",")[1])
            j = next(n for n, t in enumerate(seg) if t.lower().startswith("poker rake"))
            nums = []
            for t in seg[j + 1:]:
                if t.startswith("$"):
                    nums.append(money(t))
                else:
                    break
            # poker row: total, DP, Dover, Harrington (4 values), then grand-total row: played, won, net for total...
            net = nums[4 + 2]
            # check: grand net = table net + video net + poker net (all state totals)
            tab = next(n for n, t in enumerate(seg) if t.lower() == "table games")
            vid = next(n for n, t in enumerate(seg) if t.lower() == "video lottery")
            tn, vn = money(seg[tab + 3]), money(seg[vid + 3])
            assert abs(tn + vn + nums[0] - net) < 1.0, (seg[0], tn, vn, nums[0], net)
            out[f"{yr}-{mon:02d}"] = (net, "unknown", f"de/ig-{y}.html")
    for y in fy_years("ig"):
        for m, b in period_rows(f"ig-fy{y}", fy=y):
            out[m] = (total(b, "TOTAL NET GAMING REVENUE"), "yes", f"de/ig-fy{y}.html")
    return out

def parse():
    out = []
    vl, tg = video_lottery(), table_games()
    for m in sorted(set(vl) | set(tg)):
        if m not in vl:
            raise AssertionError(f"casino month {m} missing video lottery")
        if m not in tg:
            # Apr-May 2020: casinos closed (COVID-19); video lottery rows show 0 and table games have no row
            assert vl[m][0] == 0, f"casino month {m} missing table games"
        t = tg[m] if m in tg else (0, "no table games row, casinos closed")
        out.append(row(STATE, m, "casino", vl[m][0] + t[0], "unknown",
                       "Net Proceeds (amount played less amount won): video lottery + table games",
                       vl[m][1] + "; " + t[1]))
    for m, (rev, handle, src) in sorted(sports().items()):
        out.append(row(STATE, m, "sports", rev, "unknown", "Amount Played (Sports Sales) less Amount Won, before vendor fees", src, handle=handle))
    for m, (rev, promo, src) in sorted(igaming().items()):
        out.append(row(STATE, m, "igaming", rev, promo, "Net Gaming Revenue (total, all platforms)", src))
    return out

def _fy_total(name, label_prefix, marker=r"(?:fiscal year totals?|total fy \d+)"):
    """The page's own fiscal-year total row (total column) for a label."""
    toks = tokens(name)
    i = next(n for n, t in enumerate(toks) if re.fullmatch(marker, t, re.I))
    lab = [n for n in range(i, len(toks)) if toks[n].upper().startswith(label_prefix)][0]
    vals = []
    for t in toks[lab + 1:]:
        if re.match(r"^\$?-?[\d,]+", t):
            vals.append(t)
        else:
            break
    return money(re.sub(r"[^\d$,.()-]", "", [v for v in vals if not v.endswith("%")][-1]))

def selfcheck():
    """Monthly figures must sum to the totals the regulator prints at the foot of the same fiscal-year pages."""
    rows = parse()
    def fy_sum(vertical, first, last, field="revenue"):
        return sum(r[field] for r in rows if r["vertical"] == vertical and first <= r["month"] <= last)
    # video lottery FY2025 (2024-07..2025-06): "Fiscal Year Totals ... Net Proceeds $416,696,818"; table games on its page
    vl_fy = _fy_total("vl-fy2025", "NET PROCEEDS")
    tg_fy = _fy_total("tg-fy2025", "NET PROCEEDS")
    assert vl_fy == 416696818, vl_fy
    assert fy_sum("casino", "2024-07", "2025-06") == vl_fy + tg_fy, (fy_sum("casino", "2024-07", "2025-06"), vl_fy, tg_fy)
    # sports FY2025: Sports Sales 234,758,984 less Amount Won 208,757,952
    sales, won = _fy_total("sb-fy2025", "SPORTS SALES"), _fy_total("sb-fy2025", "AMOUNT WON")
    assert (sales, won) == (234758984, 208757952), (sales, won)
    assert abs(fy_sum("sports", "2024-07", "2025-06", "handle") - sales) <= 2   # months are rounded to whole dollars
    assert abs(fy_sum("sports", "2024-07", "2025-06") - (sales - won)) <= 3
    # iGaming FY2026: Total Net Gaming Revenue $135,928,894
    assert _fy_total("ig-fy2026", "TOTAL NET GAMING REVENUE") == 135928894
    assert fy_sum("igaming", "2025-07", "2026-06") == 135928894
    print("DE selfcheck ok")

if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    selfcheck()
