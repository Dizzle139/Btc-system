"""Stress test 4: sensitivity. Each setting moved down and up; the whole system is rebuilt and the kept signals
re-scored (next-day open entry, 0.1% fee each side, take profit +10%, exit on a close beyond the stop, 120 days)."""
import sys, json, importlib
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True)
def score(target=10):
    M, S = setuplib.all_signals(d)
    C, O, H, L, n = M.C, M.O, M.H, M.L, M.n
    res = {}
    groups = {"kept": [s for s in S if s["entry_i"] is not None and setupwatch.verdict(s).startswith("VALID")]}
    groups["with bias"] = [s for s in groups["kept"] if s["ctx"]["bias_with"]]
    groups["S6 kept"] = [s for s in groups["kept"] if s["setup"] == "S6"]
    groups["skipped"] = [s for s in S if s["entry_i"] is not None and not setupwatch.verdict(s).startswith("VALID")]
    for g, sigs in groups.items():
        for h in ("2011-18", "2019-26"):
            Rs, W = [], []
            for s in sigs:
                e = s["entry_i"]
                if (M.dates[e] < "2019-01-01") != (h == "2011-18") or e + 1 >= n: continue
                px, side, stop = O[e + 1], s["side"], s["stop"]; risk = abs(px / stop - 1); out = None
                for j in range(e + 1, min(n, e + 121)):
                    if (side > 0 and C[j] < stop) or (side < 0 and C[j] > stop): out = ((C[j] / px - 1) * side - .002, False); break
                    if ((H[j] / px - 1) if side > 0 else (1 - L[j] / px)) >= target / 100: out = (target / 100 - .002, True); break
                if out is None:
                    if e + 121 >= n: continue
                    out = ((C[e + 120] / px - 1) * side - .002, False)
                Rs.append(out[0] / risk); W.append(out[1])
            res[f"{g} {h}"] = dict(n=len(W), hit=round(100 * np.mean(W)) if W else None, avgR=round(float(np.mean(Rs)), 2) if Rs else None)
    return res
BASE = dict(ZONE_X=2.0, VOL_X=1.5, EPISODE=15, PHASE=(548, 913), EMA_LONG=200)
VAR = [("base", {}), ("zone filter 1.5", dict(ZONE_X=1.5)), ("zone filter 2.5", dict(ZONE_X=2.5)),
       ("volume 1.3x", dict(VOL_X=1.3)), ("volume 2.0x", dict(VOL_X=2.0)),
       ("confirm window 10 days", dict(EPISODE=10)), ("confirm window 20 days", dict(EPISODE=20)),
       ("bear window 2 months earlier", dict(PHASE=(488, 853))), ("bear window 2 months later", dict(PHASE=(608, 973))),
       ("bias EMA150", dict(EMA_LONG=150)), ("bias EMA250", dict(EMA_LONG=250))]
out = {}
for name, ch in VAR:
    for k, v in {**BASE, **ch}.items(): setattr(setuplib, k, v)
    out[name] = score()
    r = out[name]
    print(f"{name:30}", " | ".join(f"{g}: {r[g]['n']}x {r[g]['hit']}% {r[g]['avgR']}R" for g in ("kept 2011-18", "kept 2019-26", "with bias 2011-18", "with bias 2019-26", "S6 kept 2019-26", "skipped 2019-26")), flush=True)
for k, v in BASE.items(): setattr(setuplib, k, v)
json.dump(out, open(HERE / "sensitivity_test.json", "w"), indent=1)
