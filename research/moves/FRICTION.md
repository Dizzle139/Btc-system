# Friction report — live system

_Data to 2026-12-06. Regenerate: `python research/moves/friction_report.py`._

## 1. Summary

System Score **32** (2011–18: 28, 2019–26: 37) · accuracy 92% · capture 15% (41 of 279 moves) · filter 69% · 6.1 trades/yr · high grade 19 (95%)

## 2. Where it works — by market setting (traded signals)

| Bias setting | Side | Traded | Won | Win rate |
|---|---|---|---|---|
| BEARISH | long | 1 | 1 | 100% |
| BEARISH | short | 28 | 27 | 96% |
| BULLISH | long | 4 | 4 | 100% |
| BULLISH | short | 1 | 1 | 100% |
| LEANING | long | 8 | 7 | 88% |
| NEUTRAL | long | 49 | 45 | 92% |
| NEUTRAL | short | 2 | 1 | 50% |

## 3. By year

| Year | Traded | Won | Failed | 10%+ moves | Caught |
|---|---|---|---|---|---|
| 2011 | 0 | 0 | 0 | 18 | 0 |
| 2012 | 4 | 4 | 0 | 20 | 2 |
| 2013 | 3 | 3 | 0 | 26 | 1 |
| 2014 | 9 | 9 | 0 | 19 | 4 |
| 2015 | 5 | 5 | 0 | 12 | 2 |
| 2016 | 7 | 6 | 1 | 7 | 2 |
| 2017 | 3 | 3 | 0 | 28 | 3 |
| 2018 | 9 | 8 | 1 | 20 | 4 |
| 2019 | 7 | 6 | 1 | 24 | 3 |
| 2020 | 6 | 5 | 1 | 18 | 2 |
| 2021 | 5 | 4 | 1 | 29 | 4 |
| 2022 | 9 | 8 | 1 | 21 | 5 |
| 2023 | 8 | 7 | 1 | 6 | 2 |
| 2024 | 8 | 8 | 0 | 14 | 2 |
| 2025 | 6 | 6 | 0 | 10 | 2 |
| 2026 | 4 | 4 | 0 | 7 | 3 |

## 4. Every failed trade

| Date | Setup | Side | Setting | Stop away | Best move before the stop | Note |
|---|---|---|---|---|---|---|
| 2016-01-07 | WR | long | NEUTRAL | 14.3% | 1.8% | went against at once |
| 2018-10-29 | BD | short | BEARISH | 3.2% | 1.1% | went against at once |
| 2019-06-26 | TH | long | NEUTRAL | 10.9% | 3.4% |  |
| 2020-06-11 | S6 | short | NEUTRAL | 10.6% | 4.7% |  |
| 2021-06-13 | WR | long | NEUTRAL | 20.8% | 6.0% |  |
| 2022-10-23 | S4 | long | LEANING | 7.7% | 9.7% | nearly made it |
| 2023-06-21 | TH | long | NEUTRAL | 6.1% | 6.0% |  |

Failures by setting: NEUTRAL long: 4, BEARISH short: 1, NEUTRAL short: 1, LEANING long: 1

## 5. Friction — what each filter rule costs

Signals the filter turned down, grouped by the rule that said no.

| Rule that said no | Turned down | Would have won | Would have failed | Win rate of what it blocked |
|---|---|---|---|---|
| against the trend | 45 | 20 | 25 | 44% |
| S6 grade (no bear phase, no volume) | 20 | 10 | 10 | 50% |
| BD only in the bear phase | 16 | 7 | 9 | 44% |
| zone thinner than 0.5% - not a real zone | 10 | 6 | 4 | 60% |
| stop more than 25% away (stop cap) | 8 | 7 | 1 | 88% |
| short in a leaning-up market | 7 | 5 | 2 | 71% |
| against the bias | 3 | 1 | 2 | 33% |
| log-only setup (S2/S5) | 2 | 1 | 1 | 50% |

Overall: the filter turned down 111 signals; 57 would have won (51%). Traded signals won 92%.
A rule whose blocked signals win close to the traded rate is costing us winners; one near 50% or below is doing its job.

