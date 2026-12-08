"""Combined (multi-exchange) volume test (2026-12-07, user approved). TH's volume check and S6's grade use Bitstamp volume
only. Each exchange's volume tells a different story on some days, so test a market-wide volume instead:
  A  Bitstamp only (live today)
  B  CONSENSUS: each exchange's daily BTC volume divided by its own median of the prior 365 days (so a big and a small
     exchange count the same and an exchange joining does not create a jump), then the geometric mean across every
     exchange that has data that day (Bitstamp 2011+, Bitfinex 2013+, Coinbase 2015+, Binance 2017+)
  C  TOTAL: the sum of BTC volume across those exchanges (dominated by the biggest exchange)
For each: the whole live system (v10) rebuilt, TH volume threshold 2.0 / 2.5 / 3.0x, S6 grade at 1.5x.
Judged on accuracy in both halves, TH vs matched random, and how stable TH is when the threshold moves."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(ROOT / "bot"))
from btcdata import load
import setuplib, system_score, setupwatch
import long_edge as LE
base = load(utc=True)
day = base.time.dt.normalize()
vols = {"bitstamp": pd.Series(base.volume.values, index=pd.DatetimeIndex(day))}
for name, f in (("bitfinex", "bitfinex_1D.csv"), ("coinbase", "coinbase_1D.csv"), ("binance", "binance_spot_1D.csv")):
    x = pd.read_csv(ROOT / "data" / f); x["time"] = pd.to_datetime(x.time, utc=True).dt.normalize()
    vols[name] = x.set_index("time").volume
V = pd.DataFrame(vols).reindex(pd.DatetimeIndex(day))
V[V <= 0] = np.nan
norm = V / V.shift(1).rolling(365, min_periods=60).median()
cons = np.exp(np.log(norm).mean(axis=1, skipna=True))
cons = cons.fillna(V.bitstamp / V.bitstamp.rolling(365, min_periods=1).median())      # first days: Bitstamp only
total = V.sum(axis=1, skipna=True)
SERIES = {"A Bitstamp only": base.volume.values, "B consensus (4 exchanges)": cons.values, "C total volume (4 exchanges)": total.values}
print("exchanges with data:", {k: str(V[k].first_valid_index())[:10] for k in V})
# how often the exchanges disagree on a TH-type volume day (2.5x)
rat = V / V.shift(1).rolling(20).mean()
both = rat.dropna()
print("days where Bitstamp says 2.5x+ but the consensus does not:", int(((rat.bitstamp >= 2.5) & (pd.Series(cons.values / pd.Series(cons.values).shift(1).rolling(20).mean().values, index=V.index) < 2.5)).sum()))

OUT = dict(doc=__doc__.strip(), results={})
for name, vser in SERIES.items():
    d = base.copy(); d["volume"] = vser
    for thv in (2.0, 2.5, 3.0):
        setuplib.TH_VOL = thv
        M, S = setuplib.all_signals(d)
        with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
        K = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
        th = [s for s in K if s["setup"] == "TH"]; s6 = [s for s in K if s["setup"] == "S6"]
        def rnd(ts):
            r = [LE.expected(abs(s["entry"] / s["stop"] - 1) * 100, LE.HALF(s["entry_i"]), bool(LE.above[s["entry_i"]])) for s in ts]
            return round(100 * np.nanmean(r)) if r else None
        h = lambda ts, hh: [s for s in ts if (s["entry_day"] < "2019") == (hh == "2011-18")]
        acc = lambda ts: round(100 * np.mean([s["_hit"] for s in ts])) if ts else None
        r = dict(system_acc=sc["all"]["accuracy"], halves=(sc["2011-18"]["accuracy"], sc["2019-26"]["accuracy"]), trades=sc["all"]["kept"], score=sc["all"]["score"], capture=sc["all"]["capture"],
                 TH=dict(n=len(th), acc=acc(th), rand=rnd(th), halves=(acc(h(th, "2011-18")), acc(h(th, "2019-26"))), n_halves=(len(h(th, "2011-18")), len(h(th, "2019-26")))),
                 S6=dict(n=len(s6), acc=acc(s6)), th_days=[(s["entry_day"], bool(s["_hit"])) for s in th])
        OUT["results"][f"{name} | TH {thv}x"] = r
        print(f"{name:30} TH {thv}x: system {r['system_acc']}% {r['halves']} {r['trades']} trades score {r['score']} capture {r['capture']}% | TH {r['TH']['n']}x {r['TH']['acc']}% (random {r['TH']['rand']}%) halves {r['TH']['halves']} n {r['TH']['n_halves']} | S6 {r['S6']['n']}x {r['S6']['acc']}%")
setuplib.TH_VOL = 2.5
# which TH trades change between A and B at 2.5x
a = set(OUT["results"]["A Bitstamp only | TH 2.5x"]["th_days"]); b = set(OUT["results"]["B consensus (4 exchanges) | TH 2.5x"]["th_days"])
OUT["only_bitstamp"] = sorted(a - b); OUT["only_consensus"] = sorted(b - a)
print("TH only with Bitstamp volume:", OUT["only_bitstamp"]); print("TH only with consensus volume:", OUT["only_consensus"])
json.dump(OUT, open(HERE / "volume_consensus.json", "w"), indent=1, default=str)
