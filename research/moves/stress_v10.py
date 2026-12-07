"""Stress test of the LIVE system v10 (2026-12-07, user request). Every test uses the live rules: setups + verdict (trend,
bias, leaning-up shorts, grade, cap 30%), one trade per day per direction, split exit (half at +10%, rest at 3R, stop to
entry after +10%), close-based stop + safety stop order 8% beyond, 120-day limit, size = 10% / stop distance (max 1x).
 T1 Record: halves, each year, each setup, side, tier, with/without the bias; recent years.
 T2 Edge vs luck: each trade against random entries matched on half, side, bias cell and stop width.
 T3 Execution: next-day open, fees 0.1/0.2% each side, extra slippage 0.25/0.5%, one-day-late entry.
 T4 Risk: per-trade returns, worst loss, losing streaks; account curve (normal position 20% of the account, so a 10% stop
    risks 2%), max drawdown; 5,000 reshuffles of the trade order for the drawdown range.
 T5 Sensitivity: every main setting moved both ways; accuracy in both halves must stay high.
 T6 Confidence: 90% range of the win rates (bootstrap).
 T7 Stability: rolling 3-year accuracy."""
import sys, json, contextlib, io, copy
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
rng = np.random.default_rng(7)
d = load(utc=True)
OUT = {}


def build():
    M, S = setuplib.all_signals(d)
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    K = [s for s in S if s.get("_keep") and s.get("_hit") is not None and not s.get("dup_of")]
    return M, S, sc, K


def sim(M, s, entry="close", fee=0.001, slip=0.0, delay=0, horizon=120):
    """Split-exit return in % of the position, with costs. None if still open."""
    C, O, H, L, n = M.C, M.O, M.H, M.L, M.n
    side, stop = s["side"], s["stop"]
    e = s["entry_i"] + delay
    if entry == "open" or delay:
        e = e + 1 if entry == "open" else e
        if e >= n: return None
        px = (O[e] if entry == "open" else C[e])
        j0 = e if entry == "open" else e + 1
    else:
        px, j0 = C[e], e + 1
    px *= (1 + side * slip)
    if (side > 0 and px <= stop) or (side < 0 and px >= stop): return dict(ret=-2 * fee * 100, won=False, risk=0)
    risk = abs(px / stop - 1); tp1 = px * (1 + side * setuplib.TP1); tp2 = px * (1 + side * setuplib.RUNNER_R * risk)
    sf = stop * (1 - side * setuplib.SAFETY); st = stop; half = None
    g = lambda p: (p / px - 1) * side
    for j in range(j0, min(n, j0 + horizon)):
        if half is None and ((side > 0 and L[j] <= sf) or (side < 0 and H[j] >= sf)):
            fill = min(O[j], sf) if side > 0 else max(O[j], sf)
            return dict(ret=(g(fill * (1 - side * slip)) - 2 * fee) * 100, won=False, risk=risk)
        if (side > 0 and C[j] < st) or (side < 0 and C[j] > st):
            if half is None: return dict(ret=(g(C[j] * (1 - side * slip)) - 2 * fee) * 100, won=False, risk=risk)
            return dict(ret=(0.5 * half + 0.5 * g(C[j] * (1 - side * slip)) - 2 * fee) * 100, won=True, risk=risk)
        if half is None and ((side > 0 and H[j] >= tp1) or (side < 0 and L[j] <= tp1)):
            half = setuplib.TP1; st = px
        if half is not None and ((side > 0 and H[j] >= tp2) or (side < 0 and L[j] <= tp2)):
            return dict(ret=(0.5 * half + 0.5 * setuplib.RUNNER_R * risk - 2 * fee) * 100, won=True, risk=risk)
    if j0 + horizon >= n: return None
    last = C[min(n - 1, j0 + horizon - 1)]
    r = (0.5 * half + 0.5 * g(last)) if half is not None else g(last)
    return dict(ret=(r - 2 * fee) * 100, won=half is not None, risk=risk)


def acc(x): return round(100 * np.mean(x)) if len(x) else None


M, S, sc, K = build()
H = lambda s: "2011-18" if s["entry_day"] < "2019" else "2019-26"
rows = []
for s in K:
    r = sim(M, s)
    if r is None: continue
    sp = s["ctx"]["stop_pct"] or 10
    rows.append(dict(day=s["entry_day"], year=s["entry_day"][:4], half=H(s), setup=s["setup"], side="long" if s["side"] > 0 else "short",
                     tier=setupwatch.TIER[s["setup"]], withb=bool(s["ctx"]["bias_with"]), won=bool(s["_hit"]), ret=round(r["ret"], 2),
                     size=min(1.0, 10.0 / sp), stop=sp, i=s["entry_i"], s=s))
