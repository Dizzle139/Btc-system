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
import tracker

ROOT = Path(__file__).resolve().parent.parent
JDIR = ROOT / "journal"
COLS = ["key", "setup", "name", "side", "grade", "verdict", "verdict_live", "trend", "setup_day", "entry_day", "entry", "stop", "stop_pct",
        "zone", "phase", "below_ath", "weekly_structure", "daily_structure", "targets", "status", "best_pct", "hit10", "hit20",
        "closed_day", "source", "logged"]
RECORD = {  # tested record, research/moves strict_test.py / confirm_test.py / trend_test.py (+10% before the stop)
    "DP": "watch list (upmove_rules.py): 89% vs 78% random (9 trades, 2011-18), 81% vs 74% (16 trades, 2019-26); not proven, logged only",
    "TH": "tested (long_edge.py): 10/10 (2011-18) and 14/16 (2019-26) vs matched random 71%/65%; threshold picked after a grid (pre-set 2x version 80%/74%), so forward proof needed",
    "S1": "tested: 5/5 since 2019 (random in the same phase 52%); no signals before 2019, so forward proof needed",
    "S2": "tested: 2/2 (2011-18) and 4/5 (2019-26); too few to judge",
    "S4": "tested: 12/12 (2011-18, random 72%) but 3/6 since 2019 (random 57%); mixed. v4 filter = bias only: 8 of 9 won (LESS PROVEN: few trades)",
    "S5": "tested: 2/2 and 2/5; too few to judge",
    "S6": "tested: 65% (2011-18) and 53% (2019-26) vs matched random 45%/45%; grade A 9/9 and 10/11",
    "WR": "candidate: 89% (9) and 81% (16) vs matched random 75%/71%; not independent proof",
    "BD": "tested through the filter: 80% (15) and 100% (12) vs matched random 54%/77% in the bear phase; bull-phase BD won 5 of 12 (LESS PROVEN: the bear-phase rule rests on 2019-26 only)",
}
TREND_RECORD = ("all setups (2011-18 / 2019-26): kept by the trend + bias rule 82% / 74%; also with the bias 94% / 87%; "
                "skipped by the rule 72% / 41%")


TIER = {"DP": "LOG ONLY", "TH": "SECONDARY", "S6": "CORE", "BD": "CORE", "S1": "SECONDARY", "WR": "SECONDARY", "S4": "SECONDARY", "S2": "LOG ONLY", "S5": "LOG ONLY"}
TIER_TEXT = {"CORE": "CORE signal (proven in both halves of history)",
             "SECONDARY": "SECONDARY signal - LESS PROVEN (good record, thinner evidence)",
             "LOG ONLY": "LOG ONLY - no alert (too rare or repeats S6)"}
_RANK = {"CORE": 0, "SECONDARY": 1, "LOG ONLY": 2}


def mark_duplicates(S):
    """v6 (user 2026-12-06): one trade per day per direction. When several setups confirm on the same day in the same
    direction, the best one is the trade (a valid verdict first, then tier, then with the bias); the others are marked
    dup_of and are neither alerted nor counted."""
    groups = {}
    for s in S:
        s.pop("dup_of", None)
        if s["entry_i"] is not None:
            groups.setdefault((s["entry_day"], s["side"]), []).append(s)
    for g in groups.values():
        if len(g) < 2:
            continue
        g.sort(key=lambda s: (not verdict(s).startswith("VALID"), _RANK[TIER[s["setup"]]], not s["ctx"]["bias_with"], s["setup"]))
        for s in g[1:]:
            s["dup_of"] = g[0]["setup"]
    return S


def verdict(s):
    v = _verdict(s)
    if v.startswith("VALID") and TIER.get(s["setup"]) == "LOG ONLY":
        return "LOG ONLY (would be valid; this setup is logged without alerts)"
    return v


