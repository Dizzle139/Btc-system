"""Data for the live trade chart page (user 2026-12-08): every trade the system took (backtest, 2011 to now) and the live
tracked trades, with their whole life (entry, stop, safety, targets, Target 1 day, close day, result), plus candles and the
current bias. Written to journal/chart_data.json after each daily run."""
import json
from pathlib import Path
import contextlib, io
import pandas as pd
import setuplib, setupwatch, tracker, tgfmt

OUT = Path(__file__).resolve().parent.parent / "docs" / "chart" / "data.json"     # served by GitHub Pages with the chart page


def build(M, S):
    sys_score = None
    try:
        import sys as _s
        _s.path.insert(0, str(Path(__file__).resolve().parent.parent / "research" / "moves"))
        import system_score
        with contextlib.redirect_stdout(io.StringIO()):
            system_score.score(M, S)        # marks _keep / _hit exactly as the tested record
    except Exception:
        pass
    trades = []
    for s in S:
        if not (s.get("_keep") and not s.get("dup_of")) or s["pending"]:
            continue
        o = setuplib.outcome(M, s)
        p = setuplib.plan(s)
        zb = setupwatch.zone_bounds(s)
        chasing = False
        if zb and s["setup"] in ("S6", "WR"):
            dist = (zb[0] / s["entry"] - 1) * 100 if s["side"] < 0 else (s["entry"] / zb[1] - 1) * 100
            chasing = dist > 8
        st, why = tgfmt.quality(setupwatch.TIER[s["setup"]] == "CORE", s["grade"], chasing, bool(s["ctx"]["bias_with"]))
        res = o.get("result")
        runner_open = "runner open" in o.get("status", "")
        trades.append(dict(setup=s["setup"], name=tgfmt.NAMES.get(s["setup"], s["setup"]), side=s["side"], day=s["entry_day"],
                           entry=round(s["entry"], 2), stop=round(s["stop"], 2), safety=round(p["safety"], 2), tp1=round(p["tp1"], 2),
                           tp2=round(p["tp2"], 2), size=p["size"], stars=st, why=", ".join(why),
                           t1=o.get("hit10"), end=o.get("day") if res in ("won", "failed") else None,
                           result=("open" if runner_open or res not in ("won", "failed") else res), half=bool(o.get("hit10")),
                           ret=o.get("ret"), status=o.get("status", ""),
                           source="backtest"))
    T = tracker.load()
    live = {f"{r['setup']}|{r['entry_day']}": r for _, r in T.iterrows()} if len(T) else {}
    for t in trades:
        if f"{t['setup']}|{t['day']}" in live:
            t["source"] = "live"
    B = setuplib.bias(M)
    candles = [[int(pd.Timestamp(d).timestamp()), round(float(o_), 2), round(float(h), 2), round(float(l), 2), round(float(c), 2)]
               for d, o_, h, l, c in zip(M.dates, M.O, M.H, M.L, M.C)]
    phase = [[int(pd.Timestamp(d).timestamp()), 1 if (b and hc == hc) else (0 if hc == hc else -1)]
             for d, b, hc in zip(M.dates, M.bull_phase, M.hc)]
    ema = [[int(pd.Timestamp(d).timestamp()), round(float(e), 2)] for d, e in zip(M.dates, M.we200) if e == e]
    return dict(updated=M.dates[-1], close=round(float(M.C[-1]), 2),
                bias=B["label"].split(" - ")[0].split(" (")[0].title(), up_first=B["up_first"], no_precedent="NO PRECEDENT" in B["label"],
                phase_now="bull" if M.bull_phase[-1] else "bear", record_live=tracker.record_text(T),
                trades=trades, candles=candles, phase=phase, ema=ema)


def write(M, S):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(build(M, S), separators=(",", ":")))


def write_from(closed):
    """Rebuild from the closed candles (used by run.daily after the alerts)."""
    M, S = setuplib.all_signals(closed)
    setupwatch.mark_duplicates(S)
    write(M, S)
