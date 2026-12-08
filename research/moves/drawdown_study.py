"""Drawdown / close-call study (2026-12-07, user: "how many of the trades had a lot of draw down and potentially could have
been stopped out"). Every closed v10 trade, from the signal close until the +10% target (or the exit if it failed):
  worst wick against us (% of entry), and how much of the stop distance that used (wick and close basis);
  'wick through the stop' = a real stop order AT the level would have been filled (we survive because the stop is close-based).
Buckets by the wick share of the stop distance used: comfortable < 50%, heavy 50-80%, close call 80-100%,
wick through the stop > 100% (close held), lost."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True); M, S = setuplib.all_signals(d)
with contextlib.redirect_stdout(io.StringIO()): system_score.score(M, S)
C, H, L, n = M.C, M.H, M.L, M.n
K = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
rows = []
for s in K:
    e, side, stop = s["entry_i"], s["side"], s["stop"]; px = C[e]; dist = abs(px - stop)
    worst_w = worst_c = 0.0; end = None; days_under = 0
    for j in range(e + 1, min(n, e + 121)):
        adv_w = (px - L[j]) if side > 0 else (H[j] - px)
        adv_c = (px - C[j]) if side > 0 else (C[j] - px)
        worst_w, worst_c = max(worst_w, adv_w), max(worst_c, adv_c)
        days_under += (C[j] - px) * side < 0
        if (side > 0 and H[j] >= px * 1.1) or (side < 0 and L[j] <= px * 0.9): end = j; break
        if (side > 0 and C[j] < stop) or (side < 0 and C[j] > stop): end = j; break
    used_w, used_c = worst_w / dist * 100, worst_c / dist * 100
    won = bool(s["_hit"])
    b = "lost" if not won else "wick through the stop" if used_w > 100 else "close call (80-100%)" if used_w >= 80 else "heavy (50-80%)" if used_w >= 50 else "comfortable (<50%)"
    rows.append(dict(day=s["entry_day"], setup=s["setup"], side="long" if side > 0 else "short", entry=round(px), stop=round(stop),
                     stop_pct=round(dist / px * 100, 1), worst_against=round(worst_w / px * 100, 1), stop_used_wick=round(used_w), stop_used_close=round(used_c),
                     closest_close_to_stop=round(max(0.0, (dist - worst_c) / px * 100), 1), days_to_result=(end - e) if end else None,
                     days_under_entry=int(days_under), won=won, bucket=b))
R = pd.DataFrame(rows).sort_values("day")
order = ["comfortable (<50%)", "heavy (50-80%)", "close call (80-100%)", "wick through the stop", "lost"]
tab = pd.crosstab(R.setup, R.bucket).reindex(columns=order, fill_value=0)
tab.loc["ALL"] = tab.sum()
med = R.groupby("setup").agg(trades=("won", "size"), median_against=("worst_against", "median"), median_stop_used=("stop_used_wick", "median"),
                              median_days_under=("days_under_entry", "median"))
print(tab.to_string()); print(med.to_string())
risky = R[R.bucket.isin(["close call (80-100%)", "wick through the stop", "lost"])].sort_values("stop_used_wick", ascending=False)
print(risky[["day", "setup", "side", "entry", "stop", "stop_pct", "worst_against", "stop_used_wick", "stop_used_close", "closest_close_to_stop", "bucket"]].to_string(index=False))
R.to_csv(HERE / "drawdown_study.csv", index=False)
json.dump(dict(doc=__doc__.strip(), table=tab.reset_index().to_dict("records"), medians=med.reset_index().to_dict("records"),
               risky=risky.to_dict("records")), open(HERE / "drawdown_study.json", "w"), indent=1, default=str)