R = pd.DataFrame([{k: v for k, v in r.items() if k != "s"} for r in rows])
print("system score", {h: sc[h]["score"] for h in sc}, "accuracy", {h: sc[h]["accuracy"] for h in sc}, "traded", len(R))

# ---------------- T1 record
def grp(col):
    g = R.groupby(col).agg(n=("won", "size"), won=("won", "sum"), acc=("won", lambda x: round(100 * x.mean())), avg=("ret", lambda x: round(x.mean(), 1)))
    return g.reset_index().to_dict("records")
OUT["T1"] = dict(score={h: sc[h] for h in sc}, half=grp("half"), year=grp("year"), setup=grp("setup"), side=grp("side"), tier=grp("tier"), bias=grp("withb"))
for k in ("half", "setup", "side", "tier", "year"): print("T1", k, OUT["T1"][k])

# ---------------- T2 vs matched random (same half, side, bias cell, stop width)
BUCK = np.array([2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 30]); cache = {}
C_, L_, H_, n = M.C, M.L, M.H, M.n
cell = np.array([(bool(M.bull_phase[i]), bool(C_[i] < M.welong[i])) if M.hc[i] == M.hc[i] else (None, None) for i in range(n)], dtype=object)
def rhit(i, side, sp):
    stop = C_[i] * (1 - side * sp / 100); sf = stop * (1 - side * setuplib.SAFETY); px = C_[i]
    for j in range(i + 1, min(n, i + 121)):
        if (side > 0 and (L_[j] <= sf or C_[j] < stop)) or (side < 0 and (H_[j] >= sf or C_[j] > stop)): return False
        if (side > 0 and H_[j] / px - 1 >= .1) or (side < 0 and 1 - L_[j] / px >= .1): return True
    return None
def expect(r):
    sp = float(BUCK[np.abs(BUCK - r["stop"]).argmin()]); side = 1 if r["side"] == "long" else -1; cl = tuple(cell[r["i"]])
    k = (r["half"], side, cl, sp)
    if k not in cache:
        idx = [i for i in range(300, n - 125, 3) if (M.dates[i] < "2019") == (r["half"] == "2011-18") and tuple(cell[i]) == cl]
        v = [x for i in idx for x in [rhit(i, side, sp)] if x is not None]
        cache[k] = np.mean(v) if v else np.nan
    return cache[k]
R["rand"] = [expect(r) for _, r in R.iterrows()]
OUT["T2"] = {}
for h in ("2011-18", "2019-26", None):
    x = R if h is None else R[R.half == h]; x = x[x.rand.notna()]
    z = (x.won.sum() - x.rand.sum()) / np.sqrt((x.rand * (1 - x.rand)).sum())
    OUT["T2"][h or "all"] = dict(n=len(x), win=acc(x.won), random=round(100 * x.rand.mean()), edge=round(100 * (x.won.mean() - x.rand.mean())), z=round(float(z), 1))
for st in sorted(R.setup.unique()):
    x = R[(R.setup == st) & R.rand.notna()]
    OUT["T2"][st] = dict(n=len(x), win=acc(x.won), random=round(100 * x.rand.mean()), edge=round(100 * (x.won.mean() - x.rand.mean())))
print("T2", OUT["T2"])

# ---------------- T3 execution
OUT["T3"] = {}
for nm, kw in (("signal close, 0.1% fee (as tested)", {}), ("next-day open", dict(entry="open")), ("fee 0.2% each side", dict(fee=0.002)),
               ("+0.25% slippage each way", dict(slip=0.0025)), ("+0.5% slippage each way", dict(slip=0.005)), ("entry one day late", dict(delay=1)),
               ("worst case: next open, 0.2% fee, 0.5% slip", dict(entry="open", fee=0.002, slip=0.005))):
    rs = [sim(M, r["s"], **kw) for r in rows]; rs = [(r, q) for r, q in zip(rows, rs) if q is not None]
    w = [q["won"] for _, q in rs]; a = [q["ret"] for _, q in rs]
    hs = {h: acc([q["won"] for r, q in rs if r["half"] == h]) for h in ("2011-18", "2019-26")}
    OUT["T3"][nm] = dict(n=len(rs), acc=acc(w), halves=hs, avg=round(float(np.mean(a)), 2), sized_avg=round(float(np.mean([q["ret"] * r["size"] for r, q in rs])), 2))
    print("T3", nm, OUT["T3"][nm])

