"""System-level effect of adding the TH (volume thrust) long: gain 5%+, volume 2.5x+ prior 20-day avg, new 20-day closing
high, bull phase, live filter. Also the pre-registered 2x version for honesty. Merged with v8 trades (same day + direction = one)."""
import sys, contextlib, io, json
import numpy as np, pandas as pd
import long_edge as le
from long_edge import C, V, L, H, n, M, dates, bull, hi20_prev, va20_prev, rows_for, hit
import setuplib, system_score
from btcdata import load
d = load(utc=True); M2, S = setuplib.all_signals(d)
with contextlib.redirect_stdout(io.StringIO()): base = system_score.score(M2, S)
k = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
mv = pd.read_csv("moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10)]
def th(vx):
    out, last = [], -10**9
    for e in range(400, n):
        if e <= last or not bull[e]: continue
        if not (C[e]/C[e-1]-1 >= .05 and V[e] >= vx*va20_prev[e] and C[e] > hi20_prev[e]) or L[e] >= C[e]: continue
        last = e + 15; out.append(dict(e=e, stop=float(L[e])))
    return out
def caught(trades):
    c = 0
    for _, r in mv.iterrows():
        st, en = int(r.start), int(r.end); side = 1 if r.dir == "up" else -1; hp = r.ps + (r.pe - r.ps) / 2
        if any(t["side"] == side and st - 5 <= t["i"] <= en and ((side > 0 and t["px"] <= hp) or (side < 0 and t["px"] >= hp)) for t in trades): c += 1
    return c
basel = [dict(i=s["entry_i"], side=s["side"], px=s["entry"], hit=bool(s["_hit"]), day=s["entry_day"]) for s in k]
R = {}
for vx in (2.5, 2.0):
    rows = [r for r in rows_for(th(vx)) if r["keep"]]
    new = [dict(i=r["e"], side=1, px=C[r["e"]], hit=bool(r["hit"]), day=r["day"]) for r in rows if not any(b["i"] == r["e"] and b["side"] == 1 for b in basel)]
    allt = basel + new
    acc = lambda x: round(100*np.mean([t["hit"] for t in x]))
    h1 = [t for t in allt if t["day"] < "2019"]; h2 = [t for t in allt if t["day"] >= "2019"]
    cap = round(100*caught(allt)/len(mv), 1)
    R[vx] = dict(th_trades=len(rows), th_won=sum(r["hit"] for r in rows), overlap=len(rows)-len(new), new=len(new), new_won=sum(t["hit"] for t in new),
                 total=len(allt), acc=acc(allt), halves=(acc(h1), acc(h2)), capture=cap, base_capture=round(100*caught(basel)/len(mv),1),
                 trades=[(r["day"], round(C[r["e"]]), round(r["sp"],1), bool(r["hit"])) for r in rows])
    print(vx, {x: R[vx][x] for x in R[vx] if x != "trades"})
    for t in R[vx]["trades"]: print("   ", t)
print("base", base["all"]["accuracy"], base["all"]["capture"], base["all"]["kept"])
json.dump(R, open("long_edge_sys.json", "w"), indent=1, default=str)
