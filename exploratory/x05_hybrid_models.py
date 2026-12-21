"""EXPLORATORY (post hoc; changes no frozen output). Two models meant to work at every separation:
  aniso_krige : per-gateway OLS trend on [1, log10 d, sin b, cos b, sin 2b, cos 2b] (log-distance + azimuthal
                harmonics) + simple kriging of the location-mean residual (exponential covariance, as x02)
  rfrk        : RF on log10 d + bearing + gateway (rf_bear, fixed rf_loc hyperparameters) as the trend, + kriging
                of its residuals. Training residuals for the kriging step are GROUPED out-of-fold (3 folds by
                location), so a location's own packets never shrink its residual.
GP hyperparameters are fitted on the training locations of each block only.
Usage: python x05_hybrid_models.py <model> <buffer> [<buffer> ...]   model in {aniso, rfrk}
Writes exploratory/predictions/x05<model>_<dir>_B<b>.csv
"""
import json, sys, time, warnings
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, Matern, WhiteKernel
from sklearn.model_selection import GroupKFold
from models import *
warnings.filterwarnings("ignore")

MODEL = sys.argv[1]; BUFS = [int(a) for a in sys.argv[2:]]
pk = load_packets()
pk["sin2_b"], pk["cos2_b"] = np.sin(2 * np.radians(pk.bearing_deg)), np.cos(2 * np.radians(pk.bearing_deg))
lf = pd.read_csv(SPLITS / "location_folds.csv", dtype={"location_id": str})
pk = pk.merge(lf[["location_id", "block250"]], on="location_id", validate="many_to_one")
ex = pd.read_csv(SPLITS / "lobo_excluded.csv", dtype={"location_id": str, "block": str})
EXCL = {k: set(v.location_id) for k, v in ex.groupby(["grid", "buffer_m", "block"])}
HP = json.loads((RES / "eval" / "hp_fixed.json").read_text())
FB = ["log10_d", "sin_b", "cos_b"] + GW
HARM = ["log10_d", "sin_b", "cos_b", "sin2_b", "cos2_b"]
OUT = Path(__file__).resolve().parent / "predictions"


def ols_trend(tr, te):
    ptr, pte = np.zeros(len(tr)), np.zeros(len(te))
    for g in tr.gateway.unique():
        a, b = (tr.gateway == g).values, (te.gateway == g).values
        A = np.c_[np.ones(a.sum()), tr.loc[a, HARM].values]
        w = np.linalg.lstsq(A, tr.snr_db.values[a], rcond=None)[0]
        ptr[a] = A @ w
        if b.any(): pte[b] = np.c_[np.ones(b.sum()), te.loc[b, HARM].values] @ w
    return ptr, pte


def rf_trend(tr, te, hp):
    ptr = np.zeros(len(tr))
    for a, b in GroupKFold(3).split(tr, groups=tr.location_id):
        ptr[b] = rf(**hp).fit(tr.iloc[a][FB], tr.snr_db.values[a]).predict(tr.iloc[b][FB])
    pte = rf(**hp).fit(tr[FB], tr.snr_db.values).predict(te[FB])
    return ptr, pte


def krige_resid(tr, te, ptr, pte):
    tr = tr.assign(r=tr.snr_db.values - ptr)
    sn2 = tr.groupby("loc_gw").r.var(ddof=1).mean()
    out = pte.copy()
    for g in te.gateway.unique():
        m = tr[tr.gateway == g].groupby("location_id").agg(r=("r", "mean"), K=("r", "size"), x=("x_m", "first"), y=("y_m", "first"))
        k = C(max(m.r.var(), 1e-2), (1e-2, 1e3)) * Matern(200.0, (10.0, 5e3), nu=0.5) + WhiteKernel(1.0, (1e-3, 1e2))
        gp = GaussianProcessRegressor(k, alpha=sn2 / m.K.values, random_state=SEED).fit(m[["x", "y"]].values, m.r.values - m.r.mean())
        s = (te.gateway == g).values
        out[s] += gp.predict(te.loc[s, ["x_m", "y_m"]].values) + m.r.mean()
    return out


t0 = time.time()
for b in BUFS:
    for d in DIRECTIONS:
        D = pk[pk.direction == d].reset_index(drop=True); parts = []
        for blk in np.unique(D.block250):
            te = D[D.block250 == blk]
            tr = D[(D.block250 != blk) & ~D.location_id.isin(EXCL.get(("o0", b, blk), set()))].reset_index(drop=True)
            assert not set(te.location_id) & set(tr.location_id)
            ptr, pte = ols_trend(tr, te) if MODEL == "aniso" else rf_trend(tr, te, HP[d]["rf_loc"])
            o = pd.DataFrame({"packet_id": te.packet_id.values, f"{MODEL}_trend": pte, MODEL: krige_resid(tr, te, ptr, pte)})
            parts.append(o)
        pd.concat(parts).to_csv(OUT / f"x05{MODEL}_{d}_B{b}.csv", index=False)
        print(f"{MODEL} B{b} {d} done {time.time()-t0:.0f}s", flush=True)
