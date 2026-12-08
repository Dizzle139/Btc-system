"""Mixed: TH uses the consensus volume, S6 grade keeps Bitstamp volume (consensus lowered S6 to 75%)."""
import sys, contextlib, io, json
import numpy as np, pandas as pd
import volume_consensus as VC   # builds cons (prints its own run)
import setuplib, system_score
from btcdata import load
base = VC.base; cons = VC.cons.values
orig_th = setuplib.th
def th_cons(M):
    keepV = M.V; M.V = cons
    try: return orig_th(M)
    finally: M.V = keepV
setuplib.th = th_cons; setuplib.SETUPS["TH"] = th_cons
OUT = {}
for thv in (2.0, 2.5, 3.0):
    setuplib.TH_VOL = thv
    M, S = setuplib.all_signals(base)
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    K = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
    th = [s for s in K if s["setup"] == "TH"]
    acc = lambda ts: round(100*np.mean([s["_hit"] for s in ts])) if ts else None
    OUT[thv] = dict(system=sc["all"]["accuracy"], halves=(sc["2011-18"]["accuracy"], sc["2019-26"]["accuracy"]), trades=sc["all"]["kept"], score=sc["all"]["score"], capture=sc["all"]["capture"], TH=(len(th), acc(th)))
    print("MIXED TH", thv, OUT[thv])
json.dump(OUT, open("volume_mixed.json", "w"), indent=1)
