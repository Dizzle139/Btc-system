"""Easy-to-read Telegram layouts (user 2026-12-08): bold labels, short lines, blank lines between blocks, one idea per
line, details in italics. Uses Telegram HTML (the sender falls back to plain text if Telegram cannot read it)."""
from html import escape as esc


def n(x):
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}"


NAMES = {"TH": "Volume Thrust", "S6": "Zone Rejection", "BD": "Breakdown", "WR": "Weekly Zone Retest", "S4": "Sweep & Reclaim",
         "S1": "Trend Pullback", "DP": "Deep Pullback"}


def trade(setup, side, entry, stop, stop_pct, safety, tp1, tp2, size, record=None, why=None, grade=None,
          less_proven=False, market_vol=None, chasing=None):
    up = side > 0
    head = f"{'🟢' if up else '🔴'} <b>{'LONG' if up else 'SHORT'} BTC</b>  ·  {NAMES.get(setup, setup)}" + (f"  ·  grade {grade}" if grade else "")
    L = [head, "",
         f"<b>Entry</b>  {n(entry)}",
         f"<b>Stop</b>  {n(stop)}  <i>(daily close {'below' if up else 'above'}, {stop_pct:.0f}% away)</i>", "",
         f"<b>Target 1</b>  {n(tp1)}  → take half",
         f"<b>Target 2</b>  {n(tp2)}  → close the rest", "",
         f"<b>Size</b>  {int(size * 100)}%" + (f"  ·  <b>Record</b>  {record}" if record else "")]
    notes = []
    if why:
        notes.append(esc(why))
    if market_vol:
        notes.append(esc(market_vol))
    if chasing:
        notes.append(f"⚠️ {esc(chasing)}")
    notes.append(f"Safety order {n(safety)}  ·  after target 1, stop moves to entry")
    if less_proven:
        notes.append("Less proven setup")
    L += [""] + [f"<i>{x}</i>" for x in notes]
    return "\n".join(L)


def watch(setup, side, zone, stop=None):
    up = side > 0
    L = [f"👀 <b>WATCH</b>  ·  possible {'long' if up else 'short'}  ·  {NAMES.get(setup, setup)}", "",
         f"Price reached the zone <b>{esc(zone)}</b>.",
         f"<i>Becomes a trade only if the daily trend turns {'up' if up else 'down'} within 15 days"
         + (f" (no close {'below' if up else 'above'} {n(stop)})" if stop else "") + ". No action yet.</i>"]
    return "\n".join(L)


def tp1(setup, side, tp1_px, entry, now_pct):
    return "\n".join([f"✅ <b>{NAMES.get(setup, setup)} {side.lower()}  ·  Target 1 hit</b>", "",
                      f"Take half at <b>{n(tp1_px)}</b>",
                      f"Move the stop to <b>{n(entry)}</b> (entry)", "",
                      f"<i>Now {now_pct:+.1f}%</i>"])


def closed(setup, side, kind, ret, extra=None):
    icon, what = {"3R": ("🏁", "Target 2 hit"), "runner": ("🏁", "rest stopped at entry"), "stop": ("🛑", "Stop hit"),
                  "safety": ("🛑", "Safety order hit"), "time": ("⏱", "120-day limit")}[kind]
    L = [f"{icon} <b>{NAMES.get(setup, setup)} {side.lower()}  ·  {what}</b>", "",
         f"Trade closed  ·  <b>{ret:+.1f}%</b>"]
    if extra:
        L += ["", f"<i>{esc(extra)}</i>"]
    return "\n".join(L)


def bias(old, new, up1, up2, no_precedent=False):
    L = [f"🔄 <b>Bias changed</b>  ·  {old.title()} → <b>{new.title()}</b>", "",
         f"<i>In this setting price rose 10% before falling 10% {up1}% / {up2}% of the time.</i>"]
    if no_precedent:
        L.append("<i>No precedent today, so it does not block or upgrade trades.</i>")
    return "\n".join(L)


def turn(side, move, signs, past_pct):
    return "\n".join([f"🔔 <b>TURN WATCH</b>  ·  possible {side.lower()}", "",
                      f"{move}  ·  {signs} of 4 signs",
                      f"<i>{past_pct}% of past alerts saw a 10% {'bounce' if side == 'BOTTOM' else 'pullback'}. Not a trade.</i>"])


def weekly(day_label, close, bias_label, phase, open_lines, closed_lines, record, week_line=None):
    L = [f"📊 <b>Weekly  ·  {day_label}</b>", "",
         f"BTC <b>{n(close)}</b>  ·  Bias <b>{bias_label}</b>  ·  {phase} phase", "", "<b>Open trades</b>"]
    L += open_lines or ["None"]
    if closed_lines:
        L += ["", "<b>Closed this week</b>"] + closed_lines
    L += ["", f"<b>Live record</b>  {record}"]
    if week_line:
        L += ["", f"<i>{week_line}</i>"]
    L += ["", "<i>Quiet weeks are normal. Research, not financial advice.</i>"]
    return "\n".join(L)
