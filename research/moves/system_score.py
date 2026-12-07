"""Overall system score (defined 2026-11-29, before the breakout setup was built, so before/after compare fairly).
Trade plan: next-day open entry, 0.1% fee each side, take profit +10% (intraday), exit on a close beyond the stop, 120 days.
  Accuracy  = kept trades that hit +10% before the stop
  Capture   = 10%+ daily-close moves (answer key) with a kept signal in the move's direction, entered before the move
              was half done (entry from 5 days before the start to the end of the move)
  Filter    = raw signals the filter judged right: kept and hit, or skipped and did not hit
  SYSTEM SCORE = harmonic mean of the three (0-100): the weakest part pulls it down most.
  High grade = kept trades that also go with the bias: count per year and accuracy."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
def trade_hit(M, s, target=0.10, horizon=120):
    e, side, stop = s["entry_i"], s["side"], s["stop"]
    if e + 1 >= M.n: return None
    px = M.C[e]                     # measured from the signal close, like the alert and the journal
    for j in range(e + 1, min(M.n, e + 1 + horizon)):
        if setuplib.STOP_ON == "wick":         # a real stop order: any touch ends it; same-day touch of both counts as a loss
            b = getattr(setuplib, "STOP_BUFFER", 0.0)    # order placed this fraction beyond the level
            if (side > 0 and M.L[j] <= stop * (1 - b)) or (side < 0 and M.H[j] >= stop * (1 + b)): return False
        else:
            sf = stop * (1 - side * getattr(setuplib, "SAFETY", 0))     # v8 safety stop order
            if getattr(setuplib, "SAFETY", 0) and ((side > 0 and M.L[j] <= sf) or (side < 0 and M.H[j] >= sf)): return False
            if (side > 0 and M.C[j] < stop) or (side < 0 and M.C[j] > stop): return False
        if ((M.H[j] / px - 1) if side > 0 else (1 - M.L[j] / px)) >= target: return True
    return None if e + horizon >= M.n - 1 else False
def score(M, S, label=""):
    mv = pd.read_csv(HERE / "moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10)]
    setupwatch.mark_duplicates(S)
    sig = [s for s in S if s["entry_i"] is not None and not s.get("dup_of")]   # one trade per day per direction (v6)
    for s in sig:
        s["_keep"] = setupwatch.verdict(s).startswith("VALID"); s["_hit"] = trade_hit(M, s)
    out = {}
    for h, (a, b) in {"2011-18": ("0000", "2019-01-01"), "2019-26": ("2019-01-01", "9999"), "all": ("0000", "9999")}.items():
        x = [s for s in sig if a <= s["entry_day"] < b and s["_hit"] is not None]
        k = [s for s in x if s["_keep"]]
        acc = 100 * np.mean([s["_hit"] for s in k]) if k else 0
        filt = 100 * np.mean([(s["_keep"] and s["_hit"]) or (not s["_keep"] and not s["_hit"]) for s in x]) if x else 0
        m = mv[(mv.start_date >= a) & (mv.start_date < b)]
        caught = 0
        for _, r in m.iterrows():
            st, en = int(r.start), int(r.end); side = 1 if r.dir == "up" else -1; hp = r.ps + (r.pe - r.ps) / 2
            if any(s["_keep"] and s["side"] == side and st - 5 <= s["entry_i"] <= en and ((side > 0 and s["entry"] <= hp) or (side < 0 and s["entry"] >= hp)) for s in sig):
                caught += 1
        cap = 100 * caught / len(m) if len(m) else 0
        hm = 3 / sum(1 / max(v, 1e-9) for v in (acc, cap, filt))
        hg = [s for s in k if s["ctx"]["bias_with"]]
        years = (pd.Timestamp(min(b, "2026-11-29")) - pd.Timestamp(max(a, "2011-08-18"))).days / 365.25
        out[h] = dict(score=round(hm), accuracy=round(acc), capture=round(cap), filter=round(filt), kept=len(k), raw=len(x),
                      moves=len(m), caught=caught, trades_per_year=round(len(k) / years, 1),
                      high_grade=len(hg), high_grade_per_year=round(len(hg) / years, 1), high_grade_acc=round(100 * np.mean([s["_hit"] for s in hg])) if hg else None)
        print(f"{label}{h:8} SYSTEM SCORE {out[h]['score']:3}  accuracy {out[h]['accuracy']}%  capture {out[h]['capture']}% ({caught}/{len(m)})  filter {out[h]['filter']}%  "
              f"kept {len(k)}/{len(x)} ({out[h]['trades_per_year']}/yr)  high grade {len(hg)} ({out[h]['high_grade_per_year']}/yr, {out[h]['high_grade_acc']}%)")
    return out
if __name__ == "__main__":
    d = load(utc=True); M, S = setuplib.all_signals(d)
    res = score(M, S, "BEFORE breakout  ")
    json.dump(res, open(HERE / "system_score_before.json", "w"), indent=1)
