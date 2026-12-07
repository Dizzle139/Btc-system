"""What the long trades that WORK have in common at entry (v10), and how much of each up-move is left after each kind of
daily-close confirmation (what a daily-close system can still catch)."""
import sys, json, contextlib, io
import numpy as np, pandas as pd
import upmove_study as U
from upmove_study import M, C, L, H, V, n, dates, rsi, va20p, up, CELL, HALF
import setuplib, system_score
d = U.d; M2, S2 = setuplib.all_signals(d)
with contextlib.redirect_stdout(io.StringIO()): system_score.score(M2, S2)
hi20p = pd.Series(C).shift(1).rolling(20).max().values
K = [s for s in S2 if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of") and s["side"] > 0]
rows = []
for s in K:
    i = s["entry_i"]
    rows.append(dict(setup=s["setup"], won=bool(s["_hit"]), cell=CELL[i], from_hi60=round((1 - C[i] / M.hi60[i]) * 100, 1),
                     new20=bool(C[i] > hi20p[i]), volx=round(V[i] / va20p[i], 2), rsi=round(rsi[i]), day_gain=round((C[i] / C[i - 1] - 1) * 100, 1),
                     wk_bull=M.st_w[i] == "bull", d_bull=M.st_d[i] == "bull"))
R = pd.DataFrame(rows)
print(R.groupby("setup")[["won", "new20", "wk_bull", "d_bull"]].mean().round(2)); print(R.groupby("setup")[["from_hi60", "volx", "rsi", "day_gain"]].median())
print("all longs: new 20d high", round(R.new20.mean()*100), "% | median vol", R.volx.median(), "| median RSI", R.rsi.median(), "| cells", R.cell.value_counts().to_dict())
evup = M.ev["any"][1]
TH = sorted(x["entry_i"] for x in setuplib.th(M))
res = {"CHoCH/BOS up": [], "new 20-day closing high": [], "TH thrust": []}
for _, m in up.iterrows():
    st, en = int(m.start), int(m.end)
    for k, idx in (("CHoCH/BOS up", [e for e in evup if st < e <= en]), ("new 20-day closing high", [e for e in range(st + 1, en + 1) if C[e] > hi20p[e]]), ("TH thrust", [e for e in TH if st < e <= en])):
        res[k].append(None if not idx else (m.pe / C[idx[0]] - 1) * 100)
OUT = {"winners": R.to_dict("records")}
for k, v in res.items():
    have = [x for x in v if x is not None]
    OUT[k] = dict(fires_in=len(have), of=len(v), with_10_left=sum(x >= 10 for x in have), median_left=round(float(np.median(have)), 1) if have else None)
    print(k, OUT[k])
nb = up[[CELL[int(s)] == "NEUTRAL" for s in up.start]]
print("NEUTRAL cell moves", len(nb), "median size", nb.pct.median(), "median days", nb.days.median())
json.dump(OUT, open("upmove_winners.json", "w"), indent=1, default=str)
