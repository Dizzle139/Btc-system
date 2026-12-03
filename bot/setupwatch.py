"""
Setup watch: logs every approved setup signal with its context, sends an alert on new ones, and tracks each one
forward (+10% / +20% before the stop, 120 days). Research, not financial advice.

Files (committed by the Daily alerts workflow):
  journal/setups.csv   one row per signal (and per zone being watched for confirmation), outcome filled in daily
  journal/SETUPS.md    readable log, newest first, with the full context of each signal

Trade or not (user rule 2026-11-29: "We never want to trade against the trend in most cases"; step 14 test):
  AGAINST the trend (halving phase AND weekly structure both against the trade) -> NO TRADE by default
  S6 grade "no trade" (neither bear phase nor 1.5x volume on the confirmation day) -> NO TRADE
  otherwise -> VALID SETUP (WITH trend = stronger than MIXED)
"""
import json
from pathlib import Path
import pandas as pd

import setuplib

ROOT = Path(__file__).resolve().parent.parent
JDIR = ROOT / "journal"
COLS = ["key", "setup", "name", "side", "grade", "verdict", "trend", "setup_day", "entry_day", "entry", "stop", "stop_pct",
        "zone", "phase", "below_ath", "weekly_structure", "daily_structure", "targets", "status", "best_pct", "hit10", "hit20",
        "closed_day", "source", "logged"]
RECORD = {  # tested record, research/moves strict_test.py / confirm_test.py / trend_test.py (+10% before the stop)
    "S1": "tested: 5/5 since 2019 (random in the same phase 52%); no signals before 2019, so forward proof needed",
    "S2": "tested: 2/2 (2011-18) and 4/5 (2019-26); too few to judge",
    "S4": "tested: 12/12 (2011-18, random 72%) but 3/6 since 2019 (random 57%); mixed",
    "S5": "tested: 2/2 and 2/5; too few to judge",
    "S6": "tested: 65% (2011-18) and 53% (2019-26) vs matched random 45%/45%; grade A 9/9 and 10/11",
    "WR": "candidate: 89% (9) and 81% (16) vs matched random 75%/71%; not independent proof",
    "BD": "tested through the filter: 75% (20) and 71% (24) vs matched random 60%/58%; with the bias 92% (12) and 100% (10)",
}
TREND_RECORD = ("all setups (2011-18 / 2019-26): kept by the trend + bias rule 82% / 74%; also with the bias 94% / 87%; "
                "skipped by the rule 72% / 41%")


def verdict(s):
    """Step 15 (option C): skip if against the trend (phase + weekly structure) OR against the bias (phase + weekly EMA200).
    Tested: kept signals 82% / 74% (2011-18 / 2019-26); kept AND with the bias 94% / 87%."""
    c = s["ctx"]
    if s["setup"] == "S6" and s["grade"] == "no trade":
        return "NO TRADE (grade: neither bear phase nor 1.5x volume)"
    if c["trend_score"] == 0:
        return "NO TRADE (against the trend)"
    if c["stop_pct"] is not None and c["stop_pct"] > setuplib.STOP_CAP:
        return f"NO TRADE (stop {c['stop_pct']}% away, cap {setuplib.STOP_CAP:.0f}%)"
    if c["bias_against"]:
        return f"NO TRADE (against the bias: {c['bias']})"
    if c["bias_with"]:
        return "VALID SETUP - with the bias (strongest group: 94% / 87% tested)"
    return "VALID SETUP" + (" - with the trend" if c["trend_score"] == 2 else " - mixed trend")


def key(s):
    return f"{s['setup']}|{s['setup_day']}|{s['zone']}|{'pending' if s['pending'] else s['entry_day']}"


def fmt(x):
    return f"{x:,.0f}" if x >= 100 else f"{x:,.2f}"


