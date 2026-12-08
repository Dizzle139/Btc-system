"""
Setup watch: the approved setups (research/moves steps 9-13), detected from closed daily candles only, with a
context block for every signal. One set of definitions for history, testing and the live bot.

Input: closed daily Bitstamp candles (time = candle open, UTC). Every value for day i uses only data known at that
day's close. Weekly values = last CLOSED weekly candle (W-MON weeks).

  S1  Bull pullback (long)        approved; forward-test only (no signals before 2019)
  S2  Bear rally short            approved; too few signals to judge
  S4  Sweep & reclaim (long)      approved; mixed (strong 2011-18, weak since 2019)
  S5  Cycle top (short)           approved; too few signals to judge
  S6  FVG/OB retest short         approved; beat matched random in both halves. Grade A/B/none
  WR  Weekly zone repeat retest (long)  candidate; forward-test only

Context (every signal): halving phase, distance from the all-time high, weekly and daily structure (state and last
BOS/CHoCH), trend verdict for the trade, where price is likely to go (nearest opposing zones and swing levels in the
trade's direction, distance and room in multiples of the stop distance), and the stop.
"""
import numpy as np
import pandas as pd

from zones import find_fvgs, find_obs, dedupe
from structure import trend_state, map_state
import turnlib

D1, W1 = pd.Timedelta(days=1), pd.Timedelta(days=7)
EPISODE = 15
ZONE_X = 2.0          # displacement filter for FVG/OB zones
VOL_X = 1.5           # S6 grade: confirmation-day volume vs its 20-day average
PHASE = (548, 913)    # bear window on the halving clock, days after the halving
EMA_LONG = 200        # weekly EMA used for the bias
CLOCK_START = None    # before the first halving (2012-11-28) the clock has no phase; set "2009-01-03" to start it at launch
STOP_ON = "close"     # "close": a daily close beyond the stop ends the trade; "wick": any touch does (a real stop order)
NAMES = {"S1": "Bull pullback", "S2": "Bear rally into resistance", "S4": "Sweep & reclaim", "S5": "Cycle top",
         "S6": "FVG/OB retest short", "WR": "Weekly zone repeat retest", "BD": "Breakdown short"}
NAMES["TH"] = "Volume thrust"
NAMES["DP"] = "Deep pullback long"
STATUS = {"DP": "LOG ONLY (watch list, 2026-12-07): no alerts, logged to collect live evidence", "TH": "approved 2026-12-07 as SECONDARY (forward test)", "S1": "approved, forward-test only", "S2": "approved, too few signals so far", "S4": "approved, mixed results",
          "S5": "approved, too few signals so far", "S6": "approved, tested in both halves", "WR": "candidate, forward-test only",
          "BD": "approved 2026-11-29, passes both halves only through the trend + bias filter"}