## 6. Blind spots — moves of 10%+ we did not catch

| | Up-moves | Down-moves |
|---|---|---|
| caught | 28 | 13 |
| filtered | 4 | 19 |
| late | 14 | 51 |
| no signal | 93 | 57 |
| too fast for a daily-close system (halfway within 3 days) | 57 | 64 |

Catchable moves with NO signal, by setting at the move's start:

| Setting | Up | Down |
|---|---|---|
| BEARISH | 10 | 3 |
| BULLISH | 1 | 0 |
| LEANING | 10 | 4 |
| NEUTRAL | 24 | 11 |

Biggest misses (30%+), 62 moves:

| Start | Direction | Size | Why missed | Setting |
|---|---|---|---|---|
| 2011-08-20 | down | -31.6% | no signal | BEARISH |
| 2011-09-04 | down | -45.4% | no signal | LEANING |
| 2011-09-25 | down | -35.7% | late (fast) | LEANING |
| 2011-10-10 | down | -50.3% | filtered | LEANING |
| 2011-10-20 | up | 87.5% | no signal | LEANING |
| 2011-11-21 | up | 33.3% | no signal (fast) | LEANING |
| 2011-12-03 | up | 138.9% | no signal | LEANING |
| 2012-02-03 | down | -32.9% | late | LEANING |
| 2012-08-16 | down | -39.9% | late (fast) | BEARISH |
| 2012-08-19 | up | 60.0% | no signal | LEANING |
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
| 2015-01-09 | down | -41.7% | no signal | BEARISH |
| 2015-01-14 | up | 60.3% | no signal | LEANING |
| 2015-02-05 | up | 36.8% | no signal | LEANING |
| 2015-07-12 | down | -32.5% | filtered | NEUTRAL |
| 2015-11-11 | up | 49.9% | no signal | NEUTRAL |
| 2017-01-04 | down | -30.2% | late (fast) | NEUTRAL |
| 2017-05-27 | up | 44.7% | no signal | NEUTRAL |
| 2017-06-20 | down | -30.0% | no signal | NEUTRAL |
| 2017-07-16 | up | 49.9% | no signal | NEUTRAL |
| 2017-07-26 | up | 94.9% | no signal | NEUTRAL |
| 2017-09-01 | down | -34.4% | no signal | NEUTRAL |
| 2017-11-12 | up | 182.8% | no signal | NEUTRAL |
| 2017-12-09 | up | 31.4% | no signal | NEUTRAL |
| 2017-12-30 | up | 35.7% | no signal | NEUTRAL |
| 2018-01-06 | down | -34.7% | late | NEUTRAL |
| 2018-02-05 | up | 63.4% | no signal | BEARISH |
| 2018-03-04 | down | -31.4% | late | BEARISH |
| 2018-04-06 | up | 48.4% | filtered | BEARISH |
| 2018-06-28 | up | 43.7% | no signal | BEARISH |
| 2019-06-09 | up | 69.3% | late | NEUTRAL |
| 2019-09-03 | down | -30.0% | late | NEUTRAL |
| 2020-02-14 | down | -53.3% | filtered | NEUTRAL |
| 2020-03-16 | up | 34.5% | no signal (fast) | BULLISH |
| 2020-04-15 | up | 51.1% | late | NEUTRAL |
| 2020-06-27 | up | 36.5% | late | NEUTRAL |
| 2021-01-27 | up | 89.0% | no signal | NEUTRAL |
| 2021-02-28 | up | 35.2% | no signal | NEUTRAL |
| 2021-05-08 | down | -37.6% | filtered | NEUTRAL |
| 2021-09-21 | up | 62.6% | no signal | NEUTRAL |
| 2023-03-10 | up | 50.8% | no signal | BULLISH |
| 2024-01-22 | up | 85.0% | late | NEUTRAL |
| 2025-10-06 | down | -32.1% | filtered | NEUTRAL |
| 2026-06-30 | up | 47.9% | late | LEANING |