"""Connecticut: online casino gaming and sports wagering (online and retail), Department of Consumer Protection, published
on data.ct.gov (Socrata, public domain). One row per licensee per month; summed to the state here. Connecticut's
casinos are tribal and report no commercial land-based revenue, so there is no casino vertical."""
import csv, io, json, os
from collections import defaultdict
from common import archive_dir, get, row

STATE = "CT"
SOURCES = [
    {"title": "Connecticut Department of Consumer Protection, Selected Online Casino Gaming Data (data.ct.gov)",
     "path": "https://data.ct.gov/d/imqd-at3c"},
    {"title": "Connecticut Department of Consumer Protection, Selected Online Sport Wagering Data (data.ct.gov)",
     "path": "https://data.ct.gov/d/xf6g-659c"},
    {"title": "Connecticut Department of Consumer Protection, Schedule of Selected Retail Sports Wagering Data (data.ct.gov)",
     "path": "https://data.ct.gov/d/yb54-t38r"},
]
# vertical -> data.ct.gov dataset ids; sports = online + retail. The retail dataset reuses the online column name
# online_sports_wagering_win for its win.
DATASETS = {"igaming": ["imqd-at3c"], "sports": ["xf6g-659c", "yb54-t38r"]}

def fetch():
    for ident in sum(DATASETS.values(), []):
        get(f"https://data.ct.gov/resource/{ident}.json?$limit=50000&$order=month_ending",
            dest=f"{ident}.json", state=STATE, expect="json")
        get(f"https://data.ct.gov/api/views/{ident}.json", dest=f"{ident}-metadata.json", state=STATE, expect="json")

def parse():
    out = []
    for vertical, idents in DATASETS.items():
        win_field = "online_casino_gaming_win" if vertical == "igaming" else "online_sports_wagering_win"
        win, handle = defaultdict(float), defaultdict(float)
        for ident in idents:
            for r in json.load(open(os.path.join(archive_dir(STATE), f"{ident}.json"))):
                m = r["month_ending"][:7]
                win[m] += float(r[win_field])
                handle[m] += float(r["wagers"])
        label = "Online casino gaming win" if vertical == "igaming" else "Sports wagering win, online and retail"
        for m in sorted(win):
            out.append(row(STATE, m, vertical, win[m], "no", label + " (before promotional deductions)",
                           ";".join(f"ct/{i}.json" for i in idents), handle=handle[m] if vertical == "sports" else None))
    return out
