# Friction report — live system

_Data to 2026-11-30. Regenerate: `python research/moves/friction_report.py`._

## 1. Summary

System Score **28** (2011–18: 23, 2019–26: 32) · accuracy 87% · capture 12% (34 of 279 moves) · filter 66% · 5.1 trades/yr · high grade 19 (95%)

## 2. Where it works — by market setting (traded signals)

| Bias setting | Side | Traded | Won | Win rate |
|---|---|---|---|---|
| BEARISH | long | 1 | 1 | 100% |
| BEARISH | short | 30 | 28 | 93% |
| BULLISH | long | 1 | 1 | 100% |
| LEANING | long | 6 | 5 | 83% |
| LEANING | short | 12 | 8 | 67% |
| NEUTRAL | long | 25 | 23 | 92% |
| NEUTRAL | short | 3 | 2 | 67% |

## 3. By year

| Year | Traded | Won | Failed | 10%+ moves | Caught |
|---|---|---|---|---|---|
| 2011 | 2 | 2 | 0 | 18 | 1 |
| 2012 | 6 | 5 | 1 | 20 | 2 |
| 2013 | 0 | 0 | 0 | 26 | 0 |
| 2014 | 9 | 8 | 1 | 19 | 3 |
| 2015 | 4 | 4 | 0 | 12 | 2 |
| 2016 | 5 | 4 | 1 | 7 | 2 |
| 2017 | 1 | 1 | 0 | 28 | 1 |
| 2018 | 9 | 7 | 2 | 20 | 4 |
| 2019 | 2 | 2 | 0 | 24 | 1 |
| 2020 | 1 | 0 | 1 | 18 | 0 |
| 2021 | 4 | 3 | 1 | 29 | 3 |
| 2022 | 12 | 10 | 2 | 21 | 5 |
| 2023 | 5 | 5 | 0 | 6 | 2 |
| 2024 | 7 | 7 | 0 | 14 | 3 |
| 2025 | 6 | 6 | 0 | 10 | 2 |
| 2026 | 5 | 4 | 1 | 7 | 3 |

## 4. Every failed trade

| Date | Setup | Side | Setting | Stop away | Best move before the stop | Note |
|---|---|---|---|---|---|---|
| 2012-03-19 | BD | short | LEANING | 11.2% | 5.8% |  |
| 2014-06-24 | S6 | short | BEARISH | 6.9% | 3.4% |  |
| 2016-01-07 | WR | long | NEUTRAL | 14.3% | 1.8% | went against at once |
| 2018-10-29 | BD | short | BEARISH | 3.2% | 1.1% | went against at once |
| 2018-12-06 | BD | short | LEANING | 22.1% | 9.2% | nearly made it |
| 2020-06-11 | S6 | short | NEUTRAL | 10.6% | 4.7% |  |
| 2021-06-13 | WR | long | NEUTRAL | 20.8% | 5.9% |  |
| 2022-09-06 | S6 | short | LEANING | 11.9% | 1.4% | went against at once |
| 2022-10-23 | S4 | long | LEANING | 7.7% | 9.7% | nearly made it |
| 2026-02-23 | S6 | short | LEANING | 9.9% | 3.3% |  |

Failures by setting: LEANING short: 4, BEARISH short: 2, NEUTRAL long: 2, NEUTRAL short: 1, LEANING long: 1

## 5. Friction — what each filter rule costs

Signals the filter turned down, grouped by the rule that said no.

| Rule that said no | Turned down | Would have won | Would have failed | Win rate of what it blocked |
|---|---|---|---|---|
| against the trend | 44 | 20 | 24 | 45% |
| S6 grade (no bear phase, no volume) | 23 | 11 | 12 | 48% |
| stop more than 25% away (stop cap) | 17 | 14 | 3 | 82% |
| BD only in the bear phase | 11 | 5 | 6 | 45% |
| against the bias | 2 | 0 | 2 | 0% |
| log-only setup (S2/S5) | 2 | 1 | 1 | 50% |

Overall: the filter turned down 99 signals; 51 would have won (52%). Traded signals won 87%.
A rule whose blocked signals win close to the traded rate is costing us winners; one near 50% or below is doing its job.

## 6. Blind spots — moves of 10%+ we did not catch

| | Up-moves | Down-moves |
|---|---|---|
| caught | 16 | 18 |
| filtered | 5 | 14 |
| late | 7 | 51 |
| no signal | 111 | 57 |
| too fast for a daily-close system (halfway within 3 days) | 57 | 64 |

Catchable moves with NO signal, by setting at the move's start:

| Setting | Up | Down |
|---|---|---|
| BEARISH | 11 | 3 |
| BULLISH | 4 | 0 |
| LEANING | 11 | 4 |
| NEUTRAL | 35 | 11 |

Biggest misses (30%+), 74 moves:

