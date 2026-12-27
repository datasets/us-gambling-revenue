Gambling businesses in the 19 states in this dataset reported about $64 billion in revenue in 2025, almost a third of it from sports betting and online casinos. In 2018 those two made up 2%.

This dataset tracks monthly gambling revenue (roughly, the money bet minus the winnings paid out) by state and type: land-based casinos, sports betting and online casinos. Every figure comes from the state regulator's own reports, from January 2018 to the latest month published.

## What stands out

- **Sports betting and online casinos went from almost nothing to about $20 billion a year.** In the 19 states, they took in under $1 billion in 2018 and $19.7 billion in 2025: $13.1 billion from sports betting and $6.6 billion from online casinos.
- **Casinos still bring in most of the money, but they have grown more slowly.** Casino revenue rose by about a fifth, from $36 billion in 2018 to $44 billion in 2025, not adjusted for inflation.
- **In New Jersey, online casinos now out-earn Atlantic City.** In 2025 New Jersey's online casinos took in $2.91 billion, just ahead of the $2.89 billion won by its casinos. In 2018 online casinos made $300 million.
- **Nevada is still the biggest market.** It took in $15.8 billion in 2025, a quarter of the total, almost all of it in casinos. Pennsylvania ($7.6 billion) and New Jersey ($7 billion) come next.
- **New York is the biggest sports betting market here.** Sports betting there took in $2.6 billion in 2025, ahead of Illinois ($1.5 billion) and Ohio ($1.4 billion).

## Data

