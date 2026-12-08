"""Trade tracker (user 2026-12-08: "I also want it to track the trade it suggests").
Every VALID trade alert the live bot sends opens a tracked trade. After each daily close the tracker re-checks every open
trade with exactly the tested rules (setuplib.outcome: safety order, daily close beyond the stop, half at +10% and the
stop moved to the entry, the rest at 3x the stop distance, 120 days max) and sends one Telegram update per event.
Live record: journal/trades.csv. Research, not financial advice."""
from pathlib import Path
import pandas as pd
import setuplib

JDIR = Path(__file__).resolve().parent.parent / "journal"
FILE = JDIR / "trades.csv"
COLS = ["id", "setup", "name", "side", "entry_day", "entry", "stop", "safety", "tp1", "tp2", "size", "events", "state", "result",
        "ret_pct", "closed_day", "best_pct", "opened"]


def fmt(x):
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}"


def load():
    return pd.read_csv(FILE, dtype=str).fillna("") if FILE.exists() else pd.DataFrame(columns=COLS)


def save(T):
    JDIR.mkdir(exist_ok=True)
    T[COLS].to_csv(FILE, index=False)


def open_trade(s, today):
    """Called when a VALID trade alert is sent live."""
    T = load()
    tid = f"{s['setup']}|{s['entry_day']}|{'long' if s['side'] > 0 else 'short'}"
    if tid in set(T.id):
        return
    p = setuplib.plan(s)
    row = dict(id=tid, setup=s["setup"], name=s["name"], side="long" if s["side"] > 0 else "short", entry_day=s["entry_day"],
               entry=f"{s['entry']:.2f}", stop=f"{s['stop']:.2f}", safety=f"{p['safety']:.2f}", tp1=f"{p['tp1']:.2f}", tp2=f"{p['tp2']:.2f}",
               size=str(p["size"]), events="", state="open", result="", ret_pct="", closed_day="", best_pct="", opened=today)
    save(pd.concat([T, pd.DataFrame([row])], ignore_index=True))


def _sig(M, r):
    e = M.pos.get(r["entry_day"])
    return None if e is None else dict(entry_i=e, side=1 if r["side"] == "long" else -1, stop=float(r["stop"]), entry=float(r["entry"]))


def updates(M, send):
    """Check every open trade against all closed candles so far; send one message per new event. Returns messages sent."""
    T = load()
    if not len(T):
        return []
    out = []
    for k, r in T.iterrows():
        if r["state"] == "closed":
            continue
        s = _sig(M, r)
        if s is None:
            continue
        o = setuplib.outcome(M, s)
        ev = [x for x in r["events"].split(";") if x]
        side, px, now = s["side"], s["entry"], float(M.C[-1])
        pnl = lambda price: (price / px - 1) * side * 100
        head = f"[TRADE UPDATE] {r['setup']} {r['side'].upper()} from {fmt(px)} ({r['entry_day']})"
        new = []
        if o.get("hit10") and "tp1" not in ev:
            new.append(("tp1", f"{head}\n+10% TARGET HIT on {o['hit10']} ({fmt(float(r['tp1']))}).\n"
                               f"Action: take HALF the position at {fmt(float(r['tp1']))}; move the stop on the rest to the entry {fmt(px)}.\n"
                               f"Runner target: {fmt(float(r['tp2']))} (3x the stop distance). Close now {fmt(now)} ({pnl(now):+.1f}%)."))
        if o.get("result") in ("won", "failed") and o.get("day") and "closed" not in ev:
            st = o["status"]
            if st.startswith("FAILED - safety"):
                txt = f"SAFETY STOP ORDER HIT on {o['day']} ({fmt(float(r['safety']))}). The trade is closed: about {o.get('ret', 0):+.1f}%."
            elif st.startswith("FAILED - stopped"):
                txt = f"STOP: daily close beyond {fmt(float(r['stop']))} on {o['day']}. Action: close the trade (about {o.get('ret', 0):+.1f}%)."
            elif "3R" in st:
                txt = f"3R TARGET HIT on {o['day']} ({fmt(float(r['tp2']))}). Action: close the rest. Trade result about {o.get('ret', 0):+.1f}% (half at +10%, half at 3R)."
            elif "runner stopped" in st:
                txt = f"Runner stopped at the entry on {o['day']} (daily close back through {fmt(px)}). Trade closed: about +{setuplib.TP1 * 50:.0f}% (half taken at +10%)."
            else:
                txt = f"TIME LIMIT (120 days) reached on {o['day']}. Action: close what is left. Close {fmt(float(M.C[M.pos[o['day']]]))}."
            new.append(("closed", f"{head}\n{txt}\nBest move in the trade: {o.get('best', 0):+.1f}%."))
            T.at[k, "state"], T.at[k, "result"], T.at[k, "closed_day"] = "closed", o["result"], o["day"]
            T.at[k, "ret_pct"] = str(o.get("ret", ""))
        elif o.get("hit10"):
            T.at[k, "state"] = "half taken"
        T.at[k, "best_pct"] = str(o.get("best", ""))
        for name, msg in new:
            ok = send(msg) if send else True
            if ok is not False:
                ev.append(name)
                out.append(msg)
            else:                      # not delivered: do not record, so the next run tries again
                if name == "closed":
                    T.at[k, "state"] = "half taken" if "tp1" in ev else "open"
        T.at[k, "events"] = ";".join(ev)
    save(T)
    return out


