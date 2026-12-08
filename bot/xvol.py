"""Market-wide volume check for TH alerts (info only, user approved 2026-12-07; research/moves/volume_consensus.py).
TH's rule uses Bitstamp volume. This adds a second opinion: the same day's volume vs the prior 20-day average on Coinbase
and Bitfinex (public exchange data; Binance's archive lags too far to use live). Never changes the verdict; if the
exchanges cannot be reached the line is simply left out."""
import statistics
import pandas as pd
import requests

UA = {"User-Agent": "btc-system-bot"}


def _coinbase(day):
    end = pd.Timestamp(day, tz="UTC") + pd.Timedelta(days=1)
    r = requests.get("https://api.exchange.coinbase.com/products/BTC-USD/candles", headers=UA, timeout=10,
                     params={"granularity": 86400, "start": (end - pd.Timedelta(days=30)).isoformat(), "end": end.isoformat()})
    r.raise_for_status()
    d = pd.DataFrame(r.json(), columns=["ts", "low", "high", "open", "close", "volume"])
    d["time"] = pd.to_datetime(d.ts, unit="s", utc=True)
    return d.drop_duplicates("ts").sort_values("time").set_index("time").volume


def _bitfinex(day):
    end = pd.Timestamp(day, tz="UTC") + pd.Timedelta(days=1)
    r = requests.get("https://api-pub.bitfinex.com/v2/candles/trade:1D:tBTCUSD/hist", headers=UA, timeout=10,
                     params={"limit": 30, "sort": 1, "start": int((end - pd.Timedelta(days=30)).timestamp() * 1000), "end": int(end.timestamp() * 1000) - 1})
    r.raise_for_status()
    d = pd.DataFrame(r.json(), columns=["ts", "open", "close", "high", "low", "volume"])
    d["time"] = pd.to_datetime(d.ts, unit="ms", utc=True)
    return d.drop_duplicates("ts").sort_values("time").set_index("time").volume


def ratio(v, day):
    t = pd.Timestamp(day, tz="UTC")
    if t not in v.index: return None
    prior = v[v.index < t].tail(20)
    return float(v[t] / prior.mean()) if len(prior) >= 15 and prior.mean() > 0 else None


def line(day, bitstamp_ratio):
    """Text line for a TH alert, or None."""
    got = {"Bitstamp": bitstamp_ratio}
    for name, f in (("Coinbase", _coinbase), ("Bitfinex", _bitfinex)):
        try:
            got[name] = ratio(f(day), day)
        except Exception:
            got[name] = None
    other = [v for k, v in got.items() if k != "Bitstamp" and v is not None]
    if not other:
        return None
    med = statistics.median([v for v in got.values() if v is not None])
    parts = ", ".join(f"{k} {v:.1f}x" for k, v in got.items() if v is not None)
    verdict = "confirms the thrust" if med >= 2.5 else "weaker than on Bitstamp - treat with extra care" if med < 2.0 else "partly confirms"
    return f"Market-wide volume (info only): {parts}; median {med:.1f}x the 20-day average - {verdict}."
