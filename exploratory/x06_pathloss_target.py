"""EXPLORATORY (post hoc; changes no frozen output). Same buffered LOBO comparison with PATH LOSS as the target.
Target (per location x gateway x direction, as in 09 / Azevedo & Mendonca 2026):
  ESP = RSSI + SNR - 10 log10(1 + 10^(0.1 SNR)); location ESP = linear-domain mean over received packets;
  PL = 14 dBm + 1 dBi + 1 dBi - ESP.
Models (same features / fixed rf_loc hyperparameters as the SNR study, except min_samples_leaf = 5 because each
row is now one location, not ~8 packets): logdist (per-gateway OLS PL = a + b log10 d), rf_dist, rf_loc, rf_bear,
krige (logdist trend + exponential-covariance kriging, fitted on training locations), blend (rho = exp(-s/L)).
Same LOBO splits (block250, grid o0, buffers 0/500/1000 m). Paired block bootstrap (500 m blocks, 2,000 reps).
Writes exploratory/predictions/x06_pl_<dir>_B<b>.csv and exploratory/results/E5_pathloss_*.csv
"""
import json, sys, time, warnings
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, Matern, WhiteKernel
from models import *
warnings.filterwarnings("ignore")
X = Path(__file__).resolve().parent; (X / "results").mkdir(exist_ok=True)

p = pd.read_csv(PROC / "packets.csv", dtype={"location_id": str})
p = p[p.rssi_dbm.notna()]          # 13 received packets have no RSSI -> no ESP (dropped, as in 09)
p["esp"] = p.rssi_dbm + p.snr_db - 10 * np.log10(1 + 10 ** (0.1 * p.snr_db))
L = p.groupby(["direction", "location_id", "gateway"]).agg(
    esp=("esp", lambda x: 10 * np.log10(np.mean(10 ** (x / 10)))), n=("esp", "size"), log10_d=("log10_d", "first"),
    bearing_deg=("bearing_deg", "first"), x_m=("x_m", "first"), y_m=("y_m", "first")).reset_index()
L["pl"] = 14 + 1 + 1 - L.esp
L["sin_b"], L["cos_b"] = np.sin(np.radians(L.bearing_deg)), np.cos(np.radians(L.bearing_deg))
for g in GATEWAYS: L[f"gw_{g}"] = (L.gateway == g).astype(float)
lf = pd.read_csv(SPLITS / "location_folds.csv", dtype={"location_id": str})
L = L.merge(lf[["location_id", "block250", "block500"]], on="location_id", validate="many_to_one")
ex = pd.read_csv(SPLITS / "lobo_excluded.csv", dtype={"location_id": str, "block": str})
EXCL = {k: set(v.location_id) for k, v in ex.groupby(["grid", "buffer_m", "block"])}
hp = json.loads((RES / "eval" / "hp_fixed.json").read_text())
FB = ["log10_d", "sin_b", "cos_b"] + GW
XY = lf.set_index("location_id")[["x_m", "y_m"]]


def ols(tr, te):
    out = np.zeros(len(te)); ptr = np.zeros(len(tr))
    for g in tr.gateway.unique():
        a, b = (tr.gateway == g).values, (te.gateway == g).values
        A = np.c_[np.ones(a.sum()), tr.log10_d.values[a]]; w = np.linalg.lstsq(A, tr.pl.values[a], rcond=None)[0]
        ptr[a] = A @ w; out[b] = w[0] + w[1] * te.log10_d.values[b]
    return ptr, out


def krige(tr, te):
    ptr, out = ols(tr, te); r = tr.pl.values - ptr; Ls = np.full(len(te), np.nan); out = out.copy()
    for g in te.gateway.unique():
        a, b = (tr.gateway == g).values, (te.gateway == g).values
        k = C(r[a].var(), (1e-2, 1e3)) * Matern(200.0, (10.0, 5e3), nu=0.5) + WhiteKernel(1.0, (1e-3, 1e2))
        gp = GaussianProcessRegressor(k, random_state=SEED).fit(tr.loc[a, ["x_m", "y_m"]].values, r[a] - r[a].mean())
        out[b] += gp.predict(te.loc[b, ["x_m", "y_m"]].values) + r[a].mean(); Ls[b] = gp.kernel_.k1.k2.length_scale
    return out, Ls