def message(s, out):
    c = s["ctx"]
    side = "LONG" if s["side"] > 0 else "SHORT"
    head = f"[SETUP {s['setup']}] {s['name']} ({side})" + (f" - grade {s['grade']}" if s["grade"] else "")
    lines = [head]
    if s["pending"]:
        lines += [f"WATCH: price reached the {s['zone']} on {s['setup_day']}.",
                  f"Confirmation needed: a daily {'CHoCH or BOS' if s['setup'] in ('S6', 'WR') else 'CHoCH'} {'up' if s['side'] > 0 else 'down'} within 15 days, "
                  f"without a daily close {'below' if s['side'] > 0 else 'above'} {fmt(s['stop'])}." if s["stop"] else
                  "Confirmation needed: a daily CHoCH down within 15 days."]
    else:
        lines += [f"Entry: {s['entry_day']} close {fmt(s['entry'])}" + (f" (setup day {s['setup_day']})" if s["setup_day"] != s["entry_day"] else ""),
                  f"Stop: a daily close {'below' if s['side'] > 0 else 'above'} {fmt(s['stop'])} ({c['stop_pct']}% away)",
                  "Plan (split exit): take half at {tp1}, the other half at {tp2} (3x the stop distance); once the first half is taken, move the stop to the entry.".format(
                      tp1=fmt(setuplib.plan(s)["tp1"]), tp2=fmt(setuplib.plan(s)["tp2"]))]
        if s["zone"]:
            lines.append(f"Zone: {s['zone']}")
    lines += ["", "CONTEXT",
              f"Trend: {c['trend']}",
              f"Bias: {c['bias']}" + (" - this trade goes WITH it" if c["bias_with"] else " - this trade goes AGAINST it" if c["bias_against"] else ""),
              f"- Cycle: {c['phase_text']}; {c['below_ath']}% below the all-time high",
              f"- Weekly structure: {c['weekly_structure']}" + (f" (last: {c['weekly_last']})" if c["weekly_last"] else ""),
              f"- Daily structure: {c['daily_structure']}" + (f" (last: {c['daily_last']})" if c["daily_last"] else ""),
              f"- {c['weekly_ema']}"]
    if c["targets"]:
        lines.append(f"Where price is likely to meet {'resistance' if s['side'] > 0 else 'support'} next (nearest levels in the trade's direction):")
        for t in c["targets"]:
            lines.append(f"- {fmt(t['price'])}: {t['what']}, {t['dist_pct']}% away" + (f" ({t['room']}x the stop distance)" if t["room"] is not None else ""))
    lines += ["", f"Verdict: {verdict(s)}" if not s["pending"] else "Verdict: not a trade yet - waiting for confirmation",
              f"Setup status: {setuplib.STATUS[s['setup']]}; {RECORD[s['setup']]}.", f"Trend record: {TREND_RECORD}.",
              "Research, not financial advice."]
    return "\n".join(lines)


def row(s, out, source, logged):
    c = s["ctx"]
    return dict(key=key(s), setup=s["setup"], name=s["name"], side="long" if s["side"] > 0 else "short", grade=s["grade"],
                verdict="watching" if s["pending"] else verdict(s), trend=c["trend"], setup_day=s["setup_day"],
                entry_day=s["entry_day"] or "", entry="" if s["entry"] is None else f"{s['entry']:.2f}",
                stop="" if s["stop"] is None else f"{s['stop']:.2f}", stop_pct="" if c["stop_pct"] is None else c["stop_pct"],
                zone=s["zone"], phase=c["phase_text"], below_ath=c["below_ath"], weekly_structure=c["weekly_structure"],
                daily_structure=c["daily_structure"], targets=" ; ".join(f"{fmt(t['price'])} {t['what']} ({t['dist_pct']}%)" for t in c["targets"]),
                status=out.get("status", ""), best_pct=out.get("best", ""), hit10=out.get("hit10") or "", hit20=out.get("hit20") or "",
                closed_day=out.get("day") or "", source=source, logged=logged)


