"""Maryland: Maryland Lottery and Gaming Control Agency (mdgaming.com), monthly revenue reports.

casino  = six casinos (MGM National Harbor, Live!, Horseshoe, Hollywood Perryville, Ocean Downs, Rocky Gap):
          "Gross Terminal Revenue" (VLT = slot machines) + "Table Game Revenue" (banked + non-banked, incl. poker), from the
          "VLT Gaming Revenue - Total" and "Table Game Revenue - Total" pages of each monthly "Casino Revenue Data" PDF
          (from Apr 2026: "Casino Revenue Worksheets": Slot Machines "Total <month>" + Table Games "TOTAL <month> ... Total").
          Sports wagering is separate in Maryland (not inside the casino totals), so nothing is subtracted. No route
          gaming, historical racing or fantasy; Maryland has no iGaming (online casino is not legal).
sports  = "Combined statewide totals" (retail + mobile) of the monthly Sports Wagering workbook; revenue = Handle less Prizes
          Paid (the agency's "Hold" in its Bets-By-Sport table), i.e. before Promotion Play and Other Deductions, which the
          agency subtracts to reach "Taxable Win" (= "handle less prizes paid less promotional play redeemed less other
          deductions"; handle "including promotional play, if any"). promos_deducted="no". Hold is by wagers placed in the
          month even if the event is unsettled, so it is revised in later months only inside the agency's own files;
          each month here is read from its own month's file. Retail launched Dec 2021, mobile Nov 2022.
Measure for casino: the agency does not say whether free play is netted from "Gross Terminal Revenue" -> "unknown".
History: casino Jan 2018 onward (files earlier than that exist back to 2010 but were not read); sports from launch.
Known breaks and notes:
  * Apr-May 2020: casinos closed 16 Mar-19 Jun 2020, no PDF; the agency's posts say FY revenue was unchanged (0). June 2020
    is the reopening month (4 of 6 casinos reopened 19 Jun, 2 on 26 Jun).
  * Oct 2022: table games $99.8M (agency headline "$212.9 Million ... New Record"), about twice a normal month; this is
    consistent with the calendar-YTD columns of the Sep/Oct/Nov 2022 files, so kept as published.
  * Aug 2021 PDF has two month columns (July, August); the August column is used.
  * Feb 2026 sports data was posted only as an accessible PDF, not XLSX; parsed from the PDF.
  * Casino files before 2019 are "press release" PDFs with the same statewide totals.
Files are found by scraping the agency's list pages (casino and sports "all financial reports"), then each post's
wp-content/uploads link.
"""
import json, os, re, time
from common import archive_dir, get, log, pdftext, money, row, month_num

STATE = "MD"
SOURCES = [
    {"title": "Maryland Lottery and Gaming, Casino Revenue Reports", "path": "https://www.mdgaming.com/marylands-casinos/revenue-reports/"},
    {"title": "Maryland Lottery and Gaming, Sports Wagering Revenue Reports", "path": "https://www.mdgaming.com/maryland-sports-wagering/revenue-reports/"},
]
B = "https://www.mdgaming.com/marylands-casinos/revenue-reports/"

def fetch_section(sub, base, min_upload_year=2018, pages=7):
    d = archive_dir(STATE)
    os.makedirs(os.path.join(d, sub), exist_ok=True)
    posts = []
    lists = [base] + [base + "all-financial-reports/"] + [base + f"all-financial-reports/page/{n}/" for n in range(2, pages + 1)]
    for i, p in enumerate(lists):
        h = get(p, dest=f"{sub}/list{i}.html", state=STATE).decode("utf8", "replace")
        time.sleep(1)
        for u in re.findall(r"<a href=['\"](https://www\.mdgaming\.com/[^'\"]*)['\"][^>]*title=['\"]", h):
            if u not in posts:
                posts.append(u)
    manifest = []
    for u in posts:
        slug = u.rstrip("/").split("/")[-1]
        path = f"{sub}/post-{slug}.html"
        if os.path.exists(os.path.join(d, path)):
            h = open(os.path.join(d, path), encoding="utf8").read()
        else:
            h = get(u, dest=path, state=STATE).decode("utf8", "replace")
            time.sleep(1)
        links = [l for l in dict.fromkeys(re.findall(r'href=["\']([^"\']*/wp-content/uploads/[^"\']*\.(?:pdf|xlsx?))["\']', h, re.I))]
        if not links:
            log("no file link in", u)
            continue
        links = [l if l.startswith("http") else "https://www.mdgaming.com" + l for l in links]
        yr = int(re.search(r"/uploads/(\d{4})/", links[0]).group(1))
        if yr < min_upload_year:
            break
        for l in links:
            fn = l.split("/")[-1]
            dest = f"{sub}/{l.split('/uploads/')[1].replace('/', '_')}"
            if not os.path.exists(os.path.join(d, dest)):
                get(l, dest=dest, state=STATE)
                time.sleep(1)
            manifest.append({"post": u, "url": l, "file": dest})
    # the list pages only reach back a limited number of posts, so keep earlier manifest entries (their files stay in archive/)
    mpath = os.path.join(d, f"{sub}-manifest.json")
    old = json.load(open(mpath)) if os.path.exists(mpath) else []
    have = {x["file"] for x in manifest}
    manifest += [x for x in old if x["file"] not in have and os.path.exists(os.path.join(d, x["file"]))]
    json.dump(manifest, open(mpath, "w"), indent=1)
    log(len(manifest), sub, "files")