class Market:
    """All arrays the setups need, built once from closed daily candles."""

    def __init__(self, d):
        d = d.reset_index(drop=True)
        self.d = d
        self.n = n = len(d)
        self.O, self.H, self.L, self.C, self.V = (d[k].values.astype(float) for k in ("open", "high", "low", "close", "volume"))
        self.dates = np.asarray(d.time.dt.tz_convert(None).dt.strftime("%Y-%m-%d"), dtype=object)
        self.pos = {x: k for k, x in enumerate(self.dates)}
        self.X = turnlib.compute(d)
        W = turnlib.weekly(d)
        W["e50"] = W.close.ewm(span=50, adjust=False).mean()
        W["e200"] = W.close.ewm(span=200, adjust=False).mean()
        W["elong"] = W.close.ewm(span=EMA_LONG, adjust=False).mean()
        self.W = W
        wk = np.searchsorted((W.time + W1).values, (d.time + D1).values, side="right") - 1
        self.we50 = np.where(wk >= 0, W.e50.values[np.clip(wk, 0, None)], np.nan)
        self.we200 = np.where(wk >= 0, W.e200.values[np.clip(wk, 0, None)], np.nan)
        self.welong = np.where(wk >= 0, W.elong.values[np.clip(wk, 0, None)], np.nan)
        self.st_d, self.sw_d, self.ev_d = trend_state(d, 2)
        st_w, self.sw_w, self.ev_w = trend_state(W, 2)
        self.st_w = map_state(d, W, st_w, W1)
        self.ev = {k: {s: np.array(sorted(e["idx"] for e in self.ev_d if (k == "any" or e["kind"] == k) and e["dir"] == ("up" if s > 0 else "down")), dtype=int)
                       for s in (1, -1)} for k in ("CHoCH", "BOS", "any")}
        C = self.C
        self.hc = self.X.days_since_halving.values.astype(float)
        if CLOCK_START:
            launch = (d.time.dt.tz_convert(None) - pd.Timestamp(CLOCK_START)).dt.days.values.astype(float)
            self.hc = np.where(np.isnan(self.hc), launch, self.hc)
        self.below_ath = self.X.below_ath_pct.values
        self.bull_phase = (self.hc < PHASE[0]) | (self.hc >= PHASE[1])
        self.bear_phase = (self.hc >= PHASE[0]) & (self.hc < PHASE[1])
        self.hi60 = pd.Series(C).rolling(60).max().values
        self.lo60 = pd.Series(C).rolling(60).min().values
        self.hi20 = pd.Series(C).rolling(20).max().values
        self.va20 = pd.Series(self.V).rolling(20).mean().values        # includes the day itself (as tested, step 12)
        m, worst = C[0], 1.0
        self.dd_since_ath = np.zeros(n)
        for i in range(n):
            if C[i] >= m:
                m, worst = C[i], 1.0
            worst = min(worst, C[i] / m)
            self.dd_since_ath[i] = 1 - worst
        self.Zw = turnlib.zone_arrays(d, W)                            # weekly zones, weekly invalidation (S1/S2 stops)
        self.topen = d.time.dt.tz_convert(None).values
        self.ZT = {"W": self._zone_table("W"), "D": self._zone_table("D")}

    # zones as (side, bottom, top, first usable day, first day gone, kind, timeframe)
    def _zone_table(self, tf):
        d, W, n = self.d, self.W, self.n
        fr = d if tf == "D" else W
        dday = d.time.dt.tz_convert(None).dt.normalize().values
        zs = dedupe(find_fvgs(fr, ZONE_X) + find_obs(fr, ZONE_X))
        rows = []
        for z in zs:
            k = z["known_idx"]
            if tf == "D":
                kd = k
            else:
                kd = int(np.searchsorted(dday, (W.time[k] + W1).tz_convert(None).normalize().to_datetime64()))
            inv = n + 1                       # n + 1 = never broken (fix 2026-12-08: with inv = n the live bot treated every unbroken zone as broken today, so BD fired falsely)
            for j in range(k + 1, len(fr)):
                if (z["side"] == "bull" and fr.close[j] < z["bottom"]) or (z["side"] == "bear" and fr.close[j] > z["top"]):
                    inv = j + 1 if tf == "D" else int(np.searchsorted(dday, (W.time[j] + W1).tz_convert(None).normalize().to_datetime64()))
                    break
            rows.append((1 if z["side"] == "bull" else -1, float(z["bottom"]), float(z["top"]), kd, inv, z["kind"], tf))
        return rows

    def zone_edge(self, i, side):
        """Far edge of the weekly zone touched on day i (bottom for longs, top for shorts), weekly invalidation."""
        Z, L, H, C, t = self.Zw, self.L, self.H, self.C, self.topen[i]
        if not len(Z["bot"]):
            return None
        if side > 0:
            act = (Z["kt"] <= t) & (Z["inv"] > t) & Z["bull"] & (L[i] <= Z["top"]) & (C[i] >= Z["bot"])
            return float(Z["bot"][act].min()) if act.any() else None
        act = (Z["kt"] <= t) & (Z["inv"] > t) & ~Z["bull"] & (H[i] >= Z["bot"]) & (C[i] <= Z["top"])
        return float(Z["top"][act].max()) if act.any() else None

    def first_event(self, kind, side, i, window=EPISODE):
        ev = self.ev[kind][side]
        later = ev[(ev > i) & (ev <= i + window)]
        return int(later[0]) if len(later) else None


# ---------------------------------------------------------------- setups
def _spaced(days):
    out, last = [], -10 ** 9
    for i in days:
        if i > last:
            out.append(i)
            last = i + EPISODE
    return out


def _sig(M, key, side, setup_i, entry_i, stop, zone="", grade="", pending=False):
    return dict(setup=key, name=NAMES[key], side=side, setup_day=M.dates[setup_i], setup_i=setup_i,
                entry_day=None if entry_i is None else M.dates[entry_i], entry_i=entry_i,
                entry=None if entry_i is None else float(M.C[entry_i]), stop=None if stop is None else float(stop),
                zone=zone, grade=grade, pending=pending)