def write_md(J, details, B=None):
    lines = ["# Setup journal", ""]
    if B is not None:
        lines += ["## Today's bias", "", "```", setuplib.bias_text(B), "```", ""]
    lines += [
             "Every approved setup signal since Sep 1, 2026, newest first, with its context and what happened next "
             "(+10% / +20% in the trade's direction before a daily close beyond the stop, 120 days). "
             "`backfill` rows were found afterwards from history; `live` rows were alerted on the day. Research, not financial advice.", "",
             "| Logged | Setup | Side | Grade | Verdict | Entry day | Entry | Stop | Status | Best |", "|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in J.sort_values(["setup_day", "setup"], ascending=False).iterrows():
        lines.append(f"| {r.source} | {r.setup} {r['name']} | {r.side} | {r.grade or '-'} | {r.verdict} | {r.entry_day or '(watching)'} | "
                     f"{r.entry or '-'} | {r.stop or '-'} | {r.status} | {r.best_pct} |")
    lines += ["", "## Details", ""]
    for k in sorted(details, key=lambda k: k.split("|")[1], reverse=True):
        lines += ["```", details[k], "```", ""]
    (JDIR / "SETUPS.md").write_text("\n".join(lines))


def process(d, days, source, send=None, since="2026-09-01"):
    """d: closed daily candles. days: candle dates to alert on (normally the last closed day).
    Logs every signal with a setup or entry day on/after `since`; alerts only for `days`."""
    JDIR.mkdir(exist_ok=True)
    M, S = setuplib.all_signals(d)
    p = JDIR / "setups.csv"
    J = pd.read_csv(p, dtype=str).fillna("") if p.exists() else pd.DataFrame(columns=COLS)
    today = M.dates[-1]
    keep, details, msgs = [], {}, []
    live_keys = set()
    for s in S:
        day = s["entry_day"] or s["setup_day"]
        if day < since:
            continue
        if s["pending"] and s["setup_day"] < M.dates[max(0, M.n - 1 - setuplib.EPISODE)]:
            continue
        k = key(s)
        out = setuplib.outcome(M, s)
        prev = J[J.key == k]
        src = prev.source.iloc[0] if len(prev) else (source if day in days else "backfill")
        logged = prev.logged.iloc[0] if len(prev) else today
        keep.append(row(s, out, src, logged))
        live_keys.add(k)
        txt = message(s, out)
        details[k] = f"{k.split('|')[0]} | {s['setup_day']}\n" + txt + (f"\nOutcome so far: {out.get('status')}, best {out.get('best')}%" if not s["pending"] else "")
        if day in days and not len(prev):
            msgs.append(txt)
    # watches that were confirmed or dropped stay in the file as history
    old = J[~J.key.isin(live_keys)].copy()
    if len(old):
        old.loc[old.verdict == "watching", "verdict"] = "watch ended"
    N = pd.concat([old, pd.DataFrame(keep, columns=COLS)], ignore_index=True).sort_values(["setup_day", "setup"])
    N.to_csv(p, index=False)
    B = setuplib.bias(M)
    bp = JDIR / "bias_log.csv"
    BL = pd.read_csv(bp, dtype=str).fillna("") if bp.exists() else pd.DataFrame(columns=["date", "close", "bias", "up_first_2011_18", "up_first_2019_26", "phase", "vs_weekly_ema200"])
    prev_bias = BL.bias.iloc[-1] if len(BL) else None
    if B["date"] not in set(BL.date):
        BL = pd.concat([BL, pd.DataFrame([dict(date=B["date"], close=f"{B['close']:.2f}", bias=B["label"], up_first_2011_18=B["up_first"][0],
                                                up_first_2019_26=B["up_first"][1], phase="bull" if M.bull_phase[-1] else "bear",
                                                vs_weekly_ema200="below" if M.C[-1] < M.we200[-1] else "above")]).astype(str)], ignore_index=True)
        BL.to_csv(bp, index=False)
        if B["date"] in days and (prev_bias != B["label"] or pd.Timestamp(B["date"]).weekday() == 6):
            msgs.insert(0, ("BIAS CHANGED\n" if prev_bias and prev_bias != B["label"] else "") + setuplib.bias_text(B))
    # context alerts (not trades)
    cp = JDIR / "context.csv"
    CX = pd.read_csv(cp, dtype=str).fillna("") if cp.exists() else pd.DataFrame(columns=["day", "kind", "close", "note"])
    for t in setuplib.trend_resume(M):
        if t["day"] < since or t["day"] in set(CX.day):
            continue
        note = (f"Bull market (bull phase, above the weekly EMA200): pullback of {t['pullback']}% from the 60-day high {t['hi60']:,.0f} "
                f"is over - daily structure turned up. Base low {t['base_low']:,.0f}.")
        CX = pd.concat([CX, pd.DataFrame([dict(day=t["day"], kind="trend resumes", close=f"{t['close']:.2f}", note=note)])], ignore_index=True)
        if t["day"] in days:
            msgs.append(f"[CONTEXT {t['day']}] Bull-market trend resumes (NOT a trade signal)\n{note}\n"
                        "Tested: no edge over simply being long in a bull market (random longs win about as often), so it is context, not a setup. "
                        "Research, not financial advice.")
    CX.to_csv(cp, index=False)
    write_md(N, details, B)
    if send:
        for m in msgs:
            send(m)
    return msgs, N
