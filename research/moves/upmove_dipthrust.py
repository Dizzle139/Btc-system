"""DIP + THRUST (2026-12-07): fixed before the run. Stage: within the last 15 days a close 20%+ below the 60-day high close
(halving bull phase). Trigger: a close up 4%+ on 1.5x+ the prior 20-day volume (demand returns). Stop: a close below the
lowest low of the 15 days (the dip low). Neighbours reported for robustness (pullback 15/20/25; gain 3/4/5; volume 1.5/2).
Overlap with TH (5%+, 2.5x, new 20-day high) is removed so only NEW trades count."""
import sys, json, itertools, contextlib, io
import numpy as np
import long_edge as LE
from long_edge import C, V, L, n, M, dates, bull, va20_prev, rows_for
import setuplib
TH = {s["entry_i"] for s in setuplib.th(M)}
def sig(P, g, vx):
    out, last = [], -10**9
    for e in range(420, n):
        if e <= last or not bull[e]: continue
        w = range(e - 15, e)
        if not any(C[k] <= (1 - P/100) * M.hi60[k] for k in w): continue
        if not (C[e]/C[e-1]-1 >= g and V[e] >= vx*va20_prev[e]) or e in TH: continue
        stop = float(L[e-15:e+1].min())
        if stop >= C[e]: continue
        last = e + 15; out.append(dict(e=e, stop=stop))
    return out
OUT = {}
for P, g, vx in itertools.product((15, 20, 25), (.03, .04, .05), (1.5, 2.0)):
    rows = [r for r in rows_for(sig(P, g, vx)) if r["keep"]]
    res = {}
    for h in ("2011-18", "2019-26"):
        x = [r for r in rows if r["half"] == h]
        w = np.array([r["hit"] for r in x], float); p = np.array([r["exp"] for r in x])
        res[h] = dict(n=len(x), win=round(100*w.mean()) if len(x) else None, rand=round(100*p.mean()) if len(x) else None, edge=round(100*(w.mean()-p.mean())) if len(x) else None)
    OUT[f"P{P} g{int(g*100)} v{vx}"] = res
    fixed = " <- FIXED" if (P, g, vx) == (20, .04, 1.5) else ""
    print(f"P{P} +{int(g*100)}% {vx}x: " + " | ".join(f"{h} {r['n']}x {r['win']}% vs {r['rand']}% edge {r['edge']}" for h, r in res.items()) + fixed)
json.dump(OUT, open("upmove_dipthrust.json", "w"), indent=1)