t0 = time.time(); allres = []
for b in (0, 500, 1000):
    for d in DIRECTIONS:
        D = L[L.direction == d].reset_index(drop=True); parts = []
        for blk in np.unique(D.block250):
            te = D[D.block250 == blk]
            tr = D[(D.block250 != blk) & ~D.location_id.isin(EXCL.get(("o0", b, blk), set()))].reset_index(drop=True)
            assert not set(te.location_id) & set(tr.location_id)
            h = dict(hp[d]["rf_loc"], min_samples_leaf=5); hd = dict(hp[d]["rf_dist"], min_samples_leaf=5)
            o = te[["location_id", "gateway", "block500", "log10_d", "pl"]].copy()
            o["logdist"] = ols(tr, te)[1]
            o["rf_dist"] = rf(**hd).fit(tr[FEAT_DIST], tr.pl).predict(te[FEAT_DIST])
            o["rf_loc"] = rf(**h).fit(tr[FEAT_LOC], tr.pl).predict(te[FEAT_LOC])
            o["rf_bear"] = rf(**h).fit(tr[FB], tr.pl).predict(te[FB])
            o["krige"], o["krige_L_m"] = krige(tr, te)
            P = XY.loc[tr.location_id.unique()].values; Q = XY.loc[te.location_id].values
            o["sep_m"] = np.sqrt(((Q[:, None] - P[None]) ** 2).sum(-1)).min(1)
            sup = np.zeros(len(te), bool)
            for g in GATEWAYS:
                m = (te.gateway == g).values; ref = tr.loc[tr.gateway == g, "log10_d"].values
                if m.any() and len(ref): sup[m] = np.abs(te.log10_d.values[m][:, None] - ref[None]).min(1) <= 0.1
            o["supported"] = sup; parts.append(o)
        o = pd.concat(parts); rho = np.exp(-o.sep_m / o.krige_L_m); o["blend"] = rho * o.krige + (1 - rho) * o.rf_bear
        o.to_csv(X / "predictions" / f"x06_pl_{d}_B{b}.csv", index=False)
        print(f"PL B{b} {d} {len(o)} rows {time.time()-t0:.0f}s", flush=True)

# ---------- analysis: RMSE table + paired block bootstrap (blocks of 500 m, same location rows across buffers)
rng = np.random.default_rng(SEED); NB = 2000; rows, prs = [], []
MODELS = ["logdist", "rf_dist", "rf_loc", "rf_bear", "krige", "blend"]
COMP = [("rf_loc", "rf_dist"), ("rf_bear", "rf_dist"), ("krige", "logdist"), ("rf_loc", "krige"), ("blend", "rf_loc"),
        ("blend", "krige"), ("blend", "rf_bear"), ("blend", "logdist")]
for d in DIRECTIONS:
    base = pd.read_csv(X / "predictions" / f"x06_pl_{d}_B0.csv", dtype={"location_id": str}).set_index(["location_id", "gateway"])
    codes, uniq = pd.factorize(base.block500); cnt = rng.multinomial(len(uniq), np.full(len(uniq), 1 / len(uniq)), size=NB)
    for b in (0, 500, 1000):
        o = pd.read_csv(X / "predictions" / f"x06_pl_{d}_B{b}.csv", dtype={"location_id": str}).set_index(["location_id", "gateway"]).loc[base.index]
        for subset, mk in [("all", np.ones(len(o), bool)), ("B1000_supported", o.supported.values)]:
            if subset == "B1000_supported" and b != 1000: continue
            for g in ["all"] + GATEWAYS:
                m = mk & ((o.reset_index().gateway == g).values if g != "all" else True)
                rows.append(dict(buffer_m=b, direction=d, subset=subset, gateway=g, locations=int(m.sum()),
                                 **{mm: round(float(np.sqrt(np.mean((o[mm].values[m] - o.pl.values[m]) ** 2))), 3) for mm in MODELS}))
                w = m.astype(float); N = np.bincount(codes, weights=w, minlength=len(uniq))
                def bm(e2): return np.sqrt((cnt @ np.bincount(codes, weights=e2 * w, minlength=len(uniq))) / (cnt @ N))
                for a, c in COMP:
                    ea, ec = o[a].values - o.pl.values, o[c].values - o.pl.values
                    pt = np.sqrt(np.mean(ea[m] ** 2)) - np.sqrt(np.mean(ec[m] ** 2))
                    lo, hi = np.percentile(bm(ea ** 2) - bm(ec ** 2), [2.5, 97.5])
                    prs.append(dict(buffer_m=b, direction=d, subset=subset, gateway=g, comparison=f"{a} - {c}",
                                    diff_db=round(pt, 3), ci95_low=round(lo, 3), ci95_high=round(hi, 3)))
pd.DataFrame(rows).to_csv(X / "results" / "E5_pathloss_rmse.csv", index=False)
pd.DataFrame(prs).to_csv(X / "results" / "E5_pathloss_paired.csv", index=False)
print("done", round(time.time() - t0), "s")
