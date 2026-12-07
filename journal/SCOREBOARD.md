# Scoreboard

_Updated 2026-12-06. Reference metric for our progress. A trade WINS if it reaches +10% before a daily close beyond the stop._

## Live (since v4 went live, 2026-12-03)

| Spotted | Passed (traded) | Won | Failed | Open | Filtered out |
|---|---|---|---|---|---|
| 1 | 0 | 0 | 0 | 0 | 1 |

Verdicts are frozen as they were on the day; later rule changes do not rewrite this record.
Filtered out on the day but would have won: 1 (S6 2026-12-03)

## Whole history 2011-2026 (current rules, as tested)

**System Score 25** (accuracy 90%, capture 11% = 30 of 279 moves of 10%+, filter 64%). Trades 4.5 a year; high grade 1.1 a year at 94%.

| | Spotted | Passed | Won | Failed | Win rate | Filtered out | ...would have won | High grade | ...won |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 178 | 69 | 62 | 7 | 90% | 109 | 57 | 17 | 16 |
| S1 | 5 | 5 | 5 | 0 | 100% | 0 | 0 | 0 | 0 |
| S2 | 3 | 0 | 0 | 0 | - | 3 | 2 | 0 | 0 |
| S4 | 18 | 10 | 9 | 1 | 90% | 8 | 7 | 0 | 0 |
| S5 | 2 | 0 | 0 | 0 | - | 2 | 1 | 0 | 0 |
| S6 | 48 | 11 | 9 | 2 | 82% | 37 | 23 | 4 | 4 |
| WR | 25 | 18 | 16 | 2 | 89% | 7 | 5 | 0 | 0 |
| BD | 77 | 25 | 23 | 2 | 92% | 52 | 19 | 13 | 12 |

## Version log

| Version | Date | Change | Score | Accuracy | Capture | Trades/yr | High grade/yr |
|---|---|---|---|---|---|---|---|
| v1 | 2026-11-29 | S1, S2, S4, S5, S6, WR + trend/bias filter | 26 | 88% | 11% | 5.0 | 2.0 |
| v2 | 2026-11-29 | + BD breakdown short | 31 | 83% | 14% | 7.9 | 3.5 |
| v3 | 2026-11-29 | + 25% stop cap, split exit (half at +10%, rest at 3R, stop to entry) | 27 | 83% | 12% | 7.1 | 3.2 |
| v3+ | 2026-12-02 | + bull-market trend-resume context alert (not a trade) | 27 | 83% | 12% | 7.1 | 3.2 |
| v4 | 2026-12-03 | S4 filter = bias only; BD only in the bear phase | 28 | 88% | 12% | 6.7 | 3.2 |
| v5 | 2026-12-07 | bias steps aside when today has no precedent (no-precedent guard) | 28 | 88% | 13% | 6.8 | 2.1 |
| v6 | 2026-12-07 | tiers (S2, S5 log only); one trade per day per direction (48 duplicates merged) | 28 | 87% | 12% | 5.1 | 1.2 |
| v7 | 2026-12-07 | QC: no halving phase before Nov 2012; zones under 0.5% not traded; chasing warning; all results measured from the signal close | 25 | 90% | 11% | 4.4 | 1.1 |
| v8 | 2026-12-07 | stops: daily close beyond the level + a real safety stop order 8% beyond (accuracy 90%, worst loss -38.6% vs -42.5%) | 25 | 90% | 11% | 4.4 | 1.1 |