def s1(M):
    C, n = M.C, M.n
    out = []
    days = [i for i in range(60, n) if not np.isnan(M.hc[i]) and not np.isnan(M.we200[i])
            and M.bull_phase[i] and M.we50[i] > M.we200[i] and C[i] > M.we200[i] and M.dd_since_ath[i] < 0.5
            and C[i] <= 0.90 * M.hi60[i] and bool(M.X.zone_b[i]) and abs(C[i] / M.we50[i] - 1) <= 0.03]
    for i in _spaced(days):
        zb = M.zone_edge(i, 1) or M.L[i]
        out.append(_sig(M, "S1", 1, i, i, zb, zone=f"weekly bullish zone, stop {zb:,.0f}"))
    return out


def _choch_short(M, key, days, stop_fn):
    out = []
    for i in _spaced(days):
        e = M.first_event("CHoCH", -1, i)
        if e is None:
            if i + EPISODE >= M.n - 1:
                out.append(_sig(M, key, -1, i, None, None, pending=True))
            continue
        out.append(_sig(M, key, -1, i, e, stop_fn(i, e)))
    return out


def s2(M):
    C, n = M.C, M.n
    days = [i for i in range(60, n) if not np.isnan(M.hc[i]) and not np.isnan(M.we200[i])
            and M.bear_phase[i] and M.below_ath[i] >= 20 and C[i] >= 1.10 * M.lo60[i] and bool(M.X.zone_t[i])]
    return _choch_short(M, "S2", days, lambda i, e: max(M.zone_edge(i, -1) or M.H[i], M.H[i:e + 1].max()))


def s5(M):
    C, n = M.C, M.n
    days = [i for i in range(60, n) if not np.isnan(M.hc[i]) and not np.isnan(M.we200[i])
            and M.below_ath[i] <= 10 and 365 <= M.hc[i] < 730 and C[i] >= 1.90 * M.we200[i] and C[i] >= M.hi20[i]]
    return _choch_short(M, "S5", days, lambda i, e: M.H[i:e + 1].max())


def s4(M):
    """Weekly close below an active bullish weekly zone, then a weekly close back above its bottom within 4 weeks,
    50%+ below the all-time high. Entry: the reclaim week's close. Stop: lowest low since the break."""
    W, d = M.W.reset_index(drop=True), M.d
    Wc, Wl, Wt = W.close.values, W.low.values, W.time
    zs = [z for z in dedupe(find_fvgs(W, ZONE_X) + find_obs(W, ZONE_X)) if z["side"] == "bull"]
    dpos = {t: k for k, t in enumerate(d.time.dt.tz_convert(None).dt.normalize().values)}
    events = {}
    for z in zs:
        j = z["known_idx"] + 1
        while j < len(W):
            if Wc[j] < z["bottom"]:
                rec = next((r for r in range(j + 1, min(len(W), j + 5)) if Wc[r] > z["bottom"]), None)
                if rec is not None:
                    di = dpos.get((Wt[rec] + pd.Timedelta(days=6)).tz_convert(None).normalize().to_datetime64())
                    if di is not None and rec not in events:
                        events[rec] = (di, float(Wl[j:rec + 1].min()), f"weekly {z['kind']} {z['bottom']:,.0f}-{z['top']:,.0f}", str(Wt[j].date()))
                    j = rec + 1
                    continue
                break
            j += 1
    out = []
    for rec, (di, stop, zone, brk) in sorted(events.items()):
        if M.below_ath[di] >= 50:
            out.append(_sig(M, "S4", 1, di, di, stop, zone=f"{zone} (closed below it week of {brk})"))
    return out


