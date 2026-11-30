"""Step 16: breakout setup from the user's breakout marks (Feb 2019, Mar 2020, Dec 2022, Jun 2023, Sep 2023, Apr 2025, Aug 2026).
Fixed before the run (2026-11-29):
  BK long : a daily CHoCH or BOS up, and a daily close above an ACTIVE daily bearish FVG/OB (2x) on the same day or
            within the 3 days before (the zone is flipped). Entry: the break-day close. Stop: a close below the lowest
            low of the 10 days before the break (the base). Variant stop: a close below the bottom of the flipped zone.
  BD short: mirror (CHoCH or BOS down + close below an active daily bullish zone; stop above the 10-day high).
  One signal per side per 15 days. Factors reported: break-day volume 1.5x+ (20-day avg), new 20-day closing high/low.
Scored like everything else: next-day open, 0.1% fee each side, +10% before a close beyond the stop, 120 days,
against random entries matched on side, half, halving phase and stop width. Then run through the trend + bias filter."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib
d = load(utc=True); M = setuplib.Market(d)
C, O, H, L, V, n, dates = M.C, M.O, M.H, M.L, M.V, M.n, M.dates
HALF = lambda i: "2011-18" if dates[i] < "2019-01-01" else "2019-26"
flip = {1: {}, -1: {}}      # day -> list of (bot, top) flipped that day
for zside, bot, top, kd, inv, kind, tf in M.ZT["D"]:
    j = inv - 1                 # inv = day after the close through the far side
    if kd < j < n: flip[-zside].setdefault(j, []).append((bot, top))
def signals(stop_kind="base"):
    out = []
    for side in (1, -1):
        last = -10 ** 9
        for e in M.ev["any"][side]:
            if e <= last or e < 30: continue
            fl = [z for k in range(e - 3, e + 1) for z in flip[side].get(k, [])]
            if not fl: continue
            if stop_kind == "base": stop = L[e - 10:e].min() if side > 0 else H[e - 10:e].max()
            else: stop = min(z[0] for z in fl) if side > 0 else max(z[1] for z in fl)
            if (side > 0 and stop >= C[e]) or (side < 0 and stop <= C[e]): continue
            last = e + 15
            out.append(dict(e=int(e), side=side, stop=float(stop), vol=bool(V[e] >= 1.5 * M.va20[e]),
                            new20=bool(C[e] > C[e - 20:e].max()) if side > 0 else bool(C[e] < C[e - 20:e].min())))
    return out
def hit(e, side, stop, target=.10):
    if e + 1 >= n: return None
    px = O[e + 1]
    for j in range(e + 1, min(n, e + 121)):
        if (side > 0 and C[j] < stop) or (side < 0 and C[j] > stop): return False
        if ((H[j] / px - 1) if side > 0 else (1 - L[j] / px)) >= target: return True
    return None if e + 120 >= n - 1 else False
BUCK = np.array([2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 30, 40]); _bc = {}
def expected(side, stop_pct, half, bull):
    b = float(BUCK[np.abs(BUCK - stop_pct).argmin()]); k = (side, b, half, bull)
    if k not in _bc:
        r = []
        for i in range(200, n - 2, 3):
            if HALF(i) != half or bool(M.bull_phase[i]) != bull: continue
            x = hit(i, side, C[i] * (1 - side * b / 100))
            if x is not None: r.append(x)
        _bc[k] = np.mean(r) if r else np.nan
    return _bc[k]
def table(rows, f, lab):
    res = {}
    for h in ("2011-18", "2019-26"):
        x = [r for r in rows if r["half"] == h and f(r)]
        if not x: res[h] = dict(n=0); continue
        w = np.array([r["hit"] for r in x], float); p = np.array([r["exp"] for r in x])
        z = (w.sum() - p.sum()) / max(1e-9, np.sqrt((p * (1 - p)).sum()))
        res[h] = dict(n=len(x), win=round(100 * w.mean()), exp=round(100 * p.mean()), edge=round(100 * (w.mean() - p.mean())), z=round(float(z), 1),
                      stop=round(float(np.median([r["stop_pct"] for r in x])), 1))
    print(f"{lab:40}", " | ".join(f"{h}: " + (f"{s['n']:3}x {s['win']:3}% exp {s['exp']:3}% edge {s['edge']:+4} z {s['z']:+.1f} stop {s['stop']}%" if s["n"] else "none") for h, s in res.items()))
    return res
OUT = {}
for sk in ("base", "zone"):
    rows = []
    for s in signals(sk):
        e = s["e"]; h_ = hit(e, s["side"], s["stop"])
        if h_ is None: continue
        sp = abs(O[e + 1] / s["stop"] - 1) * 100
        trend_ok = None
        rows.append(dict(s, hit=h_, half=HALF(e), stop_pct=sp, day=dates[e], exp=expected(s["side"], sp, HALF(e), bool(M.bull_phase[e]))))
    print(f"\n=== stop = {'10-day base' if sk == 'base' else 'flipped zone'}")
    for side, nm in ((1, "BK long"), (-1, "BD short")):
        OUT[f"{sk} {nm}"] = table(rows, lambda r, s=side: r["side"] == s, f"{nm} all")
        OUT[f"{sk} {nm} vol"] = table(rows, lambda r, s=side: r["side"] == s and r["vol"], f"{nm} + volume 1.5x")
        OUT[f"{sk} {nm} novol"] = table(rows, lambda r, s=side: r["side"] == s and not r["vol"], f"{nm} no volume")
        OUT[f"{sk} {nm} new20"] = table(rows, lambda r, s=side: r["side"] == s and r["new20"], f"{nm} + new 20-day extreme")
    if sk == "base":
        marks = ["2019-02-09", "2020-03-22", "2022-12-19", "2023-06-15", "2023-09-13", "2025-04-08", "2026-08-16"]
        allsig = signals(sk)
        print("\nuser's breakout marks -> first BK long within 25 days of the mark's start:")
        for m in marks:
            i = M.pos[m]; hits_ = [s for s in allsig if s["side"] > 0 and i <= s["e"] <= i + 25]
            if hits_:
                s = hits_[0]; print(f"  {m}: BK {dates[s['e']]} close {C[s['e']]:,.0f} (mark low {C[i]:,.0f}, +{(C[s['e']]/C[i]-1)*100:.0f}% later) stop {s['stop']:,.0f} -> {'hit +10%' if hit(s['e'],1,s['stop']) else 'stopped/none'}")
            else: print(f"  {m}: none")
json.dump(dict(doc=__doc__.strip(), results=OUT), open(HERE / "breakout_test.json", "w"), indent=1)
