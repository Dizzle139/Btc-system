"""Quality control (user 2026-12-06): every signal must prove it meets its own written rule, checked INDEPENDENTLY from
raw daily candles, the zone list and the structure events - not with the detection code that found it.

Two kinds of finding:
  RULE BREAK   a written condition does not hold (the signal should not exist as stated) - must be fixed
  QUALITY FLAG the rule holds, but something looks wrong for trading it (e.g. entry far from the zone, a zone years old,
               a zone thinner than 0.5%) - to review with the user
Writes research/moves/QC.md and qc_audit.json.
"""
import sys, json, contextlib, io
from pathlib import Path
from collections import Counter
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
from zones import find_fvgs, find_obs, dedupe

d = load(utc=True)
M, S = setuplib.all_signals(d)
with contextlib.redirect_stdout(io.StringIO()):
    system_score.score(M, S)
C, O, H, L, V, n, dates = M.C, M.O, M.H, M.L, M.V, M.n, M.dates
EV = {(e["idx"], e["dir"]): e for e in M.ev_d}
ZD = dedupe(find_fvgs(d, 2.0) + find_obs(d, 2.0))
W = M.W.reset_index(drop=True)
ZW = dedupe(find_fvgs(W, 2.0) + find_obs(W, 2.0))
wk_end = (W.time + pd.Timedelta(days=7)).dt.strftime("%Y-%m-%d").values      # day the weekly candle has closed

def find_zone(zs, bot, top):
    m = [z for z in zs if abs(z["bottom"] - bot) < 1 and abs(z["top"] - top) < 1]
    return m[0] if m else None

def parse_zone(s):
    import re
    m = re.findall(r"([\d,]+)-([\d,]+)", s["zone"] or "")
    return [(float(a.replace(",", "")), float(b.replace(",", ""))) for a, b in m]

def check(s):
    k, side, e, i = s["setup"], s["side"], s["entry_i"], s["setup_i"]
    br, fl = [], []
    # common checks
    if abs(s["entry"] - C[e]) > 1e-6: br.append("entry price is not the entry day's close")
    if side < 0 and not s["stop"] > C[e]: br.append("short stop is not above the entry")
    if side > 0 and not s["stop"] < C[e]: br.append("long stop is not below the entry")
    sp = abs(C[e] / s["stop"] - 1) * 100
    v = setupwatch.verdict(s)
    if v.startswith("VALID") and sp > setuplib.STOP_CAP + 1e-9: br.append(f"traded with a stop {sp:.1f}% away (cap 25%)")
    zs = parse_zone(s)
    if k in ("S6", "WR", "BD") and (e, "down" if side < 0 else "up") not in EV:
        br.append("no daily CHoCH/BOS in the trade's direction on the entry day")
    if k == "S6":
        bot, top = zs[0]; top = s["stop"]          # the text is rounded; the stop is the exact zone top
        z = next((z for z in ZD if z["side"] == "bear" and abs(z["top"] - top) < 1e-6), None)
        if z: bot = z["bottom"]
        if not z or z["side"] != "bear": br.append("zone is not a daily bearish zone from the zone list")
        else:
            if z["known_idx"] >= i: br.append("zone was not yet known on the setup day")
            if (C[z["known_idx"] + 1:i] > top).any(): br.append("zone was already broken (a close above it) before the setup day")
            age = i - z["form_idx"]
            if age > 365: fl.append(f"zone formed {age} days before the setup")
        if not (H[i - 1] < bot and H[i] >= bot and C[i] <= top): br.append("setup day is not an arrival into the zone from below with the close holding")
        if not (0 < e - i <= 15): br.append(f"entry {e - i} days after the setup (rule: 1-15)")
        if (C[i:e + 1] > top).any(): br.append("a close above the zone before the entry")
        if abs(s["stop"] - top) > 1: br.append("stop is not the zone top")
        if (top - bot) / top < .005: fl.append(f"zone is only {100 * (top - bot) / top:.2f}% tall")
        dist = (bot / C[e] - 1) * 100
        if dist > 8: fl.append(f"entry is {dist:.1f}% below the zone (price had already fallen far before the break)")
    elif k == "BD":
        ok = False
        for z in ZD:
            if z["side"] != "bull" or z["known_idx"] >= e: continue
            for j in range(max(z["known_idx"] + 1, e - 3), e + 1):
                if C[j] < z["bottom"] and C[j - 1] >= z["bottom"] and not (C[z["known_idx"] + 1:j] < z["bottom"]).any():
                    ok = True; zb = z; break
            if ok: break
        if not ok: br.append("no active daily bullish zone flipped by a close within 3 days of the break")
        if abs(s["stop"] - H[e - 10:e].max()) > 1: br.append("stop is not the 10-day high")
        if v.startswith("VALID") and not M.bear_phase[e]: br.append("traded outside the bear phase")
        if ok:
            age = e - zb["form_idx"]
            if age > 365: fl.append(f"flipped zone formed {age} days earlier")
    elif k == "WR":
        bot, top = zs[0]; bot = s["stop"]
        z = next((z for z in ZW if z["side"] == "bull" and abs(z["bottom"] - bot) < 1e-6), None)
        if z: top = z["top"]
        if not z or z["side"] != "bull": br.append("zone is not a bullish weekly zone from the zone list")
        else:
            known_day = wk_end[z["known_idx"]]
            if known_day > dates[i]: br.append("weekly zone not yet known (its week had not closed) on the setup day")
            arrivals = [j for j in range(1, i + 1) if dates[j] >= known_day and L[j - 1] > top and L[j] <= top and C[j] >= bot]
            if len(arrivals) < 2: br.append(f"setup is arrival #{len(arrivals)} (rule: second or later)")
            if (C[i:e + 1] < bot).any(): br.append("a close below the zone before the entry")
            age = i - M.pos.get(str(W.time[z["form_idx"]].date()), i)
            if age > 730: fl.append(f"weekly zone formed {age} days before the setup")
        if not (0 < e - i <= 15): br.append(f"entry {e - i} days after the setup (rule: 1-15)")
        if not (L[i - 1] > top and L[i] <= top and C[i] >= bot): br.append("setup day is not an arrival into the zone from above with the close holding")
        dist = (C[e] / top - 1) * 100
        if dist > 8: fl.append(f"entry is {dist:.1f}% above the zone")
    elif k == "S1":
        conds = {"bull phase": M.bull_phase[i], "weekly EMA50 > EMA200": M.we50[i] > M.we200[i], "close > weekly EMA200": C[i] > M.we200[i],
                 "no 50%+ fall since the ATH": M.dd_since_ath[i] < .5, "10%+ below 60-day high": C[i] <= .9 * M.hi60[i],
                 "within 3% of weekly EMA50": abs(C[i] / M.we50[i] - 1) <= .03, "low in a bullish weekly zone": bool(M.X.zone_b[i])}
        for c_, ok in conds.items():
            if not ok: br.append(f"condition fails: {c_}")
    elif k == "S4":
        if M.below_ath[e] < 50: br.append("less than 50% below the ATH")
        if not zs: br.append("no zone recorded")
    elif k in ("S2", "S5"):
        if (e, "down") not in EV or EV[(e, "down")]["kind"] != "CHoCH": br.append("no daily CHoCH down on the entry day")
    if np.isnan(M.hc[e]): fl.append("before the first halving (Nov 2012): the halving clock has no phase")
    # verdict consistency
    c = s["ctx"]
    if v.startswith("VALID"):
        if c["trend_score"] == 0 and k != "S4": br.append("traded against the trend")
        if c["bias_against"]: br.append("traded against the bias")
        if k == "S6" and s["grade"] == "no trade": br.append("S6 traded with grade 'no trade'")
    return br, fl

