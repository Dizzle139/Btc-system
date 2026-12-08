"""Independent data check (2026-12-07). Runs the whole live system (v10) on Coinbase and Bitfinex public daily candles and
compares each trade with the Bitstamp run. To keep indicators (weekly EMA200, zones, 60-day highs) warmed up, each test
feed = Bitstamp candles before that exchange's first day + the exchange's own candles after; trades are compared from
one year after the exchange's first day. Same trade = same setup, same direction, entry within 2 days."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(ROOT / "bot"))
from btcdata import load
import setuplib, system_score


def run(d):
    M, S = setuplib.all_signals(d.reset_index(drop=True))
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    K = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
    return [dict(setup=s["setup"], side=s["side"], day=s["entry_day"], won=bool(s["_hit"]), entry=round(s["entry"]), stop=round(s["stop"])) for s in K]


base = load(utc=True)
B = run(base)
OUT = dict(doc=__doc__.strip(), bitstamp=dict(trades=len(B), acc=round(100 * np.mean([t["won"] for t in B]))))
for name, f in (("Coinbase", "coinbase_1D.csv"), ("Bitfinex", "bitfinex_1D.csv")):
    x = pd.read_csv(ROOT / "data" / f); x["time"] = pd.to_datetime(x.time, utc=True); x["ts"] = (x.time.astype("int64") // 10**9).astype("int64")
    x = x[x.time < base.time.iloc[-1] + pd.Timedelta(days=1)]
    first = x.time.iloc[0]
    hyb = pd.concat([base[base.time < first][x.columns], x], ignore_index=True)
    T = run(hyb)
    since = str((first + pd.Timedelta(days=365)).date())
    b = [t for t in B if t["day"] >= since]; e = [t for t in T if t["day"] >= since]
    dd = lambda a, c: abs((pd.Timestamp(a) - pd.Timestamp(c)).days)
    match, flips, only_b, only_e = [], [], [], []
    used = set()
    for t in b:
        m = [k for k, u in enumerate(e) if k not in used and u["setup"] == t["setup"] and u["side"] == t["side"] and dd(u["day"], t["day"]) <= 2]
        if m:
            used.add(m[0]); u = e[m[0]]
            (match if u["won"] == t["won"] else flips).append(dict(bitstamp=t, other=u))
        else: only_b.append(t)
    only_e = [u for k, u in enumerate(e) if k not in used]
    acc = lambda z: round(100 * np.mean([t["won"] for t in z])) if z else None
    OUT[name] = dict(from_day=since, bitstamp_trades=len(b), bitstamp_acc=acc(b), trades=len(e), acc=acc(e), same=len(match), same_result=len(match),
                     result_flips=flips, only_on_bitstamp=only_b, only_on_this_feed=only_e)
    print(f"{name} (trades from {since}): Bitstamp {len(b)} at {acc(b)}% | {name} {len(e)} at {acc(e)}% | same trade & result {len(match)} | flips {len(flips)} | only Bitstamp {len(only_b)} | only {name} {len(only_e)}")
    for t in only_b: print("   only Bitstamp:", t)
    for u in only_e: print(f"   only {name}:", u)
    for f_ in flips: print("   FLIP:", f_)
json.dump(OUT, open(HERE / "data_check.json", "w"), indent=1, default=str)