def _retest(M, key, tf, side, repeat_only):
    """Arrival at an active zone + first daily CHoCH or BOS in the trade's direction within 15 days, no close beyond
    the zone's far side before it. Stop: a daily close beyond the far side."""
    L, H, C, n = M.L, M.H, M.C, M.n
    sigs, pend = [], []
    for zside, bot, top, kd, inv, kind, ztf in M.ZT[tf]:
        if zside != side:
            continue
        arrivals = 0
        for i in range(max(kd, 1), min(inv, n)):
            arrive = (L[i - 1] > top and L[i] <= top and C[i] >= bot) if side > 0 else (H[i - 1] < bot and H[i] >= bot and C[i] <= top)
            if not arrive:
                continue
            arrivals += 1
            first = arrivals == 1
            zone = f"{'daily' if tf == 'D' else 'weekly'} {'bullish' if side > 0 else 'bearish'} {kind} {bot:,.0f}-{top:,.0f}"
            far = bot if side > 0 else top
            e = M.first_event("any", side, i)
            seg_end = e if e is not None else min(n - 1, i + EPISODE)
            seg = C[i:seg_end + 1]
            broken = (seg < bot).any() if side > 0 else (seg > top).any()
            if e is None:
                if not broken and i + EPISODE >= n - 1 and not (repeat_only and first):
                    pend.append((i, far, zone))
                continue
            if broken:
                continue
            sigs.append((e, i, far, zone, first))
    # space signals 15 days apart over ALL arrivals first, then keep repeats only (as tested in step 12/13)
    sigs.sort(key=lambda s: (s[0], -s[2] * side))
    out, last = [], -10 ** 9
    for e, i, far, zone, first in sigs:
        if e <= last:
            continue
        last = e + EPISODE
        if repeat_only and first:
            continue
        g = ""
        if key == "S6":
            ph = bool(M.bear_phase[e])
            vol = bool(M.V[e] >= VOL_X * M.va20[e]) if M.va20[e] == M.va20[e] else False
            g = "A" if ph and vol else "B" if ph or vol else "no trade"
        out.append(_sig(M, key, side, i, e, far, zone=zone, grade=g))
    latest = {}
    for i, far, zone in pend:                      # one pending alert per zone: the latest arrival
        latest[zone] = (i, far, zone)
    for i, far, zone in latest.values():
        out.append(_sig(M, key, side, i, None, far, zone=zone, pending=True))
    return out


def s6(M):
    return _retest(M, "S6", "D", -1, False)


def wr(M):
    return _retest(M, "WR", "W", 1, True)


def bd(M):
    """Breakdown short (step 16): a daily CHoCH or BOS down, and a daily close below an ACTIVE daily bullish FVG/OB
    on that day or within the 3 days before (the zone is flipped). Entry: the break-day close. Stop: a daily close
    above the highest high of the 10 days before the break. One signal per 15 days."""
    C, H, n = M.C, M.H, M.n
    flip = {}
    for zside, bot, top, kd, inv, kind, tf in M.ZT["D"]:
        j = inv - 1
        if zside > 0 and kd < j < n:
            flip.setdefault(j, []).append(f"daily bullish {kind} {bot:,.0f}-{top:,.0f}")
    out, last = [], -10 ** 9
    for e in M.ev["any"][-1]:
        if e <= last or e < 30:
            continue
        fl = [z for k in range(e - 3, e + 1) for z in flip.get(k, [])]
        if not fl:
            continue
        stop = float(H[e - 10:e].max())
        if stop <= C[e]:
            continue
        last = e + EPISODE
        out.append(_sig(M, "BD", -1, int(e), int(e), stop, zone="broke below " + "; ".join(fl[:2])))
    return out


def th(M):
    """Volume thrust long (v10, user 2026-12-07; research/moves/long_edge.py): in the halving bull phase, a daily close up
    5%+ on the day, on 2.5x+ the prior 20-day average volume, at a new 20-day closing high (above the prior 20 closes).
    Entry: that close. Stop: a daily close below that day's low. One signal per 15 days."""
    C, L, V, n = M.C, M.L, M.V, M.n
    hi20p = pd.Series(C).shift(1).rolling(20).max().values
    va20p = pd.Series(V).shift(1).rolling(20).mean().values
    out, last = [], -10 ** 9
    for e in range(21, n):
        if e <= last or M.hc[e] != M.hc[e] or not M.bull_phase[e]:
            continue
        if not (C[e] / C[e - 1] - 1 >= TH_GAIN and V[e] >= TH_VOL * va20p[e] and C[e] > hi20p[e]) or L[e] >= C[e]:
            continue
        last = e + EPISODE
        out.append(_sig(M, "TH", 1, int(e), int(e), float(L[e]), zone=f"thrust day: +{(C[e] / C[e - 1] - 1) * 100:.1f}% on {V[e] / va20p[e]:.1f}x volume, new 20-day closing high"))
    return out


