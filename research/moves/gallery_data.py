"""Examples for the Setup Gallery page: for each setup, recent winners and a failure, with everything needed to draw them."""
import sys, json, re, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
from zones import find_fvgs, find_obs, dedupe
d = load(utc=True)
DDS = pd.read_csv(HERE / "drawdown_study.csv")      # run drawdown_study.py first
DDK = {(r.setup, r.day): r for r in DDS.itertuples()}
M, S = setuplib.all_signals(d)
ZD = dedupe(find_fvgs(d, 2.0) + find_obs(d, 2.0)); WW = M.W.reset_index(drop=True); ZW = dedupe(find_fvgs(WW, 2.0) + find_obs(WW, 2.0))
def zone_form(s, z):
    """day index the zone formed (daily zones) or the first day of the week it formed (weekly zones)"""
    if not z: return None
    for zs, tf in ((ZD, "D"), (ZW, "W")):
        for q in zs:
            if abs(q["bottom"] - z[0]) <= 1 and abs(q["top"] - z[1]) <= 1:
                return q["form_idx"] if tf == "D" else M.pos.get(str(WW.time[q["form_idx"]].date()))
    return None
with contextlib.redirect_stdout(io.StringIO()): system_score.score(M, S)
num = lambda x: float(x.replace(",", ""))
def zone_of(s):
    m = re.search(r"([\d,]+)-([\d,]+)", s["zone"] or "")
    return [num(m.group(1)), num(m.group(2))] if m else None
def outcome(s):
    e, side, stop = s["entry_i"], s["side"], s["stop"]; px = M.C[e]; risk = abs(px / stop - 1)
    tp1, tp2 = px * (1 + side * .10), px * (1 + side * 3 * risk)
    t1 = t2 = st = None; cur = stop
    for j in range(e + 1, min(M.n, e + 121)):
        if (side > 0 and M.C[j] < cur) or (side < 0 and M.C[j] > cur): st = j; break
        if t1 is None and ((side > 0 and M.H[j] >= tp1) or (side < 0 and M.L[j] <= tp1)): t1 = j; cur = px
        if t1 is not None and ((side > 0 and M.H[j] >= tp2) or (side < 0 and M.L[j] <= tp2)): t2 = j; break
    return dict(tp1=tp1, tp2=tp2, t1=t1, t2=t2, st=st)
def card(s, tag):
    e, i0 = s["entry_i"], s["setup_i"]; o = outcome(s); c = s["ctx"]
    zf = zone_form(s, zone_of(s))
    # closest approach to the stop before the trade ended (wick), and whether a wick touched it
    endj = o["t1"] or o["st"] or min(M.n - 1, e + 120); near = None; touched = None
    for j in range(e + 1, endj + 1):
        g = (s["stop"] / M.L[j] - 1) * 100 if s["side"] > 0 else (1 - M.H[j] / s["stop"]) * 100
        g = -g if s["side"] > 0 else g
        dist = (M.L[j] / s["stop"] - 1) * 100 if s["side"] > 0 else (s["stop"] / M.H[j] - 1) * 100
        if near is None or dist < near[0]: near = (dist, M.dates[j])
        if dist <= 0 and touched is None: touched = M.dates[j]
    a = max(0, min(i0, e) - 45); end_ = [x for x in (o["t2"], o["st"], o["t1"]) if x]; b = min(M.n - 1, max(end_ + [e]) + 15)
    b = min(b, e + 75)
    cand = [[M.dates[j], round(M.O[j], 2), round(M.H[j], 2), round(M.L[j], 2), round(M.C[j], 2)] for j in range(a, b + 1)]
    ev = [[e_["idx"] - a, e_["kind"], e_["dir"], round(e_["level"], 2)] for e_ in M.ev_d if a <= e_["idx"] <= b]
    side = "long" if s["side"] > 0 else "short"
    z = zone_of(s); px = M.C[e]
    res = ("won: +10%% on %s" % M.dates[o["t1"]] + (", 3R on %s" % M.dates[o["t2"]] if o["t2"] else "") + (", runner stopped at entry %s" % M.dates[o["st"]] if o["st"] and o["t1"] else "")) if o["t1"] else (("failed: stopped %s" % M.dates[o["st"]]) if o["st"] else "open / timed out")
    story = []
    if s["setup"] in ("S6",):
        story.append(f"Price came back up into the {s['zone']} on {M.dates[i0]} and the close held at or below the zone top.")
        story.append(f"On {M.dates[e]} the daily structure broke down (CHoCH or BOS) - that close ({px:,.0f}) is the entry. Stop: a daily close above {s['stop']:,.0f}.")
    elif s["setup"] == "BD":
        story.append(f"On {M.dates[e]} the daily structure broke down AND price closed below a support zone ({s['zone']}), flipping it to resistance.")
        story.append(f"Entry {px:,.0f}; stop: a daily close above the 10-day high {s['stop']:,.0f}.")
    elif s["setup"] == "S1":
        story.append(f"In a bull market, price pulled back 10%+ from its 60-day high into a bullish weekly zone near the weekly EMA50 ({M.we50[e]:,.0f}).")
        story.append(f"Entry on that close ({px:,.0f}); stop: a daily close below the zone at {s['stop']:,.0f}.")
    elif s["setup"] == "WR":
        story.append(f"Price returned to the {s['zone']} for the second time or more (the first touch of a weekly zone is a warning, later touches hold better).")
        story.append(f"On {M.dates[e]} the daily structure turned up (CHoCH or BOS) - entry {px:,.0f}. Stop: a daily close below {s['stop']:,.0f}.")
    elif s["setup"] == "S4":
        story.append(f"Deep in a bear market (50%+ below the high), a weekly close broke below a bullish weekly zone, then within 4 weeks a weekly close reclaimed it: {s['zone']}.")
        story.append(f"Entry at the reclaim week's close ({px:,.0f}); stop: the lowest low since the break, {s['stop']:,.0f}.")
    elif s["setup"] == "TH":
        story.append(f"Bull phase. On {M.dates[e]} the day closed up strongly on heavy volume at a new 20-day closing high ({s['zone']}): buyers stepping in as price leaves its base.")
        story.append(f"Entry on that close ({px:,.0f}); stop: a daily close below the thrust day's low, {s['stop']:,.0f}.")
    elif s["setup"] == "DP":
        story.append(f"Bull phase: price fell 20%+ from its 60-day high, then the daily structure turned up (CHoCH or BOS) on {M.dates[e]}.")
        story.append(f"Entry {px:,.0f}; stop: a daily close below the dip low, {s['stop']:,.0f}. Logged only - no alert.")
    elif s["setup"] == "S2":
        story.append(f"In a bear phase, price rallied 10%+ off its 60-day low into a bearish weekly zone ({M.dates[i0]}); entry on the first daily CHoCH down ({M.dates[e]}, {px:,.0f}).")
    elif s["setup"] == "S5":
        story.append(f"Near the all-time high, 12-24 months after the halving and 90%+ above the weekly EMA200; entry on the first daily CHoCH down ({M.dates[e]}, {px:,.0f}).")
    return dict(tag=tag, setup=s["setup"], name=s["name"], side=side, setup_day=M.dates[i0], entry_day=M.dates[e], entry=round(px, 2),
                stop=round(s["stop"], 2), tp1=round(o["tp1"], 2), tp2=round(o["tp2"], 2), zone=z, zone_text=s["zone"],
                i_setup=i0 - a, i_entry=e - a, i_t1=(o["t1"] - a) if o["t1"] else None, i_t2=(o["t2"] - a) if o["t2"] else None, i_st=(o["st"] - a) if o["st"] else None,
                result=res, won=bool(o["t1"]), verdict=setupwatch.verdict(s), grade=s["grade"], tier=setupwatch.TIER[s["setup"]],
                trend=c["trend"], bias=c["bias"], phase=c["phase_text"], below_ath=c["below_ath"], wstruct=c["weekly_structure"], dstruct=c["daily_structure"],
                stop_pct=c["stop_pct"], story=story,
                i_zone=(zf - a) if zf is not None else None, zone_formed=M.dates[zf] if zf is not None else None,
                dd=(lambda r: None if r is None else dict(against=r.worst_against, used_wick=int(r.stop_used_wick), used_close=int(r.stop_used_close), bucket=r.bucket, days_under=int(r.days_under_entry)))(DDK.get((s["setup"], M.dates[e]))),
                nearest_stop=None if near is None else [round(near[0], 2), near[1]], wick_touch=touched, candles=cand, events=ev,
                e50=[round(M.we50[j], 2) for j in range(a, b + 1)], e200=[round(M.we200[j], 2) for j in range(a, b + 1)])