rows = []
for s in S:
    if s["entry_i"] is None or s.get("dup_of"):
        continue
    br, fl = check(s)
    rows.append(dict(setup=s["setup"], entry=s["entry_day"], side="long" if s["side"] > 0 else "short", traded=setupwatch.verdict(s).startswith("VALID"),
                     won=s.get("_hit"), breaks=br, qflags=fl))
R = pd.DataFrame(rows)
L_ = ["# Quality control — every signal checked against its written rule", "",
      f"_Data to {dates[-1]}. Independent re-check from raw candles, the zone list and the structure events. Regenerate: `python research/moves/qc_audit.py`._", "",
      "| Setup | Signals | Pass | Rule breaks | Quality flags | Traded | Traded with a rule break |", "|---|---|---|---|---|---|---|"]
for k in ("S6", "BD", "S1", "WR", "S4", "S2", "S5"):
    x = R[R.setup == k]
    if not len(x): continue
    nb = x.breaks.map(len) > 0; nf = x["qflags"].map(len) > 0
    L_.append(f"| {k} | {len(x)} | {int((~nb).sum())} | {int(nb.sum())} | {int(nf.sum())} | {int(x.traded.sum())} | {int((nb & x.traded).sum())} |")
L_ += ["", "## Rule breaks (most common)", ""]
for msg, cnt in Counter(m for b in R.breaks for m in b).most_common():
    L_.append(f"- {cnt}× {msg}")
L_ += ["", "## Quality flags", ""]
import re as _re
for msg, cnt in Counter(_re.sub(r"[\d.]+%", "X%", _re.sub(r"\d+ days", "N days", m.split(" (")[0])) for f in R.qflags for m in f).most_common():
    L_.append(f"- {cnt}× {msg}")
L_ += ["", "## Every traded signal with a break or flag", "", "| Entry | Setup | Side | Result | Rule breaks | Quality flags |", "|---|---|---|---|---|---|"]
for r in R[R.traded & ((R.breaks.map(len) > 0) | (R.qflags.map(len) > 0))].itertuples():
    L_.append(f"| {r.entry} | {r.setup} | {r.side} | {'won' if r.won else 'failed' if r.won is False else 'open'} | {'; '.join(r.breaks) or '-'} | {'; '.join(r.qflags) or '-'} |")
(HERE / "QC.md").write_text("\n".join(L_))
R.to_json(HERE / "qc_audit.json", orient="records", indent=1)
print("\n".join(L_[:60]))
