"""L4 volume thrust robustness (2026-12-07): neighbours of the fixed thresholds (day gain 4-7%, volume 1.5-3x, with/without
the 20-day closing high), any bull phase, after the live filter. A real edge should hold across neighbours, not one cell."""
import sys, contextlib, io, json
import numpy as np
import long_edge as le
from long_edge import C, V, L, n, bull, hi20_prev, va20_prev, rows_for, tab
def sig(g, vx, nh):
    out, last = [], -10**9
    for e in range(400, n):
        if e <= last or not bull[e]: continue
        if not (C[e]/C[e-1]-1 >= g and V[e] >= vx*va20_prev[e] and (not nh or C[e] > hi20_prev[e])): continue
        if L[e] >= C[e]: continue
        last = e + 15; out.append(dict(e=e, stop=float(L[e])))
    return out
OUT = {}
for nh in (True, False):
    for g in (.04, .05, .06, .07):
        for vx in (1.5, 2.0, 2.5, 3.0):
            rows = rows_for(sig(g, vx, nh))
            OUT[f"{g} {vx} {nh}"] = tab(rows, lambda r: r["keep"], f"gain {int(g*100)}% vol {vx}x {'new20H' if nh else 'any'}")
json.dump(OUT, open("long_edge_l4.json", "w"), indent=1, default=str)