def fetch():
    get("https://www.mdgaming.com/publicly-available-records/", dest="publicly-available-records.html", state=STATE)
    fetch_section("casino", B)
    fetch_section("sports", "https://www.mdgaming.com/maryland-sports-wagering/revenue-reports/")

MONTH_YEAR = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d\d)\b")
AMT = re.compile(r"\$\s?(-?[\d,]+\.\d\d)")

def casino_file(path):
    """(month 'YYYY-MM', slots/VLT revenue, table game revenue) from one monthly casino PDF, statewide totals."""
    t = pdftext(path)
    if "VLT Gaming Revenue - Total" in t:
        # two layouts of the same statement; first page: "VLT Gaming Revenue - Total", then "Table Game Revenue - Total"
        i = t.index("VLT Gaming Revenue - Total")
        j = t.index("Table Game Revenue - Total")
        # the Aug 2021 file has two month columns (July, August) before the YTD columns: take the last month's column
        hdr = t[i:t.index("Gross Terminal Revenue", i)]
        mos = MONTH_YEAR.findall(hdr)
        mo = mos[-1]
        m = f"{mo[1]}-{month_num(mo[0]):02d}"
        slots = money(AMT.findall(t[t.index("Gross Terminal Revenue", i):])[len(mos) - 1])
        tmo = MONTH_YEAR.search(t[j:j + 400])
        assert (tmo.group(2), month_num(tmo.group(1))) == (mo[1], month_num(mo[0])), "VLT and table game months differ"
        tables = money(AMT.search(t[t.index("Gross Terminal Revenue", j):]).group(1))
        return m, slots, tables
    # 2026 worksheet layout: "<Month> <YYYY> Casino Revenue Worksheet - SLOT MACHINES" / "... - TABLE GAMES"
    i = t.index("SLOT MACHINES")
    j = t.index("TABLE GAMES")
    mo = MONTH_YEAR.search(t[:i + 100])
    m = f"{mo.group(2)}-{month_num(mo.group(1)):02d}"
    line = next(l for l in t[i:j].splitlines() if re.match(r"\s*Total\s+" + mo.group(1), l))
    slots = money(AMT.search(line).group(1))
    line = next(l for l in t[j:].splitlines() if re.match(r"\s*TOTAL\s+" + mo.group(1), l, re.I))
    amts = AMT.findall(line)
    tables = money(amts[2])     # banked + non-banked; columns are banked, non-banked, total, ETF, local, casino share
    assert abs(money(amts[0]) + money(amts[1]) - tables) < 1, line
    return m, slots, tables

def casino_rows():
    d = archive_dir(STATE)
    man = json.load(open(os.path.join(d, "casino-manifest.json")))
    best = {}
    for x in man:
        if not x["file"].endswith(".pdf"):
            continue
        m, slots, tables = casino_file(os.path.join(d, x["file"]))
        # later upload (restatement) wins over an earlier file for the same month
        if m not in best or x["file"][:7] > best[m][2][:7]:
            if m in best and abs(best[m][0] + best[m][1] - slots - tables) > 1:
                log("MD casino restated", m, best[m][2], x["file"])
            best[m] = (slots, tables, x["file"])
    return best