def zone_bounds(s):
    import re
    m = re.search(r"([\d,]+)-([\d,]+)", s.get("zone") or "")
    return (float(m.group(1).replace(",", "")), float(m.group(2).replace(",", ""))) if m else None


def _verdict(s):
    """Step 15 (option C): skip if against the trend (phase + weekly structure) OR against the bias (phase + weekly EMA200).
    Tested: kept signals 82% / 74% (2011-18 / 2019-26); kept AND with the bias 94% / 87%."""
    c = s["ctx"]
    if s.get("dup_of"):
        return f"DUPLICATE (same day as {s['dup_of']}; counted once)"
    zb = zone_bounds(s)
    if s["setup"] in ("S6", "WR") and zb and (zb[1] - zb[0]) / zb[1] < 0.005:      # v7 Q1 (qc_audit.py)
        return "NO TRADE (zone thinner than 0.5% - not a real zone)"
    if s["setup"] == "S6" and s["grade"] == "no trade":
        return "NO TRADE (grade: neither bear phase nor 1.5x volume)"
    if c["trend_score"] == 0 and s["setup"] != "S4":     # v4: S4 (cycle bottoms) is judged by the bias only
        return "NO TRADE (against the trend)"
    if s["setup"] == "BD" and c["phase"] != "bear":     # v4: breakdown shorts only in the bear phase
        return "NO TRADE (BD only in the bear phase)"
    if c["stop_pct"] is not None and c["stop_pct"] > setuplib.STOP_CAP:
        return f"NO TRADE (stop {c['stop_pct']}% away, cap {setuplib.STOP_CAP:.0f}%)"
    if c["bias_against"]:
        return f"NO TRADE (against the bias: {c['bias']})"
    if s["side"] < 0 and c.get("leaning_up"):     # v10 (user 2026-12-07): shorts in a LEANING UP market won 67% in both halves, -5.4%/trade
        return "NO TRADE (short in a leaning-up market: bear phase but below the weekly EMA200)"
    if c["bias_with"]:
        return "VALID SETUP - with the bias (strongest group: 94% / 87% tested)"
    return "VALID SETUP" + (" - with the trend" if c["trend_score"] == 2 else " - mixed trend" if c["trend_score"] == 1 else " - against the trend, allowed: S4 is judged by the bias only")


def key(s):
    return f"{s['setup']}|{s['setup_day']}|{s['zone']}|{'pending' if s['pending'] else s['entry_day']}"


def fmt(x):
    return f"{x:,.0f}" if x >= 100 else f"{x:,.2f}"


RECORD10 = {  # v10 record, research/moves/stress_v10.py (2011-2026, +10% before the stop) vs matched random entries
    "BD": "21 trades, 95% won (random 79%)", "TH": "26 trades, 92% won (random 68%)", "S4": "12 trades, 92% won (random 70%)",
    "WR": "19 trades, 89% won (random 78%)", "S6": "10 trades, 89% won (random 74%)", "S1": "5 trades, 100% won (random 51%)"}


