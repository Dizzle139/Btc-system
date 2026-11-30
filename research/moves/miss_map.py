"""Step 1 (approved 2026-11-29): where do we miss trades? Every 10%+ daily-close move (answer key, 279) is put in one group:
  CAUGHT        a traded (passed) signal in the move's direction, entered before the move was half done
  FILTERED      a signal in time, but the filter (trend / bias / grade / stop cap) said no trade
  LATE          a signal in the move's direction, but only after the move was half done
  NO SIGNAL     no setup fired in the move's direction at all
Also: how fast each move reached its halfway point (a daily-close system cannot act before the first close), and how many
moves are separate opportunities rather than legs inside a bigger move."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch
d = load(utc=True); M, S = setuplib.all_signals(d); C = M.C
sig = [s for s in S if s["entry_i"] is not None]
for s in sig: s["_keep"] = setupwatch.verdict(s).startswith("VALID")
mv = pd.read_csv(HERE / "moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10)].reset_index(drop=True)
big = pd.read_csv(HERE / "moves.csv"); big = big[(big.basis == "close") & (big.level == 20)]
rows = []
for _, m in mv.iterrows():
    a, b = int(m.start), int(m.end); side = 1 if m.dir == "up" else -1; hp = m.ps + (m.pe - m.ps) / 2
    half_i = next(j for j in range(a, b + 1) if (side > 0 and C[j] >= hp) or (side < 0 and C[j] <= hp))
    inwin = [s for s in sig if s["side"] == side and a - 5 <= s["entry_i"] <= b]
    early = [s for s in inwin if (side > 0 and s["entry"] <= hp) or (side < 0 and s["entry"] >= hp)]
    if any(s["_keep"] for s in early): grp = "CAUGHT"
    elif early: grp = "FILTERED"
    elif inwin: grp = "LATE"
    else: grp = "NO SIGNAL"
    why = sorted({setupwatch.verdict(s).split("(")[-1].rstrip(")") for s in early if not s["_keep"]}) if grp == "FILTERED" else []
    inside = ((big.start <= a) & (big.end >= b) & (big.dir == m.dir)).any()
    rows.append(dict(start=m.start_date, dir=m.dir, pct=m.pct, days=int(m.days), half_days=half_i - a, grp=grp, why="; ".join(why),
                     setups=",".join(sorted({s["setup"] for s in early})), half="2011-18" if m.start_date < "2019" else "2019-26",
                     bias=setuplib.BIAS_CELLS[(bool(M.bull_phase[a]), bool(C[a] < M.welong[a]))][0], leg_of_20=bool(inside)))
R = pd.DataFrame(rows)
print("ALL 279 moves:", R.grp.value_counts().to_dict())
for h in ("2011-18", "2019-26"): print(f"  {h}:", R[R.half == h].grp.value_counts().to_dict())
for dr in ("up", "down"): print(f"  {dr}:", R[R.dir == dr].grp.value_counts().to_dict())
print("\nFILTERED - which rule said no:", R[R.grp == "FILTERED"].why.str.split("; ").explode().value_counts().to_dict())
print("\nSPEED: moves that reached halfway within 1 day of the start (a daily-close system can't act in time):", int((R.half_days <= 1).sum()),
      "| within 3 days:", int((R.half_days <= 3).sum()))
print("  NO SIGNAL moves by speed:", pd.cut(R[R.grp == 'NO SIGNAL'].half_days, [-1, 1, 3, 7, 999], labels=["<=1d", "2-3d", "4-7d", "8d+"]).value_counts().sort_index().to_dict())
print("\nSIZE of moves:", pd.cut(R.pct.abs(), [10, 15, 20, 30, 50, 1e9], labels=["10-15%", "15-20%", "20-30%", "30-50%", "50%+"]).value_counts().sort_index().to_dict())
print("  caught by size:", R[R.grp == "CAUGHT"].pipe(lambda x: pd.cut(x.pct.abs(), [10, 15, 20, 30, 50, 1e9], labels=["10-15%", "15-20%", "20-30%", "30-50%", "50%+"]).value_counts().sort_index().to_dict()))
print("\nNO SIGNAL by direction x bias at the move's start:")
print(R[R.grp == "NO SIGNAL"].groupby(["dir", "bias"]).size().to_string())
print("\nper year: moves, caught")
print(R.groupby(R.start.str[:4]).agg(moves=("grp", "size"), caught=("grp", lambda g: (g == "CAUGHT").sum())).T.to_string())
slow = R[(R.half_days >= 4)]
print(f"\nCATCHABLE (halfway took 4+ days): {len(slow)} moves; caught {int((slow.grp=='CAUGHT').sum())}, filtered {int((slow.grp=='FILTERED').sum())}, late {int((slow.grp=='LATE').sum())}, no signal {int((slow.grp=='NO SIGNAL').sum())}")
R.to_csv(HERE / "miss_map.csv", index=False)
