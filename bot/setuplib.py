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
NAMES = {"S1": "Bull pullback", "S2": "Bear rally into resistance", "S4": "Sweep & reclaim", "S5": "Cycle top",
         "S6": "FVG/OB retest short", "WR": "Weekly zone repeat retest"}
STATUS = {"S1": "approved, forward-test only", "S2": "approved, too few signals so far", "S4": "approved, mixed results",
          "S5": "approved, too few signals so far", "S6": "approved, tested in both halves", "WR": "candidate, forward-test only"}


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
        self.W = W
        wk = np.searchsorted((W.time + W1).values, (d.time + D1).values, side="right") - 1
        self.we50 = np.where(wk >= 0, W.e50.values[np.clip(wk, 0, None)], np.nan)
        self.we200 = np.where(wk >= 0, W.e200.values[np.clip(wk, 0, None)], np.nan)
        self.st_d, self.sw_d, self.ev_d = trend_state(d, 2)
        st_w, self.sw_w, self.ev_w = trend_state(W, 2)
        self.st_w = map_state(d, W, st_w, W1)
        self.ev = {k: {s: np.array(sorted(e["idx"] for e in self.ev_d if (k == "any" or e["kind"] == k) and e["dir"] == ("up" if s > 0 else "down")), dtype=int)
                       for s in (1, -1)} for k in ("CHoCH", "BOS", "any")}
        C = self.C
        self.hc = self.X.days_since_halving.values
        self.below_ath = self.X.below_ath_pct.values
        self.bull_phase = (self.hc < 548) | (self.hc >= 913)
        self.bear_phase = (self.hc >= 548) & (self.hc < 913)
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
        zs = dedupe(find_fvgs(fr, 2.0) + find_obs(fr, 2.0))
        rows = []
        for z in zs:
            k = z["known_idx"]
            if tf == "D":
                kd = k
            else:
                kd = int(np.searchsorted(dday, (W.time[k] + W1).tz_convert(None).normalize().to_datetime64()))
            inv = n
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
    zs = [z for z in dedupe(find_fvgs(W, 2.0) + find_obs(W, 2.0)) if z["side"] == "bull"]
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
            vol = bool(M.V[e] >= 1.5 * M.va20[e]) if M.va20[e] == M.va20[e] else False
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


SETUPS = {"S1": s1, "S2": s2, "S4": s4, "S5": s5, "S6": s6, "WR": wr}


# ---------------------------------------------------------------- context
def _phase_text(hc):
    months = hc / 30.44
    name = "bull" if (hc < 548 or hc >= 913) else "bear"
    return name, f"{months:.0f} months after the halving ({name} phase on the halving clock)"


def _last_event(evs, upto):
    e = [x for x in evs if x["idx"] <= upto]
    return e[-1] if e else None


def targets(M, i, side, entry, stop, k=3):
    """Where price is likely to go next, from structure: the nearest active opposing zones (daily and weekly) and the
    nearest swing levels in the trade's direction, beyond the entry. Room = distance / stop distance."""
    C = M.C
    risk = abs(entry / stop - 1) if stop else None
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


def outcome(M, s, horizon=120):
    """Daily closes after the entry: +10% / +20% in the trade's direction before a close beyond the stop (120 days)."""
    if s["entry_i"] is None or not s["stop"]:
        return dict(status="pending")
    e, side, stop, C = s["entry_i"], s["side"], s["stop"], M.C
    best, hit10, hit20 = 0.0, None, None
    for j in range(e + 1, min(M.n, e + 1 + horizon)):
        if (side > 0 and C[j] < stop) or (side < 0 and C[j] > stop):
            return dict(status="stopped", day=M.dates[j], best=round(best, 1), hit10=hit10, hit20=hit20)
        g = (C[j] / C[e] - 1) * 100 * side
        best = max(best, g)
        if hit10 is None and g >= 10:
            hit10 = M.dates[j]
        if hit20 is None and g >= 20:
            hit20 = M.dates[j]
            return dict(status="+20% reached", day=hit20, best=round(best, 1), hit10=hit10, hit20=hit20)
    status = "open" if e + horizon >= M.n - 1 else "time out"
    if hit10 and status == "open":
        status = "+10% reached, open"
    return dict(status=status, day=None, best=round(best, 1), hit10=hit10, hit20=hit20,
                now=round((C[-1] / C[e] - 1) * 100 * side, 1))
