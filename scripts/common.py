"""Shared helpers for the per-state modules in scripts/states/.

Each state module (scripts/states/<xx>.py, xx = lower-case USPS code) defines:

  STATE = "PA"
  SOURCES = [{"title": ..., "path": ...}]   # regulator pages the data come from
  def fetch(): ...      # download the regulator's files into archive/<xx>/ (via get())
  def parse(): ...      # read archive/<xx>/ only, return a list of row() dicts

parse() must not touch the network, so the build is reproducible from archive/.
"""
import datetime, os, re, subprocess, sys, time, urllib.request, urllib.error

UA = "datahub-commons-refresh/1.0 (+https://github.com/datasets; hello@datahub.io)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERTICALS = ("casino", "sports", "igaming")
PROMOS = ("yes", "no", "unknown")

def archive_dir(state):
    d = os.path.join(ROOT, "archive", state.lower())
    os.makedirs(d, exist_ok=True)
    return d

def get(url, dest=None, state=None, data=None, headers=None, expect=None, retries=2):
    """GET (or POST when data is given) with the house User-Agent. Returns bytes; writes them to
    archive/<state>/<dest> when dest is given. expect: a substring the content-type must contain
    (e.g. "pdf", "sheet", "json") so an HTML error page served with 200 fails loudly."""
    h = {"User-Agent": UA}
    h.update(headers or {})
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read()
                ctype = r.headers.get("content-type", "")
            break
        except urllib.error.HTTPError as e:
            if e.code in (403, 404) or attempt == retries:
                raise SystemExit(f"fetch failed {e.code}: {url}")
        except urllib.error.URLError as e:
            if attempt == retries:
                raise SystemExit(f"fetch failed {e}: {url}")
        time.sleep(3)
    if expect and expect not in ctype:
        raise SystemExit(f"unexpected content-type {ctype!r} (wanted {expect}): {url}")
    if dest:
        with open(os.path.join(archive_dir(state), dest), "wb") as f:
            f.write(body)
    return body

def pdftext(path):
    """Text of a PDF with layout kept (poppler's pdftotext -layout)."""
    return subprocess.run(["pdftotext", "-layout", path, "-"], check=True, capture_output=True, text=True).stdout

def money(s):
    """'$1,234,567.89', '(1,234)', '-' -> float (negative for parentheses); '' or '-' -> None."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip().replace("$", "").replace(",", "").replace(" ", "")
    if s in ("", "-", "--", "—", "N/A", "n/a"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    v = float(s)
    return -v if neg else v

def row(state, month, vertical, revenue, promos_deducted, source_measure, source_file, handle=None):
    """One output row. month 'YYYY-MM'; revenue and handle in US dollars (rounded to whole dollars);
    promos_deducted: 'yes' if promotional credits were subtracted from revenue, 'no' if not, 'unknown'.
    source_measure: the regulator's own label for the figure (e.g. 'Gross Revenue (Taxable)').
    source_file: archive-relative path of the file the figure was read from."""
    assert re.fullmatch(r"(19|20)\d\d-(0[1-9]|1[0-2])", month), month
    assert vertical in VERTICALS, vertical
    assert promos_deducted in PROMOS, promos_deducted
    assert revenue is not None
    return {
        "state": state, "month": month, "vertical": vertical,
        "revenue": round(revenue), "handle": None if handle is None else round(handle),
        "promos_deducted": promos_deducted, "source_measure": source_measure, "source_file": source_file,
    }

MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}

def month_num(name):
    """'Oct', 'October', 'oct.' -> 10."""
    n = name.strip().lower().rstrip(".")
    for full, i in MONTHS.items():
        if full.startswith(n[:3]):
            return i
    raise ValueError(name)

def fy_month(fy_end_year, month, fy_start_month=7):
    """Calendar 'YYYY-MM' for a month in a fiscal year ending in fy_end_year that starts in fy_start_month."""
    year = fy_end_year - 1 if month >= fy_start_month else fy_end_year
    return f"{year}-{month:02d}"

def current_fy(start_month=7, today=None):
    """Year in which the current fiscal year ENDS (start_month=1 -> the calendar year). Derived from the clock."""
    t = today or datetime.date.today()
    return t.year + (1 if start_month > 1 and t.month >= start_month else 0)

def is_open_fy(fy, start_month=7):
    """True for the current and the previous fiscal (or calendar) year: regulators revise these, so re-fetch them;
    older years are closed and files already in archive/ are kept as they are."""
    return fy >= current_fy(start_month) - 1

def log(*a):
    print(*a, file=sys.stderr)
