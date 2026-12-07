# Stress test v10 + up-move study — 2026-12-07

_Live system v10. Data: Bitstamp daily, Aug 2011 – Dec 6 2026. Every test uses the live rules (setups, trend + bias filter,
no leaning-up shorts, 30% stop cap, close-based stop + 8% safety order, split exit, size = 10% ÷ stop distance).
Scripts: research/moves/stress_v10.py, upmove_study.py, upmove_rules.py, upmove_dipthrust.py, upmove_winners.py._

## 1. Graded score sheet

| Area | What was tested | Result | Grade |
|---|---|---|---|
| Accuracy | 92 closed trades, +10% before the stop | 92% (95% 2011–18 / 90% 2019–26); 90% range 88–97% | **A** |
| Edge vs luck | Each trade vs random entries in the same half, side, bias cell and stop width | 92% vs 73% random (+20 points); z = 4.4; both halves +19 / +21 | **A** |
| Execution | Next-day open, 0.2% fees, 0.5% slippage, one day late | Worst case 91% (95/88); profit per trade +12.8% → +12.6% | **A** |
| Risk | Losing streaks, worst trade, account drawdown (normal size 20% of the account = 2% risk at a 10% stop) | Longest losing streak 1; worst trade −21%; avg loss −15.3% vs avg win +15.1%; max drawdown 4.0% (95% of 5,000 reshuffles under 6.9%); account ×5.2 since 2011 (11.4%/yr at this small size) | **A** |
| Setting robustness | 18 settings each moved both ways | All stay 87–94%. Most sensitive: TH volume 2.0x (87%), safety order 5% (87% since 2019), zone filter 1.5x (86% since 2019) | **B+** |
| Stability over time | Rolling 3-year accuracy | 83–100%; soft patch 2019–2021 (83–86%); last 3 years 100% (17/17) | **B** |
| Opportunity capture | Share of the 279 moves of 10%+ caught before half done | 15%; ~6 trades a year | **D** |
| Forward proof | Live record since Dec 3 2026 | 0 trades yet (1 short correctly blocked) | **Incomplete** |
| Over-fitting risk | Rules refined 10 times on the same history | Edge vs random is large and in both halves, but expect live accuracy below 92% | **C** |

**Overall: B+.** Accurate, hard to break with costs or settings, very low drawdown. The weak spots are capture (we sit out most moves) and the lack of live proof.

### Record by setup
| Setup | Trades | Won | vs random | Avg per trade |
|---|---|---|---|---|
| BD (short) | 21 | 95% | 79% | +14.0% |
| TH (long) | 26 | 92% | 68% | +13.4% |
| S4 (long) | 12 | 92% | 70% | +10.4% |
| WR (long) | 19 | 89% | 78% | +17.0% |
| S6 (short) | 9 | 89% | 74% | +5.3% |
| S1 (long) | 5 | 100% | 51% | +8.4% |

## 2. Faults and risks (only the ones that carry weight)
1. **Over-fitting (high weight).** Ten versions were tuned on the same 15 years. Fix: freeze the rules; judge by the live record; change only with a test in both halves. Treat 80–90% as the realistic live range.
2. **Low capture (high weight for the goal).** 15% of 10%+ moves. Structural limit: only 53 of the 139 up-moves still had 10%+ left after the first daily CHoCH/BOS, so a daily-close system can reach at most ~40% of up-moves.
3. **TH depends on its volume threshold (medium).** 2.5x was picked after a grid; at 2.0x system accuracy falls to 87%. Fix: keep it SECONDARY until the live record confirms it.
4. **Soft patch 2019–21 (medium).** 83–86% over 3 years. Not a fault in a rule; a reminder that streaks of weaker years happen.
5. **One data source (low–medium).** The TradingView export is the same Bitstamp feed, so there is no independent check. Fix later: a second exchange's daily candles.
6. **S6 earns little (low).** 89% accuracy but +5.3% per trade (wins rarely run past +10%).

## 3. Up-move study — what creates a 10%+ move up
**Answer key:** 139 daily-close up-moves of 10%+. 77 start in a normal bull market (bull phase, above the weekly EMA200; median +28.5% in 12 days). That is where we miss most.

**What the low looks like (median):** price falls ~17% over 20 days, RSI drops to ~36, volume spikes to 1.4x on the low day; the next day is already +4.8%; the rally then runs on BELOW-average volume (0.8x).

**Finding 1 — the "bottom signs" describe every dip, not the turn.** At the lows these are common: oversold RSI (5x more than normal), 3+ red days (4–6x), a sweep of the 20-day low (4–7x), volume spike (2–3.5x), touching a bullish FVG/OB (1.5–2x). But on all the days they appear, price goes +10% before −10% no more often than on any day in that market. Only RSI bullish divergence passed in both halves, and it is rare (2% of lows before 2019).

**Finding 2 — buying the confirmed dip has no edge in bull markets.** 36 dip-plus-confirmation rules (pullback 10/15/20%, 1–3 exhaustion signs, 4 triggers) and 18 dip-plus-volume rules: the best one picked on 2011–18 failed on 2019–26 (68% vs 72% random). Random longs in bull markets already win 70–79%; dip-buying only matches that and would cut system accuracy to 86–88%. Not adopted.

**Finding 3 — the edge is STRENGTH, not weakness.** What our winning longs share at entry: daily structure already turned up (TH 100%, WR 100%, S4 83%), RSI ~59 (not oversold), volume above average (median 1.7x), 58% at a new 20-day closing high. TH fires inside only 24 of the 139 moves, but 20 of those still had 10%+ left (median 29% left), against 53 of 93 for a plain CHoCH/BOS. **The quality of the confirmation matters more than how early it comes.**

**The principles that line up for an up-move (cumulative alignment):**
1. Cycle: halving bull phase (the bias cells: up-first 60–96%).
2. Higher-timeframe: not fighting the weekly trend / weekly EMA200 (already in the filter).
3. Structure: the daily structure has turned up (a CHoCH/BOS has happened).
4. Demand: a high-volume up close (2x+ normal) — buyers showing up.
5. Strength: a close at a new 20-day high (price leaving the base, not bouncing inside it).
TH is items 1+3+4+5; adding 2 through the filter gives 92%.

**Watch list (not adopted):** deep pullback 20%+ then a daily CHoCH/BOS in the bull phase: 89% vs 78% (9 trades) and 81% vs 74% (16 trades). Passes the old rule but not the pre-set method for this study.

## 4. Proposed next steps (for approval)
1. Freeze v10 rules; let the live record build (scoreboard already tracks it).
2. Test a WEEKLY version of the strength principle (weekly close at a new 10-week high on 2x weekly volume, bull phase) — a second strength long, slower, for bigger moves.
3. Log the watch-list deep-pullback long as LOG ONLY (no alert) to gather forward evidence.
4. Add a second exchange's candles as an independent data check.