def dp(M):
    """Deep pullback long (LOG ONLY, user 2026-12-07; research/moves/upmove_rules.py watch list): in the halving bull phase,
    within the last 10 days a close 20%+ below the 60-day high close; trigger: the first daily CHoCH/BOS up.
    Entry: that close. Stop: a daily close below the lowest low of the last 11 days. One signal per 15 days. No alerts."""
    C, L, n = M.C, M.L, M.n
    up = set(M.ev["any"][1].tolist()); out, last = [], -10 ** 9
    for e in range(420, n):
        if e <= last or e not in up or M.hc[e] != M.hc[e] or not M.bull_phase[e]:
            continue
        w = range(e - 10, e)
        if not any(C[k] <= 0.80 * M.hi60[k] for k in w):
            continue
        stop = float(L[e - 10:e + 1].min())
        if stop >= C[e]:
            continue
        last = e + EPISODE
        out.append(_sig(M, "DP", 1, int(e), int(e), stop, zone=f"pullback {(1 - min(C[k] for k in w) / max(M.hi60[k] for k in w)) * 100:.0f}% from the 60-day high, then a daily CHoCH/BOS up"))
    return out


SETUPS = {"S1": s1, "S2": s2, "S4": s4, "S5": s5, "S6": s6, "WR": wr, "BD": bd, "TH": th, "DP": dp}


# ---------------------------------------------------------------- context
def _phase_text(hc):
    if hc != hc:
        return "none", "before the first halving (Nov 2012): the halving clock has no phase"
    months = hc / 30.44
    name = "bull" if (hc < PHASE[0] or hc >= PHASE[1]) else "bear"
    return name, f"{months:.0f} months after the halving ({name} phase on the halving clock)"


def _last_event(evs, upto):
    e = [x for x in evs if x["idx"] <= upto]
    return e[-1] if e else None


def targets(M, i, side, entry, stop, k=3):
    """Where price is likely to go next, from structure: the nearest active opposing zones (daily and weekly) and the
    nearest swing levels in the trade's direction, beyond the entry. Room = distance / stop distance."""
    C = M.C
    risk = abs(entry / stop - 1) if stop else None  # no stop -> no room figure
    lv = []
    for tf in ("D", "W"):
        for zside, bot, top, kd, inv, kind, ztf in M.ZT[tf]:
            if not (kd <= i < inv) or zside == side:
                continue
            edge = bot if side > 0 else top          # first price where the opposing zone starts
            if (side > 0 and edge > entry) or (side < 0 and edge < entry):
                lv.append((abs(edge / entry - 1), edge, f"{'daily' if tf == 'D' else 'weekly'} {'bearish' if side > 0 else 'bullish'} {kind} {bot:,.0f}-{top:,.0f}"))
    for s in M.sw_d:
        if s["known_idx"] > i or s["idx"] < i - 365:
            continue
        if side > 0 and s["type"] == "H" and s["price"] > entry:
            lv.append((s["price"] / entry - 1, s["price"], f"daily swing high {s['price']:,.0f} ({M.dates[s['idx']]})"))
        if side < 0 and s["type"] == "L" and s["price"] < entry:
            lv.append((1 - s["price"] / entry, s["price"], f"daily swing low {s['price']:,.0f} ({M.dates[s['idx']]})"))
    lv.sort()
    out, seen = [], set()
    for dist, px, txt in lv:
        key = round(px, -2)
        if key in seen:
            continue
        seen.add(key)
        out.append(dict(price=px, dist_pct=round(dist * 100, 1), room=None if not risk else round(dist / risk, 1), what=txt))
        if len(out) >= k:
            break
    return out


