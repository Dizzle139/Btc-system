"""(2026-12-07, user approved: "let's create an edge") Long setups for normal bull markets, our biggest blind spot.
Already tried and rejected: FVG/OB retest longs (step 13), zone-flip breakout (16), weekly sweep-reclaim, 10% pullback +
CHoCH/BOS (tc_test). Four NEW ideas, fixed before the run:
  L1 BAND   bull-market support band: the last closed week's low touched the band (21-week EMA / 20-week SMA, the higher one)
            and the week closed at or above the lower one (the band held). Trigger: the first daily CHoCH/BOS up within
            10 days after that week, closing above the band. Stop: a close below that week's low.
  L2 SQUEEZE volatility squeeze breakout: yesterday's 20-day Bollinger width was in the lowest 15% of the past 365 days;
            today closes above the highest close of the prior 20 days. Stop: a close below the prior 20-day low.
  L3 FLUSH  bull flush and reclaim: within the last 10 days a close 15%+ below the 60-day high close with RSI(14) under 35;
            trigger: a daily CHoCH/BOS up. Stop: a close below the lowest low of the last 15 days.
  L4 THRUST volume thrust: a close up 5%+ on the day, on 2x+ the prior 20-day average volume, at a new 20-day closing high.
            Stop: a close below the thrust day's low.
Regimes: (a) NEUTRAL cell (bull phase, above the weekly EMA200) = normal bull market; (b) any bull phase.
One signal per setup per 15 days. Scored as v8: from the signal close, +10% before a close below the stop (or the safety
order 8% below it), 120 days; against random longs matched on half, phase, side of the weekly EMA200 and stop width.
PASS = 5+ points over random in BOTH halves with 8+ trades in each (and reported after the live filter)."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True); M = setuplib.Market(d)
C, O, H, L, V, n, dates = M.C, M.O, M.H, M.L, M.V, M.n, M.dates
HALF = lambda i: "2011-18" if dates[i] < "2019-01-01" else "2019-26"
above = C >= M.welong
bull = M.bull_phase & ~np.isnan(M.hc)
SAFETY = setuplib.SAFETY

# weekly band mapped to days (the last CLOSED week)
W = M.W.copy(); W["e21"] = W.close.ewm(span=21, adjust=False).mean(); W["s20"] = W.close.rolling(20).mean()
wk = np.searchsorted((W.time + pd.Timedelta(days=7)).values, (d.reset_index(drop=True).time + pd.Timedelta(days=1)).values, side="right") - 1
def wmap(col): return np.where(wk >= 0, W[col].values[np.clip(wk, 0, None)], np.nan)
w_lo, w_cl, w_e21, w_s20 = wmap("low"), wmap("close"), wmap("e21"), wmap("s20")
band_hi, band_lo = np.fmax(w_e21, w_s20), np.fmin(w_e21, w_s20)
s = pd.Series(C)
bw = (4 * s.rolling(20).std() / s.rolling(20).mean()).values
bw_rank = pd.Series(bw).rolling(365, min_periods=200).apply(lambda x: (x[:-1] < x[-1]).mean() if len(x) > 1 else np.nan, raw=True).values
delta = s.diff(); up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
rsi = (100 - 100 / (1 + up / dn)).values
hi20_prev = s.shift(1).rolling(20).max().values
lo20_prev = pd.Series(L).shift(1).rolling(20).min().values
va20_prev = pd.Series(V).shift(1).rolling(20).mean().values
evup = set(M.ev["any"][1].tolist())


def signals(kind, regime):
    out, last = [], -10 ** 9
    for e in range(400, n):
        if e <= last or not bull[e] or (regime == "cell" and not above[e]): continue
        stop = None
        if kind == "L1":
            if e not in evup or C[e] <= band_hi[e]: continue
            # a band-holding week closed within the last 10 days
            for k in range(e, max(e - 11, 0), -1):
                if wk[k] != wk[k - 1] and w_lo[k] <= band_hi[k] and w_cl[k] >= band_lo[k]:
                    stop = float(w_lo[k]); break
        elif kind == "L2":
            if not (bw_rank[e - 1] <= 0.15 and C[e] > hi20_prev[e]): continue
            stop = float(lo20_prev[e])
        elif kind == "L3":
            if e not in evup: continue
            w = range(e - 10, e + 1)
            if not any(C[k] <= 0.85 * M.hi60[k] and rsi[k] < 35 for k in w): continue
            stop = float(L[e - 15:e + 1].min())
        elif kind == "L4":
            if not (C[e] / C[e - 1] - 1 >= 0.05 and V[e] >= 2 * va20_prev[e] and C[e] > hi20_prev[e]): continue
            stop = float(L[e])
        if stop is None or not np.isfinite(stop) or stop >= C[e]: continue
        last = e + 15
        out.append(dict(e=int(e), stop=stop))
    return out


def hit(e, stop):
    px = C[e]; sf = stop * (1 - SAFETY)
    for j in range(e + 1, min(n, e + 121)):
        if L[j] <= sf or C[j] < stop: return False
        if H[j] / px - 1 >= .10: return True
    return None if e + 120 >= n - 1 else False


BUCK = np.array([2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 30, 40]); _bc = {}
def expected(sp, h, ab):
    b = float(BUCK[np.abs(BUCK - sp).argmin()]); k = (b, h, ab)
    if k not in _bc:
        r = [x for i in range(400, n - 2, 2) if HALF(i) == h and bull[i] and bool(above[i]) == ab
             for x in [hit(i, C[i] * (1 - b / 100))] if x is not None]
        _bc[k] = np.mean(r) if r else np.nan
    return _bc[k]


def rows_for(sigs):
    rows = []
    for g in sigs:
        e = g["e"]; h_ = hit(e, g["stop"])
        if h_ is None: continue
        sp = abs(C[e] / g["stop"] - 1) * 100
        sg = setuplib._sig(M, "S1", 1, e, e, g["stop"]); sg["ctx"] = setuplib.context(M, sg)
        v = setupwatch._verdict(sg)
        rows.append(dict(e=e, day=dates[e], hit=h_, half=HALF(e), sp=sp, exp=expected(sp, HALF(e), bool(above[e])), keep=v.startswith("VALID"), verdict=v))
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
    print(f"{lab:34}", " | ".join(f"{h}: " + (f"{s_['n']:3}x {s_['win']:3}% rand {s_['exp']:3}% edge {s_['edge']:+4} z {s_['z']:+.1f} stop {s_['stop']}%" if s_["n"] else "none") for h, s_ in res.items()), "PASS" if ok else "")
    return dict(res, passes=ok)


if __name__ == "__main__":
    OUT, ROWS = {}, {}
    for kind in ("L1", "L2", "L3", "L4"):
        for rg in ("cell", "bull"):
            rows = rows_for(signals(kind, rg)); nm = f"{kind} {'normal bull (above EMA200)' if rg == 'cell' else 'any bull phase'}"
            ROWS[nm] = rows
            OUT[nm] = tab(rows, lambda r: True, nm)
            OUT[nm + " | after filter"] = tab(rows, lambda r: r["keep"], "   ... after the live filter")
    json.dump(dict(doc=__doc__.strip(), results=OUT, rows={k: [dict(r, hit=bool(r["hit"])) for r in v] for k, v in ROWS.items()}),
              open(HERE / "long_edge.json", "w"), indent=1, default=str)
