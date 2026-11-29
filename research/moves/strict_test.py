"""Step 11: strict test of the approved rules (2026-11-28), plus S6 FVG/OB retest drafted from the user's FVG marks.
Rules are fixed in this file BEFORE the run. The user's marks are all 2019-2026, so 2011-2018 is the unseen half.
Outcome: from the entry close, daily closes, 120 days: +10% (and +20%) in the trade's direction before a close beyond
the stop. Baseline: random entries every 3rd day IN THE SAME HALF, same side, same stop width (median of the rule).
Pass: beats its same-half random baseline by 5+ points at +10%, with at least 8 finished signals in that half.

S1 Bull pullback (long)   regime: halving bull phase, weekly EMA50 > EMA200, close > weekly EMA200, and no 50%+ fall
                          from the all-time-high close since that high was made
                          setup: close 10%+ below the 60-day high close; low in an active bullish weekly FVG/OB and
                          close within 3% of the weekly EMA50.  entry: setup-day close.  stop: close below zone bottom
S2 Bear rally (short)     regime: halving bear phase, close 20%+ below ATH. setup: close 10%+ above 60-day low close,
                          high in an active bearish weekly FVG/OB. entry: first daily CHoCH down within 15 days.
                          stop: close above max(zone top, highest high since the setup day)
S4 Sweep & reclaim (long) 50%+ below ATH; weekly close below a bullish weekly zone, weekly close back above its bottom
                          within 4 weeks. entry: that weekly close. stop: lowest low since the break
S5 Cycle top (short)      within 10% of ATH, 12-24 months after halving; close 90%+ above weekly EMA200; highest close
                          of 20 days. entry: first daily CHoCH down within 15 days. stop: close above the high since setup
S6 FVG/OB retest (draft)  zone: active FVG/OB (2x filter). long: price ARRIVES at a bullish zone from above (yesterday's
                          low above the zone top, today's low inside it) and the close holds (close >= zone bottom).
                          short: mirror with a bearish zone (arrives from below, close <= zone top).
                          entry: first daily CHoCH in the trade's direction within 15 days, with no close beyond the
                          zone's far side before it. stop: a daily close beyond the zone's far side.
                          Primary version fixed in advance: WEEKLY zones, CHoCH entry, no regime filter.
                          Also reported (information only): daily zones; setup-day entry; with the halving-phase filter.
"""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
with contextlib.redirect_stdout(io.StringIO()):
    import setups as su, fixes as fx
from zones import find_fvgs, find_obs, dedupe
d, W = su.d, su.W.reset_index(drop=True)
C, H, L, n, dates = su.C, su.H, su.L, su.n, su.dates
HALF = lambda i: "2011-18" if dates[i] < "2019-01-01" else "2019-26"

def outcome(entry, side, stop):
    res, best, status, _ = su.outcome(entry, side, stop)
    w10 = None if res[10] is None else res[10][0]; w20 = None if res[20] is None else res[20][0]
    return dict(entry=dates[entry], close=round(float(C[entry]), 2), stop=round(float(stop), 2),
                stop_dist=round(abs(C[entry] / stop - 1) * 100, 1), win10=w10, win20=w20, best=best, half=HALF(entry), i=entry)

_bcache = {}
def baseline(side, stop_pct, half):
    key = (side, round(stop_pct, 1), half)
    if key in _bcache: return _bcache[key]
    w10 = t10 = w20 = t20 = 0
    for i in range(60, n - 1, 3):
        if HALF(i) != half: continue
        stop = C[i] * (1 - stop_pct / 100) if side > 0 else C[i] * (1 + stop_pct / 100)
        res, _, _, _ = su.outcome(i, side, stop)
        if res[10] is not None: t10 += 1; w10 += res[10][0]
        if res[20] is not None: t20 += 1; w20 += res[20][0]
    _bcache[key] = (round(100 * w10 / t10) if t10 else None, round(100 * w20 / t20) if t20 else None)
    return _bcache[key]