# ---------------- T4 risk
R = R.sort_values("day").reset_index(drop=True)
streak = mx = 0
for w in R.won:
    streak = 0 if w else streak + 1; mx = max(mx, streak)
SZ, RT = R["size"].values, R["ret"].values
def curve(order):
    eq, peak, dd = 1.0, 1.0, 0.0
    for k in order:
        eq *= 1 + 0.20 * SZ[k] * RT[k] / 100; peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
    return eq, dd
eq, dd = curve(range(len(R)))
mc = np.array([curve(rng.permutation(len(R)))[1] for _ in range(5000)])
years = (pd.Timestamp("2026-11-30") - pd.Timestamp("2011-08-18")).days / 365.25
OUT["T4"] = dict(avg_ret=round(R.ret.mean(), 2), median_ret=round(R.ret.median(), 2), worst=round(R.ret.min(), 1), best=round(R.ret.max(), 1),
                 avg_loss=round(R.ret[~R.won].mean(), 1), avg_win=round(R.ret[R.won].mean(), 1), longest_losing_streak=int(mx),
                 account_growth_x=round(eq, 1), cagr=round(100 * (eq ** (1 / years) - 1), 1), max_dd=round(100 * dd, 1),
                 dd_mc_median=round(100 * np.median(mc), 1), dd_mc_95=round(100 * np.percentile(mc, 95), 1), dd_mc_99=round(100 * np.percentile(mc, 99), 1),
                 worst5=R.nsmallest(5, "ret")[["day", "setup", "side", "ret", "stop"]].to_dict("records"))
print("T4", OUT["T4"])

# ---------------- T6 confidence
def boot(x):
    x = np.asarray(x, float); b = [rng.choice(x, len(x)).mean() for _ in range(5000)]
    return [round(100 * np.percentile(b, 5)), round(100 * np.percentile(b, 95))]
OUT["T6"] = {k: boot(v) for k, v in (("all", R.won), ("2011-18", R.won[R.half == "2011-18"]), ("2019-26", R.won[R.half == "2019-26"]),
                                       ("TH", R.won[R.setup == "TH"]), ("high grade", R.won[R.withb]))}
print("T6", OUT["T6"])

# ---------------- T7 rolling 3-year accuracy
OUT["T7"] = {}
for y in range(2013, 2027):
    x = R[(R.year.astype(int) > y - 3) & (R.year.astype(int) <= y)]
    OUT["T7"][f"{y-2}-{y}"] = dict(n=len(x), acc=acc(x.won))
print("T7", OUT["T7"])
json.dump(OUT, open(HERE / "stress_v10.json", "w"), indent=1, default=str)

# ---------------- T5 sensitivity (rebuilds signals each time)
BASE = {k: copy.copy(getattr(setuplib, k)) for k in ("EPISODE", "VOL_X", "PHASE", "EMA_LONG", "STOP_CAP", "SAFETY", "TP1", "RUNNER_R", "TH_GAIN", "TH_VOL", "ZONE_X")}
TRY = [("EPISODE", 10), ("EPISODE", 20), ("VOL_X", 1.3), ("VOL_X", 1.8), ("PHASE", (518, 883)), ("PHASE", (578, 943)), ("EMA_LONG", 150), ("EMA_LONG", 250),
       ("STOP_CAP", 25.0), ("STOP_CAP", 35.0), ("SAFETY", 0.05), ("SAFETY", 0.12), ("TH_GAIN", 0.04), ("TH_GAIN", 0.06), ("TH_VOL", 2.0), ("TH_VOL", 3.0), ("ZONE_X", 1.5), ("ZONE_X", 2.5)]
OUT["T5"] = {"base": dict(acc=sc["all"]["accuracy"], halves=(sc["2011-18"]["accuracy"], sc["2019-26"]["accuracy"]), kept=sc["all"]["kept"], score=sc["all"]["score"], capture=sc["all"]["capture"])}
for k, v in TRY:
    setattr(setuplib, k, v)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            M2, S2 = setuplib.all_signals(d); s2 = system_score.score(M2, S2)
        OUT["T5"][f"{k}={v}"] = dict(acc=s2["all"]["accuracy"], halves=(s2["2011-18"]["accuracy"], s2["2019-26"]["accuracy"]), kept=s2["all"]["kept"], score=s2["all"]["score"], capture=s2["all"]["capture"])
    except Exception as ex:
        OUT["T5"][f"{k}={v}"] = dict(error=str(ex)[:120])
    setattr(setuplib, k, BASE[k])
    print("T5", k, v, OUT["T5"][f"{k}={v}"])
json.dump(OUT, open(HERE / "stress_v10.json", "w"), indent=1, default=str)