def short_message(s, out):
    """Phone-first Telegram alert (user 2026-12-08, option C). The full text stays in journal/SETUPS.md."""
    c = s["ctx"]
    side = "LONG" if s["side"] > 0 else "SHORT"
    tier = {"CORE": "core setup", "SECONDARY": "less proven setup"}.get(TIER[s["setup"]], "logged setup")
    if s["pending"]:
        return "\n".join([f"[WATCH] possible {s['setup']} {side} - {s['name']} ({tier})",
                          f"Price reached the {s['zone']} on {s['setup_day']}.",
                          f"Becomes a trade only on a daily {'CHoCH or BOS' if s['setup'] in ('S6', 'WR') else 'CHoCH'} {'up' if s['side'] > 0 else 'down'} within 15 days"
                          + (f", with no daily close {'below' if s['side'] > 0 else 'above'} {fmt(s['stop'])}." if s["stop"] else "."),
                          f"Bias: {c['bias'].split(' - ')[0].split(' (')[0]} - Trend: {c['trend'].split(' (')[0]}",
                          "No action yet. Research, not financial advice."])
    p = setuplib.plan(s)
    L = [f"[TRADE] {side} BTC - {s['setup']} {s['name']} ({tier})" + (f", grade {s['grade']}" if s["grade"] else ""),
         f"Entry: {fmt(s['entry'])} (daily close {s['entry_day']})",
         f"Stop: a daily close {'below' if s['side'] > 0 else 'above'} {fmt(s['stop'])} ({c['stop_pct']}% away); safety stop order {fmt(p['safety'])}",
         f"Size: {int(p['size'] * 100)}% of a normal position",
         f"Take half at {fmt(p['tp1'])} (+10%), then move the stop to the entry",
         f"Rest at {fmt(p['tp2'])} (3x the stop distance)"]
    if s["zone"]:
        L.append(f"Why: {s['zone']}")
    L.append(f"Bias: {c['bias'].split(' - ')[0].split(' (')[0]}" + (" (with it)" if c["bias_with"] else "") + f" - Trend: {c['trend'].split(' (')[0]}")
    if s["setup"] in RECORD10:
        L.append(f"Record: {s['setup']} {RECORD10[s['setup']]}")
    zb = zone_bounds(s)
    if zb and s["setup"] in ("S6", "WR"):
        dist = (zb[0] / s["entry"] - 1) * 100 if s["side"] < 0 else (s["entry"] / zb[1] - 1) * 100
        if dist > 8:
            L.append(f"Caution: entry is {dist:.1f}% from the zone (chasing): 80% won in testing vs 90% near the zone.")
    L.append("Tracking this trade: you will get an update at +10%, at the 3x target, or if the stop closes. Research, not financial advice.")
    return "\n".join(L)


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
                  f"Stop: a daily close {'below' if s['side'] > 0 else 'above'} {fmt(s['stop'])} ({c['stop_pct']}% away). Safety stop order (fills on any wick): {fmt(setuplib.plan(s)['safety'])}",
                  f"Size: {int(setuplib.plan(s)['size'] * 100)}% of a normal position (wide stops get smaller size so every trade risks about the same)",
                  "Plan (split exit): take half at {tp1}, the other half at {tp2} (3x the stop distance); once the first half is taken, move the stop to the entry.".format(
                      tp1=fmt(setuplib.plan(s)["tp1"]), tp2=fmt(setuplib.plan(s)["tp2"]))]
        if s["zone"]:
            lines.append(f"Zone: {s['zone']}")
        if s["setup"] == "TH" and s["entry_day"] >= (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=3)).strftime("%Y-%m-%d") and not s.get("_no_xvol"):
            try:                                   # live alerts only; info line, never changes the verdict
                import re, xvol
                m = re.search(r"on ([\d.]+)x volume", s["zone"] or "")
                xl = xvol.line(s["entry_day"], float(m.group(1)) if m else None)
                if xl: lines.append(xl)
            except Exception:
                pass
    zb = zone_bounds(s)
    if zb and not s["pending"] and s["setup"] in ("S6", "WR"):
        dist = (zb[0] / s["entry"] - 1) * 100 if s["side"] < 0 else (s["entry"] / zb[1] - 1) * 100
        if dist > 8:
            lines.append(f"CAUTION: entry is {dist:.1f}% away from the zone (chasing). Such trades won 80% in testing vs 90% for entries near the zone.")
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
              f"Tier: {TIER_TEXT[TIER[s['setup']]]}",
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


