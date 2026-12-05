# Provenance

Raw files from 19 state gaming regulators, downloaded by `scripts/fetch.py` (one module per state in `scripts/states/`) with the User-Agent `datahub-commons-refresh/1.0 (+https://github.com/datasets; hello@datahub.io)`. First retrieved 2026-12-05; the monthly GitHub Actions job adds and refreshes files. Each subfolder holds one regulator's reports, the index pages they were found on and, where one exists, its terms or disclaimer page. Each state module's docstring records the regulator, the exact measure used, what is included and excluded, history start, known breaks and anything skipped.

Redaction: `il/casino-reports-page.html` embedded a Mapbox access token belonging to the Illinois site's web developer; it was replaced with `REDACTED-MAPBOX-TOKEN`. Nothing else was changed in any archived file.

Not used: the American Gaming Association's Commercial Gaming Revenue Tracker. Its website refuses automated access (Cloudflare challenge, HTTP 403, 2026-12-05) and its spreadsheet, the Commercial Gaming Database, is provided to AGA members "for their exclusive, internal use".

Not reachable with the house User-Agent on 2026-12-05 (HTTP 403, not worked around): Michigan Gaming Control Board, Colorado Division of Gaming, West Virginia Lottery, Maine Gambling Control Unit, Tennessee Sports Wagering Council, Arizona Department of Gaming, New Hampshire Lottery, Kansas Lottery (sports betting). No monthly report found: Kentucky, Washington DC, Virginia casinos (news releases only).
