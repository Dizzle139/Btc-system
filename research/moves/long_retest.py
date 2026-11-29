"""Step 13: FVG/OB retest LONGS - does it work only as a later touch, or alongside the S1 / S4 conditions?
Fixed before the run (2026-11-29). Signals = confirm_test.py long signals, confirmation = CHoCH or BOS up (either),
daily and weekly bullish zones. Each split is scored against matched random (side, half, phase, stop width).
  repeat  = second-or-later arrival at that zone
  s1_reg  = S1 regime: weekly EMA50 above EMA200 and close above weekly EMA200 at arrival
  deep    = S4 regime: close 50%+ below the all-time-high close at arrival
  vol     = confirmation-day volume 1.5x+ its 20-day average
  phase   = halving bull phase at entry
A split counts only if it beats matched random by 5+ points in BOTH halves with 8+ trades in each."""
import sys, json, contextlib, io
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
with contextlib.redirect_stdout(io.StringIO()):
    import confirm_test as K
su = K.su; C = K.C; pos = su.pos
for k in ("D|any", "W|any"):
    for r in K.ROWS[k]:
        i = pos[r["setup"]]
        r["repeat"] = not r["fresh"]
        r["s1_reg"] = bool(su.we50[i] > su.we200[i] and C[i] > su.we200[i])
        r["deep"] = bool(su.below_ath[i] >= 50)
SPL = [("all", lambda r: True), ("repeat", lambda r: r["repeat"]), ("first", lambda r: not r["repeat"]),
       ("s1_reg", lambda r: r["s1_reg"]), ("not s1_reg", lambda r: not r["s1_reg"]), ("deep", lambda r: r["deep"]),
       ("vol", lambda r: r["vol"]), ("phase", lambda r: r["phase"]),
       ("repeat+s1_reg", lambda r: r["repeat"] and r["s1_reg"]), ("repeat+vol", lambda r: r["repeat"] and r["vol"]),
       ("s1_reg+vol", lambda r: r["s1_reg"] and r["vol"]), ("repeat+phase", lambda r: r["repeat"] and r["phase"])]
out = {}
for k in ("D|any", "W|any"):
    for lab, f in SPL:
        sc = {h: K.score([r for r in K.ROWS[k] if r["side"] > 0 and r["half"] == h and f(r)]) for h in ("2011-18", "2019-26")}
        ok = all(sc[h].get("n", 0) >= 8 and sc[h]["edge"] >= 5 for h in sc)
        out[f"{k} {lab}"] = dict(sc, passes=ok)
        print(f"{k:6} {lab:14}", " | ".join(f"{h}: " + (f"{s['n']:3}x {s['win']:3}% exp {s['exp']:3}% edge {s['edge']:+4} z {s['z']:+.1f}" if s.get('n') else "none") for h, s in sc.items()), "PASS" if ok else "")
json.dump(dict(doc=__doc__.strip(), results=out), open(HERE / "long_retest.json", "w"), indent=1)
