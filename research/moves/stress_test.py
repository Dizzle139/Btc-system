"""Stress tests 2-6 on the live system (bot/setuplib.py + setupwatch.verdict = trend + bias filter).
2 Execution: entry at the NEXT day's open instead of the signal close, 0.1% fee each side. Plan: take profit at +10%
  (also +20%), exit on the first close beyond the stop, or at day 120. Expectancy in % and in R (R = stop distance).
3 Risk: losing streaks, worst loss, worst drawdown of a 1%-risk-per-trade account (trades taken one at a time).
4 Sensitivity: each setting moved up and down; does the result keep its sign in both halves?
5 Coverage: of the 278 daily-close moves of 10%+, how many had a kept signal in the right direction before the move
  was half done?
6 Confidence: bootstrap 90% range of the key win rates."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot")); sys.path.insert(0, str(HERE))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True)
M, S = setuplib.all_signals(d)
C, O, n, dates = M.C, M.O, M.n, M.dates
HALF = lambda i: "2011-18" if dates[i] < "2019-01-01" else "2019-26"
FEE = 0.001
OUT = {}

def trade(s, target=10, next_open=True, horizon=120):
    e, side, stop = s["entry_i"], s["side"], s["stop"]
    if next_open:
        if e + 1 >= n: return None
        px, j0 = O[e + 1], e + 1
    else:
        px, j0 = C[e], e
    risk = abs(px / stop - 1)
    if (side > 0 and px <= stop) or (side < 0 and px >= stop): return dict(ret=-FEE * 2 * 100, R=-1.0, risk=risk * 100, res="stop at entry", days=0, done=True)
    for j in range(j0 + (0 if next_open else 1), min(n, j0 + horizon)):
        g = (C[j] / px - 1) * side
        if (side > 0 and C[j] < stop) or (side < 0 and C[j] > stop):
            r = g - 2 * FEE; return dict(ret=r * 100, R=r / risk, risk=risk * 100, res="stop", days=j - e, done=True)
        hi = (H_[j] / px - 1) if side > 0 else (1 - L_[j] / px)
        if hi >= target / 100:
            r = target / 100 - 2 * FEE; return dict(ret=r * 100, R=r / risk, risk=risk * 100, res="target", days=j - e, done=True)
    if j0 + horizon >= n: return None          # still open
    g = (C[min(n - 1, j0 + horizon - 1)] / px - 1) * side - 2 * FEE
    return dict(ret=g * 100, R=g / risk, risk=risk * 100, res="time", days=horizon, done=True)
H_, L_ = M.H, M.L

kept = [s for s in S if s["entry_i"] is not None and setupwatch.verdict(s).startswith("VALID")]
skipped = [s for s in S if s["entry_i"] is not None and not setupwatch.verdict(s).startswith("VALID")]
withb = [s for s in kept if s["ctx"]["bias_with"]]

def book(sigs, target=10, next_open=True):
    rows = []
    for s in sigs:
        t = trade(s, target, next_open)
        if t: rows.append(dict(t, setup=s["setup"], day=s["entry_day"], half=HALF(s["entry_i"]), i=s["entry_i"]))
    return rows
def summ(rows):
    if not rows: return dict(n=0)
    r = np.array([x["ret"] for x in rows]); R = np.array([x["R"] for x in rows]); w = np.array([x["res"] == "target" for x in rows])
    # losing streak and drawdown, trades taken one at a time (skip a signal while a trade is open), 1% risk each
    seq, busy = [], -1
    for x in sorted(rows, key=lambda x: x["i"]):
        if x["i"] <= busy: continue
        seq.append(x); busy = x["i"] + x["days"]
    eq, peak, dd, streak, worst_streak = 1.0, 1.0, 0.0, 0, 0
    for x in seq:
        eq *= 1 + 0.01 * x["R"]; peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
        streak = streak + 1 if x["R"] < 0 else 0; worst_streak = max(worst_streak, streak)
    return dict(n=len(rows), target_hit=round(100 * w.mean()), avg_ret=round(r.mean(), 2), avg_R=round(R.mean(), 2), median_risk=round(float(np.median([x["risk"] for x in rows])), 1),
                worst=round(r.min(), 1), taken_one_at_a_time=len(seq), worst_losing_streak=worst_streak, max_drawdown_1pct_risk=round(100 * dd, 1),
                growth_1pct_risk=round(100 * (eq - 1), 1))
def by_half(rows): return {h: summ([x for x in rows if x["half"] == h]) for h in ("2011-18", "2019-26")}

# 2 + 3 execution and risk
OUT["execution"] = {}
for lab, sigs in (("kept (trade)", kept), ("kept + with bias", withb), ("skipped by filter", skipped)):
    for tgt in (10, 20):
        for no in (False, True):
            OUT["execution"][f"{lab} | target {tgt}% | {'next open' if no else 'signal close'}"] = by_half(book(sigs, tgt, no))
OUT["by_setup"] = {k: by_half(book([s for s in kept if s["setup"] == k], 10, True)) for k in ("S1", "S2", "S4", "S5", "S6", "WR")}
OUT["by_year"] = {}
for x in book(kept, 10, True):
    y = x["day"][:4]; OUT["by_year"].setdefault(y, [0, 0]); OUT["by_year"][y][0 if x["res"] == "target" else 1] += 1

# 6 bootstrap
rng = np.random.default_rng(7)
def boot(rows):
    w = np.array([x["res"] == "target" for x in rows], float)
    if len(w) < 5: return None
    b = [rng.choice(w, len(w)).mean() for _ in range(4000)]
    return [round(100 * np.percentile(b, 5)), round(100 * np.percentile(b, 95))]
OUT["bootstrap_90pct"] = {f"{lab} {h}": boot([x for x in book(sigs, 10, True) if x["half"] == h])
                          for lab, sigs in (("kept", kept), ("with bias", withb), ("S6", [s for s in kept if s["setup"] == "S6"])) for h in ("2011-18", "2019-26")}

# 5 coverage
mv = pd.read_csv(HERE / "moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10)]
cov = []
for _, m in mv.iterrows():
    a, b = int(m.start), int(m.end); side = 1 if m.dir == "up" else -1
    half_px = m.ps + (m.pe - m.ps) / 2
    hit = [s for s in kept if s["side"] == side and a - 5 <= s["entry_i"] <= b and ((side > 0 and s["entry"] <= half_px) or (side < 0 and s["entry"] >= half_px))]
    anysig_ = [s for s in S if s["entry_i"] is not None and s["side"] == side and a - 5 <= s["entry_i"] <= b and ((side > 0 and s["entry"] <= half_px) or (side < 0 and s["entry"] >= half_px))]
    cov.append(dict(start=m.start_date, dir=m.dir, pct=m.pct, kept=bool(hit), anys=bool(anysig_), half=HALF(a)))
cv = pd.DataFrame(cov)
OUT["coverage"] = {}
for lab, f in (("all 10%+ moves", cv.pct.abs() >= 10), ("20%+ moves", cv.pct.abs() >= 20), ("30%+ moves", cv.pct.abs() >= 30)):
    for h in ("2011-18", "2019-26"):
        x = cv[f & (cv.half == h)]
        OUT["coverage"][f"{lab} {h}"] = dict(moves=len(x), caught_kept=int(x.kept.sum()), caught_any_signal=int(x.anys.sum()),
                                             up_moves=int((x.dir == "up").sum()), up_caught=int((x.kept & (x.dir == "up")).sum()),
                                             down_moves=int((x.dir == "down").sum()), down_caught=int((x.kept & (x.dir == "down")).sum()))
json.dump(OUT, open(HERE / "stress_test.json", "w"), indent=1, default=str)
for k in ("execution", "by_setup", "bootstrap_90pct", "coverage"):
    print("\n==", k)
    for kk, v in OUT[k].items(): print(" ", kk, json.dumps(v))
print("\n== by_year (targets, stops/other)", OUT["by_year"])