VERSIONS = [  # version log (research/moves/system_score.py; whole history 2011-2026)
    ("v1", "2026-11-29", "S1, S2, S4, S5, S6, WR + trend/bias filter", 26, 88, 11, 5.0, 2.0),
    ("v2", "2026-11-29", "+ BD breakdown short", 31, 83, 14, 7.9, 3.5),
    ("v3", "2026-11-29", "+ 25% stop cap, split exit (half at +10%, rest at 3R, stop to entry)", 27, 83, 12, 7.1, 3.2),
    ("v3+", "2026-12-02", "+ bull-market trend-resume context alert (not a trade)", 27, 83, 12, 7.1, 3.2),
    ("v4", "2026-12-03", "S4 filter = bias only; BD only in the bear phase", 28, 88, 12, 6.7, 3.2),
    ("v5", "2026-12-07", "bias steps aside when today has no precedent (no-precedent guard)", 28, 88, 13, 6.8, 2.1),
    ("v6", "2026-12-07", "tiers (S2, S5 log only); one trade per day per direction (48 duplicates merged)", 28, 87, 12, 5.1, 1.2),
    ("v7", "2026-12-07", "QC: no halving phase before Nov 2012; zones under 0.5% not traded; chasing warning; all results measured from the signal close", 25, 90, 11, 4.4, 1.1),
    ("v8", "2026-12-07", "stops: daily close beyond the level + a real safety stop order 8% beyond (accuracy 90%, worst loss -38.6% vs -42.5%)", 25, 90, 11, 4.4, 1.1),
    ("v9", "2026-12-07", "stop cap 25% -> 30% + risk-based size (10% / stop distance, max 1x)", 26, 90, 11, 4.7, 1.1),
    ("v10", "2026-12-07", "no shorts in a leaning-up market; + TH volume-thrust long (SECONDARY)", 32, 92, 15, 6.1, 1.2),
]
GO_LIVE = "2026-12-03"   # v4 live: forward record starts here


