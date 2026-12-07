"""Up-move anatomy (2026-12-07, user: "reverse engineer the moves ... what created those actions ... the cumulative alignment").
Answer key: the 139 daily-close up-moves of 10%+ (moves.csv). For each move we take the LOW day (start) and ask what was
true at that close, using only what was known then. Each factor is judged twice, in each half separately:
  lift      how much more often the factor is present at a move's low than on an ordinary day in the same market
            (same bias cell: halving phase x weekly EMA200)
  up-first  on every day the factor is present, how often price reaches +10% before -10% (daily closes, 120 days),
            vs every day in the same market. This is the honest, tradeable view (no hindsight about where the low is).
A factor counts as a real ingredient only if it beats its market in BOTH halves on both views.
Also: the timeline around the low (price, volume, RSI), how long until the first daily CHoCH/BOS up and how much of the
move is left after it (what a daily-close trigger can still catch), and which moves v10 already catches."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, system_score
d = load(utc=True)
M, S = setuplib.all_signals(d)
with contextlib.redirect_stdout(io.StringIO()): system_score.score(M, S)
C, O, H, L, V, n, dates = M.C, M.O, M.H, M.L, M.V, M.n, M.dates
mv = pd.read_csv(HERE / "moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10)]
assert all(dates[int(r.start)] == r.start_date for _, r in mv.iterrows()), "move index does not match the market index"
up = mv[mv.dir == "up"].copy()
HALF = np.array(["2011-18" if x < "2019" else "2019-26" for x in dates])
valid = ~np.isnan(M.hc)
CELL = np.array(["none"] * n, dtype=object)
for i in range(n):
    if valid[i]: CELL[i] = setuplib.BIAS_CELLS[(bool(M.bull_phase[i]), bool(C[i] < M.welong[i]))][0].split(" (")[0]

# ------------------------------------------------ indicators (known at each close)
s = pd.Series(C)
delta = s.diff(); g_ = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); l_ = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
rsi = (100 - 100 / (1 + g_ / l_)).values
ema50 = s.ewm(span=50, adjust=False).mean().values; ema200 = s.ewm(span=200, adjust=False).mean().values
lo20p = pd.Series(L).shift(1).rolling(20).min().values
va20p = pd.Series(V).shift(1).rolling(20).mean().values
bw = (4 * s.rolling(20).std() / s.rolling(20).mean())
bw_rank = bw.rolling(365, min_periods=200).rank(pct=True).values
W = M.W.copy(); W["e21"] = W.close.ewm(span=21, adjust=False).mean(); W["s20"] = W.close.rolling(20).mean()
wk = np.searchsorted((W.time + pd.Timedelta(days=7)).values, (d.time + pd.Timedelta(days=1)).values, side="right") - 1
wmap = lambda c: np.where(wk >= 0, W[c].values[np.clip(wk, 0, None)], np.nan)
band_hi, band_lo = np.fmax(wmap("e21"), wmap("s20")), np.fmin(wmap("e21"), wmap("s20"))
def zone_touch(tf):
    t = np.zeros(n, bool)
    for zs, bot, top, kd, inv, kind, _ in M.ZT[tf]:
        if zs < 0: continue
        a, b = max(kd, 0), min(inv, n)
        if a >= b: continue
        idx = np.arange(a, b); t[idx] |= (L[idx] <= top) & (C[idx] >= bot)
    return t
zD, zW = zone_touch("D"), zone_touch("W")
down_run = np.zeros(n, int)
for i in range(1, n): down_run[i] = down_run[i - 1] + 1 if C[i] < C[i - 1] else 0
rng_ = np.maximum(H - L, 1e-12)
lowwick = (np.minimum(O, C) - L) / rng_
closepos = (C - L) / rng_
# bullish RSI divergence: close at a 20-day closing low, and RSI above its value at the previous 20-day closing low (5-40 days ago)
lo20c = s.rolling(20).min().values
div = np.zeros(n, bool)
for i in range(60, n):
    if C[i] <= lo20c[i]:
        prev = [k for k in range(i - 40, i - 4) if C[k] <= lo20c[k]]
        if prev and C[i] < C[prev[-1]] and rsi[i] > rsi[prev[-1]] + 3: div[i] = True
stw = np.array([x == "bull" for x in M.st_w]); std_ = np.array([x == "bull" for x in M.st_d])

F = {
    "pullback 10%+ from the 60-day high": C <= 0.90 * M.hi60,
    "pullback 20%+ from the 60-day high": C <= 0.80 * M.hi60,
    "RSI(14) under 35 (oversold)": rsi < 35,
    "RSI bullish divergence": div,
    "sweep: took the 20-day low, closed back above": (L < lo20p) & (C >= lo20p),
    "at an active daily bullish FVG/OB": zD,
    "at an active weekly bullish FVG/OB": zW,
    "at the weekly support band (21W EMA / 20W SMA)": (L <= band_hi * 1.03) & (C >= band_lo * 0.97),
    "volume 1.5x+ (capitulation / absorption)": V >= 1.5 * va20p,
    "volatility squeeze (20-day width in the lowest 20%)": bw_rank <= 0.20,
    "3+ down closes in a row": down_run >= 3,
    "hammer / long lower wick (50%+ of the range)": (lowwick >= 0.5) & (closepos >= 0.5),
    "daily structure still bearish": ~std_,
    "weekly structure bullish": stw,
    "below the daily EMA50": C < ema50,
    "above the daily EMA200": C > ema200,
}

def upfirst(i):
    px = C[i]
    for j in range(i + 1, min(n, i + 121)):
        if C[j] >= 1.10 * px: return True
        if C[j] <= 0.90 * px: return False
    return None
UF = np.array([upfirst(i) if valid[i] else None for i in range(n)], dtype=object)

lows = up.start.astype(int).values
OUT = dict(doc=__doc__.strip(), n_moves=len(up), factors={})
rows = []
for name, f in F.items():
    r = dict(factor=name)
    ok = True
    for h in ("2011-18", "2019-26"):
        base = valid & (HALF == h)
        lw = [i for i in lows if base[i]]
        # lift: share at lows vs share on ordinary days in the same cell (weighted by the cells of the lows)
        at_low = np.mean([f[i] for i in lw])
        exp = np.mean([np.mean(f[base & (CELL == CELL[i])]) for i in lw])
        lift = at_low / exp if exp else np.nan
        dd = [i for i in np.where(base & f)[0] if UF[i] is not None]
        uf = np.mean([UF[i] for i in dd]) if dd else np.nan
        ufb = np.mean([np.mean([UF[k] for k in np.where(base & (CELL == CELL[i]))[0] if UF[k] is not None]) for i in dd[::max(1, len(dd) // 300)]]) if dd else np.nan
        r[h] = dict(at_lows=round(100 * at_low), normal=round(100 * exp), lift=round(lift, 2), days=len(dd), upfirst=round(100 * uf), market=round(100 * ufb), edge=round(100 * (uf - ufb)))
        ok &= lift >= 1.2 and (uf - ufb) >= 0.03
    r["ingredient"] = bool(ok)
    rows.append(r)
    print(f"{name:52} " + " | ".join(f"{h}: lows {r[h]['at_lows']:3}% vs {r[h]['normal']:3}% (x{r[h]['lift']:.1f}), up-first {r[h]['upfirst']}% vs {r[h]['market']}% ({r[h]['edge']:+})" for h in ("2011-18", "2019-26")), "INGREDIENT" if ok else "")
OUT["factors"] = rows

# ------------------------------------------------ per move: snapshot, trigger, what is left, caught by v10
keep = [s_ for s_ in S if s_.get("_keep") and not s_.get("dup_of") and s_["side"] > 0]
mrows = []
for _, m in up.iterrows():
    st, en = int(m.start), int(m.end); hp = m.ps + (m.pe - m.ps) / 2
    ch = [e for e in M.ev["any"][1] if st < e <= en]
    t = ch[0] if ch else None
    caught = [s_["setup"] for s_ in keep if st - 5 <= s_["entry_i"] <= en and s_["entry"] <= hp]
    mrows.append(dict(start=m.start_date, cell=CELL[st], half=HALF[st], pct=m.pct, days=int(m.days),
                      factors=[k for k, f in F.items() if f[st]], n_factors=int(sum(bool(f[st]) for f in F.values())),
                      trigger_days=None if t is None else t - st, gained_at_trigger=None if t is None else round((C[t] / m.ps - 1) * 100, 1),
                      left_after_trigger=None if t is None else round((m.pe / C[t] - 1) * 100, 1), caught_by=caught[:2]))
MV = pd.DataFrame(mrows)
OUT["moves"] = mrows
trig = MV[MV.trigger_days.notna()]
OUT["trigger"] = dict(moves_with_a_choch_bos=len(trig), of=len(MV), median_days=float(trig.trigger_days.median()), median_gained=float(trig.gained_at_trigger.median()),
                      median_left=float(trig.left_after_trigger.median()), share_10_left=round(100 * (trig.left_after_trigger >= 10).mean()))
print("TRIGGER", OUT["trigger"])
OUT["by_cell"] = MV.groupby("cell").agg(moves=("pct", "size"), caught=("caught_by", lambda x: sum(bool(v) for v in x)), median_pct=("pct", "median")).reset_index().to_dict("records")
print("CELLS", OUT["by_cell"])
OUT["caught_vs_missed_factors"] = {k: dict(caught=round(100 * np.mean([k in r["factors"] for r in mrows if r["caught_by"]])), missed=round(100 * np.mean([k in r["factors"] for r in mrows if not r["caught_by"]]))) for k in F}
# ------------------------------------------------ timeline around the lows (median)
tl = {}
for off in (-20, -10, -5, -3, -1, 0, 1, 3, 5, 10, 20):
    idx = [i + off for i in lows if 0 <= i + off < n]
    tl[off] = dict(price_vs_low=round(float(np.median([(C[i] / C[i - off] - 1) * 100 for i in idx])), 1),
                   vol_x=round(float(np.nanmedian([V[i] / va20p[i] for i in idx])), 2), rsi=round(float(np.nanmedian([rsi[i] for i in idx])), 1))
OUT["timeline"] = tl
print("TIMELINE", tl)
# ------------------------------------------------ confluence: number of ingredients present
ING = [r["factor"] for r in rows if r["ingredient"]]
OUT["ingredients"] = ING
cnt = sum(F[k].astype(int) for k in ING) if ING else np.zeros(n, int)
OUT["confluence"] = {}
for k in range(0, len(ING) + 1):
    for h in ("2011-18", "2019-26"):
        base = valid & (HALF == h)
        dd = [i for i in np.where(base & (cnt >= k))[0] if UF[i] is not None]
        OUT["confluence"][f"{k}+ {h}"] = dict(days=len(dd), upfirst=round(100 * np.mean([UF[i] for i in dd])) if dd else None,
                                              at_lows=round(100 * np.mean([cnt[i] >= k for i in lows if base[i]])))
print("INGREDIENTS", ING); print("CONFLUENCE", OUT["confluence"])
np.save(HERE / "upmove_cnt.npy", cnt)
json.dump(OUT, open(HERE / "upmove_study.json", "w"), indent=1, default=str)
