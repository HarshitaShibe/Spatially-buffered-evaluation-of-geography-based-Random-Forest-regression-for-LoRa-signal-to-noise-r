"""EXPLORATORY (post hoc, not part of the frozen protocol; changes no frozen output).
Feature ablation of the location-aware RF under the same buffered LOBO splits:
  rf_bear = log10 d + sin/cos bearing + gateway     (direction only)
  rf_xy   = log10 d + x, y + gateway                (position only)
Same fixed hyperparameters as rf_loc (results/eval/hp_fixed.json), same training sets as 04b main.
Writes exploratory/predictions/x01_<dir>_B<b>.csv keyed by packet_id.
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from models import *

FEAT = {"rf_bear": ["log10_d", "sin_b", "cos_b"] + GW, "rf_xy": ["log10_d"] + GW + ["x_m", "y_m"]}
pk = load_packets()
lf = pd.read_csv(SPLITS / "location_folds.csv", dtype={"location_id": str})
pk = pk.merge(lf[["location_id", "block250"]], on="location_id", validate="many_to_one")
ex = pd.read_csv(SPLITS / "lobo_excluded.csv", dtype={"location_id": str, "block": str})
EXCL = {k: set(v.location_id) for k, v in ex.groupby(["grid", "buffer_m", "block"])}
hp = json.loads((RES / "eval" / "hp_fixed.json").read_text())
OUT = Path(__file__).resolve().parent / "predictions"
t0 = time.time()
for b in [int(a) for a in sys.argv[1:]] or [0, 500, 1000]:
    for d in DIRECTIONS:
        D = pk[pk.direction == d].reset_index(drop=True); parts = []
        for blk in np.unique(D.block250):
            te = D[D.block250 == blk]
            tr = D[(D.block250 != blk) & ~D.location_id.isin(EXCL.get(("o0", b, blk), set()))]
            assert not set(te.location_id) & set(tr.location_id)
            o = te[["packet_id"]].copy()
            for m, f in FEAT.items():
                o[m] = rf(**hp[d]["rf_loc"]).fit(tr[f], tr.snr_db.values).predict(te[f])
            parts.append(o)
        pd.concat(parts).to_csv(OUT / f"x01_{d}_B{b}.csv", index=False)
        print(f"B{b} {d} done {time.time()-t0:.0f}s", flush=True)
