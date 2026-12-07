"""Long rules built from the up-move anatomy (2026-12-07). Finding: dip conditions (oversold, sweep, volume spike, zone
touch, 3+ red days) are present at most lows but equally at dips that keep falling, so they set the stage only; the edge
must come from how the turn is CONFIRMED. Family "DIP": the stage + an early confirmation, in the halving bull phase.
  Stage (within the last 10 days): close P%+ below the 60-day high close, and k+ exhaustion signs on some day in the window:
         RSI(14) < 35 | took the 20-day low and closed back above | 1.5x+ volume on a down close | at an active daily or
         weekly bullish FVG/OB | RSI bullish divergence
  Trigger: A close above the HIGH of the lowest-close day of the window (the low day is reclaimed)
           B close above the highest high of the last 3 days
           C first daily CHoCH/BOS up (the old way, for comparison)
           D close above the 10-day EMA after the low, with the low 2+ days old
  Stop: a close below the lowest low of the window (the dip low), plus the 8% safety order.
METHOD: every combination is run; the best is PICKED ON 2011-18 ONLY (edge vs matched random, 10+ trades); 2019-26 is the
untouched exam. Then the pick goes through the live filter and into the system score."""
import sys, json, contextlib, io, itertools
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
import upmove_study as U          # reuses the market, indicators and factors (prints its own summary)
from upmove_study import M, C, O, H, L, V, n, dates, rsi, lo20p, va20p, zD, zW, div, valid
import setuplib, setupwatch, system_score
import long_edge as LE
s = pd.Series(C); ema10 = s.ewm(span=10, adjust=False).mean().values
HALF = lambda i: "2011-18" if dates[i] < "2019" else "2019-26"
bull = M.bull_phase & valid
above = C >= M.welong
signs = np.vstack([rsi < 35, (L < lo20p) & (C >= lo20p), (V >= 1.5 * va20p) & (C < np.r_[C[0], C[:-1]]), zD | zW, div]).astype(int)
evup = set(M.ev["any"][1].tolist())


def signals(P, k, trig):
    out, last = [], -10 ** 9
    for e in range(420, n):
        if e <= last or not bull[e]: continue
        w = np.arange(e - 10, e)                           # window before today
        if not (C[w] <= (1 - P / 100) * M.hi60[w]).any(): continue
        if signs[:, w].max(axis=1).sum() < k: continue
        lo_day = w[np.argmin(C[w])]; stop = float(L[e - 10:e + 1].min())
        if trig == "A": ok = C[e] > H[lo_day] and C[e - 1] <= H[lo_day]
        elif trig == "B": ok = C[e] > H[e - 3:e].max() and C[e - 1] <= H[e - 4:e - 1].max()
        elif trig == "C": ok = e in evup
        else: ok = e - lo_day >= 2 and C[e] > ema10[e] and C[e - 1] <= ema10[e - 1]
        if not ok or stop >= C[e]: continue
        last = e + 15
        out.append(dict(e=int(e), stop=stop))
    return out


def judge(rows):
    res = {}
    for h in ("2011-18", "2019-26"):
        x = [r for r in rows if r["half"] == h]
        if not x: res[h] = dict(n=0, edge=-99); continue
        w = np.array([r["hit"] for r in x], float); p = np.array([r["exp"] for r in x])
        res[h] = dict(n=len(x), win=round(100 * w.mean()), rand=round(100 * p.mean()), edge=round(100 * (w.mean() - p.mean())),
                      z=round(float((w.sum() - p.sum()) / max(1e-9, np.sqrt((p * (1 - p)).sum()))), 1), stop=round(float(np.median([r["sp"] for r in x])), 1))
    return res


GRID = list(itertools.product((10, 15, 20), (1, 2, 3), ("A", "B", "C", "D")))
ALL = {}
for P, k, t in GRID:
    rows = LE.rows_for(signals(P, k, t))
    ALL[(P, k, t)] = dict(raw=judge(rows), filt=judge([r for r in rows if r["keep"]]), rows=rows)
    a = ALL[(P, k, t)]["filt"]
    print(f"P{P} k{k} {t}: " + " | ".join(f"{h} {a[h].get('n',0)}x {a[h].get('win','-')}% vs {a[h].get('rand','-')}% edge {a[h]['edge']:+}" for h in a))
# pick on 2011-18 only: highest edge after the filter with 10+ trades
cand = [(v["filt"]["2011-18"]["edge"], key) for key, v in ALL.items() if v["filt"]["2011-18"].get("n", 0) >= 10]
cand.sort(reverse=True)
pick = cand[0][1]
print("PICKED ON 2011-18:", pick, ALL[pick]["filt"])
# the C trigger (CHoCH/BOS) vs early triggers: how early, from the dip low
speed = {}
for t in "ABCD":
    gs = [r for key, v in ALL.items() if key[2] == t and key[:2] == pick[:2] for r in v["rows"]]
    lowgap = [(C[r["e"]] / L[max(0, r["e"] - 10):r["e"] + 1].min() - 1) * 100 for r in gs]
    speed[t] = dict(n=len(gs), median_above_dip_low=round(float(np.median(lowgap)), 1) if gs else None)
print("SPEED", speed)

# system effect of the pick as a SECONDARY long (merged, one trade per day per direction)
d = U.d; M2, S2 = setuplib.all_signals(d)
with contextlib.redirect_stdout(io.StringIO()): base = system_score.score(M2, S2)
K = [x for x in S2 if x.get("_keep") and x.get("_hit") is not None and not x.get("dup_of")]
mv = U.mv
def caught(trades):
    c = 0
    for _, r in mv.iterrows():
        st, en = int(r.start), int(r.end); side = 1 if r.dir == "up" else -1; hp = r.ps + (r.pe - r.ps) / 2
        if any(t["side"] == side and st - 5 <= t["i"] <= en and ((side > 0 and t["px"] <= hp) or (side < 0 and t["px"] >= hp)) for t in trades): c += 1
    return round(100 * c / len(mv), 1)
basel = [dict(i=x["entry_i"], side=x["side"], px=x["entry"], hit=bool(x["_hit"]), day=x["entry_day"]) for x in K]
SYS = {}
for key in [pick] + [kk for _, kk in cand[1:4]]:
    pr = [r for r in ALL[key]["rows"] if r["keep"]]
    new = [dict(i=r["e"], side=1, px=C[r["e"]], hit=bool(r["hit"]), day=r["day"]) for r in pr if not any(b["i"] == r["e"] and b["side"] == 1 for b in basel)]
    allt = basel + new
    a = lambda x: round(100 * np.mean([t["hit"] for t in x]))
    SYS[str(key)] = dict(added=len(new), added_won=sum(t["hit"] for t in new), total=len(allt), acc=a(allt),
                         halves=(a([t for t in allt if t["day"] < "2019"]), a([t for t in allt if t["day"] >= "2019"])), capture=caught(allt), base_capture=caught(basel))
    print("SYSTEM with", key, SYS[str(key)])
json.dump(dict(doc=__doc__.strip(), grid={str(k): dict(raw=v["raw"], filt=v["filt"]) for k, v in ALL.items()}, pick=str(pick),
               pick_trades=[dict(day=r["day"], won=bool(r["hit"]), stop=round(r["sp"], 1), verdict=r["verdict"]) for r in ALL[pick]["rows"]],
               speed=speed, system=SYS), open(HERE / "upmove_rules.json", "w"), indent=1, default=str)
