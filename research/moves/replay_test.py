"""Stress test 1: look-ahead and repaint. The bot is re-run on data that ENDS at day T (what it would have seen live).
Signals it would have alerted that day (entry on T) are compared with the full-history signals for day T:
  missing live  = in full history but not visible on the day  -> look-ahead (history overstates)
  extra live    = alerted on the day but gone from full history -> repaint (live alerts history doesn't count)
  changed       = same signal but a different stop or verdict."""
import sys, json
from pathlib import Path
from multiprocessing import Pool
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot")); sys.path.insert(0, str(HERE))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True)
def sig_key(s): return (s["setup"], s["entry_day"])
def desc(s): return dict(setup=s["setup"], entry=s["entry_day"], stop=round(s["stop"], 2) if s["stop"] else None, verdict=setupwatch.verdict(s), zone=s["zone"])
def run(T):
    M, S = setuplib.all_signals(d.iloc[:T + 1].reset_index(drop=True))
    day = M.dates[-1]
    return day, [desc(s) for s in S if s["entry_day"] == day]
if __name__ == "__main__":
    M, S = setuplib.all_signals(d)
    full = {}
    for s in S:
        if s["entry_day"]: full.setdefault(s["entry_day"], []).append(desc(s))
    days = sorted({M.pos[k] for k in full} | set(range(400, M.n, 45)))
    with Pool(2) as p: res = p.map(run, days, chunksize=4)
    out = dict(days=len(days), missing=[], extra=[], changed=[], ok=0)
    for day, live in res:
        F = {(x["setup"], x["entry"]): x for x in full.get(day, [])}; Lv = {(x["setup"], x["entry"]): x for x in live}
        for k in F.keys() - Lv.keys(): out["missing"].append(F[k])
        for k in Lv.keys() - F.keys(): out["extra"].append(Lv[k])
        for k in F.keys() & Lv.keys():
            if F[k]["stop"] != Lv[k]["stop"] or F[k]["verdict"] != Lv[k]["verdict"]: out["changed"].append(dict(full=F[k], live=Lv[k]))
            else: out["ok"] += 1
    json.dump(out, open(HERE / "replay_test.json", "w"), indent=1)
    print(json.dumps({k: (v if isinstance(v, int) else len(v)) for k, v in out.items()}))
