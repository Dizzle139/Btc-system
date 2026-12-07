"""QC follow-up (approved 2026-12-07): (1) halving clock before Nov 2012 - 'no phase' vs started at Bitcoin's launch;
(2) close-based stops (current) vs wick stops (a real stop order). Everything measured from the signal close, Q1 on."""
import sys, json, contextlib, io
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent.parent / "bot"))
from btcdata import load
import setuplib, setupwatch, system_score
d = load(utc=True); OUT = {}
for clock in (None, "2009-01-03"):
    setuplib.CLOCK_START = clock
    M, S = setuplib.all_signals(d)
    for stop in ("close", "wick"):
        setuplib.STOP_ON = stop
        for s in S: s.pop("_hit", None)
        with contextlib.redirect_stdout(io.StringIO()): r = system_score.score(M, S)
        sig = [s for s in S if s["entry_i"] is not None and s.get("_hit") is not None and not s.get("dup_of")]
        k = [s for s in sig if s["_keep"]]; e12 = [s for s in k if s["entry_day"] < "2012-11-28"]
        name = f"clock {'no phase' if not clock else 'launch'} | stops {stop}"
        OUT[name] = {h: r[h] for h in r}
        print(f"{name:32} score {r['all']['score']} (halves {r['2011-18']['score']}/{r['2019-26']['score']}) acc {r['all']['accuracy']}% (halves {r['2011-18']['accuracy']}/{r['2019-26']['accuracy']}) capture {r['all']['capture']}% traded {len(k)} won {sum(s['_hit'] for s in k)} | pre-Nov-2012 traded {len(e12)} won {sum(s['_hit'] for s in e12)}")
setuplib.CLOCK_START = None; setuplib.STOP_ON = "close"
json.dump(OUT, open(HERE / "phase_stop_test.json", "w"), indent=1, default=str)