sig = [s for s in S if s["entry_i"] is not None and not s.get("dup_of")]
OUT = {}
for key in ("S6", "BD", "TH", "S1", "WR", "S4", "DP", "S2", "S5"):
    x = [s for s in sig if s["setup"] == key and s.get("_hit") is not None]
    valid = [s for s in x if setupwatch.verdict(s).startswith("VALID")]
    wins = [s for s in valid if s["_hit"] and s["entry_day"] != "2026-12-03"][-2:]; fails = [s for s in valid if not s["_hit"]][-1:]
    cards = [card(s, "winner") for s in wins] + [card(s, "failure") for s in fails]
    if key in ("S2", "S5", "DP") and not cards:
        x2 = [s for s in x if "LOG ONLY" in setupwatch.verdict(s)]
        cards = [card(s, "logged (no alert)") for s in [t for t in x2 if t["_hit"]][-2:] + [t for t in x2 if not t["_hit"]][-1:]]
    if key in ("S2", "S5") and not cards:
        cards = [card(s, "logged (no alert)") for s in x[-2:]]
    blocked = [s for s in x if not setupwatch.verdict(s).startswith("VALID") and "LOG ONLY" not in setupwatch.verdict(s) and "DUPLICATE" not in setupwatch.verdict(s)][-1:]
    used = {c["entry_day"] for c in cards}
    cards += [card(s, "filtered out") for s in blocked if s["entry_day"] not in used]
    OUT[key] = cards
# the live Dec 3 S6
live = [s for s in S if s["setup"] == "S6" and s["entry_day"] == "2026-12-03"]
if live:
    c_ = card(live[0], "live (Dec 3)"); c_["verdict"] = "On the day (v4): NO TRADE (against the bias: BULLISH). Under v5+ rules it is a valid trade."; OUT["S6"].insert(0, c_)
# close calls: every trade that used 80%+ of its stop distance, had a wick through the stop, or lost
risky = DDS[DDS.bucket.isin(["close call (80-100%)", "wick through the stop", "lost"])].sort_values("stop_used_wick", ascending=False)
bykey = {(s["setup"], s["entry_day"]): s for s in sig}
OUT["CC"] = []
for r in risky.itertuples():
    s = bykey.get((r.setup, r.day))
    if s is None: continue
    tag = "failure" if r.bucket == "lost" else "wick through" if r.bucket.startswith("wick") else "close call"
    OUT["CC"].append(card(s, tag))
OUT["CC_TABLE"] = pd.crosstab(DDS.setup, DDS.bucket).reset_index().to_dict("records")
json.dump(OUT, open("/home/claude/gallery/examples.json", "w"))
for k, v in OUT.items():
    if k != "CC_TABLE": print(k, [(c["tag"], c["entry_day"], c["result"][:24]) for c in v])