def selfcheck():
    """Monthly figures must add up to the year-to-date totals printed in the agency's latest files."""
    rows = parse()
    def total(vertical, first, last, field="revenue"):
        return sum(r[field] for r in rows if r["vertical"] == vertical and first <= r["month"] <= last)
    # Oct 2026 worksheet: FY2027 to date slot machines $452,184,720.97 + table games $176,848,003.65 (Jul-Oct 2026)
    assert abs(total("casino", "2026-07", "2026-10") - (452184720.97 + 176848003.65)) < 4
    # Nov 2025 data file: calendar-year-to-date VLT $1,242,960,124.32 + table games $544,139,617.59 (Jan-Nov 2025)
    assert abs(total("casino", "2025-01", "2025-11") - (1242960124.32 + 544139617.59)) < 12
    # Oct 2026 sports file: FYTD handle $2,324,612,156.25 and prizes paid $2,092,933,836.75 (Jul-Oct 2026)
    assert abs(total("sports", "2026-07", "2026-10", "handle") - 2324612156.25) < 4
    assert abs(total("sports", "2026-07", "2026-10") - (2324612156.25 - 2092933836.75)) < 4
    # headline of the agency's Oct 2026 post: "Maryland Casinos Generate $159.7 Million in Gaming Revenue During October"
    assert round(total("casino", "2026-10", "2026-10") / 1e6, 1) == 159.7
    print("MD selfcheck ok")

def sports_file(path):
    """(month, handle, prizes paid, promotion play) statewide, retail + mobile, from one monthly sports workbook (or
    the accessible PDF the agency posted instead for Feb 2026). Taxable Win in the agency's file is handle - prizes -
    promotion play - other deductions; this module takes handle - prizes (before the deductions)."""
    if path.endswith(".pdf"):
        t = pdftext(path)
        mo = MONTH_YEAR.search(t)
        m = f"{mo.group(2)}-{month_num(mo.group(1)):02d}"
        lines = t.splitlines()
        k = next(n for n, l in enumerate(lines) if l.strip() == "Mobile and Retail")
        a = [money(x) for x in AMT.findall(lines[k - 1])]
        assert lines[k - 1].strip().startswith(mo.group(1)), lines[k - 1]
        return m, a[0], a[1], a[2]
    import openpyxl, datetime
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    for ws in wb.worksheets:
        rows = [[c for c in r if c is not None] for r in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if r]
        dates = [c for r in rows for c in r if isinstance(c, datetime.datetime)]
        for r in rows:
            if isinstance(r[0], str) and r[0].strip().lower() in ("combined", "mobile and retail"):
                nums = [c for c in r[1:] if isinstance(c, (int, float))]
                # nums: handle, prizes paid, hold %, promotion play, other deductions, taxable win, contributions...
                handle, prizes, promo = nums[0], nums[1], nums[3]
                return f"{dates[0].year}-{dates[0].month:02d}", handle, prizes, promo
    raise AssertionError("no combined row in " + path)

def sports_rows():
    d = archive_dir(STATE)
    man = json.load(open(os.path.join(d, "sports-manifest.json")))
    best = {}
    for x in man:
        m, handle, prizes, promo = sports_file(os.path.join(d, x["file"]))
        if m not in best or x["file"][:7] > best[m][3][:7]:
            best[m] = (handle, prizes, promo, x["file"])
    return best

def closure_rows():
    """Apr-May 2020: no monthly PDF (casinos closed 16 Mar - 19 Jun 2020). The agency's own posts say FY2020 revenue
    "remained unchanged in April" and the FY-to-date total through May is the same $1,245,029,239, so both months are 0."""
    d = archive_dir(STATE)
    def text(name):
        h = open(os.path.join(d, "casino", name), encoding="utf8").read()
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))
    a = text("post-closure-of-maryland-casinos-reduces-revenues-contributions-to-the-state.html")
    assert "remained unchanged in April" in a and "$1,245,029,239" in a
    b = text("post-casino-revenues-contributions-to-the-state-down-more-than-20-compared-to-last-year.html")
    assert "through May 2020" in b and "$1,245,029,239" in b      # same FY-to-date total as through April: May was 0 too
    return {"2020-04": (0, "casino/post-closure-of-maryland-casinos-reduces-revenues-contributions-to-the-state.html"),
            "2020-05": (0, "casino/post-casino-revenues-contributions-to-the-state-down-more-than-20-compared-to-last-year.html")}

def parse():
    out = []
    for m, (rev, f) in sorted(closure_rows().items()):
        out.append(row(STATE, m, "casino", rev, "unknown", "Zero: agency news post says gaming revenue unchanged (no monthly PDF; casinos closed Mar 16 - Jun 19, 2020: FY-to-date total unchanged)", "md/" + f))
    for m, (slots, tables, f) in sorted(casino_rows().items()):
        out.append(row(STATE, m, "casino", slots + tables, "unknown",
                       "Gross Terminal Revenue (VLT slots) + Table Game Revenue", "md/" + f))
    for m, (handle, prizes, promo, f) in sorted(sports_rows().items()):
        out.append(row(STATE, m, "sports", handle - prizes, "no", "Handle less Prizes Paid (before Promotion Play and Other Deductions)",
                       "md/" + f, handle=handle))
    return out

if __name__ == "__main__":
    selfcheck()
