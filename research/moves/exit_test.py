"""Exit plans on all kept signals (live system incl. BD). Next-day open entry, 0.1% fee each side, 120 days max.
  A  all out at +10%
  B  all out at +20%
  C  all out at 3R
  D  SPLIT: half out at +10%; the other half at 3R, with its stop moved to the entry price once +10% is hit"""
import sys, json
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True); M, S = setuplib.all_signals(d); C, O, H, L, n = M.C, M.O, M.H, M.L, M.n
kept = [s for s in S if s["entry_i"] is not None and setupwatch.verdict(s).startswith("VALID")]
def run(s, plan):
    e, side, stop = s["entry_i"], s["side"], s["stop"]
    if e + 121 >= n: return None
    px = O[e + 1]; risk = abs(px / stop - 1)
    fav = lambda j: (H[j] / px - 1) if side > 0 else (1 - L[j] / px)
    ret_at = lambda j: (C[j] / px - 1) * side
    tgt = {"A": [.10], "B": [.20], "C": [3 * risk], "D": [.10, 3 * risk]}[plan]
    parts = [1.0] if plan != "D" else [.5, .5]
    res, stops, open_ = [], [stop] * len(parts), list(range(len(parts)))
    for j in range(e + 1, e + 121):
        for k in list(open_):
            st = stops[k]
            if (side > 0 and C[j] < st) or (side < 0 and C[j] > st):
                res.append(parts[k] * ret_at(j)); open_.remove(k); continue
            if fav(j) >= tgt[k]:
                res.append(parts[k] * tgt[k]); open_.remove(k)
                if plan == "D" and k == 0: stops[1] = px
        if not open_: break
    for k in open_: res.append(parts[k] * ret_at(e + 120))
    r = sum(res) - .002
    return r, r / risk
out = {}
for plan in "ABCD":
    for h in ("2011-18", "2019-26"):
        x = [run(s, plan) for s in kept if (M.dates[s["entry_i"]] < "2019-01-01") == (h == "2011-18")]
        x = [v for v in x if v]
        r = np.array([v[0] for v in x]); R = np.array([v[1] for v in x])
        out[f"{plan} {h}"] = dict(n=len(x), win=round(100 * (r > 0).mean()), avg_ret=round(100 * r.mean(), 1), avg_R=round(R.mean(), 2), worst=round(100 * r.min(), 1))
    print(plan, " | ".join(f"{h}: {out[f'{plan} {h}']}" for h in ("2011-18", "2019-26")))
json.dump(dict(doc=__doc__.strip(), results=out), open(HERE / "exit_test.json", "w"), indent=1)
