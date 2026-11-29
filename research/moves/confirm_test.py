"""Step 12: FVG/OB retest - which confirmation works best (CHoCH, BOS, either), and what else changes the result.
Fixed before the run (user, 2026-11-28: "test which would be better the CHoCH or BOS ... consider anything else").
Arrival  long: yesterday's low above a bullish zone's top, today's low inside it, close >= zone bottom.
         short: mirror with a bearish zone. Zones: FVG/OB, 2x filter, daily or weekly, still active.
Confirm  first daily structure break in the trade's direction within 15 days after arrival, no close beyond the zone's
         far side before it:  CHoCH only / BOS only / either.  Reference: enter on the arrival-day close.
Stop     a daily close beyond the zone's far side.  Outcome: +10% (and +20%) before the stop, 120 days.
Expected every signal gets its own random baseline: random entries, same side, same half (2011-18 / 2019-26),
         same halving phase (bull/bear) and same stop width. Edge = win rate - average expected. z = how many standard
         errors the wins sit above expected (|z| < 2 is within luck).
Factors  (each split only reported, judged by whether BOTH halves agree):
         fresh = first arrival at that zone; trend_d / trend_w = daily / weekly structure state at arrival points the
         trade's way; phase = halving phase matches the trade (bull for longs, bear for shorts); vol = confirmation-day
         volume 1.5x+ its 20-day average; tight = stop 10% or less away."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
with contextlib.redirect_stdout(io.StringIO()):
    import strict_test as T
from structure import trend_state, map_state
su = T.su; d, W, C, H, L, n, dates = T.d, T.W, T.C, T.H, T.L, T.n, T.dates
V = d.volume.values; va = pd.Series(V).rolling(20).mean().values
st_d, _, ev = trend_state(d, 2)
st_w_raw, _, _ = trend_state(W, 2)
st_w = map_state(d, W, st_w_raw, pd.Timedelta(days=7))
EV = {k: {s: np.array(sorted(e["idx"] for e in ev if (k == "any" or e["kind"] == k) and e["dir"] == ("up" if s > 0 else "down")))
          for s in (1, -1)} for k in ("CHoCH", "BOS", "any")}
BUCK = np.array([2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 30, 40])
_bc = {}
def expected(side, stop_pct, half, bull):
    b = float(BUCK[np.abs(BUCK - stop_pct).argmin()]); key = (side, b, half, bull)
    if key not in _bc:
        w = t = 0
        for i in range(60, n - 1, 3):
            if T.HALF(i) != half or bool(su.bull_phase[i]) != bull: continue
            stop = C[i] * (1 - b / 100) if side > 0 else C[i] * (1 + b / 100)
            res, _, _, _ = su.outcome(i, side, stop)
            if res[10] is not None: t += 1; w += res[10][0]
        _bc[key] = w / t if t else np.nan
    return _bc[key]
def signals(tf, conf):
    sigs = []
    for zid, (side, bot, top, kd, inv, kind) in enumerate(T.ZT[tf]):
        arrivals = 0
        for i in range(max(kd, 1), min(inv, n)):
            arrive = (L[i - 1] > top and L[i] <= top and C[i] >= bot) if side > 0 else (H[i - 1] < bot and H[i] >= bot and C[i] <= top)
            if not arrive: continue
            arrivals += 1
            if conf == "arrival": e = i
            else:
                ch = EV[conf][side]; later = ch[(ch > i) & (ch <= i + 15)]
                if not len(later): continue
                e = int(later[0]); seg = C[i:e + 1]
                if (side > 0 and (seg < bot).any()) or (side < 0 and (seg > top).any()): continue
            far = bot if side > 0 else top
            sigs.append(dict(e=e, i=i, side=side, far=far, zone=f"{tf} {kind} {bot:,.0f}-{top:,.0f}", fresh=arrivals == 1))
    sigs.sort(key=lambda s: (s["e"], -s["far"] * s["side"]))
    out, last = [], {1: -10**9, -1: -10**9}
    for s in sigs:
        if s["e"] <= last[s["side"]]: continue
        last[s["side"]] = s["e"] + 15
        o = T.outcome(s["e"], s["side"], s["far"])
        if o["win10"] is None: continue
        e, i, side = s["e"], s["i"], s["side"]
        o.update(setup=dates[i], side=side, zone=s["zone"], fresh=s["fresh"],
                 trend_d=st_d[i] == ("bull" if side > 0 else "bear"), trend_w=st_w[i] == ("bull" if side > 0 else "bear"),
                 phase=bool(su.bull_phase[e]) == (side > 0), vol=bool(V[e] >= 1.5 * va[e]) if va[e] == va[e] else False,
                 tight=o["stop_dist"] <= 10, exp=expected(side, o["stop_dist"], o["half"], bool(su.bull_phase[e])))
        out.append(o)
    return out
def score(rows):
    if not rows: return dict(n=0)
    w = np.array([r["win10"] for r in rows], float); p = np.array([r["exp"] for r in rows])
    z = (w.sum() - p.sum()) / max(1e-9, np.sqrt((p * (1 - p)).sum()))
    w20 = [r["win20"] for r in rows if r["win20"] is not None]
    return dict(n=len(rows), win=round(100 * w.mean()), exp=round(100 * p.mean()), edge=round(100 * (w.mean() - p.mean())), z=round(float(z), 1),
                win20=round(100 * np.mean(w20)) if w20 else None, stop_med=round(float(np.median([r["stop_dist"] for r in rows])), 1))
FACTORS = ("fresh", "trend_d", "trend_w", "phase", "vol", "tight")
RES = {}; ROWS = {}
for tf in ("D", "W"):
    for conf in ("CHoCH", "BOS", "any", "arrival"):
        rows = signals(tf, conf); ROWS[f"{tf}|{conf}"] = rows
        for side in (1, -1):
            for half in ("2011-18", "2019-26"):
                x = [r for r in rows if r["side"] == side and r["half"] == half]
                ent = dict(all=score(x))
                for f in FACTORS:
                    ent[f] = dict(yes=score([r for r in x if r[f]]), no=score([r for r in x if not r[f]]))
                RES[f"{tf}|{conf}|{'long' if side > 0 else 'short'}|{half}"] = ent
marks = [("2024-09-07", 1), ("2025-04-10", 1), ("2026-09-15", 1), ("2026-01-14", -1), ("2026-05-06", -1), ("2026-06-14", -1), ("2026-10-21", -1)]
CATCH = {k: [dict(mark=m, hits=[(r["setup"], r["entry"], r["zone"], r["win10"]) for r in rows if r["side"] == s and abs((pd.Timestamp(r["setup"]) - pd.Timestamp(m)).days) <= 20])
             for m, s in marks] for k, rows in ROWS.items()}
if __name__ == "__main__":
    print("MAIN TABLE: win% vs matched expected% (edge, z)")
    for k, v in RES.items():
        a = v["all"]
        if a["n"]: print(f"{k:28} n={a['n']:3} win {a['win']:3}% exp {a['exp']:3}% edge {a['edge']:+4} z {a['z']:+.1f}  +20%:{a['win20']}  stop~{a['stop_med']}")
    print("\nFACTOR SPLITS where yes-edge minus no-edge >= 10 in BOTH halves (n>=5 each side):")
    for tf in ("D", "W"):
        for conf in ("CHoCH", "BOS", "any", "arrival"):
            for sd in ("long", "short"):
                for f in FACTORS:
                    vals = []
                    for half in ("2011-18", "2019-26"):
                        e = RES[f"{tf}|{conf}|{sd}|{half}"][f]
                        if e["yes"].get("n", 0) >= 5 and e["no"].get("n", 0) >= 5: vals.append((e["yes"], e["no"]))
                    if len(vals) == 2 and all(y["edge"] - nn["edge"] >= 10 for y, nn in vals):
                        print(f"  {tf}|{conf}|{sd} {f}: " + " ; ".join(f"yes {y['n']}x {y['win']}% (edge {y['edge']:+}) vs no {nn['n']}x {nn['win']}% (edge {nn['edge']:+})" for y, nn in vals))
                    if len(vals) == 2 and all(nn["edge"] - y["edge"] >= 10 for y, nn in vals):
                        print(f"  {tf}|{conf}|{sd} NOT {f}: " + " ; ".join(f"no {nn['n']}x {nn['win']}% (edge {nn['edge']:+}) vs yes {y['n']}x {y['win']}% (edge {y['edge']:+})" for y, nn in vals))
    print("\nMARKS CAUGHT")
    for k, v in CATCH.items(): print(k, sum(1 for m in v if m["hits"]), "/7", [m["mark"] for m in v if not m["hits"]])
    json.dump(dict(doc=__doc__.strip(), results=RES, catch=CATCH, rows={k: v for k, v in ROWS.items()}), open(HERE / "confirm_test.json", "w"), indent=1,
              default=lambda o: o.item() if hasattr(o, "item") else str(o))
