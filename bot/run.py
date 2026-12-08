#!/usr/bin/env python3
"""
BTC alert bot v5 (daily close): turn watch + setup watch.
  python bot/run.py                       live: fetch Bitstamp daily, alert on the last closed day
  python bot/run.py --dry-run             print instead of sending
  python bot/run.py --status              send status
  python bot/run.py --replay data/btc_1D.csv --from 2026-10-01   replay history from a CSV
Env: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID. Not financial advice.
"""
import argparse, json, os, sys
from pathlib import Path
import pandas as pd
import requests
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "data_agent"))
from engine import Engine, D1


SENT = HERE.parent / "journal" / "sent.csv"     # every message actually sent (day, fingerprint) - backup runs never repeat one


ERRORS = HERE.parent / "journal" / "send_errors.csv"
_last = [0.0]


def _post(tok, chat, text):
    """One Telegram message with retries. Returns (ok, reason). Never raises.
    Messages containing <b> are sent with Telegram's HTML formatting (bold, italics); if Telegram cannot read the
    formatting, the same message is sent again as plain text."""
    import time, re
    html = "<b>" in text
    for attempt in range(4):
        wait = 1.2 - (time.time() - _last[0])          # Telegram: about 1 message a second to one chat
        if wait > 0:
            time.sleep(wait)
        try:
            body = {"chat_id": chat, "text": text}
            if html:
                body["parse_mode"] = "HTML"
            r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=body, timeout=20)
            _last[0] = time.time()
            if r.ok:
                return True, ""
            if html and r.status_code == 400 and "parse" in r.json().get("description", "").lower():
                html, text = False, re.sub(r"</?(b|i|u|code)>", "", text).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
                continue
            if r.status_code == 429:                       # asked to slow down: wait as told, then retry
                time.sleep(min(60, int(r.json().get("parameters", {}).get("retry_after", 5)) + 1)); continue
            if r.status_code >= 500:
                time.sleep(3 * (attempt + 1)); continue
            return False, f"{r.status_code} {r.json().get('description', '')}"   # 4xx: retrying will not help
        except Exception as ex:                            # network problem: wait and retry
            _last[0] = time.time()
            time.sleep(3 * (attempt + 1)); reason = str(ex)[:120]
    return False, locals().get("reason", "gave up after retries")


def _chunks(text, size=3900):
    """Telegram allows 4,096 characters: split long messages on line breaks."""
    out, cur = [], ""
    for line in text.splitlines(keepends=True):
        while len(line) > size:
            out.append(cur + line[:size - len(cur)]); line = line[size - len(cur):]; cur = ""
        if len(cur) + len(line) > size:
            out.append(cur); cur = ""
        cur += line
    return [c for c in out + [cur] if c.strip()]


def send(text, dry):
    """Send one alert. Never stops the run: failures are logged to journal/send_errors.csv and the next scheduled run
    tries again (only delivered messages are recorded in journal/sent.csv). Returns True if delivered (or printed)."""
    import hashlib
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if dry or not tok or not chat:
        print(("---- ALERT (Telegram not set up, printed only) ----\n" if not dry else "---- ALERT ----\n") + text + "\n")
        return True
    fp = hashlib.sha1(text.encode()).hexdigest()[:16]
    done = set(SENT.read_text().split()) if SENT.exists() else set()
    if fp in done:
        print("already sent, skipped:", text.splitlines()[0]); return True
    parts = _chunks(text)
    for k, part in enumerate(parts):
        ok, why = _post(tok, chat, part if len(parts) == 1 else f"({k + 1}/{len(parts)}) {part}")
        if not ok:
            ERRORS.parent.mkdir(exist_ok=True)
            with open(ERRORS, "a") as f:
                f.write(f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M},{fp},{text.splitlines()[0][:60].replace(',', ' ')},{why.replace(',', ' ')}\n")
            print("SEND FAILED (will retry next run):", text.splitlines()[0], "-", why)
            return False
    SENT.parent.mkdir(exist_ok=True)
    with open(SENT, "a") as f:
        f.write(fp + "\n")
    return True


