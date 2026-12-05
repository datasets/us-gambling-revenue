#!/usr/bin/env python3
"""Recomputes every number quoted in README.md and datapackage.json from data/*.csv. Run from the dataset root."""
import csv
from collections import defaultdict
a = defaultdict(float)
for r in csv.DictReader(open("data/annual-by-state.csv")):
    a[(int(r["year"]), r["state"], r["vertical"])] += float(r["revenue"])
def tot(y, state=None, v=None):
    return sum(x for (yy, s, vv), x in a.items() if yy == y and (state is None or s == state) and (v is None or vv == v))
for y in (2018, 2025):
    t = tot(y); o = tot(y, v="sports") + tot(y, v="igaming")
    print(f"{y}: total {t/1e9:.2f}bn; casino {tot(y, v='casino')/1e9:.2f}; sports {tot(y, v='sports')/1e9:.2f}; "
          f"igaming {tot(y, v='igaming')/1e9:.2f}; sports+igaming {o/1e9:.2f} = {o/t:.1%}")
print(f"casino growth 2018-2025: {tot(2025, v='casino')/tot(2018, v='casino')-1:.1%}")
print(f"NJ igaming 2025 {tot(2025,'NJ','igaming'):,.0f}; NJ casino 2025 {tot(2025,'NJ','casino'):,.0f}; NJ igaming 2018 {tot(2018,'NJ','igaming'):,.0f}; ratio {tot(2025,'NJ','igaming')/tot(2018,'NJ','igaming'):.1f}x")
print(f"NJ casino 2019 {tot(2019,'NJ','casino'):,.0f} -> 2025 growth {tot(2025,'NJ','casino')/tot(2019,'NJ','casino')-1:.1%}")
print(f"NV 2025 {tot(2025,'NV')/1e9:.2f}bn = {tot(2025,'NV')/tot(2025):.1%} of total; casino share of NV {tot(2025,'NV','casino')/tot(2025,'NV'):.1%}")
for s in ("PA", "NJ"):
    print(f"{s} 2025 total {tot(2025, s)/1e9:.2f}bn")
sp = sorted(((tot(2025, s, 'sports'), s) for s in {k[1] for k in a}), reverse=True)[:3]
print("top sports 2025:", [(s, round(x/1e9, 2)) for x, s in sp])
states = {k[1] for k in a}; sports_states = {k[1] for k in a if k[2] == "sports"}
print(f"states {len(states)}; with sports {len(sports_states)}; with igaming {sorted({k[1] for k in a if k[2]=='igaming'})}")
m = {(r["state"], r["month"], r["vertical"]): r for r in csv.DictReader(open("data/revenue-by-state.csv"))}
print("OH sports 2026-10:", m[("OH", "2026-10", "sports")]["revenue"], m[("OH", "2026-10", "sports")]["source_measure"])
print("rows:", len(m))
