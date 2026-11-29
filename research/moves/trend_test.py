"""Step 14: does trading against the trend hurt? (user, 2026-11-29: "We never want to trade against the trend in most cases.")
Fixed before the run. Trend for a trade = halving phase (bull/bear) + weekly structure state (bull/bear), both known at entry.
  WITH = both point the trade's way; MIXED = one does; AGAINST = neither.
Also: ROOM = distance to the nearest opposing level (zone or swing) in the trade's direction, in multiples of the stop.
Every signal of every setup (bot/setuplib.py, identical to the research signals) is scored against matched random
entries (side, half, halving phase, stop width), +10% before the stop, 120 days."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
with contextlib.redirect_stdout(io.StringIO()):
    import confirm_test as K
import setuplib
T = K.T
M, S = setuplib.all_signals(T.d)
rows = []
for s in S:
    if s["entry_i"] is None or s["setup"] == "S6" and s["grade"] == "no trade": pass
    if s["entry_i"] is None: continue
    o = T.outcome(s["entry_i"], s["side"], s["stop"])
    if o["win10"] is None: continue
    e = s["entry_i"]
    o.update(setup=s["setup"], grade=s["grade"], side=s["side"], trend=s["ctx"]["trend_score"],
             room=(s["ctx"]["targets"][0]["room"] if s["ctx"]["targets"] else 99),
             exp=K.expected(s["side"], o["stop_dist"], o["half"], bool(M.bull_phase[e])))
    rows.append(o)
def tab(f, lab):
    r = {h: K.score([x for x in rows if x["half"] == h and f(x)]) for h in ("2011-18", "2019-26")}
    print(f"{lab:34}", " | ".join(f"{h}: " + (f"{s['n']:3}x {s['win']:3}% exp {s['exp']:3}% edge {s['edge']:+4} z {s['z']:+.1f}" if s.get("n") else "none") for h, s in r.items()))
    return r
R = {}
print("ALL SETUPS POOLED"); 
for t, lab in ((2, "WITH"), (1, "MIXED"), (0, "AGAINST")):
    R[f"all {lab}"] = tab(lambda x, t=t: x["trend"] == t, f"  {lab}")
print("BY SETUP")
for k in ("S1", "S2", "S4", "S5", "S6", "WR"):
    for t, lab in ((2, "WITH"), (1, "MIXED"), (0, "AGAINST")):
        R[f"{k} {lab}"] = tab(lambda x, t=t, k=k: x["setup"] == k and x["trend"] == t, f"  {k} {lab}")
print("ROOM to the first opposing level (pooled)")
for lo, hi, lab in ((0, 1, "under 1x stop"), (1, 2, "1-2x stop"), (2, 999, "2x stop or more")):
    R[f"room {lab}"] = tab(lambda x, lo=lo, hi=hi: lo <= x["room"] < hi, f"  {lab}")
json.dump(dict(doc=__doc__.strip(), results=R), open(HERE / "trend_test.json", "w"), indent=1)
