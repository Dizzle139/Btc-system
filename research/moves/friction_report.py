"""Friction report: a full backtest of the LIVE system (bot/setuplib.py + setupwatch.verdict), run after every change, so
we can see where the system works, where it fails, and what it misses. Writes research/moves/FRICTION.md (+ .json).

Trade plan as tested everywhere: next-day open entry, 0.1% fee each side, +10% before a daily close beyond the stop,
120 days. Each trade counted once (one per day per direction). Moves = the answer key (279 daily-close moves of 10%+).
"""
import sys, json, contextlib, io
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score

def cell(M, i):
    return setuplib.BIAS_CELLS[(bool(M.bull_phase[i]), bool(M.C[i] < M.welong[i]))][0].split(" ")[0]

def build(d=None):
    d = load(utc=True) if d is None else d
    M, S = setuplib.all_signals(d)
    with contextlib.redirect_stdout(io.StringIO()):
        sc = system_score.score(M, S)
    sig = [s for s in S if s["entry_i"] is not None and s.get("_hit") is not None and not s.get("dup_of")]
    for s in sig:
        e = s["entry_i"]; px = M.O[e + 1] if e + 1 < M.n else M.C[e]
        fav = []
        for j in range(e + 1, min(M.n, e + 121)):          # best move BEFORE the stop was hit
            fav.append((M.H[j] / px - 1) if s["side"] > 0 else (1 - M.L[j] / px))
            if (s["side"] > 0 and M.C[j] < s["stop"]) or (s["side"] < 0 and M.C[j] > s["stop"]): break
        s["_best"] = round(100 * max(fav), 1) if fav else 0
        s["_cell"] = cell(M, e); s["_why"] = setupwatch.verdict(s)
    return M, S, sc, sig

