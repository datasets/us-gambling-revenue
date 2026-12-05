# Fact check

Reviewer: Codex `gpt-6.1-sol` (independent; read-only on the repo and archive), 2026-12-05. Recompute command: `python3 scripts/factcheck.py`.

Verdict: data PASS (every README and view number recomputed from data/*.csv; 21 cells across 10 states and 2018-2026 matched the archived regulator files, including adjustments). Write-up FAIL on wording; all must-fixes applied:
- Mississippi months where casino still includes sports: disclosed.
- "Americans lost" framing replaced with "reported revenue"; measure differences (promotions, Virginia/Missouri deductions) disclosed in README and field description.
- Revision policy described as implemented (cumulative-file states refresh; others kept as first downloaded).
- Closure months: "0 or close to it" (Nevada about $3 million in April and May 2020).
- Rhode Island refresh bug (cumulative FY files not re-downloaded): fixed.
Should-fixes applied: cron day, Nebraska sports end, PA/NY casino free-play add-backs, Nevada online poker, NJ handle/revenue basis, New York trademark line, Connecticut has no selfcheck, Illinois $1.5 billion, NC quote typography.

Headline (2025, 19 states): total $63.63bn; casino $43.94bn; sports $13.12bn; igaming $6.56bn; sports+igaming 30.9% (2018: 2.0%). NJ igaming $2,911,241,318 vs casino $2,894,141,795. Nevada $15.77bn, 24.8%.
