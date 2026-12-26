#!/usr/bin/env python3
"""Builds data/*.csv from archive/ by running each state module's parse(). Fails if a check breaks.
Usage: python3 scripts/build.py [xx ...] (a subset only prints its rows' checks; it does not write data/).
Needs openpyxl and poppler's pdftotext. Run from the dataset root."""
import csv, datetime, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import state_modules
from common import ROOT, VERTICALS

FIELDS = ["state", "month", "vertical", "revenue", "handle", "promos_deducted", "source_measure", "source_file"]
LAST_MONTH = datetime.date.today().strftime("%Y-%m")  # no row may be later than this
FIRST_MONTH = "2018-01"  # common start: the year sports betting was legalised outside Nevada

def months_between(a, b):
    y, m = map(int, a.split("-"))
    out = []
    while f"{y}-{m:02d}" <= b:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out

def check(rows, fail, known_gaps):
    seen = set()
    by = defaultdict(dict)
    for r in rows:
        k = (r["state"], r["month"], r["vertical"])
        if k in seen:
            fail.append(f"duplicate {k}")
        seen.add(k)
        if r["month"] > LAST_MONTH:
            fail.append(f"future month {k}")
        if r["vertical"] != "sports" and r["revenue"] < 0:
            fail.append(f"negative {r['vertical']} revenue {k}: {r['revenue']}")
        by[(r["state"], r["vertical"])][r["month"]] = r
    for (st, v), ms in by.items():
        first, last = min(ms), max(ms)
        gaps = [m for m in months_between(first, last) if m not in ms and m not in known_gaps.get((st, v), ())]
        if gaps:
            fail.append(f"{st} {v}: {len(gaps)} missing months between {first} and {last}: {gaps[:6]}")
        # a month more than 3x or under a third of its neighbours' median is likely a parse error
        # (casino only; sports and igaming swing too much at launch)
        if v == "casino":
            seq = [ms[m]["revenue"] for m in sorted(ms)]
            for i, x in enumerate(seq):
                nb = sorted(seq[max(0, i - 3):i] + seq[i + 1:i + 4])
                if len(nb) >= 4 and nb[len(nb) // 2] > 0:
                    med = nb[len(nb) // 2]
                    if (x > 3 * med or x < med / 3) and not ("2020-03" <= sorted(ms)[i] <= "2021-06"):
                        fail.append(f"{st} casino {sorted(ms)[i]}: {x:,} vs neighbour median {med:,}")
    return by

def write(path, fields, rows):
    with open(os.path.join(ROOT, path), "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r[k]) for k in fields})

if __name__ == "__main__":
    only = sys.argv[1:]
    rows, fail, known_gaps = [], [], {}
    for mod in state_modules(only):
        # KNOWN_GAPS = {"sports": ["2021-03", ...]}: months the regulator never published, left out of the data
        for v, months in getattr(mod, "KNOWN_GAPS", {}).items():
            known_gaps[(mod.STATE, v)] = set(months)
        got = mod.parse()
        if not got:
            fail.append(f"{mod.STATE}: no rows")
        if any(r["state"] != mod.STATE for r in got):
            fail.append(f"{mod.STATE}: rows for another state")
        rows += [r for r in got if r["month"] >= FIRST_MONTH]
    rows.sort(key=lambda r: (r["state"], r["vertical"], r["month"]))
    by = check(rows, fail, known_gaps)
    for (st, v), ms in sorted(by.items()):
        print(f"{st} {v:8} {min(ms)}..{max(ms)} {len(ms):4} months  latest {ms[max(ms)]['revenue']:>14,}", file=sys.stderr)
    if fail:
        sys.exit("CHECKS FAILED:\n  " + "\n  ".join(fail))
    if only:
        sys.exit(0)
    write("data/revenue-by-state.csv", FIELDS, rows)
    tot = defaultdict(lambda: [0, 0])
    for r in rows:
        t = tot[(r["month"], r["vertical"])]
        t[0] += r["revenue"]
        t[1] += 1
    write("data/monthly-totals.csv", ["month", "vertical", "revenue", "states_reporting"],
          [{"month": m, "vertical": v, "revenue": t[0], "states_reporting": t[1]} for (m, v), t in sorted(tot.items())])
    # calendar years: totals by vertical (complete years only) and by state
    # a year counts as complete only once every state and type has its December
    behind = min(max(ms) for ms in by.values())
    last_full = str(int(behind[:4]) - (0 if behind.endswith("-12") else 1))
    yr = defaultdict(lambda: [0, set()])
    ys = defaultdict(lambda: [0, 0])
    for r in rows:
        y = r["month"][:4]
        if y > last_full:
            continue
        yr[(y, r["vertical"])][0] += r["revenue"]
        yr[(y, r["vertical"])][1].add(r["state"])
        ys[(y, r["state"], r["vertical"])][0] += r["revenue"]
        ys[(y, r["state"], r["vertical"])][1] += 1
    bn = lambda x: round(x / 1e9, 3)
    write("data/annual-totals.csv", ["year", "vertical", "revenue", "revenue_billions", "states_reporting"],
          [{"year": y, "vertical": v, "revenue": t[0], "revenue_billions": bn(t[0]), "states_reporting": len(t[1])}
           for (y, v), t in sorted(yr.items())])
    write("data/annual-by-state.csv", ["year", "state", "vertical", "revenue", "revenue_billions", "months"],
          [{"year": y, "state": st, "vertical": v, "revenue": t[0], "revenue_billions": bn(t[0]), "months": t[1]}
           for (y, st, v), t in sorted(ys.items())])
    cov = []
    for (st, v), ms in sorted(by.items()):
        last = ms[max(ms)]
        cov.append({"state": st, "vertical": v, "first_month": min(ms), "last_month": max(ms), "months": len(ms),
                    "source_measure": last["source_measure"], "promos_deducted": last["promos_deducted"]})
    write("data/coverage.csv", ["state", "vertical", "first_month", "last_month", "months", "source_measure",
                                "promos_deducted"], cov)
    # keep datapackage.json's sources in step with the state modules
    import json
    dp_path = os.path.join(ROOT, "datapackage.json")
    if os.path.exists(dp_path):
        dp = json.load(open(dp_path, encoding="utf8"))
        dp["sources"] = [src for mod in state_modules() for src in mod.SOURCES]
        with open(dp_path, "w", encoding="utf8") as f:
            json.dump(dp, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"wrote {len(rows)} rows", file=sys.stderr)