def first_choch(side, i):
    ch = su.choch[side]; later = ch[(ch > i) & (ch <= i + 15)]
    return int(later[0]) if len(later) else None

# ---- S1 ------------------------------------------------------------------
ath = np.maximum.accumulate(C); dd_since_ath = np.zeros(n); m = C[0]; worst = 1.0
for i in range(n):
    if C[i] >= m: m = C[i]; worst = 1.0
    worst = min(worst, C[i] / m); dd_since_ath[i] = 1 - worst
def run_rule(key, extra=lambda i: True):
    days = [i for i in su.location_days(key) if extra(i)]
    out, last = [], -10**9
    for i in days:
        if i <= last: continue
        out.append(i); last = i + 15
    return out
trades = {"S1": [], "S2": [], "S4": [], "S5": []}
for i in run_rule("S1", lambda i: dd_since_ath[i] < 0.5):
    zb = fx.zone_edge(i, 1) or L[i]
    trades["S1"].append(dict(outcome(i, 1, zb), setup=dates[i]))
for i in run_rule("S2"):
    e = first_choch(-1, i)
    if e is None: trades["S2"].append(dict(setup=dates[i], entry=None, half=HALF(i))); continue
    zt = fx.zone_edge(i, -1) or H[i]
    trades["S2"].append(dict(outcome(e, -1, max(zt, H[i:e + 1].max())), setup=dates[i]))
for i in run_rule("S5"):
    e = first_choch(-1, i)
    if e is None: trades["S5"].append(dict(setup=dates[i], entry=None, half=HALF(i))); continue
    trades["S5"].append(dict(outcome(e, -1, H[i:e + 1].max()), setup=dates[i]))
for ev in json.load(open(HERE / "sweep_reclaim.json"))["events"]:
    if ev["below_ath"] >= 50:
        i = su.pos[ev["date"]]; trades["S4"].append(dict(outcome(i, 1, ev["stop"]), setup=ev["date"], zone=ev["zone"]))

# ---- S6 ------------------------------------------------------------------
dday = d.time.dt.tz_convert(None).dt.normalize().values
def zone_table(tf):
    fr = d if tf == "D" else W
    zs = dedupe(find_fvgs(fr, 2.0) + find_obs(fr, 2.0)); rows = []
    for z in zs:
        k = z["known_idx"]
        if tf == "D": kd = k
        else:
            t = (W.time[k] + pd.Timedelta(days=7)).tz_convert(None).normalize().to_datetime64()
            kd = int(np.searchsorted(dday, t))           # first day after the week closed
        inv = n                                           # first day on which the zone is gone (close through far side, on its own timeframe)
        for j in range(k + 1, len(fr)):
            if (z["side"] == "bull" and fr.close[j] < z["bottom"]) or (z["side"] == "bear" and fr.close[j] > z["top"]):
                if tf == "D": inv = j + 1
                else:
                    t = (W.time[j] + pd.Timedelta(days=7)).tz_convert(None).normalize().to_datetime64(); inv = int(np.searchsorted(dday, t))
                break
        rows.append((1 if z["side"] == "bull" else -1, z["bottom"], z["top"], kd, inv, z["kind"]))
    return rows
ZT = {"W": zone_table("W"), "D": zone_table("D")}
def s6(tf, entry_kind, regime):
    sigs = []
    for side, bot, top, kd, inv, kind in ZT[tf]:
        for i in range(max(kd, 1), min(inv, n)):
            arrive = (L[i - 1] > top and L[i] <= top and C[i] >= bot) if side > 0 else (H[i - 1] < bot and H[i] >= bot and C[i] <= top)
            if not arrive: continue
            if regime and not (su.bull_phase[i] if side > 0 else su.bear_phase[i]): continue
            far = bot if side > 0 else top
            if entry_kind == "aggr": e = i
            else:
                e = first_choch(side, i)
                if e is None: continue
                seg = C[i:e + 1]
                if (side > 0 and (seg < bot).any()) or (side < 0 and (seg > top).any()): continue
            sigs.append((e, side, far, i, f"{tf} {kind} {bot:,.0f}-{top:,.0f}"))
    # one signal per side per 15 days (earliest entry; if several zones on that day, the tightest stop)
    sigs.sort(key=lambda s: (s[0], -s[2] * s[1]))
    out, last = [], {1: -10**9, -1: -10**9}
    for e, side, far, i, z in sigs:
        if e <= last[side]: continue
        last[side] = e + 15
        out.append(dict(outcome(e, side, far), setup=dates[i], zone=z, side=side))
    return out

