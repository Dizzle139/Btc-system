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
        tag = f"{r['setup']} {r['side'].upper()}"
        new = []
        if o.get("hit10") and "tp1" not in ev:
            new.append(("tp1", f"✅ {tag} · +10% hit at {fmt(float(r['tp1']))}\nTake half. Move stop to {fmt(px)}. Now {pnl(now):+.1f}%"))
        if o.get("result") in ("won", "failed") and o.get("day") and "closed" not in ev:
            st = o["status"]
            if st.startswith("FAILED - safety"):
                txt = f"🛑 {tag} closed · safety order hit · {o.get('ret', 0):+.1f}%"
            elif st.startswith("FAILED - stopped"):
                txt = f"🛑 {tag} closed · stop hit (daily close) · {o.get('ret', 0):+.1f}%\nClose the trade."
            elif "3R" in st:
                txt = f"🏁 {tag} closed · 3x target hit · {o.get('ret', 0):+.1f}%\nClose the rest."
            elif "runner stopped" in st:
                txt = f"🏁 {tag} closed · rest stopped at entry · +{setuplib.TP1 * 50:.0f}%"
            else:
                txt = f"⏱ {tag} · 120-day limit reached\nClose what is left at {fmt(float(M.C[M.pos[o['day']]]))}."
            new.append(("closed", txt))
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
    return (f"Live record: {len(closed)} closed ({won} won)" + (f", avg {rets.mean():+.1f}%" if len(rets) else "") + f" · {len(t) - len(closed)} open")


def weekly_summary(M, B, J):
    """One clean Sunday message: bias, open trades, live record, zones and blocked signals of the week."""
    T = load()
    day, now = M.dates[-1], float(M.C[-1])
    wk0 = M.dates[max(0, M.n - 7)]
    lab = B["label"].split(" - ")[0].split(" (")[0].title()
    L = [f"📊 Week to {pd.Timestamp(day):%b %-d} · BTC {fmt(now)}",
         f"Bias: {lab} · {'bull' if M.bull_phase[-1] else 'bear'} phase" + (" · no precedent" if "NO PRECEDENT" in B["label"] else "")]
    op = T[T.state != "closed"] if len(T) else T
    for _, r in op.iterrows():
        side = 1 if r["side"] == "long" else -1
        px = float(r["entry"])
        stop = px if r["state"] == "half taken" else float(r["stop"])
        nxt = float(r["tp2"]) if r["state"] == "half taken" else float(r["tp1"])
        L.append(f"Open: {r['setup']} {r['side']} {(now / px - 1) * side * 100:+.1f}% · stop {fmt(stop)} · next {fmt(nxt)}" + (" · ½ taken" if r["state"] == "half taken" else ""))
    if not len(op):
        L.append("Open: none")
    cl = T[(T.state == "closed") & (T.closed_day >= wk0)] if len(T) else T
    for _, r in cl.iterrows():
        L.append(f"Closed: {r['setup']} {r['side']} {r['result']} ({float(r['ret_pct']):+.1f}%)")
    L.append(record_text(T))
    if len(J):
        wk = J[(J.setup_day >= wk0) | (J.entry_day >= wk0)]
        nw, nf = int((wk.verdict == "watching").sum()), int(wk.verdict.str.startswith("NO TRADE").sum())
        if nw or nf:
            L.append(f"This week: {nw} zone(s) reached, {nf} signal(s) blocked by the filter")
    L.append("Quiet weeks are normal. Research, not financial advice.")
    return "\n".join(L)