def record_text(T, since="2026-12-03"):
    t = T[T.entry_day >= since] if len(T) else T
    closed = t[t.state == "closed"] if len(t) else t
    won = int((closed.result == "won").sum()) if len(closed) else 0
    rets = pd.to_numeric(closed.ret_pct, errors="coerce").dropna() if len(closed) else pd.Series(dtype=float)
    return (f"Live record since {since}: {len(closed)} closed ({won} won, {len(closed) - won} lost)"
            + (f", average {rets.mean():+.1f}% per trade" if len(rets) else "") + f"; {len(t) - len(closed)} open. "
            "Tested history: 92% won.")


def weekly_summary(M, B, J):
    """One Sunday message: bias, open trades, live record, watches and filtered signals of the week."""
    T = load()
    day, now = M.dates[-1], float(M.C[-1])
    wk0 = M.dates[max(0, M.n - 7)]
    L = [f"[WEEKLY SUMMARY] week ending {day} - BTC close {fmt(now)}",
         f"Bias: {B['label'].split(' - ')[0].split(' (')[0]} (up 10% first {B['up_first'][0]}% / {B['up_first'][1]}% historically)"
         + (" - no precedent, so it does not block or upgrade trades" if "NO PRECEDENT" in B["label"] else ""),
         f"Halving phase: {'bull' if M.bull_phase[-1] else 'bear'}; close {'below' if now < M.we200[-1] else 'above'} the weekly EMA200 ({fmt(float(M.we200[-1]))}).", ""]
    op = T[T.state != "closed"] if len(T) else T
    if len(op):
        L.append("Open trades:")
        for _, r in op.iterrows():
            side = 1 if r["side"] == "long" else -1
            px = float(r["entry"])
            stop = px if r["state"] == "half taken" else float(r["stop"])
            nxt = float(r["tp2"]) if r["state"] == "half taken" else float(r["tp1"])
            L.append(f"- {r['setup']} {r['side']} from {fmt(px)} ({r['entry_day']}): now {(now / px - 1) * side * 100:+.1f}%; "
                     f"stop (daily close) {fmt(stop)}; next target {fmt(nxt)}" + ("; half already taken" if r["state"] == "half taken" else ""))
    else:
        L.append("Open trades: none.")
    cl = T[(T.state == "closed") & (T.closed_day >= wk0)] if len(T) else T
    for _, r in cl.iterrows():
        L.append(f"- Closed this week: {r['setup']} {r['side']} from {fmt(float(r['entry']))}: {r['result']} ({r['ret_pct']}%).")
    L.append(record_text(T))
    if len(J):
        wk = J[(J.setup_day >= wk0) | (J.entry_day >= wk0)]
        w = wk[wk.verdict == "watching"]
        f = wk[wk.verdict.str.startswith("NO TRADE")]
        if len(w):
            L += ["", "Zones reached this week (not trades yet):"] + [f"- {r['setup']} {r['side']}: {r['zone']}" for _, r in w.head(4).iterrows()]
        if len(f):
            L += ["", f"Signals the filter blocked this week: {len(f)}"] + [f"- {r['setup']} {r['entry_day']}: {r['verdict']}" for _, r in f.head(4).iterrows()]
    L += ["", "Quiet weeks are normal: about 6 trades a year. Research, not financial advice."]
    return "\n".join(L)
