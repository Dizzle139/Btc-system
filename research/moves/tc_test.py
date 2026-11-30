"""Step 2 (approved 2026-11-30): trend-continuation long in bull markets. Fixed before the run:
  Regime   primary: halving bull phase AND close above the weekly EMA200 (the NEUTRAL bias cell = normal bull market)
           variant: any bull phase
  Setup    within the last 20 days the close was P% or more below the 60-day high close (P = 10 primary; 7, 15 variants)
  Trigger  a daily CHoCH or BOS up (entry: that close). One signal per 15 days.
  Stop     primary: a close below the lowest low of the 10 days before the trigger; variant: below the 20-day low (pullback low)
Score: next-day open, 0.1% fee each side, +10% before a close beyond the stop, 120 days, against random longs matched on
half, halving phase, side of the weekly EMA200 and stop width (stricter than before). Pass = 5+ points over random in both
halves, 8+ trades each. Then through the live filter (trend, bias, 25% stop cap)."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True); M = setuplib.Market(d)
C, O, H, L, n, dates = M.C, M.O, M.H, M.L, M.n, M.dates
HALF = lambda i: "2011-18" if dates[i] < "2019-01-01" else "2019-26"
above = C >= M.welong
lo20c = pd.Series(C).rolling(20).min().values
def signals(P=10, regime="cell", stop_kind="base"):
    out, last = [], -10 ** 9
    for e in M.ev["any"][1]:
        if e <= last or e < 200: continue
        if not M.bull_phase[e] or (regime == "cell" and not above[e]): continue
        if not (lo20c[e] <= (1 - P / 100) * M.hi60[e]): continue
        stop = float(L[e - 10:e].min()) if stop_kind == "base" else float(L[e - 20:e].min())
        if stop >= C[e]: continue
        last = e + 15
        out.append(dict(e=int(e), stop=stop))
    return out
def hit(e, stop):
    if e + 1 >= n: return None
    px = O[e + 1]
    for j in range(e + 1, min(n, e + 121)):
        if C[j] < stop: return False
        if H[j] / px - 1 >= .10: return True
    return None if e + 120 >= n - 1 else False
BUCK = np.array([2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 30, 40]); _bc = {}
def expected(sp, h, bull, ab):
    b = float(BUCK[np.abs(BUCK - sp).argmin()]); k = (b, h, bull, ab)
    if k not in _bc:
        r = [x for i in range(200, n - 2, 2) if HALF(i) == h and bool(M.bull_phase[i]) == bull and bool(above[i]) == ab
             for x in [hit(i, C[i] * (1 - b / 100))] if x is not None]
        _bc[k] = np.mean(r) if r else np.nan
    return _bc[k]
def rows_for(sigs):
    rows = []
    for s in sigs:
        e = s["e"]; h_ = hit(e, s["stop"])
        if h_ is None: continue
        sp = abs(O[e + 1] / s["stop"] - 1) * 100
        sg = setuplib._sig(M, "S1", 1, e, e, s["stop"]); sg["ctx"] = setuplib.context(M, sg)
        rows.append(dict(e=e, hit=h_, half=HALF(e), sp=sp, exp=expected(sp, HALF(e), bool(M.bull_phase[e]), bool(above[e])),
                         keep=setupwatch.verdict(sg).startswith("VALID"), withb=sg["ctx"]["bias_with"]))
    return rows
def tab(rows, f, lab):
    res = {}
    for h in ("2011-18", "2019-26"):
        x = [r for r in rows if r["half"] == h and f(r)]
        if not x: res[h] = dict(n=0); continue
        w = np.array([r["hit"] for r in x], float); p = np.array([r["exp"] for r in x])
        z = (w.sum() - p.sum()) / max(1e-9, np.sqrt((p * (1 - p)).sum()))
        res[h] = dict(n=len(x), win=round(100 * w.mean()), exp=round(100 * p.mean()), edge=round(100 * (w.mean() - p.mean())), z=round(float(z), 1), stop=round(float(np.median([r["sp"] for r in x])), 1))
    ok = all(res[h].get("n", 0) >= 8 and res[h]["edge"] >= 5 for h in res)
    print(f"{lab:44}", " | ".join(f"{h}: " + (f"{s['n']:3}x {s['win']:3}% exp {s['exp']:3}% edge {s['edge']:+4} z {s['z']:+.1f} stop {s['stop']}%" if s["n"] else "none") for h, s in res.items()), "PASS" if ok else "")
    return dict(res, passes=ok)
OUT = {}
for P in (7, 10, 15):
    for rg in ("cell", "bull"):
        for sk in ("base", "pullback"):
            rows = rows_for(signals(P, rg, sk)); nm = f"P{P} {'bull+aboveEMA' if rg == 'cell' else 'any bull'} stop={sk}"
            OUT[nm] = tab(rows, lambda r: True, nm)
            OUT[nm + " | filtered"] = tab(rows, lambda r: r["keep"], "   ... after the live filter")
json.dump(dict(doc=__doc__.strip(), results=OUT), open(HERE / "tc_test.json", "w"), indent=1)
# user's long marks: caught by the primary version?
prim = signals(10, "cell", "base")
for m in ("2023-06-15", "2023-09-13", "2024-09-07", "2025-04-08", "2026-09-15", "2019-02-09"):
    i = M.pos[m]; h_ = [s for s in prim if i - 3 <= s["e"] <= i + 20]
    print("mark", m, "->", [(dates[s["e"]], round(C[s["e"]]), hit(s["e"], s["stop"])) for s in h_] or "none")