| Start | Direction | Size | Why missed | Setting |
|---|---|---|---|---|
| 2011-08-20 | down | -31.6% | no signal | BEARISH |
| 2011-09-04 | down | -45.4% | no signal | LEANING |
| 2011-09-25 | down | -35.7% | late (fast) | LEANING |
| 2011-10-20 | up | 87.5% | no signal | LEANING |
| 2011-11-21 | up | 33.3% | no signal (fast) | LEANING |
| 2011-12-03 | up | 138.9% | no signal | LEANING |
| 2012-02-03 | down | -32.9% | late | LEANING |
| 2012-08-16 | down | -39.9% | late (fast) | BEARISH |
| 2012-08-19 | up | 60.0% | no signal | LEANING |
| 2012-10-26 | up | 622.3% | no signal | BEARISH |
| 2013-03-23 | up | 258.4% | no signal | NEUTRAL |
| 2013-04-09 | down | -63.6% | no signal (fast) | NEUTRAL |
| 2013-04-11 | up | 31.8% | no signal (fast) | NEUTRAL |
| 2013-04-12 | down | -38.0% | no signal (fast) | NEUTRAL |
| 2013-04-16 | up | 118.8% | no signal (fast) | NEUTRAL |
| 2013-04-29 | down | -31.6% | no signal (fast) | NEUTRAL |
| 2013-05-03 | up | 32.9% | no signal (fast) | NEUTRAL |
| 2013-05-29 | down | -49.1% | late | NEUTRAL |
| 2013-07-06 | up | 97.0% | filtered | NEUTRAL |
| 2013-10-02 | up | 96.4% | no signal | NEUTRAL |
| 2013-10-26 | up | 272.6% | no signal | NEUTRAL |
| 2013-11-19 | up | 111.2% | no signal | NEUTRAL |
| 2013-12-04 | down | -38.8% | late (fast) | NEUTRAL |
| 2013-12-07 | up | 41.2% | no signal (fast) | NEUTRAL |
| 2013-12-10 | down | -46.9% | late | NEUTRAL |
| 2013-12-18 | up | 31.7% | no signal (fast) | NEUTRAL |
| 2013-12-21 | up | 54.5% | filtered | NEUTRAL |
| 2014-01-11 | down | -32.6% | no signal | NEUTRAL |
| 2014-03-03 | down | -46.4% | late | NEUTRAL |
| 2014-04-10 | up | 46.0% | no signal | NEUTRAL |
| 2014-05-06 | up | 56.6% | no signal | NEUTRAL |
| 2015-01-09 | down | -41.7% | no signal | BEARISH |
| 2015-01-14 | up | 60.3% | no signal | LEANING |
| 2015-02-05 | up | 36.8% | no signal | LEANING |
| 2015-04-14 | up | 43.9% | no signal | LEANING |
| 2015-07-12 | down | -32.5% | filtered | NEUTRAL |
| 2015-11-11 | up | 49.9% | no signal | NEUTRAL |
| 2017-01-04 | down | -30.2% | late (fast) | NEUTRAL |
| 2017-03-24 | up | 160.5% | no signal | NEUTRAL |
| 2017-05-27 | up | 44.7% | no signal | NEUTRAL |
| 2017-06-20 | down | -30.0% | no signal | NEUTRAL |
| 2017-07-16 | up | 49.9% | no signal | NEUTRAL |
| 2017-07-26 | up | 94.9% | no signal | NEUTRAL |
| 2017-09-01 | down | -34.4% | no signal | NEUTRAL |
| 2017-09-22 | up | 106.3% | filtered | NEUTRAL |
| 2017-11-12 | up | 182.8% | no signal | NEUTRAL |
| 2017-12-09 | up | 31.4% | no signal | NEUTRAL |
| 2017-12-30 | up | 35.7% | no signal | NEUTRAL |
| 2018-01-06 | down | -34.7% | late | NEUTRAL |
| 2018-01-20 | down | -46.2% | filtered | BEARISH |
| 2018-02-05 | up | 63.4% | no signal | BEARISH |
| 2018-03-04 | down | -31.4% | late | BEARISH |
| 2018-04-06 | up | 48.4% | filtered | BEARISH |
| 2018-06-28 | up | 43.7% | no signal | BEARISH |
| 2019-03-04 | up | 121.9% | no signal | BULLISH |
| 2019-06-09 | up | 69.3% | no signal | NEUTRAL |
| 2019-09-03 | down | -30.0% | late | NEUTRAL |
| 2019-12-17 | up | 56.7% | no signal | NEUTRAL |
| 2020-02-14 | down | -53.3% | filtered | NEUTRAL |
| 2020-03-16 | up | 34.5% | no signal (fast) | BULLISH |
| 2020-04-15 | up | 51.1% | no signal | NEUTRAL |
| 2020-06-27 | up | 36.5% | no signal | NEUTRAL |
| 2020-09-08 | up | 89.3% | no signal | NEUTRAL |
| 2020-11-27 | up | 137.1% | no signal | NEUTRAL |
| 2021-01-27 | up | 89.0% | no signal | NEUTRAL |
| 2021-02-28 | up | 35.2% | no signal | NEUTRAL |
| 2021-05-08 | down | -37.6% | filtered | NEUTRAL |
| 2021-07-20 | up | 77.0% | no signal | NEUTRAL |
| 2021-09-21 | up | 62.6% | no signal | NEUTRAL |
| 2022-11-21 | up | 57.6% | no signal | BULLISH |
| 2023-03-10 | up | 50.8% | no signal | BULLISH |
| 2024-01-22 | up | 85.0% | no signal | NEUTRAL |
| 2025-10-06 | down | -32.1% | filtered | NEUTRAL |
| 2026-06-30 | up | 47.9% | late | LEANING |