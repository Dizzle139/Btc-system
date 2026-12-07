# Quality control — every signal checked against its written rule

_Data to 2026-11-30. Independent re-check from raw candles, the zone list and the structure events. Regenerate: `python research/moves/qc_audit.py`._

| Setup | Signals | Pass | Rule breaks | Quality flags | Traded | Traded with a rule break |
|---|---|---|---|---|---|---|
| S6 | 46 | 46 | 0 | 30 | 10 | 0 |
| BD | 78 | 78 | 0 | 7 | 26 | 0 |
| S1 | 5 | 5 | 0 | 0 | 5 | 0 |
| WR | 25 | 25 | 0 | 10 | 19 | 0 |
| S4 | 18 | 18 | 0 | 4 | 12 | 0 |
| S2 | 3 | 3 | 0 | 0 | 0 | 0 |
| S5 | 2 | 2 | 0 | 0 | 0 | 0 |

## Rule breaks (most common)


## Quality flags

- 23× entry is X% below the zone
- 13× before the first halving
- 10× entry is X% above the zone
- 8× zone is only X% tall
- 3× zone formed N days before the setup
- 2× flipped zone formed N days earlier
- 1× weekly zone formed N days before the setup

## Every traded signal with a break or flag

| Entry | Setup | Side | Result | Rule breaks | Quality flags |
|---|---|---|---|---|---|
| 2012-03-18 | S4 | long | won | - | before the first halving (Nov 2012): the halving clock has no phase |
| 2012-04-22 | S4 | long | won | - | before the first halving (Nov 2012): the halving clock has no phase |
| 2012-05-06 | S4 | long | won | - | before the first halving (Nov 2012): the halving clock has no phase |
| 2012-05-20 | S4 | long | won | - | before the first halving (Nov 2012): the halving clock has no phase |
| 2014-08-31 | S6 | short | won | - | entry is 8.9% below the zone (price had already fallen far before the break) |
| 2014-10-23 | S6 | short | won | - | entry is 11.9% below the zone (price had already fallen far before the break) |
| 2015-01-03 | BD | short | won | - | flipped zone formed 421 days earlier |
| 2017-01-31 | WR | long | won | - | entry is 8.6% above the zone |
| 2017-09-27 | WR | long | won | - | entry is 10.5% above the zone |
| 2018-01-30 | S6 | short | won | - | entry is 18.3% below the zone (price had already fallen far before the break) |
| 2018-03-09 | S6 | short | won | - | entry is 24.0% below the zone (price had already fallen far before the break) |
| 2018-06-10 | S6 | short | won | - | entry is 14.1% below the zone (price had already fallen far before the break) |
| 2018-11-19 | BD | short | won | - | flipped zone formed 405 days earlier |
| 2019-10-23 | S6 | short | won | - | entry is 17.1% below the zone (price had already fallen far before the break) |
| 2020-06-11 | S6 | short | failed | - | entry is 10.4% below the zone (price had already fallen far before the break) |
| 2021-06-13 | WR | long | failed | - | entry is 8.9% above the zone |
| 2022-09-06 | S6 | short | failed | - | entry is 8.4% below the zone (price had already fallen far before the break) |
| 2024-07-15 | WR | long | won | - | entry is 9.2% above the zone |
| 2024-08-23 | WR | long | won | - | entry is 8.0% above the zone |
| 2024-10-14 | WR | long | won | - | entry is 11.4% above the zone |
| 2025-03-19 | WR | long | won | - | entry is 8.2% above the zone |
| 2025-04-21 | WR | long | won | - | entry is 9.0% above the zone |