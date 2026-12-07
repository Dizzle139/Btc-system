"""4H test (approved 2026-12-06). Fixed before the run.
Question: if S6 and BD (the short setups with a proven edge) confirm on 4H candles instead of the daily close, do we get in
earlier and catch more moves without adding noise?
  S6-4H  a 4H candle reaches into an active daily bearish FVG/OB from below (previous 4H high under the zone, this high in
         it, close at or below the top); entry = the first 4H CHoCH or BOS down within 15 days, no 4H close above the zone
         top before it; stop = a daily close above the zone top. Grade: bear phase + 4H volume >= 1.5x its 20-bar average.
  BD-4H  a 4H close below an active daily bullish FVG/OB (zone flips) with a 4H CHoCH or BOS down in the last 12 bars;
         stop = a daily close above the highest high of the previous 10 days.
  Both: one signal per 15 days; the same live filter (v5) using the last CLOSED day's context; zones from the daily chart
  known before the 4H candle's day.
Outcome (same engine for daily and 4H): from the entry price, +10% in the trade's direction (4H high/low) before a DAILY
close beyond the stop, 120 days. Data: the user's TradingView 4H (2017-) and Bitstamp daily. Halves: 2017-18 / 2019-26."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
from structure import trend_state
d = load(utc=True); d = d[d.time < pd.Timestamp("2026-11-30", tz="UTC")]
tv = pd.read_csv("/home/claude/tvdata/btc_1d.csv"); tv["time"] = pd.to_datetime(tv.time, utc=True)
ex = tv[(tv.time >= pd.Timestamp("2026-11-30", tz="UTC")) & (tv.time < pd.Timestamp("2026-12-07", tz="UTC"))].copy(); ex["ts"] = (ex.time.astype("int64") // 10**12).astype(int)
d = pd.concat([d, ex[d.columns]], ignore_index=True)
M, S = setuplib.all_signals(d)
h = pd.read_csv("/home/claude/tvdata/btc_4h.csv"); h["time"] = pd.to_datetime(h.time, utc=True)
h = h[h.time < pd.Timestamp("2026-12-07", tz="UTC")].reset_index(drop=True)
hO, hH, hL, hC, hV = (h[k].values for k in ("open", "high", "low", "close", "volume"))
hday = h.time.dt.strftime("%Y-%m-%d").values
hdi = np.array([M.pos.get(x, -1) for x in hday])          # daily index of each 4H bar
eod = (h.time.dt.hour.values == 20)                         # last 4H bar of the day: its close = the daily close
_, _, ev4 = trend_state(h.rename(columns={}), 2)
EV4 = {s: np.array(sorted(e["idx"] for e in ev4 if e["dir"] == ("up" if s > 0 else "down")), dtype=int) for s in (1, -1)}
va4 = pd.Series(hV).rolling(20).mean().values
def outcome4(e, side, stop, px):
    for j in range(e + 1, min(len(h), e + 721)):
        if (1 - hL[j] / px if side < 0 else hH[j] / px - 1) >= .10: return True, j
        if eod[j] and ((side < 0 and hC[j] > stop) or (side > 0 and hC[j] < stop)): return False, j
    return (None, None) if e + 720 >= len(h) - 1 else (False, None)
def ctx_sig(key, side, di_closed, px, stop, grade="", zone=""):
    s = setuplib._sig(M, key, side, di_closed, di_closed, stop, zone=zone, grade=grade); s["entry"] = float(px)
    s["ctx"] = setuplib.context(M, s); return s
def s6_4h():
    out = []
    for zside, bot, top, kd, inv, kind, tf in M.ZT["D"]:
        if zside != -1: continue
        bars = np.flatnonzero((hdi > kd) & (hdi < inv))
        for b in bars:
            if b == 0 or not (hH[b - 1] < bot and hH[b] >= bot and hC[b] <= top): continue
            later = EV4[-1][(EV4[-1] > b) & (EV4[-1] <= b + 90)]
            if not len(later): continue
            e = int(later[0])
            if (hC[b:e + 1] > top).any(): continue
            out.append((e, top, f"daily bearish {kind} {bot:,.0f}-{top:,.0f}", b))
    return out
def bd_4h():
    zones = [(bot, top, kd, inv, kind) for zside, bot, top, kd, inv, kind, tf in M.ZT["D"] if zside == 1]
    out = []
    for bot, top, kd, inv, kind in zones:
        bars = np.flatnonzero((hdi > kd) & (hdi <= inv))
        for b in bars:
            if b == 0 or not (hC[b] < bot and hC[b - 1] >= bot): continue
            if not ((EV4[-1] > b - 12) & (EV4[-1] <= b)).any(): continue
            di = hdi[b]; stop = float(M.H[max(0, di - 10):di].max())
            if stop <= hC[b]: continue
            out.append((b, stop, f"broke below daily bullish {kind} {bot:,.0f}-{top:,.0f}", b)); break
    return out
def run4(key, raw):
    raw.sort(); res, last = [], -10 ** 9
    for e, stop, zone, b in raw:
        if e <= last or hdi[e] < 1: continue
        last = e + 90
        px = hC[e]; grade = ""
        if key == "S6":
            ph = bool(M.bear_phase[hdi[e] - 1]); vol = bool(hV[e] >= 1.5 * va4[e]) if va4[e] == va4[e] else False
            grade = "A" if ph and vol else "B" if ph or vol else "no trade"
        s = ctx_sig(key, -1, hdi[e] - 1, px, stop, grade, zone)
        win, j = outcome4(e, -1, stop, px)
        res.append(dict(setup=key, t=str(h.time[e]), day=hday[e], px=float(px), stop=stop, keep=setupwatch.verdict(s).startswith("VALID"), win=win, zone=zone))
    return res
def daily(key):
    res = []
    for s in S:
        if s["setup"] != key or s["entry_i"] is None or s["entry_day"] < "2017-01-01": continue
        e = np.flatnonzero((hday == s["entry_day"]) & eod)
        if not len(e): continue
        e = int(e[0]); win, j = outcome4(e, -1, s["stop"], s["entry"])
        res.append(dict(setup=key, t=str(h.time[e]), day=s["entry_day"], px=s["entry"], stop=s["stop"], keep=setupwatch.verdict(s).startswith("VALID"), win=win, zone=s["zone"]))
    return res
R = {"S6 daily": daily("S6"), "S6 4H": run4("S6", s6_4h()), "BD daily": daily("BD"), "BD 4H": run4("BD", bd_4h())}
mv = pd.read_csv(HERE / "moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10) & (mv.dir == "down") & (mv.start_date >= "2017-01-01")]
def captured(rows):
    c = 0
    for _, m in mv.iterrows():
        a, b_ = m.start_date, m.end_date; hp = m.ps + (m.pe - m.ps) / 2
        if any(r["keep"] and r["win"] is not None and (pd.Timestamp(a) - pd.Timedelta(days=5)).strftime("%Y-%m-%d") <= r["day"] <= b_ and r["px"] >= hp for r in rows): c += 1
    return c
OUT = {}
print(f"down-moves of 10%+ since 2017: {len(mv)}")
for k, rows in R.items():
    line = f"{k:9}"
    for half, f in (("2017-18", lambda r: r["day"] < "2019"), ("2019-26", lambda r: r["day"] >= "2019")):
        x = [r for r in rows if f(r) and r["keep"] and r["win"] is not None]
        line += f" | {half}: traded {len(x)}, won {sum(r['win'] for r in x)} ({round(100*np.mean([r['win'] for r in x])) if x else '-'}%)"
    line += f" | down-moves caught {captured(rows)}"
    print(line); OUT[k] = rows
# timing: for each daily traded signal, is there a 4H traded signal of the same setup in the 15 days before or same day? entry advantage
for key in ("S6", "BD"):
    adv = []
    for r in [r for r in R[f"{key} daily"] if r["keep"]]:
        cand = [q for q in R[f"{key} 4H"] if q["keep"] and pd.Timestamp(r["day"]) - pd.Timedelta(days=15) <= pd.Timestamp(q["day"]) <= pd.Timestamp(r["day"])]
        if cand:
            q = cand[0]; adv.append(((q["px"] / r["px"] - 1) * 100, (pd.Timestamp(r["t"]) - pd.Timestamp(q["t"])).total_seconds() / 3600))
    if adv:
        a = np.array(adv); print(f"{key}: 4H found {len(adv)} of the daily trades earlier/same: median entry {np.median(a[:,0]):+.1f}% better for the short, median {np.median(a[:,1]):.0f} hours earlier")
    only4 = [q for q in R[f"{key} 4H"] if q["keep"] and q["win"] is not None and not any(r["keep"] and abs((pd.Timestamp(r['day']) - pd.Timestamp(q['day'])).days) <= 15 for r in R[f"{key} daily"])]
    print(f"{key}: 4H-only traded signals (no daily trade within 15 days): {len(only4)}, won {sum(q['win'] for q in only4)}")
json.dump(OUT, open(HERE / "four_h_test.json", "w"), indent=1, default=str)