def scoreboard(M, S, J):
    """Reference metric: spotted / passed / won / failed, whole history (as tested: next-day open, +10% before the stop)
    and live since GO_LIVE (journal rows, split-exit outcome). Written to journal/SCOREBOARD.md and scoreboard.csv."""
    import contextlib, io, sys
    sys.path.insert(0, str(ROOT / "research" / "moves"))
    import system_score
    with contextlib.redirect_stdout(io.StringIO()):
        sc = system_score.score(M, S)
    sig = [s for s in S if s["entry_i"] is not None and s.get("_hit") is not None and not s.get("dup_of")]
    def counts(x):
        k = [s for s in x if s["_keep"]]; sk = [s for s in x if not s["_keep"]]; hg = [s for s in k if s["ctx"]["bias_with"]]
        return dict(spotted=len(x), passed=len(k), won=sum(s["_hit"] for s in k), failed=len(k) - sum(s["_hit"] for s in k),
                    filtered=len(sk), filtered_would_win=sum(s["_hit"] for s in sk), high_grade=len(hg), high_grade_won=sum(s["_hit"] for s in hg))
    allc = counts(sig)
    per = {k: counts([s for s in sig if s["setup"] == k]) for k in setuplib.SETUPS}
    live = J[(J.entry_day >= GO_LIVE) & (J.entry_day != "")].copy()
    if "verdict_live" not in live:
        live["verdict_live"] = live.verdict
    live["verdict_live"] = live.verdict_live.fillna("").where(live.verdict_live.fillna("") != "", live.verdict)
    lp = live[live.verdict_live.str.startswith("VALID")]
    won = lp.status.str.startswith("WON")
    failed = lp.status.str.startswith("FAILED") | (lp.status.str.startswith("time out") & ~lp.status.str.contains("10% taken"))
    res = int(won.sum()), int(failed.sum())
    missed = live[~live.verdict_live.str.startswith("VALID") & live.status.str.startswith("WON")]
    lines = ["# Scoreboard", "", f"_Updated {M.dates[-1]}. Reference metric for our progress. A trade WINS if it reaches +10% before a daily close beyond the stop._", "",
             f"## Live (since v4 went live, {GO_LIVE})", "", "| Spotted | Passed (traded) | Won | Failed | Open | Filtered out |", "|---|---|---|---|---|---|",
             f"| {len(live)} | {len(lp)} | {int(res[0])} | {int(res[1])} | {len(lp) - int(res[0]) - int(res[1])} | {len(live) - len(lp)} |", "",
             "Verdicts are frozen as they were on the day; later rule changes do not rewrite this record.",
             (f"Filtered out on the day but would have won: {len(missed)} (" + ", ".join(f"{r.setup} {r.entry_day}" for r in missed.itertuples()) + ")") if len(missed) else "", "",
             "## Whole history 2011-2026 (current rules, as tested)", "",
             f"**System Score {sc['all']['score']}** (accuracy {sc['all']['accuracy']}%, capture {sc['all']['capture']}% = {sc['all']['caught']} of {sc['all']['moves']} moves of 10%+, filter {sc['all']['filter']}%). "
             f"Trades {sc['all']['trades_per_year']} a year; high grade {sc['all']['high_grade_per_year']} a year at {sc['all']['high_grade_acc']}%.", "",
             "| | Spotted | Passed | Won | Failed | Win rate | Filtered out | ...would have won | High grade | ...won |", "|---|---|---|---|---|---|---|---|---|---|"]
    for name, c in [("ALL", allc)] + list(per.items()):
        wr = f"{round(100 * c['won'] / c['passed'])}%" if c["passed"] else "-"
        lines.append(f"| {name} | {c['spotted']} | {c['passed']} | {c['won']} | {c['failed']} | {wr} | {c['filtered']} | {c['filtered_would_win']} | {c['high_grade']} | {c['high_grade_won']} |")
    lines += ["", "## Version log", "", "| Version | Date | Change | Score | Accuracy | Capture | Trades/yr | High grade/yr |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {v} | {dt} | {ch} | {s_} | {a}% | {cp}% | {t} | {h} |" for v, dt, ch, s_, a, cp, t, h in VERSIONS]
    (JDIR / "SCOREBOARD.md").write_text("\n".join(lines))
    row = dict(date=M.dates[-1], score=sc["all"]["score"], accuracy=sc["all"]["accuracy"], capture=sc["all"]["capture"], filter=sc["all"]["filter"],
               **{f"all_{k}": v for k, v in allc.items()}, live_spotted=len(live), live_passed=len(lp), live_won=int(res[0]), live_failed=int(res[1]))
    p = JDIR / "scoreboard.csv"
    old = pd.read_csv(p) if p.exists() else pd.DataFrame()
    old = old[old.date != row["date"]] if len(old) else old
    pd.concat([old, pd.DataFrame([row])], ignore_index=True).to_csv(p, index=False)
    return sc, allc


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


def watch_worth_sending(s, J):
    """A WATCH (zone reached, waiting for confirmation) is sent only if the trade could pass the filter once confirmed
    (not against the trend, the bias or a leaning-up market; stop within the cap) and only the first time for that zone."""
    c = s["ctx"]
    if c["trend_score"] == 0 and s["setup"] != "S4": return False
    if c["bias_against"]: return False
    if s["side"] < 0 and c.get("leaning_up"): return False
    if c["stop_pct"] is not None and c["stop_pct"] > setuplib.STOP_CAP: return False
    f = JDIR / "watch_sent.csv"
    return f"{s['setup']}|{s['zone']}" not in (set(f.read_text().splitlines()) if f.exists() else set())