def summarize(rows, side=None):
    res = {}
    for half in ("2011-18", "2019-26"):
        x = [r for r in rows if r.get("entry") and r["half"] == half and (side is None or r.get("side", side) == side)]
        done = [r for r in x if r["win10"] is not None]
        if not x: res[half] = dict(n=0); continue
        sd = float(np.median([r["stop_dist"] for r in x]))
        sides = {r.get("side", side) for r in x}
        s_ = side if side is not None else (sides.pop() if len(sides) == 1 else None)
        b10, b20 = baseline(s_, sd, half) if s_ is not None else (None, None)
        w = sum(r["win10"] for r in done); d20 = [r["win20"] for r in x if r["win20"] is not None]
        win = round(100 * w / len(done)) if done else None
        verdict = ("too few" if len(done) < 8 else ("PASS" if win is not None and b10 is not None and win - b10 >= 5 else "FAIL"))
        res[half] = dict(n=len(done), wins=w, win10=win, win20=round(100 * np.mean(d20)) if d20 else None, stop_med=round(sd, 1),
                         base10=b10, base20=b20, edge=None if win is None or b10 is None else win - b10, verdict=verdict,
                         open=len(x) - len(done))
    return res

R = {}
for k, side in (("S1", 1), ("S2", -1), ("S4", 1), ("S5", -1)):
    R[k] = summarize(trades[k], side)
S6 = {}
for tf in ("W", "D"):
    for ek in ("conf", "aggr"):
        for rg in (False, True):
            rows = s6(tf, ek, rg); name = f"{tf}|{ek}|{'phase' if rg else 'none'}"
            S6[name] = dict(rows=rows, long=summarize(rows, 1), short=summarize(rows, -1))
# the user's FVG marks: did primary S6 catch them?
marks = [("2024-09-07", 1), ("2025-04-10", 1), ("2026-09-15", 1), ("2026-01-14", -1), ("2026-05-06", -1), ("2026-06-14", -1), ("2026-10-21", -1)]
prim = S6["W|conf|none"]["rows"]; primD = S6["D|conf|none"]["rows"]
catch = []
for md, sd in marks:
    hit = [r for r in prim if r["side"] == sd and abs((pd.Timestamp(r["setup"]) - pd.Timestamp(md)).days) <= 20]
    hitD = [r for r in primD if r["side"] == sd and abs((pd.Timestamp(r["setup"]) - pd.Timestamp(md)).days) <= 20]
    catch.append(dict(mark=md, side=sd, weekly=hit, daily=hitD))
if __name__ == "__main__":
    for k, v in R.items(): print(k, json.dumps(v))
    for k, v in S6.items(): print("S6", k, "LONG", json.dumps(v["long"]), "\n        SHORT", json.dumps(v["short"]))
    for c in catch:
        print("mark", c["mark"], c["side"], "W:", [(r["setup"], r["entry"], r["zone"], r["win10"]) for r in c["weekly"]],
              "| D:", [(r["setup"], r["entry"], r["zone"], r["win10"]) for r in c["daily"]])
    json.dump(dict(doc=__doc__.strip(), rules=R, trades=trades, s6={k: dict(long=v["long"], short=v["short"], rows=v["rows"]) for k, v in S6.items()},
                   catch=catch), open(HERE / "strict_test.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
