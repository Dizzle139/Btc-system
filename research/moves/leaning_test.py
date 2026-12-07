"""Test (approved 2026-12-06): no shorts in a LEANING UP market (bear phase, close below the weekly EMA200), since 6 of
the 12 failed trades were such shorts. Fixed before the run. Variants: (1) block all shorts in that setting;
(2) block only when the bias has a precedent (v5 guard keeps 'no precedent' days open). Judged on the v6 system."""
import sys, json, contextlib, io
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True)
ORIG = setupwatch._verdict
def leaning(M, i): return bool(M.bear_phase[i]) and bool(M.C[i] < M.welong[i])
def make(mode):
    def v(s):
        r = ORIG(s)
        if mode and r.startswith("VALID") and s["side"] < 0:
            i = s["entry_i"]
            if leaning(M, i) and (mode == 1 or not setuplib.no_precedent(M, i)):
                return "NO TRADE (short in a leaning-up market)"
        return r
    return v
M, S = setuplib.all_signals(d)
OUT = {}
for name, mode in (("v6 now", 0), ("1 block all leaning-up shorts", 1), ("2 block only with precedent", 2)):
    setupwatch._verdict = make(mode)
    with contextlib.redirect_stdout(io.StringIO()): sc = system_score.score(M, S)
    sig = [s for s in S if s["entry_i"] is not None and s.get("_hit") is not None and not s.get("dup_of")]
    k = [s for s in sig if s["_keep"]]; blocked = [s for s in sig if setupwatch.verdict(s).startswith("NO TRADE (short in")]
    OUT[name] = dict(score={h: sc[h] for h in sc}, traded=len(k), won=sum(s["_hit"] for s in k), blocked=len(blocked), blocked_won=sum(s["_hit"] for s in blocked))
    print(f"{name:30} SCORE {sc['all']['score']} (halves {sc['2011-18']['score']}/{sc['2019-26']['score']}) acc {sc['all']['accuracy']}% (halves {sc['2011-18']['accuracy']}/{sc['2019-26']['accuracy']}) capture {sc['all']['capture']}% | traded {len(k)} won {OUT[name]['won']} | blocked {len(blocked)} of which won {OUT[name]['blocked_won']}")
setupwatch._verdict = ORIG
json.dump(OUT, open(HERE / "leaning_test.json", "w"), indent=1, default=str)