def process(d, days, source, send=None, since="2026-09-01"):
    """d: closed daily candles. days: candle dates to alert on (normally the last closed day).
    Logs every signal with a setup or entry day on/after `since`; alerts only for `days`."""
    JDIR.mkdir(exist_ok=True)
    M, S = setuplib.all_signals(d)
    mark_duplicates(S)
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
        r_ = row(s, out, src, logged)
        # what the system said on the day is frozen (later rule changes do not rewrite the live record)
        r_["verdict_live"] = (prev.verdict_live.iloc[0] if len(prev) and "verdict_live" in prev and prev.verdict_live.iloc[0] else r_["verdict"])
        keep.append(r_)
        live_keys.add(k)
        txt = message(s, out)
        details[k] = f"{k.split('|')[0]} | {s['setup_day']}\n" + txt + (f"\nOutcome so far: {out.get('status')}, best {out.get('best')}%" if not s["pending"] else "")
        if day in days and not len(prev) and TIER[s["setup"]] != "LOG ONLY" and not s.get("dup_of"):
            if not s["pending"] and not verdict(s).startswith("VALID"):     # option C: blocked signals go to the journal and the Sunday summary only
                continue
            if s["pending"]:
                if not watch_worth_sending(s, J):     # user 2026-12-08: watches only if the trade could pass, once per zone
                    continue
                with open(JDIR / "watch_sent.csv", "a") as f_:
                    f_.write(f"{s['setup']}|{s['zone']}\n")
            tg = short_message(s, out)
            if s["setup"] == "TH" and not s["pending"]:
                xl = [l for l in txt.splitlines() if l.startswith("Market-wide volume")]
                if xl:
                    tg = tg.replace("\nBias:", "\n" + xl[0].replace(" (info only)", "") + "\nBias:", 1)
            msgs.append(tg)
            if not s["pending"] and source == "live":
                tracker.open_trade(s, today)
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
        base = lambda x: x.split(" - ")[0].split(" (")[0]
        if B["date"] in days and prev_bias and base(prev_bias) != base(B["label"]):      # option C: real changes only (not the no-precedent note); Sunday is in the weekly summary
            msgs.insert(0, f"[BIAS CHANGED] {base(prev_bias)} -> {base(B['label'])} (close {B['close']:,.0f})\n"
                           f"Up 10% before down 10% in this setting: {B['up_first'][0]}% (2011-18) / {B['up_first'][1]}% (2019-26).\n"
                           + "\n".join(f"- {x}" for x in B["why"][:3])
                           + ("\nNo precedent for today's distance from the high, so the bias does not block or upgrade trades." if "NO PRECEDENT" in B["label"] else "")
                           + "\nResearch, not financial advice.")
    # context alerts (not trades)
    cp = JDIR / "context.csv"
    CX = pd.read_csv(cp, dtype=str).fillna("") if cp.exists() else pd.DataFrame(columns=["day", "kind", "close", "note"])
    for t in setuplib.trend_resume(M):
        if t["day"] < since or t["day"] in set(CX.day):
            continue
        note = (f"Bull market (bull phase, above the weekly EMA200): pullback of {t['pullback']}% from the 60-day high {t['hi60']:,.0f} "
                f"is over - daily structure turned up. Base low {t['base_low']:,.0f}.")
        CX = pd.concat([CX, pd.DataFrame([dict(day=t["day"], kind="trend resumes", close=f"{t['close']:.2f}", note=note)])], ignore_index=True)
        if False and t["day"] in days:     # option C (2026-12-08): context notes stay in journal/context.csv
            msgs.append(f"[CONTEXT {t['day']}] Bull-market trend resumes (NOT a trade signal)\n{note}\n"
                        "Tested: no edge over simply being long in a bull market (random longs win about as often), so it is context, not a setup. "
                        "Research, not financial advice.")
    CX.to_csv(cp, index=False)
    write_md(N, details, B)
    try:
        scoreboard(M, S, N)
    except Exception as ex:          # the scoreboard must never stop the alerts
        print("scoreboard failed:", ex)
    if send:
        for m in msgs:
            send(m)
        if source == "live":
            msgs += tracker.updates(M, send)
            if pd.Timestamp(today).weekday() == 6 and today in days:
                wsum = tracker.weekly_summary(M, B, N)
                send(wsum)
                msgs.append(wsum)
    return msgs, N
