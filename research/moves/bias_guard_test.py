"""Step: bias guard (approved 2026-12-06), after the live Dec 3 S6 short was blocked by a BULLISH bias with no precedent.
Fixed before the run:
  A  NO-PRECEDENT GUARD: if today's distance below the all-time high is outside the 10th-90th percentile of past days
     (known 120+ days earlier) in the same bias setting, the bias is treated as NEUTRAL (cannot block or upgrade a trade).
  B  LATE-CLOCK NEUTRAL: 30+ months after a halving the bias is NEUTRAL (bull phase for the bias = 0-18 months only).
  A+B both.
Data: bot Bitstamp daily + the user's TradingView daily candles for the days after it (Dec 1-6, 2026).
Judged by the System Score (both halves), accuracy, and what each version does with the live Dec 3 signal."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True)
tv = pd.read_csv("/home/claude/tvdata/btc_1d.csv"); tv["time"] = pd.to_datetime(tv.time, utc=True)
d = d[d.time < pd.Timestamp("2026-11-30", tz="UTC")]
extra = tv[(tv.time >= pd.Timestamp("2026-11-30", tz="UTC")) & (tv.time < pd.Timestamp("2026-12-07", tz="UTC"))].copy()
extra["ts"] = (extra.time.astype("int64") // 10**12).astype(int)
d = pd.concat([d, extra[d.columns]], ignore_index=True)
ORIG = setuplib.bias_dir
_cache = {}
def no_precedent(M, i):
    bull, below = bool(M.bull_phase[i]), bool(M.C[i] < M.welong[i])
    k = (id(M), i)
    if k not in _cache:
        idx = np.arange(M.n)
        same = np.flatnonzero((M.bull_phase == bull) & ((M.C < M.welong) == below) & (idx >= 200) & (idx < i - 120))
        if len(same) < 20: _cache[k] = True
        else:
            lo, hi = np.percentile(M.below_ath[same], [10, 90]); _cache[k] = not (lo <= M.below_ath[i] <= hi)
    return _cache[k]
def late(M, i): return M.hc[i] >= 913
def make(A, B):
    def bd(M, i):
        if B and late(M, i): return 0
        if A and no_precedent(M, i): return 0
        return ORIG(M, i)
    return bd
OUT = {}
for name, A, B in (("current (v4)", False, False), ("A no-precedent guard", True, False), ("B late clock neutral", False, True), ("A+B", True, True)):
    setuplib.bias_dir = make(A, B)
    M, S = setuplib.all_signals(d)
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    sig = [s for s in S if s["entry_i"] is not None and s.get("_hit") is not None]
    k = [s for s in sig if s["_keep"]]; hg = [s for s in k if s["ctx"]["bias_with"]]
    dec3 = [s for s in S if s["entry_day"] == "2026-12-03"]
    v = {h: sc[h] for h in ("2011-18", "2019-26", "all")}
    OUT[name] = dict(score=v, passed=len(k), won=sum(s["_hit"] for s in k), high_grade=len(hg), hg_won=sum(s["_hit"] for s in hg),
                     dec3=[(s["setup"], setupwatch.verdict(s)) for s in dec3])
    print(f"{name:22} SCORE {v['all']['score']} (halves {v['2011-18']['score']}/{v['2019-26']['score']}) acc {v['all']['accuracy']}% (halves {v['2011-18']['accuracy']}/{v['2019-26']['accuracy']}) capture {v['all']['capture']}% filter {v['all']['filter']}% | traded {len(k)} won {OUT[name]['won']} | high grade {len(hg)} won {OUT[name]['hg_won']} | Dec 3: {OUT[name]['dec3']}", flush=True)
setuplib.bias_dir = ORIG
# which days does the guard / late clock touch? share of history
M = setuplib.Market(d)
np_days = np.array([no_precedent(M, i) for i in range(200, M.n)]); lt = np.array([late(M, i) for i in range(200, M.n)])
print(f"no-precedent days: {np_days.mean()*100:.0f}% of history; late-clock days: {lt.mean()*100:.0f}%")
json.dump(OUT, open(HERE / "bias_guard_test.json", "w"), indent=1, default=str)
