"""Step 15: market bias - which readings tell us whether BTC is more likely to move +10% or -10% first?
Fixed before the run (2026-11-29). For every day: on daily closes, which comes first within 120 days, +10% or -10%.
Readings (all known at that day's close): halving phase (clock), weekly structure, daily structure, weekly EMA50 vs EMA200,
close vs weekly EMA200, distance below the all-time high. Each reading is kept only if it separates up-first from
down-first by 10+ points in BOTH halves (2011-18 / 2019-26). Bias score = number of kept readings pointing up minus down.
Caution: neighbouring days overlap (same move), so the real sample is a few dozen swings per half, not thousands of days."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib
M = setuplib.Market(load(utc=True))
C, n = M.C, M.n
first = np.full(n, np.nan)
for i in range(n - 1):
    up, dn = C[i] * 1.10, C[i] * 0.90
    for j in range(i + 1, min(n, i + 121)):
        if C[j] >= up: first[i] = 1; break
        if C[j] <= dn: first[i] = 0; break
half = np.where(M.dates < "2019-01-01", "2011-18", "2019-26")
ok = (~np.isnan(first)) & (np.arange(n) >= 200)
R = dict(
    phase=np.where(M.bull_phase, "bull", "bear"),
    weekly_structure=np.where(M.st_w == "", "none", M.st_w),
    daily_structure=np.where(M.st_d == "", "none", M.st_d),
    weekly_ema=np.where(M.we50 > M.we200, "50 above 200", "50 below 200"),
    vs_weekly_ema200=np.where(C > M.we200, "above", "below"),
    below_ath=np.where(M.below_ath < 20, "under 20%", np.where(M.below_ath < 50, "20-50%", "50%+")),
)
UP = dict(phase="bull", weekly_structure="bull", daily_structure="bull", weekly_ema="50 above 200", vs_weekly_ema200="above")
DN = dict(phase="bear", weekly_structure="bear", daily_structure="bear", weekly_ema="50 below 200", vs_weekly_ema200="below")
out = dict(base={}, readings={}, kept=[], score={})
for h in ("2011-18", "2019-26"):
    m = ok & (half == h); out["base"][h] = dict(n=int(m.sum()), up_first=round(100 * first[m].mean()))
print("BASE (all days): " + " | ".join(f"{h}: up first {v['up_first']}% of {v['n']} days" for h, v in out["base"].items()))
for k, arr in R.items():
    res = {}
    for v in sorted(set(arr[ok])):
        res[v] = {h: (lambda m: dict(n=int(m.sum()), up=round(100 * first[m].mean()) if m.sum() else None))(ok & (half == h) & (arr == v)) for h in ("2011-18", "2019-26")}
    out["readings"][k] = res
    print(f"\n{k}")
    for v, r in res.items(): print(f"  {v:14}", " | ".join(f"{h}: up first {x['up']}% ({x['n']} days)" for h, x in r.items()))
    if k in UP:
        a, b = res.get(UP[k]), res.get(DN[k])
        if a and b and all(a[h]["up"] is not None and b[h]["up"] is not None and a[h]["up"] - b[h]["up"] >= 10 for h in ("2011-18", "2019-26")):
            out["kept"].append(k)
print("\nKEPT readings (10+ points apart in both halves):", out["kept"])
score = np.zeros(n, int)
for k in out["kept"]:
    score += np.where(R[k] == UP[k], 1, np.where(R[k] == DN[k], -1, 0))
print("\nBIAS SCORE (kept readings up minus down)")
for s in sorted(set(score[ok])):
    r = {h: (lambda m: dict(n=int(m.sum()), up=round(100 * first[m].mean()) if m.sum() else None))(ok & (half == h) & (score == s)) for h in ("2011-18", "2019-26")}
    out["score"][int(s)] = r
    print(f"  {s:+d}", " | ".join(f"{h}: up first {x['up']}% ({x['n']} days)" for h, x in r.items()))
out["doc"] = __doc__.strip()
json.dump(out, open(HERE / "bias_test.json", "w"), indent=1)