def context(M, sig):
    i = sig["entry_i"] if sig["entry_i"] is not None else sig["setup_i"]
    side = sig["side"]
    hc = M.hc[i]
    phase, ptxt = _phase_text(hc)
    sw_ = M.st_w[i] or "none yet"
    sd_ = M.st_d[i] or "none yet"
    lw = _last_event([dict(e, idx=e["idx"]) for e in M.ev_w], int(np.searchsorted((M.W.time + W1).values, (M.d.time[i] + D1).to_datetime64(), side="right") - 1))
    ld = _last_event(M.ev_d, i)
    want = "bull" if side > 0 else "bear"
    agree = int(phase == want) + int(sw_ == want)
    trend = "WITH the trend" if agree == 2 else "MIXED (one of phase / weekly structure agrees)" if agree == 1 else "AGAINST the trend"
    entry = sig["entry"] if sig["entry"] is not None else float(M.C[i])
    tg = targets(M, i, side, entry, sig["stop"]) if sig["stop"] else []
    return dict(
        phase=phase, phase_text=ptxt, below_ath=round(float(M.below_ath[i]), 1),
        weekly_structure=sw_, weekly_last=None if lw is None else f"weekly {lw['kind']} {lw['dir']} at {lw['level']:,.0f} (week of {M.W.time[lw['idx']].date()})",
        daily_structure=sd_, daily_last=None if ld is None else f"daily {ld['kind']} {ld['dir']} at {ld['level']:,.0f} ({M.dates[ld['idx']]})",
        weekly_ema=f"weekly EMA50 {M.we50[i]:,.0f} / EMA200 {M.we200[i]:,.0f} ({'50 above 200' if M.we50[i] > M.we200[i] else '50 below 200'})",
        trend=trend, trend_score=agree, targets=tg,
        bias=BIAS_CELLS[(bool(M.bull_phase[i]), bool(M.C[i] < M.welong[i]))][0] + (" - NO PRECEDENT, so it steps aside" if no_precedent(M, i) else ""),
        leaning_up=bool(M.bear_phase[i]) and bool(M.C[i] < M.welong[i]),
        bias_with=bias_dir(M, i) == side, bias_against=bias_dir(M, i) == -side,
        stop_pct=None if not sig["stop"] else round(abs(entry / sig["stop"] - 1) * 100, 1))


def all_signals(d):
    M = Market(d)
    out = []
    for k, f in SETUPS.items():
        for s in f(M):
            s["ctx"] = context(M, s)
            out.append(s)
    out.sort(key=lambda s: (s["entry_day"] or s["setup_day"], s["setup"]))
    return M, out


STOP_CAP = 30.0   # v9 (2026-12-07, cap review): no trade if the stop is more than 30% away (was 25%; the 5 trades at 25-30% all won)
SIZE_REF = 10.0   # v9: position size = 10% / stop distance (max 1x), so a wide stop risks the same as a 10% stop
TP1 = 0.10        # user decision 2026-11-29 (split exit): half off at +10% ...
TH_GAIN, TH_VOL = 0.05, 2.5   # v10 TH thresholds (day gain, volume vs prior 20-day average)
RUNNER_R = 3.0    # ... the other half at 3x the stop distance, its stop moved to the entry once +10% is hit
SAFETY = 0.08     # v8 (user 2026-12-07): exit on a daily CLOSE beyond the stop, plus a real safety stop order 8% beyond it


def plan(s):
    """Trade plan prices for a confirmed signal (split exit)."""
    side, px, stop = s["side"], s["entry"], s["stop"]
    risk = abs(px / stop - 1)
    return dict(tp1=px * (1 + side * TP1), tp2=px * (1 + side * RUNNER_R * risk), risk_pct=round(risk * 100, 1),
                safety=stop * (1 - side * SAFETY), size=round(min(1.0, SIZE_REF / (risk * 100)), 2) if risk else 1.0)


