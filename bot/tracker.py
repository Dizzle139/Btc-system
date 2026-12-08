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
        import tgfmt
        new = []
        if o.get("hit10") and "tp1" not in ev:
            new.append(("tp1", tgfmt.tp1(r["setup"], r["side"].upper(), float(r["tp1"]), px, pnl(now))))
        if o.get("result") in ("won", "failed") and o.get("day") and "closed" not in ev:
            st = o["status"]
            if st.startswith("FAILED - safety"):
                txt = tgfmt.closed(r["setup"], r["side"].upper(), "safety", o.get("ret", 0), "The safety stop order was hit.")
            elif st.startswith("FAILED - stopped"):
                txt = tgfmt.closed(r["setup"], r["side"].upper(), "stop", o.get("ret", 0), f"Daily close beyond {fmt(float(r['stop']))}. Close the trade.")
            elif "3R" in st:
                txt = tgfmt.closed(r["setup"], r["side"].upper(), "3R", o.get("ret", 0), "Close the rest. Half at +10%, half at Target 2.")
            elif "runner stopped" in st:
                txt = tgfmt.closed(r["setup"], r["side"].upper(), "runner", setuplib.TP1 * 50, "The rest closed at your entry. Half was taken at +10%.")
            else:
                txt = tgfmt.closed(r["setup"], r["side"].upper(), "time", float(o.get("ret", 0) or 0), f"Close what is left at {fmt(float(M.C[M.pos[o['day']]]))}.")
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


SINCE = "2026-12-03"      # live record start (go-live); replays may change it


def record_text(T, since=None):
    since = since or SINCE
    t = T[T.entry_day >= since] if len(T) else T
    closed = t[t.state == "closed"] if len(t) else t
    won = int((closed.result == "won").sum()) if len(closed) else 0
    rets = pd.to_numeric(closed.ret_pct, errors="coerce").dropna() if len(closed) else pd.Series(dtype=float)
    return (f"{len(closed)} closed ({won} won)" + (f", avg {rets.mean():+.1f}%" if len(rets) else "") + f"  ·  {len(t) - len(closed)} open")


def weekly_summary(M, B, J):
    """Easy-to-read Sunday message (tgfmt layout)."""
    import tgfmt
    T = load()
    day, now = M.dates[-1], float(M.C[-1])
    wk0 = M.dates[max(0, M.n - 7)]
    lab = B["label"].split(" - ")[0].split(" (")[0].title() + (" (no precedent)" if "NO PRECEDENT" in B["label"] else "")
    op = T[T.state != "closed"] if len(T) else T
    ol = []
    for _, r in op.iterrows():
        side = 1 if r["side"] == "long" else -1
        px = float(r["entry"])
        stop = px if r["state"] == "half taken" else float(r["stop"])
        nxt = float(r["tp2"]) if r["state"] == "half taken" else float(r["tp1"])
        ol += [f"{tgfmt.NAMES.get(r['setup'], r['setup'])} {r['side']}  <b>{(now / px - 1) * side * 100:+.1f}%</b>",
               f"<i>stop {fmt(stop)}  ·  next {fmt(nxt)}" + ("  ·  half taken" if r["state"] == "half taken" else "") + "</i>"]
    cl = T[(T.state == "closed") & (T.closed_day >= wk0)] if len(T) else T
    cls = [f"{tgfmt.NAMES.get(r['setup'], r['setup'])} {r['side']}  <b>{float(r['ret_pct']):+.1f}%</b>" for _, r in cl.iterrows()]
    wl = None
    if len(J):
        wk = J[(J.setup_day >= wk0) | (J.entry_day >= wk0)]
        nw, nf = int((wk.verdict == "watching").sum()), int(wk.verdict.str.startswith("NO TRADE").sum())
        if nw or nf:
            wl = f"This week: {nw} zone(s) reached, {nf} signal(s) blocked by the filter"
    return tgfmt.weekly(f"{pd.Timestamp(day):%b %-d}", now, lab, "Bull" if M.bull_phase[-1] else "Bear", ol, cls, record_text(T), wl)
