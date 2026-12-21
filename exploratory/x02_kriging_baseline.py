"""EXPLORATORY (post hoc; changes no frozen output).
Physics/geostatistics baseline under the same buffered LOBO splits:
  krige = per-gateway log-distance OLS trend  +  simple kriging of the shadowing residual
Shadowing = location-mean residual of the trend (per gateway). Covariance: exponential (Gudmundson)
  C(h) = s2 * exp(-h / L)  + nugget,   plus per-location noise sigma_n^2 / K (packet fading, K = packets).
Hyperparameters (s2, L, nugget) are fitted by GP marginal likelihood on the TRAINING locations of each
block only (sklearn GaussianProcessRegressor, Matern nu=0.5 == exponential).
Writes exploratory/predictions/x02_<dir>_B<b>.csv (packet_id, krige, krige_L_m) .
"""
import sys, time, warnings
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, Matern, WhiteKernel
from models import *
warnings.filterwarnings("ignore")

pk = load_packets()
lf = pd.read_csv(SPLITS / "location_folds.csv", dtype={"location_id": str})
pk = pk.merge(lf[["location_id", "block250"]], on="location_id", validate="many_to_one")
ex = pd.read_csv(SPLITS / "lobo_excluded.csv", dtype={"location_id": str, "block": str})
EXCL = {k: set(v.location_id) for k, v in ex.groupby(["grid", "buffer_m", "block"])}
OUT = Path(__file__).resolve().parent / "predictions"


def krige(tr, te):
    coef = fit_logdist(tr)
    tr = tr.assign(r=tr.snr_db.values - pred_logdist(coef, tr))
    sn2 = tr.groupby("loc_gw").r.var(ddof=1).mean()          # packet-to-packet (fading) variance
    out = pred_logdist(coef, te); Ls = np.full(len(te), np.nan)
    for g in te.gateway.unique():
        m = tr[tr.gateway == g].groupby("location_id").agg(r=("r", "mean"), K=("r", "size"), x=("x_m", "first"), y=("y_m", "first"))
        k = C(m.r.var(), (1e-2, 1e3)) * Matern(200.0, (10.0, 5e3), nu=0.5) + WhiteKernel(1.0, (1e-3, 1e2))
        gp = GaussianProcessRegressor(k, alpha=sn2 / m.K.values, normalize_y=False, random_state=SEED)
        gp.fit(m[["x", "y"]].values, m.r.values - m.r.mean())
        s = (te.gateway == g).values
        out[s] += gp.predict(te.loc[s, ["x_m", "y_m"]].values) + m.r.mean()
        Ls[s] = gp.kernel_.k1.k2.length_scale
    return out, Ls


if __name__ == "__main__":
    t0 = time.time()
    lim = None
    args = sys.argv[1:]
    if args and args[0] == "--test":
        lim = 4; args = args[1:]
    for b in [int(a) for a in args] or [0, 500, 1000]:
        for d in DIRECTIONS:
            D = pk[pk.direction == d].reset_index(drop=True); parts = []
            for blk in np.unique(D.block250)[:lim]:
                te = D[D.block250 == blk]
                tr = D[(D.block250 != blk) & ~D.location_id.isin(EXCL.get(("o0", b, blk), set()))]
                assert not set(te.location_id) & set(tr.location_id)
                p, L = krige(tr, te)
                parts.append(pd.DataFrame({"packet_id": te.packet_id.values, "krige": p, "krige_L_m": L}))
            o = pd.concat(parts)
            if lim is None:
                o.to_csv(OUT / f"x02_{d}_B{b}.csv", index=False)
            print(f"B{b} {d} {len(o)} rows {time.time()-t0:.0f}s  median L={np.nanmedian(o.krige_L_m):.0f} m", flush=True)