def load_csv(p):
    d = pd.read_csv(p).rename(columns={"Volume": "volume"})
    t = d["time"]
    d["time"] = pd.to_datetime(t.astype("int64"), unit="s", utc=True) if pd.api.types.is_numeric_dtype(t) else pd.to_datetime(t, utc=True)
    return d[["time", "open", "high", "low", "close", "volume"]].sort_values("time").reset_index(drop=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--status", action="store_true")
    p.add_argument("--replay"); p.add_argument("--from", dest="start", default="2026-10-01")
    a = p.parse_args()
    cfg = json.load(open(HERE / "config.json"))
    if a.replay:
        d = load_csv(a.replay)
        eng = Engine(d, cfg, now=d.time.iloc[-1])          # last row = still-open day
        idx = eng.D.index[eng.D.time >= pd.Timestamp(a.start, tz="UTC")]
        n = 0
        for i in idx:
            for al in eng.alerts_for_day(i):
                print(f"{al['t']:%Y-%m-%d} [{al['kind']}] {al['text']}\n"); n += 1
        print(f"{n} alerts since {a.start}\n\nSTATUS:\n{eng.status()}"); return
    import bitstamp
    d = bitstamp.daily_history("2011-08-01")
    eng = Engine(d, cfg)
    i = len(eng.D) - 1
    for al in eng.alerts_for_day(i):                 # option C (2026-12-08): old-engine notes are printed, not sent
        print(f"[{al['kind']}] {al['text']}")
    print(f"checked daily close {eng.D.time[i] + D1:%Y-%m-%d}")
    closed = d[d.time + D1 <= pd.Timestamp.now(tz="UTC")].reset_index(drop=True)
    daily(closed, lambda m: send(m, a.dry_run))


def turn_short(m):
    """3-line turn-watch alert (user 2026-12-08); falls back to the full text if the layout is not recognised."""
    import re
    try:
        side = re.search(r"possible (BOTTOM|TOP)", m).group(1)
        drop = re.search(r"Extended (?:drop|rise): ([+-]?[\d.]+%) in 30 days", m) or re.search(r"Sharp (?:drop|rise): ([+-]?[\d.]+%) in 7 days", m)
        items = re.search(r"(\d) of 4 items", m).group(1)
        past = re.search(r"all past alerts on this side: (\d+) alerts: (\d+)%", m)
        import tgfmt
        mv = (f"{'Down' if side == 'BOTTOM' else 'Up'} {drop.group(1).lstrip('+-')} " + ("in 30 days" if "30 days" in drop.group(0) else "in 7 days")) if drop else "Sharp move"
        return tgfmt.turn(side, mv, items, past.group(2) if past else "?")
    except Exception:
        return m


def daily(closed, send_fn, mac=None, asof=None):
    """Everything that can reach Telegram for the last closed day (also used by the replay tests)."""
    import turnwatch, setupwatch
    if mac is None:
        mac, asof = turnwatch.market_live()
    day = closed.time.iloc[-1].tz_convert(None).strftime("%Y-%m-%d")
    def tw(m):                                      # option C: new turn alerts only, not the daily repeats
        return send_fn(turn_short(m)) if "(new alert)" in m.splitlines()[0] else None
    msgs, _ = turnwatch.process(closed, mac, asof, [day], "live", send=tw)
    print(f"turn watch {day}: {len(msgs)} alert(s); journal updated")
    smsgs, _ = setupwatch.process(closed, [day], "live", send=send_fn)
    print(f"setup watch {day}: {len(smsgs)} message(s); journal updated")
    try:                                            # live trade chart data (docs/chart/data.json, GitHub Pages)
        import chartdata
        chartdata.write_from(closed)
        print("chart data updated")
    except Exception as ex:
        print("chart data not updated:", ex)


if __name__ == "__main__":
    main()
