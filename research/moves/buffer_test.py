"""Stop buffer test (approved 2026-12-07): real stop orders (filled on any wick) placed a buffer beyond the level, so
obvious-level sweeps don't take the trade out. Compared with close-based stops and plain wick stops. v7 rules.
Also: the average loss on failed trades in % (a buffer makes each loss a little bigger)."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True); M, S = setuplib.all_signals(d); OUT = {}
def loss(s, mode, b):
    e, side, stop = s["entry_i"], s["side"], s["stop"]; px = M.C[e]
    for j in range(e + 1, min(M.n, e + 121)):
        if mode == "wick":
            lvl = stop * (1 - b) if side > 0 else stop * (1 + b)
            if (side > 0 and M.L[j] <= lvl) or (side < 0 and M.H[j] >= lvl):
                fill = min(M.O[j], lvl) if side > 0 else max(M.O[j], lvl)      # gaps fill at the open
                return (fill / px - 1) * side * 100
        elif (side > 0 and M.C[j] < stop) or (side < 0 and M.C[j] > stop): return (M.C[j] / px - 1) * side * 100
        if ((M.H[j] / px - 1) if side > 0 else (1 - M.L[j] / px)) >= .10: return None
    return None
for name, mode, b in (("close-based (now)", "close", 0), ("wick, no buffer", "wick", 0), ("wick + 0.5%", "wick", .005), ("wick + 1%", "wick", .01),
                      ("wick + 2%", "wick", .02), ("wick + 3%", "wick", .03)):
    setuplib.STOP_ON, setuplib.STOP_BUFFER = mode, b
    for s in S: s.pop("_hit", None)
    with contextlib.redirect_stdout(io.StringIO()): r = system_score.score(M, S)
    k = [s for s in S if s["entry_i"] is not None and s.get("_hit") is not None and not s.get("dup_of") and s["_keep"]]
    ls = [x for x in (loss(s, mode, b) for s in k if not s["_hit"]) if x is not None]
    OUT[name] = dict(score=r["all"]["score"], acc=r["all"]["accuracy"], halves=[r["2011-18"]["accuracy"], r["2019-26"]["accuracy"]], traded=len(k), won=sum(s["_hit"] for s in k), avg_loss=round(float(np.mean(ls)), 1) if ls else None, worst=round(float(min(ls)), 1) if ls else None)
    o = OUT[name]; print(f"{name:20} accuracy {o['acc']}% (halves {o['halves'][0]}/{o['halves'][1]}) | {o['won']} of {o['traded']} won | avg loss {o['avg_loss']}% worst {o['worst']}% | score {o['score']}")
setuplib.STOP_ON, setuplib.STOP_BUFFER = "close", 0.0
json.dump(OUT, open(HERE / "buffer_test.json", "w"), indent=1)
