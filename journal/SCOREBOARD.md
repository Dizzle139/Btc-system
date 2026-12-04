# Scoreboard

_Updated 2026-12-03. Reference metric for our progress. A trade WINS if it reaches +10% before a daily close beyond the stop._

## Live (since v4 went live, 2026-12-03)

| Spotted | Passed (traded) | Won | Failed | Open | Filtered out |
|---|---|---|---|---|---|
| 1 | 0 | 0 | 0 | 0 | 1 |

## Whole history 2011-2026 (current rules, as tested)

**System Score 28** (accuracy 88%, capture 12% = 34 of 279 moves of 10%+, filter 68%). Trades 6.7 a year; high grade 3.2 a year at 94%.

| | Spotted | Passed | Won | Failed | Win rate | Filtered out | ...would have won | High grade | ...won |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 225 | 102 | 90 | 12 | 88% | 123 | 60 | 49 | 46 |
| S1 | 5 | 5 | 5 | 0 | 100% | 0 | 0 | 0 | 0 |
| S2 | 7 | 6 | 5 | 1 | 83% | 1 | 1 | 5 | 4 |
| S4 | 18 | 9 | 8 | 1 | 89% | 9 | 8 | 0 | 0 |
| S5 | 7 | 2 | 2 | 0 | 100% | 5 | 2 | 1 | 1 |
| S6 | 83 | 35 | 30 | 5 | 86% | 48 | 24 | 22 | 21 |
| WR | 25 | 18 | 16 | 2 | 89% | 7 | 5 | 1 | 1 |
| BD | 80 | 27 | 24 | 3 | 89% | 53 | 20 | 20 | 19 |

## Version log

| Version | Date | Change | Score | Accuracy | Capture | Trades/yr | High grade/yr |
|---|---|---|---|---|---|---|---|
| v1 | 2026-11-29 | S1, S2, S4, S5, S6, WR + trend/bias filter | 26 | 88% | 11% | 5.0 | 2.0 |
| v2 | 2026-11-29 | + BD breakdown short | 31 | 83% | 14% | 7.9 | 3.5 |
| v3 | 2026-11-29 | + 25% stop cap, split exit (half at +10%, rest at 3R, stop to entry) | 27 | 83% | 12% | 7.1 | 3.2 |
| v3+ | 2026-12-02 | + bull-market trend-resume context alert (not a trade) | 27 | 83% | 12% | 7.1 | 3.2 |
| v4 | 2026-12-03 | S4 filter = bias only; BD only in the bear phase | 28 | 88% | 12% | 6.7 | 3.2 |