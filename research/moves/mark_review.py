"""Review of the user's FVG/OB marks (Move Marker, 2026-11-28): which real zone each one is, and what price did there.
Zones: research/zones.py (FVG + order block), daily and weekly, with the 2x displacement filter and without it."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
with contextlib.redirect_stdout(io.StringIO()):
    import setups as su
from zones import find_fvgs, find_obs, dedupe
d, W = su.d, su.W.reset_index(drop=True)
C, H, L, O, dates, pos = su.C, su.H, su.L, su.O, su.dates, su.pos
def zones(frame, X):
    return dedupe(find_fvgs(frame, X) + find_obs(frame, X))
Z = {("D", 2.0): zones(d, 2.0), ("D", 1.0): zones(d, 1.0), ("W", 2.0): zones(W, 2.0), ("W", 1.0): zones(W, 1.0)}
wdate = lambda k: str(W.time[k].date())
def overlap(a0, a1, b0, b1):
    return max(0, min(a1, b1) - max(a0, b0)) / max(1e-9, a1 - a0)
evs = {e["idx"]: e for e in su.trend_state(d, 2)[2]}
def review(m):
    s = pos[m["start"]]; e = pos[m["end"]]; en = pos[m["entry"]] if m["entry"] else None
    out = dict(mark=m, matches=[])
    if m["zb"]:
        for (tf, X), zs in Z.items():
            for z in zs:
                fi = z["known_idx"]
                known = dates[fi] if tf == "D" else wdate(fi)
                if known > m["start"]: continue
                ov = overlap(m["zb"], m["zt"], z["bottom"], z["top"]); ov2 = overlap(z["bottom"], z["top"], m["zb"], m["zt"])
                if ov >= .5 and ov2 >= .3:
                    out["matches"].append(dict(tf=tf, filt=X, side=z["side"], kind=z["kind"], bot=round(z["bottom"]), top=round(z["top"]),
                                               formed=dates[z["form_idx"]] if tf == "D" else wdate(z["form_idx"]), known=known, cover=round(ov*100), fit=round(ov2*100)))
    # timeline: 25 days before start to entry (or start) + 5
    a = max(0, s - 25); b = min(len(d) - 1, (en or s) + 6)
    rows = []
    for i in range(a, b + 1):
        ev = evs.get(i)
        r = dict(date=dates[i], o=round(O[i]), h=round(H[i]), l=round(L[i]), c=round(C[i]),
                 e50w=round(su.we50[i]), ath_dn=round(su.below_ath[i], 1), hc=int(su.hc[i]),
                 ev=f"{ev['kind']} {ev['dir']}" if ev else "")
        if m["zb"]:
            r["vs_zone"] = "above" if L[i] > m["zt"] else "below" if H[i] < m["zb"] else ("close in" if m["zb"] <= C[i] <= m["zt"] else
                           "wick in, close above" if C[i] > m["zt"] else "wick in, close below")
        r["tag"] = ("START " if i == s else "") + ("ENTRY " if i == en else "")
        rows.append(r)
    out["rows"] = rows
    return out
marks = json.load(open(sys.argv[1]))
res = [review(m) for m in marks]
for r in res:
    m = r["mark"]; print("\n=====", m["type"], m["start"], "entry", m["entry"], "end", m["end"], "zone", m["zb"], m["zt"])
    for z in r["matches"]: print("  ZONE", z)
    print(pd.DataFrame(r["rows"]).to_string(index=False))
json.dump(res, open(HERE / "mark_review.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