def outcome(M, s, horizon=120):
    """Split-exit outcome (as tested in research/moves/exit_test.py): half at +10% (intraday), half at 3R with its stop
    moved to the entry after +10%; otherwise a daily close beyond the stop ends the trade; 120 days max.
    Measured from the signal close (the alert goes out at the close; the next open is in practice the same price).
    WON = the first half (+10%) was taken before the stop."""
    if s["entry_i"] is None or not s["stop"]:
        return dict(status="pending")
    e, side, stop, C, H, L = s["entry_i"], s["side"], s["stop"], M.C, M.H, M.L
    px = C[e]; p = plan(s)
    fav = lambda j: (H[j] / px - 1) if side > 0 else (1 - L[j] / px)
    best, tp1_day, st = 0.0, None, stop
    for j in range(e + 1, min(M.n, e + 1 + horizon)):
        best = max(best, fav(j) * 100)
        if tp1_day is None and ((side > 0 and L[j] <= p["safety"]) or (side < 0 and H[j] >= p["safety"])):
            fill = min(M.O[j], p["safety"]) if side > 0 else max(M.O[j], p["safety"])
            return dict(status="FAILED - safety stop order hit", result="failed", day=M.dates[j], best=round(best, 1), hit10=None, hit20=None,
                        ret=round(((fill / px - 1) * side) * 100, 1))
        if (side > 0 and C[j] < st) or (side < 0 and C[j] > st):
            if tp1_day is None:
                return dict(status="FAILED - stopped", result="failed", day=M.dates[j], best=round(best, 1), hit10=None, hit20=None,
                            ret=round(((C[j] / px - 1) * side) * 100, 1))
            return dict(status="WON - +10% taken, runner stopped at entry", result="won", day=M.dates[j], best=round(best, 1),
                        hit10=tp1_day, hit20=None, ret=round(TP1 * 50, 1))
        if tp1_day is None and fav(j) >= TP1:
            tp1_day = M.dates[j]; st = px
        if tp1_day is not None and fav(j) >= RUNNER_R * p["risk_pct"] / 100:
            return dict(status=f"WON - +10% and {RUNNER_R:.0f}R taken", result="won", day=M.dates[j], best=round(best, 1), hit10=tp1_day,
                        hit20=M.dates[j], ret=round((TP1 + RUNNER_R * p["risk_pct"] / 100) * 50, 1))
    if e + horizon >= M.n - 1:
        return dict(status="open" if tp1_day is None else "WON - +10% taken, runner open", result="open" if tp1_day is None else "won",
                    day=None, best=round(best, 1), hit10=tp1_day, hit20=None, now=round((C[-1] / px - 1) * side * 100, 1))
    return dict(status="time out" + (" (+10% taken)" if tp1_day else ""), result="won" if tp1_day else "failed", day=M.dates[min(M.n - 1, e + horizon)],
                best=round(best, 1), hit10=tp1_day, hit20=None)


# ---------------------------------------------------------------- market bias (research/moves/bias_test.py, step 15)
# Tested: which comes first on daily closes within 120 days, +10% or -10%. Only the halving phase and the close vs the
# weekly EMA200 separated up-first from down-first in BOTH halves. Structure (weekly/daily), weekly EMA50 vs 200 and
# distance from the ATH did not, so they are shown as context only.
BIAS_CELLS = {  # (bull phase, below weekly EMA200) -> label, up-first % 2011-18, 2019-26
    (True, True): ("BULLISH", 96, 81),
    (False, True): ("LEANING UP", 77, 64),
    (True, False): ("NEUTRAL (about the base rate)", 68, 60),
    (False, False): ("BEARISH", 25, 27),
}
CLOCK = [(0, 182, "0-6 months after the halving", 87, 69), (182, 548, "6-18 months after the halving", 60, 57),
         (548, 913, "18-30 months after the halving (bear window)", 36, 40), (913, 99999, "30+ months after the halving", 74, 64)]


def no_precedent(M, i):
    """v5 (user 2026-12-06; research/moves/bias_guard_test.py): True when today's distance below the all-time high is
    outside the 10th-90th percentile of past days (known 120+ days earlier) in the same bias setting. Then history
    cannot speak to today, so the bias steps aside (neutral) instead of blocking or upgrading a trade."""
    cache = M.__dict__.setdefault("_noprec", {})
    if i not in cache:
        bull, below = bool(M.bull_phase[i]), bool(M.C[i] < M.welong[i])
        idx = np.arange(M.n)
        same = np.flatnonzero((M.bull_phase == bull) & ((M.C < M.welong) == below) & (idx >= 200) & (idx < i - 120))
        if len(same) < 20:
            cache[i] = True
        else:
            lo, hi = np.percentile(M.below_ath[same], [10, 90])
            cache[i] = not (lo <= M.below_ath[i] <= hi)
    return cache[i]


def bias_dir(M, i):
    if M.hc[i] != M.hc[i] or no_precedent(M, i):      # no phase (before the first halving) or no precedent -> neutral
        return 0
    bull, below = bool(M.bull_phase[i]), bool(M.C[i] < M.welong[i])
    return 1 if (bull and below) else -1 if (not bull and not below) else 0


