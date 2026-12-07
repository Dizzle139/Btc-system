"""(2026-12-07, user approved) Two reviews on the v8 system:
A) leaning-up shorts in detail: every traded short in a LEANING UP market (bear phase, close below the weekly EMA200),
   with its outcome and return, against all other trades.
B) stop cap: what the 25% cap blocks, and caps of 25/30/35/40/none, each with (1) full size and (2) risk-sized
   positions (position = 2% account risk / stop distance, max 1x), so a wide stop means a smaller position, not a skip.
Returns are per trade on the split exit (half at +10%, rest at 3R or entry), measured from the signal close."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True)
M, S = setuplib.all_signals(d)


def ret_of(s):
    o = setuplib.outcome(M, s)
    if o["result"] == "open": return None, o
    if "ret" in o: return o["ret"], o
    e = s["entry_i"]; j = min(M.n - 1, e + 120); px = M.C[e]
    r = (M.C[j] / px - 1) * s["side"] * 100
    return round(5.0 + r / 2 if o["hit10"] else r, 1), o


def run(cap):
    setuplib.STOP_CAP = cap
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    k = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
    return sc, k


def summary(k, sized):
    rs = []
    for s in k:
        r, _ = ret_of(s)
        if r is None: continue
        sp = s["ctx"]["stop_pct"] or 10
        size = min(1.0, 2.0 / ((sp + 8) / 1)) * 4.0 if sized else 1.0   # sized: loss at the safety order = 8% of account... scaled below
        rs.append((r, sp, size))
    return rs


OUT = {}
# ---------------- A) leaning-up shorts
sc, k = run(25.0)
lean = lambda s: bool(M.bear_phase[s["entry_i"]]) and bool(M.C[s["entry_i"]] < M.welong[s["entry_i"]])
rows = []
for s in k:
    r, o = ret_of(s)
    rows.append(dict(day=s["entry_day"], setup=s["setup"], side="short" if s["side"] < 0 else "long", entry=round(s["entry"]), stop=round(s["stop"]),
                     stop_pct=s["ctx"]["stop_pct"], won=bool(s["_hit"]), status=o["status"], ret=r, best=o["best"], lean=lean(s) and s["side"] < 0,
                     precedent=not setuplib.no_precedent(M, s["entry_i"])))
L = [r for r in rows if r["lean"]]; R = [r for r in rows if not r["lean"]]
def stats(x):
    rr = [r["ret"] for r in x if r["ret"] is not None]
    return dict(n=len(x), won=sum(r["won"] for r in x), acc=round(100 * np.mean([r["won"] for r in x])) if x else None,
                avg=round(np.mean(rr), 1) if rr else None, total=round(sum(rr), 1), worst=min(rr) if rr else None)
OUT["lean"] = dict(trades=L, lean=stats(L), rest=stats(R), all=stats(rows),
                   halves={h: stats([r for r in L if (r["day"] < "2019") == (h == "2011-18")]) for h in ("2011-18", "2019-26")})
print("LEANING-UP SHORTS"); [print(" ", r) for r in L]
print(" lean", OUT["lean"]["lean"], "\n rest", OUT["lean"]["rest"], "\n halves", OUT["lean"]["halves"])

# ---------------- B) stop cap
RISK = 2.0   # % of account lost if the trade ends at the stop (close-based); sizing = RISK / stop distance, max 1x of the 10%-stop size
OUT["cap"] = {}
base_keys = {s["key"] for s in k} if "key" in k[0] else None
for cap in (25.0, 30.0, 35.0, 40.0, 999.0):
    sc, kk = run(cap)
    full, sized, extra = [], [], []
    for s in kk:
        r, o = ret_of(s)
        if r is None: continue
        sp = s["ctx"]["stop_pct"] or 10.0
        full.append(r)
        sized.append(r * min(1.0, 10.0 / sp))          # same account risk as a 10% stop trade
        if sp > 25: extra.append(dict(day=s["entry_day"], setup=s["setup"], side=s["side"], stop_pct=sp, won=bool(s["_hit"]), ret=r, status=o["status"]))
    OUT["cap"][str(cap)] = dict(score=sc["all"]["score"], acc=sc["all"]["accuracy"], halves=(sc["2011-18"]["accuracy"], sc["2019-26"]["accuracy"]),
                                kept=sc["all"]["kept"], capture=sc["all"]["capture"], hg=sc["all"]["high_grade"], hg_acc=sc["all"]["high_grade_acc"],
                                full_avg=round(np.mean(full), 2), full_total=round(sum(full), 1), worst=min(full),
                                sized_avg=round(np.mean(sized), 2), sized_total=round(sum(sized), 1), sized_worst=round(min(sized), 1), wide=extra)
    c = OUT["cap"][str(cap)]
    print(f"cap {cap:5}: score {c['score']} acc {c['acc']}% {c['halves']} kept {c['kept']} capture {c['capture']}% | full avg {c['full_avg']} total {c['full_total']} worst {c['worst']} | sized avg {c['sized_avg']} total {c['sized_total']} worst {c['sized_worst']}")
    for w in extra: print("    wide:", w)
setuplib.STOP_CAP = 25.0
json.dump(OUT, open(HERE / "cap_lean_detail.json", "w"), indent=1, default=str)
