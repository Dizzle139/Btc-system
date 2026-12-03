"""Step 3 (approved 2026-12-02): corrections to the setups. Fixed before the run:
  3a EARLY SHORTS   S6e: enter on the zone-touch day's close (no CHoCH/BOS wait), stop above the zone top.
                    BDe: enter on the close that breaks below the daily bullish zone (no structure break needed),
                         stop above the 10-day high. Each REPLACES its current version in the what-if.
  3b S4             filter = bias + stop cap only (the trend rule no longer applies to S4)
  3d S6 grade       S6 without the A/B/no-trade grade (only the trend + bias filter and the stop cap)
  (3c BD failures is a separate look at the 12 failed BD trades.)
Judged by: the setup's traded signals vs random entries matched on side, half, halving phase, side of the weekly EMA200
and stop width (pass = +5 in both halves, 8+ trades each), and the whole-system score (system_score.py)."""
import sys, json, contextlib, io, copy
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True)
ORIG_VERDICT = setupwatch.verdict
ORIG = dict(setuplib.SETUPS)

def s6_early(M):
    L, H, C, n = M.L, M.H, M.C, M.n
    sigs = []
    for zside, bot, top, kd, inv, kind, tf in M.ZT["D"]:
        if zside != -1: continue
        for i in range(max(kd, 1), min(inv, n)):
            if H[i - 1] < bot and H[i] >= bot and C[i] <= top:
                sigs.append((i, top, f"daily bearish {kind} {bot:,.0f}-{top:,.0f}"))
    sigs.sort(); out, last = [], -10 ** 9
    for i, top, z in sigs:
        if i <= last: continue
        last = i + setuplib.EPISODE
        ph = bool(M.bear_phase[i]); vol = bool(M.V[i] >= 1.5 * M.va20[i]) if M.va20[i] == M.va20[i] else False
        out.append(setuplib._sig(M, "S6", -1, i, i, top, zone=z, grade="A" if ph and vol else "B" if ph or vol else "no trade"))
    return out
def bd_early(M):
    C, H, n = M.C, M.H, M.n
    flips = sorted({inv - 1 for zside, bot, top, kd, inv, kind, tf in M.ZT["D"] if zside > 0 and kd < inv - 1 < n})
    out, last = [], -10 ** 9
    for e in flips:
        if e <= last or e < 30: continue
        stop = float(H[e - 10:e].max())
        if stop <= C[e]: continue
        last = e + setuplib.EPISODE
        out.append(setuplib._sig(M, "BD", -1, int(e), int(e), stop, zone="close below a daily bullish zone"))
    return out
def v_s4_bias_only(s):
    if s["setup"] == "S4":
        c = s["ctx"]
        if c["bias_against"]: return "NO TRADE (against the bias)"
        if c["stop_pct"] is not None and c["stop_pct"] > setuplib.STOP_CAP: return "NO TRADE (stop cap)"
        return "VALID SETUP"
    return ORIG_VERDICT(s)
def v_s6_nograde(s):
    if s["setup"] == "S6" and s["grade"] == "no trade":
        s2 = dict(s, grade="B"); return ORIG_VERDICT(s2)
    return ORIG_VERDICT(s)

BUCK = np.array([2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 30, 40]); _bc = {}
def run(setups=None, verdict=None):
    setuplib.SETUPS.clear(); setuplib.SETUPS.update(setups or ORIG)
    setupwatch.verdict = verdict or ORIG_VERDICT
    M, S = setuplib.all_signals(d)
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    return M, S, sc
def edge(M, S, key):
    C, O, n = M.C, M.O, M.n; above = C >= M.welong
    def hit(i, side, stop):
        if i + 1 >= n: return None
        px = O[i + 1]
        for j in range(i + 1, min(n, i + 121)):
            if (side > 0 and C[j] < stop) or (side < 0 and C[j] > stop): return False
            if ((M.H[j] / px - 1) if side > 0 else (1 - M.L[j] / px)) >= .10: return True
        return None if i + 120 >= n - 1 else False
    def exp(side, sp, h, bull, ab):
        b = float(BUCK[np.abs(BUCK - sp).argmin()]); k = (side, b, h, bull, ab)
        if k not in _bc:
            r = [x for i in range(200, n - 2, 2) if (M.dates[i] < "2019") == (h == "2011-18") and bool(M.bull_phase[i]) == bull and bool(above[i]) == ab
                 for x in [hit(i, side, C[i] * (1 - side * b / 100))] if x is not None]
            _bc[k] = np.mean(r) if r else np.nan
        return _bc[k]
    res = {}
    for h in ("2011-18", "2019-26"):
        x = [s for s in S if s["setup"] == key and s["entry_i"] is not None and s.get("_keep") and s.get("_hit") is not None and (s["entry_day"] < "2019") == (h == "2011-18")]
        if not x: res[h] = dict(n=0); continue
        w = np.array([s["_hit"] for s in x], float)
        p = np.array([exp(s["side"], abs(O[s["entry_i"] + 1] / s["stop"] - 1) * 100, h, bool(M.bull_phase[s["entry_i"]]), bool(above[s["entry_i"]])) for s in x])
        res[h] = dict(n=len(x), win=round(100 * w.mean()), exp=round(100 * np.nanmean(p)), edge=round(100 * (w.mean() - np.nanmean(p))))
    res["passes"] = all(res[h].get("n", 0) >= 8 and res[h]["edge"] >= 5 for h in ("2011-18", "2019-26"))
    return res
def line(lab, sc, ed):
    a = sc["all"]
    e = " | ".join(f"{h}: {v['n']}x {v['win']}% vs {v['exp']}% ({v['edge']:+})" if v.get("n") else f"{h}: none" for h, v in ed.items() if h != "passes")
    print(f"{lab:34} SCORE {a['score']} (halves {sc['2011-18']['score']}/{sc['2019-26']['score']}) acc {a['accuracy']}% capture {a['capture']}% filter {a['filter']}% trades/yr {a['trades_per_year']} HG/yr {a['high_grade_per_year']} ({a['high_grade_acc']}%) || setup {e} {'PASS' if ed['passes'] else ''}", flush=True)
    return dict(score=sc, setup=ed)
OUT = {}
M, S, sc = run(); OUT["base"] = {k: line(f"BASE v3 [{k}]", sc, edge(M, S, k)) for k in ("S6", "BD", "S4")}
M, S, sc = run(setups={**ORIG, "S6": s6_early}); OUT["3a S6 early"] = line("3a S6 early entry", sc, edge(M, S, "S6"))
M, S, sc = run(setups={**ORIG, "BD": bd_early}); OUT["3a BD early"] = line("3a BD early entry", sc, edge(M, S, "BD"))
M, S, sc = run(verdict=v_s4_bias_only); OUT["3b S4 bias only"] = line("3b S4 filter = bias only", sc, edge(M, S, "S4"))
M, S, sc = run(verdict=v_s6_nograde); OUT["3d S6 no grade"] = line("3d S6 without grade", sc, edge(M, S, "S6"))
setuplib.SETUPS.clear(); setuplib.SETUPS.update(ORIG); setupwatch.verdict = ORIG_VERDICT
json.dump(OUT, open(HERE / "step3_test.json", "w"), indent=1, default=str)
