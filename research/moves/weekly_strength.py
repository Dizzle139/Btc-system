"""Weekly strength long (2026-12-07, user approved). The up-move study's principle (buy strength: demand + new high) on the
WEEKLY chart, aimed at bigger moves. FIXED before the run: in the halving bull phase, a weekly close (Monday-Sunday weeks,
the Sunday daily close) up 8%+ on the week, on 1.5x+ the prior 10-week average volume, above the highest weekly close of the
prior 10 weeks. Entry: that Sunday close. Stop: a daily close below that week's low (+ 8% safety order).
Neighbours: week gain 5/8/12%, volume 1.5/2x, lookback 10/20 weeks. Scored like every other test (+10% before the stop,
120 days, vs matched random longs, both halves, after the live filter), then overlap with TH and the system effect."""
import sys, json, itertools, contextlib, io
import numpy as np, pandas as pd
import long_edge as LE
from long_edge import C, L, V, n, M, dates, bull, rows_for, d
import setuplib, system_score
wkid = d.time.dt.tz_convert(None).dt.to_period("W-SUN").values
ends = [i for i in range(n) if i == n - 1 or wkid[i + 1] != wkid[i]]
starts = [0] + [e + 1 for e in ends[:-1]]
Wc = np.array([C[e] for e in ends]); Wl = np.array([L[s:e + 1].min() for s, e in zip(starts, ends)]); Wv = np.array([V[s:e + 1].sum() for s, e in zip(starts, ends)])
TH = {s["entry_i"] for s in setuplib.th(M)}
def sig(g, vx, lb):
    out = []
    for k in range(lb + 1, len(ends) - 1):
        e = ends[k]
        if not bull[e] or e < 420: continue
        if Wc[k] / Wc[k - 1] - 1 >= g and Wv[k] >= vx * Wv[k - lb:k].mean() and Wc[k] > Wc[k - lb:k].max() and Wl[k] < C[e]:
            out.append(dict(e=int(e), stop=float(Wl[k])))
    return out
OUT = {}
for g, vx, lb in itertools.product((.05, .08, .12), (1.5, 2.0), (10, 20)):
    rows = [r for r in rows_for(sig(g, vx, lb)) if r["keep"]]
    res = {}
    for h in ("2011-18", "2019-26"):
        x = [r for r in rows if r["half"] == h]
        w = np.array([r["hit"] for r in x], float); p = np.array([r["exp"] for r in x])
        res[h] = dict(n=len(x), win=round(100*w.mean()) if len(x) else None, rand=round(100*p.mean()) if len(x) else None, edge=round(100*(w.mean()-p.mean())) if len(x) else None,
                      stop=round(float(np.median([r["sp"] for r in x])), 1) if x else None)
    res["near_TH"] = sum(any(abs(r["e"] - t) <= 6 for t in TH) for r in rows)
    res["days"] = [(r["day"], bool(r["hit"]), round(r["sp"], 1)) for r in rows]
    OUT[f"g{int(g*100)} v{vx} lb{lb}"] = res
    tag = " <- FIXED" if (g, vx, lb) == (.08, 1.5, 10) else ""
    print(f"week +{int(g*100)}% vol {vx}x high {lb}w: " + " | ".join(f"{h} {res[h]['n']}x {res[h]['win']}% vs {res[h]['rand']}% edge {res[h]['edge']} stop {res[h]['stop']}%" for h in ("2011-18", "2019-26")) + f" | within 6 days of a TH: {res['near_TH']}{tag}")
json.dump(OUT, open("weekly_strength.json", "w"), indent=1, default=str)
