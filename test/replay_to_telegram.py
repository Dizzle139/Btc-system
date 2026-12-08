"""Live-style replay (user 2026-12-08): replays a past period day by day through the LIVE bot (run.daily) in a throw-away
copy of the repo, and sends every message to Telegram exactly as it would have fired, labelled REPLAY with the close it
belongs to. The real journal is never touched. Also checks every trade alert against the backtest (accuracy)."""
import sys, os, shutil, json, contextlib, io
from pathlib import Path
import pandas as pd
SRC = Path(__file__).resolve().parent.parent
TMP = Path("/tmp/replay_repo")
shutil.rmtree(TMP, ignore_errors=True)
shutil.copytree(SRC, TMP, ignore=shutil.ignore_patterns(".git", "journal"))
(TMP / "journal").mkdir()
sys.path.insert(0, str(TMP / "bot")); sys.path.insert(0, str(TMP / "research")); sys.path.insert(0, str(TMP / "research/moves"))
import run, turnwatch, setupwatch, tracker, setuplib
start, end, since = sys.argv[1], sys.argv[2], sys.argv[3]
tracker.SINCE = start
_orig = setupwatch.process
setupwatch.process = lambda d, days, source, send=None, since_=None: _orig(d, days, source, send=send, since=since)
full = run.load_csv(TMP / "data/btc_1D.csv")
mac, asof = turnwatch.market_live()
sent, log = [], []
for day in [x.strftime("%Y-%m-%d") for x in pd.date_range(start, end)]:
    closed = full[full.time <= pd.Timestamp(day, tz="UTC")].reset_index(drop=True)
    lab = f"<i>REPLAY · after the close of {pd.Timestamp(day):%a %b %-d, %Y}</i>\n\n"
    def snd(m):
        ok = run.send(lab + m if "<b>" in m else f"REPLAY · after the close of {day}\n\n" + m, False)
        sent.append(dict(day=day, ok=ok, first=m.splitlines()[0][:70])); return ok
    with contextlib.redirect_stdout(io.StringIO()):
        run.daily(closed, snd, mac, asof)
    print(day, sum(1 for x in sent if x["day"] == day), flush=True)
# accuracy: every tracked trade vs the backtest on the full data
M, S = setuplib.all_signals(full)
setupwatch.mark_duplicates(S)
bt = {(s["setup"], s["entry_day"]): s for s in S}
T = tracker.load()
print("\nACCURACY CHECK (alert vs backtest)")
for _, r in T.iterrows():
    s = bt.get((r["setup"], r["entry_day"]))
    if s is None:
        print(f"  {r['setup']} {r['entry_day']}: NOT IN BACKTEST"); continue
    o = setuplib.outcome(M, s)
    same = abs(float(r["entry"]) - s["entry"]) < 0.01 and abs(float(r["stop"]) - s["stop"]) < 0.01
    print(f"  {r['setup']} {r['entry_day']}: entry/stop match {same}; replay state {r['state']} {r['result']} {r['ret_pct']} | backtest {o['status'][:30]} {o.get('ret', '')}")
print(f"\nmessages: {len(sent)}, delivered: {sum(x['ok'] for x in sent)}")