def report(M, S, sc, sig, out=HERE / "FRICTION.md"):
    L = []; J = {}
    a = sc["all"]
    L += [f"# Friction report — live system", "", f"_Data to {M.dates[-1]}. Regenerate: `python research/moves/friction_report.py`._", "",
          "## 1. Summary", "",
          f"System Score **{a['score']}** (2011–18: {sc['2011-18']['score']}, 2019–26: {sc['2019-26']['score']}) · accuracy {a['accuracy']}% · "
          f"capture {a['capture']}% ({a['caught']} of {a['moves']} moves) · filter {a['filter']}% · {a['trades_per_year']} trades/yr · "
          f"high grade {a['high_grade']} ({a['high_grade_acc']}%)", ""]
    k = [s for s in sig if s["_keep"]]; f = [s for s in sig if not s["_keep"]]
    # 2 regime
    L += ["## 2. Where it works — by market setting (traded signals)", "", "| Bias setting | Side | Traded | Won | Win rate |", "|---|---|---|---|---|"]
    g = defaultdict(lambda: [0, 0])
    for s in k: g[(s["_cell"], "long" if s["side"] > 0 else "short")][0] += 1; g[(s["_cell"], "long" if s["side"] > 0 else "short")][1] += s["_hit"]
    for (c_, sd), (n, w) in sorted(g.items()): L.append(f"| {c_} | {sd} | {n} | {w} | {round(100*w/n)}% |")
    J["regime"] = {f"{c_} {sd}": v for (c_, sd), v in g.items()}
    # 3 by year
    mv = pd.read_csv(HERE / "moves.csv"); mv = mv[(mv.basis == "close") & (mv.level == 10)]
    L += ["", "## 3. By year", "", "| Year | Traded | Won | Failed | 10%+ moves | Caught |", "|---|---|---|---|---|---|"]
    caught_ids = set()
    for _, m in mv.iterrows():
        side = 1 if m.dir == "up" else -1; hp = m.ps + (m.pe - m.ps) / 2
        if any(s["_keep"] and s["side"] == side and int(m.start) - 5 <= s["entry_i"] <= int(m.end) and ((side > 0 and s["entry"] <= hp) or (side < 0 and s["entry"] >= hp)) for s in sig):
            caught_ids.add(m.start_date + m.dir)
    for y in sorted({s["entry_day"][:4] for s in sig} | set(mv.start_date.str[:4])):
        ky = [s for s in k if s["entry_day"][:4] == y]; my = mv[mv.start_date.str[:4] == y]
        L.append(f"| {y} | {len(ky)} | {sum(s['_hit'] for s in ky)} | {len(ky) - sum(s['_hit'] for s in ky)} | {len(my)} | {sum((r.start_date + r.dir) in caught_ids for r in my.itertuples())} |")
    # 4 failures
    L += ["", "## 4. Every failed trade", "", "| Date | Setup | Side | Setting | Stop away | Best move before the stop | Note |", "|---|---|---|---|---|---|---|"]
    J["failures"] = []
    for s in [s for s in k if not s["_hit"]]:
        note = "nearly made it" if s["_best"] >= 8 else "went against at once" if s["_best"] < 3 else ""
        L.append(f"| {s['entry_day']} | {s['setup']} | {'long' if s['side'] > 0 else 'short'} | {s['_cell']} | {s['ctx']['stop_pct']}% | {s['_best']}% | {note} |")
        J["failures"].append(dict(day=s["entry_day"], setup=s["setup"], cell=s["_cell"], best=s["_best"]))
    fc = Counter(s["_cell"] + (" short" if s["side"] < 0 else " long") for s in k if not s["_hit"])
    L += ["", "Failures by setting: " + ", ".join(f"{c_}: {n}" for c_, n in fc.most_common())]
    # 5 friction: filtered but would have won
    L += ["", "## 5. Friction — what each filter rule costs", "", "Signals the filter turned down, grouped by the rule that said no.", "",
          "| Rule that said no | Turned down | Would have won | Would have failed | Win rate of what it blocked |", "|---|---|---|---|---|"]
    fr = defaultdict(lambda: [0, 0])
    for s in f:
        r = s["_why"].split("(")[1].split(":")[0].split(";")[0].rstrip(")").strip() if "(" in s["_why"] else s["_why"]
        if r.startswith("stop ") and "cap" in r: r = "stop more than 25% away (stop cap)"
        if r.startswith("would be valid"): r = "log-only setup (S2/S5)"
        if r.startswith("grade"): r = "S6 grade (no bear phase, no volume)"
        fr[r][0] += 1; fr[r][1] += s["_hit"]
    for r, (n, w) in sorted(fr.items(), key=lambda x: -x[1][0]):
        L.append(f"| {r} | {n} | {w} | {n - w} | {round(100*w/n)}% |")
    J["friction"] = dict(fr)
    L += ["", f"Overall: the filter turned down {len(f)} signals; {sum(s['_hit'] for s in f)} would have won ({round(100*np.mean([s['_hit'] for s in f])) if f else 0}%). Traded signals won {a['accuracy']}%.",
          "A rule whose blocked signals win close to the traded rate is costing us winners; one near 50% or below is doing its job."]
    # 6 blind spots
    rows = []
    for _, m in mv.iterrows():
        a_, b_ = int(m.start), int(m.end); side = 1 if m.dir == "up" else -1; hp = m.ps + (m.pe - m.ps) / 2
        half_i = next(j for j in range(a_, b_ + 1) if (side > 0 and M.C[j] >= hp) or (side < 0 and M.C[j] <= hp)) if a_ < M.n else a_
        win = [s for s in sig if s["side"] == side and a_ - 5 <= s["entry_i"] <= b_]
        early = [s for s in win if (side > 0 and s["entry"] <= hp) or (side < 0 and s["entry"] >= hp)]
        grp = "caught" if any(s["_keep"] for s in early) else "filtered" if early else "late" if win else "no signal"
        rows.append(dict(start=m.start_date, dir=m.dir, pct=round(m.pct, 1), fast=(half_i - a_) <= 3, grp=grp, cell=cell(M, a_) if a_ < M.n else "?"))
    R = pd.DataFrame(rows)
    L += ["", "## 6. Blind spots — moves of 10%+ we did not catch", "", "| | Up-moves | Down-moves |", "|---|---|---|"]
    for gname in ("caught", "filtered", "late", "no signal"):
        L.append(f"| {gname} | {int(((R.grp == gname) & (R.dir == 'up')).sum())} | {int(((R.grp == gname) & (R.dir == 'down')).sum())} |")
    L.append(f"| too fast for a daily-close system (halfway within 3 days) | {int((R.fast & (R.dir == 'up')).sum())} | {int((R.fast & (R.dir == 'down')).sum())} |")
    ns = R[(R.grp == "no signal") & ~R.fast]
    L += ["", "Catchable moves with NO signal, by setting at the move's start:", "", "| Setting | Up | Down |", "|---|---|---|"]
    for c_ in sorted(ns.cell.unique()):
        L.append(f"| {c_} | {int(((ns.cell == c_) & (ns.dir == 'up')).sum())} | {int(((ns.cell == c_) & (ns.dir == 'down')).sum())} |")
    big = R[(R.grp != "caught") & (R.pct.abs() >= 30)].sort_values("start")
    L += ["", f"Biggest misses (30%+), {len(big)} moves:", "", "| Start | Direction | Size | Why missed | Setting |", "|---|---|---|---|---|"]
    for r in big.itertuples(): L.append(f"| {r.start} | {r.dir} | {r.pct}% | {r.grp}{' (fast)' if r.fast else ''} | {r.cell} |")
    J["blind"] = R.grp.value_counts().to_dict()
    out.write_text("\n".join(L)); (out.with_suffix(".json")).write_text(json.dumps(J, indent=1, default=str))
    return "\n".join(L)

if __name__ == "__main__":
    M, S, sc, sig = build()
    txt = report(M, S, sc, sig)
    print(txt[:3500])