- `data/revenue-by-state.csv`: one row per state, month and type, from January 2018 to the latest month published. Columns: `state`, `month`, `vertical` (`casino`, `sports` or `igaming`), `revenue` (US dollars), `handle` (sports only: the total amount bet, where reported), `promos_deducted`, `source_measure` (the regulator's own name for the figure) and `source_file` (the archived file it was read from).
- `data/annual-by-state.csv`: the same by calendar year, with the number of months behind each total.
- `data/annual-totals.csv` and `data/monthly-totals.csv`: sums over the states in the dataset, by type, with the number of states in each sum.
- `data/coverage.csv`: which months each state and type covers, and what each regulator measures.

The three types:

- **casino**: land-based casinos and racinos (racetracks with slot machines): slots, table games and poker. It leaves out sports betting, horse racing, lottery, fantasy sports and video gaming machines outside casinos, such as Illinois's and Louisiana's bar and truck-stop terminals. Ohio's figure covers its four casinos but not its racinos.
- **sports**: sports betting, in person and online.
- **igaming**: online casino games (slots, table games and poker). Five states in this dataset allow them: New Jersey, Pennsylvania, Connecticut, Delaware and Rhode Island. Michigan and West Virginia do too but are not in the dataset.

First month for each state and type, from January 2018. Most run to the month before the latest update; `data/coverage.csv` has the exact first and last month of each.

| State | Casino | Sports betting | Online casino |
|---|---|---|---|
| Connecticut | (tribal only, not included) | Oct 2021– | Oct 2021– |
| Delaware | 2018– | Jun 2018– | 2018– |
| Illinois | 2018– | Mar 2020– | |
| Indiana | 2018– | Sep 2019– | |
| Iowa | 2018– | Aug 2019– | |
| Louisiana | 2018– | Oct 2021– | |
| Maryland | 2018– | Dec 2021– | |
| Massachusetts | 2018– | Feb 2023– | |
| Mississippi | 2018– | Nov 2018– (3 months missing) | |
| Missouri | 2018– | Dec 2025– | |
| Nebraska | Sep 2022– | Jun 2023– | |
| Nevada | 2018– | 2018– | |
| New Jersey | 2018– | Jun 2018– | 2018– |
| New York | 2018– | Jul 2019– | |
| North Carolina | | Mar 2024– | |
| Ohio | 2018– (four casinos) | Jan 2023– | |
| Pennsylvania | 2018– | Nov 2018– | Jul 2019– |
| Rhode Island | 2018– | Nov 2018– | Mar 2024– |
| Virginia | (open since 2022, not included) | Jan 2021– | |

Months when casinos were closed by pandemic orders in spring 2020 are 0 or close to it (Nevada reported about $3 million in each of April and May 2020).

## Caveats

- **Not every state is here.** Michigan, Colorado, West Virginia, Maine, Tennessee, Arizona, New Hampshire and Kansas sports betting are missing because their regulators' websites refuse automated downloads; Kentucky, Washington DC and some smaller markets have no report we could find. Michigan is a large market for all three types. Tribal casinos are not included anywhere, not even the two in Connecticut, whose slot machine revenue the state does publish. Virginia's casinos, open since 2022, are not included either. So the totals here are for the 19 states, not the US. For comparison, the American Gaming Association [puts](https://www.americangaming.org/commercial-gaming-revenue-hits-78-7-billion-in-2025-driving-record-18-1-billion/) US commercial gaming revenue, all states, at $78.7 billion in 2025.
- **States measure revenue differently.** The figure is roughly money bet minus winnings paid everywhere, but regulators differ on what else is subtracted first: free bets and promotional credits, and in a few states federal excise tax or other adjustments (Virginia and Missouri sports betting). We take the figure before promotions where the regulator reports it; `promos_deducted` says which basis each row uses (`no`, `yes` or `unknown` where the regulator does not say). Promotions can be large: in October 2026 Ohio's sports betting revenue was about $130 million before promotions and $98 million after. Compare states with care.
- **Some figures were derived.** Where a regulator reports revenue after promotions and prints the promotions separately, we added them back (Louisiana, Ohio, Missouri and Virginia sports betting; Pennsylvania and New York casino free play). Mississippi's casino total includes sports betting, so we subtracted the sports figure; in six months with no sports report (August to October 2018, March 2021, August 2022 and October 2024) the casino figure still includes sports. Nevada's casino figure is total gaming win minus sports and race books, and includes a small amount of online poker. `source_measure` records each adjustment.
- **Totals grow partly because states join.** Until mid-2018 full sports betting was legal only in Nevada (Delaware had allowed multi-game bets on NFL football since 2009); the other 18 states in this dataset have added it since. The `states_reporting` column shows how many states are in each total.
- **Figures may be revised.** Connecticut, Delaware, Mississippi, Nebraska, New York, North Carolina, Ohio, Pennsylvania and Rhode Island republish cumulative files, which the monthly job downloads again, so their revisions flow through. For the other states each month's report is kept as first downloaded, so later revisions by the regulator are not picked up. Revisions we saw were small.
- **Not adjusted for inflation.**
- **Some regulators change definitions.** Iowa stopped counting promotional play in casino revenue from July 2026, and New Jersey's sports handle switched from all bets taken to completed events from July 2026. Handle and revenue are not always on the same accounting basis, so dividing one by the other may not give a true hold rate. Delaware reports by accounting period; each period is assigned to the month it ends.

## Source and licence

Compiled by DataHub from the monthly reports of 19 state gaming regulators, listed under `sources` in `datapackage.json` and in each state's script in `scripts/states/`. The raw files, retrieved in December 2026, are archived in the GitHub repository under `archive/`.

Licence: this compilation is dedicated to the public domain under the [Open Data Commons Public Domain Dedication and License (PDDL) 1.0](https://opendatacommons.org/licenses/pddl/1-0/). The figures are factual statistics published by US state agencies; facts are not protected by copyright in the US. Connecticut publishes its data as public domain. Most other regulators state no licence. Some sites carry general copyright notices; we quote the relevant terms so you can judge for yourself:

- Louisiana (Department of Public Safety, [terms](https://dps.louisiana.gov/terms.html)): "The usage of data without the expressed written consent of LADPS is a violation of Louisiana copyright and other proprietary rights." and "Site information may be distributed or copied, to the extent provided by law."
- Rhode Island Lottery ([terms](https://www.rilot.com/en-us/about-us/terms-and-conditions.html)): "Any and all use of content, logos and/or other features of this website are prohibited without the written consent of the Rhode Island Lottery."
- North Carolina Lottery Commission ([disclaimer](https://ncgaming.gov/disclaimer/)): "No text, logo, graphic, sound, or image from the Commission’s website may be copied or retransmitted without the express written permission of the Commission."
- Nevada Gaming Control Board ([disclaimer](https://www.gaming.nv.gov/about-us/disclaimer-privacy-policy/)): "no warranty expressed or implied is made regarding accuracy, adequacy, completeness, legality, reliability or usefulness of any information."
- Illinois Gaming Board ([casino reports](https://igb.illinois.gov/casino-gambling/casino-reports.html)): "the Illinois Gaming Board is not accountable for the reliability of disseminated information resulting from changes to the Illinois Gaming Board's data that are made by the user."
- Iowa ([state policies](https://www.iowa.gov/policies)): "all content posted to this site is public information and available to everyone."
- Pennsylvania, Maryland, Massachusetts, Mississippi, Indiana and Virginia show only a general "All rights reserved" copyright line in their site footers; New York's adds that its Lottery trademarks need permission; Delaware, Missouri, New Jersey, Nebraska and Ohio state no terms for their reports.

Please credit the state regulators. This is DataHub's compilation, not an official product of any of them or of the American Gaming Association.

Related: [US gambling spending](https://datahub.io/core/us-gambling-spending), what Americans spend on gambling according to the national accounts.

## Upkeep

Updated monthly. A GitHub Actions job runs on the 26th of each month: it downloads the latest reports from each regulator, rebuilds the data and commits if anything changed. Each state's parser except Connecticut's (an open-data API) checks its figures against totals printed elsewhere in the same reports, and the build fails, publishing nothing, if a month goes missing, a value jumps implausibly or a report changes shape. If one regulator's site is down, the other states still update. The numbers quoted in this README and in the chart descriptions are for 2025 and are updated by hand once a year.
