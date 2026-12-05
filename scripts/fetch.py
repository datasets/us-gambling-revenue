#!/usr/bin/env python3
"""Downloads each state regulator's files into archive/<xx>/. Usage: python3 scripts/fetch.py [xx ...] (default: all
states in scripts/states/). Run from the dataset root."""
import importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "states"))

def state_modules(only=None):
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "states")
    names = sorted(f[:-3] for f in os.listdir(here) if f.endswith(".py") and not f.startswith("_"))
    return [importlib.import_module(n) for n in names if not only or n in only]

if __name__ == "__main__":
    failed = []
    for mod in state_modules(sys.argv[1:]):
        print(f"fetch {mod.STATE}", file=sys.stderr)
        try:
            mod.fetch()
        except SystemExit as e:
            print(f"  {mod.STATE} FAILED: {e}", file=sys.stderr)
            failed.append(mod.STATE)
    if failed:
        sys.exit(f"fetch failed for: {', '.join(failed)}")