def bias(M, i=None):
    i = M.n - 1 if i is None else i
    C = float(M.C[i])
    bull, below = bool(M.bull_phase[i]), bool(C < M.we200[i])
    label, a, b = BIAS_CELLS[(bull, below)]
    w = next(x for x in CLOCK if x[0] <= M.hc[i] < x[1])
    why = [f"Halving clock: {M.hc[i] / 30.44:.0f} months after the halving = {'bull' if bull else 'bear'} phase. In {w[2]}, price rose 10% before falling 10% {w[3]}% / {w[4]}% of the time (2011-18 / 2019-26; base rate 61% / 57%).",
           f"Close {C:,.0f} is {abs(C / M.we200[i] - 1) * 100:.1f}% {'below' if below else 'above'} the weekly EMA200 ({M.we200[i]:,.0f}). Below it, price rose 10% first 88% / 72% of the time; above it 56% / 54%.",
           f"Together ({'bull' if bull else 'bear'} phase, {'below' if below else 'above'} the weekly EMA200): up 10% first {a}% / {b}% of the time.",
           f"{M.below_ath[i]:.1f}% below the all-time high (shown only: 50%+ below gave 59% / 66% up first, not a clean split)."]
    struct = [f"Weekly structure {M.st_w[i] or 'none'}, daily structure {M.st_d[i] or 'none'}, weekly EMA50 {'above' if M.we50[i] > M.we200[i] else 'below'} EMA200. "
              "Context only: in testing, structure did not predict the next 10% move's direction (since 2019 a bearish weekly structure was followed by an up-move more often)."]
    same = np.flatnonzero((M.bull_phase == bull) & ((M.C < M.we200) == below) & (np.arange(M.n) >= 200) & (np.arange(M.n) < i - 120))
    if len(same):
        lo_, hi_ = np.percentile(M.below_ath[same], [10, 90])
        now = M.below_ath[i]
        fit = "inside" if lo_ <= now <= hi_ else "OUTSIDE"
        why.append(f"Caution: past days in this setting were mostly {lo_:.0f}-{hi_:.0f}% below the ATH; today is {now:.0f}% ({fit} that range"
                   + (", so history is a weaker guide here)." if fit == "OUTSIDE" else ")."))
    up = targets(M, i, 1, C, None, k=3)
    dn = targets(M, i, -1, C, None, k=3)
    if no_precedent(M, i):
        label = label + " - NO PRECEDENT (today is outside the range of past cases, so the bias does not block or upgrade trades)"
    return dict(date=M.dates[i], close=C, label=label, dir=bias_dir(M, i), up_first=(a, b), why=why, structure=struct,
                resistance=up, support=dn)


def bias_text(B):
    lines = [f"[BIAS {B['date']}] {B['label']}  (close {B['close']:,.0f})",
             f"Up 10% before down 10% in this setting: {B['up_first'][0]}% (2011-18) / {B['up_first'][1]}% (2019-26).", "", "WHY"]
    lines += [f"- {x}" for x in B["why"]] + [f"- {x}" for x in B["structure"]]
    if B["resistance"]:
        lines += ["", "Nearest levels above (resistance):"] + [f"- {t['price']:,.0f}: {t['what']}, {t['dist_pct']}% away" for t in B["resistance"]]
    if B["support"]:
        lines += ["Nearest levels below (support):"] + [f"- {t['price']:,.0f}: {t['what']}, {t['dist_pct']}% away" for t in B["support"]]
    lines += ["", "A bias is a probability from history, not a forecast. Research, not financial advice."]
    return "\n".join(lines)


# ---------------------------------------------------------------- context alerts (not trades)
def trend_resume(M, P=10):
    """CONTEXT ONLY (user decision 2026-12-02, option B; research/moves/tc_test.py): in a normal bull market (halving bull
    phase, close above the weekly EMA200), after a pullback of 10%+ from the 60-day high close within the last 20 days,
    the first daily CHoCH or BOS up. No edge over simply being long in a bull market, so it is never counted as a trade."""
    C, L = M.C, M.L
    lo20c = pd.Series(C).rolling(20).min().values
    out, last = [], -10 ** 9
    for e in M.ev["any"][1]:
        if e <= last or e < 200 or not M.bull_phase[e] or C[e] < M.welong[e]:
            continue
        if not (lo20c[e] <= (1 - P / 100) * M.hi60[e]):
            continue
        last = e + EPISODE
        out.append(dict(day=M.dates[e], i=int(e), close=float(C[e]), pullback=round((1 - lo20c[e] / M.hi60[e]) * 100, 1),
                        base_low=float(L[e - 10:e].min()), hi60=float(M.hi60[e])))
    return out
