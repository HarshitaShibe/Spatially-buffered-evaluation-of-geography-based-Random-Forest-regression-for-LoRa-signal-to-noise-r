"""EXPLORATORY analysis (post hoc; labelled as such). Reads frozen predictions + exploratory x01/x02.
Same paired spatial block bootstrap as 07_analysis.py (2,000 replicates, 500 m blocks, seed SEED).
Outputs exploratory/results/*.csv
  E1_shadowing_correlogram.csv   disattenuated shadowing correlation vs lag, per gateway/direction, +
                                 exponential (Gudmundson) fit: rho(h) = c0 * exp(-h/L)
  E2_gain_by_separation.csv      location gain RMSE(model) - RMSE(rf_dist) by nearest-training distance band
  E3_ablation_paired.csv         paired CIs: rf_bear / rf_xy / rf_loc / krige vs rf_dist, and rf_loc vs krige
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from scipy.optimize import curve_fit
from common import *

X = Path(__file__).resolve().parent; R = X / "results"; R.mkdir(exist_ok=True)
NBOOT = 2000
lf = pd.read_csv(SPLITS / "location_folds.csv", dtype={"location_id": str}).set_index("location_id")


def load(d, b):
    o = pd.read_csv(PRED / f"oof_{d}_LOBO_B{b}.csv", dtype={"location_id": str})
    for k in ("x01", "x02", "x05aniso"):
        f = X / "predictions" / f"{k}_{d}_B{b}.csv"
        if f.exists():
            o = o.merge(pd.read_csv(f), on="packet_id", how="left", validate="one_to_one")
    if {"krige", "rf_bear", "krige_L_m"} <= set(o.columns):
        # correlation-weighted fusion (no tuned parameter): weight = exponential shadowing correlation at the
        # test location's distance to the nearest training location; L = kriging range fitted on training data
        rho = np.exp(-o.sep_m / o.krige_L_m)
        o["blend"] = rho * o.krige + (1 - rho) * o.rf_bear
    return o.set_index("packet_id")


# ---------- E1 correlogram of shadowing (rf_dist LOBO-B0 out-of-fold residuals, location means, disattenuated)
bins = [0, 50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 3000]
rows, fits = [], []
for d in DIRECTIONS:
    f = load(d, 0); f["r"] = f.snr_db - f.rf_dist
    sn2 = f.groupby("loc_gw").r.var(ddof=1).mean()
    for g, G in f.groupby("gateway"):
        m = G.groupby("location_id").agg(r=("r", "mean"), K=("r", "size")).join(lf[["x_m", "y_m"]])
        r = m.r.values - m.r.mean(); ss2 = r.var() - np.mean(sn2 / m.K.values)
        D = np.hypot(m.x_m.values[:, None] - m.x_m.values, m.y_m.values[:, None] - m.y_m.values)
        iu = np.triu_indices(len(r), 1); dd = D[iu]; pp = (r[:, None] * r)[iu]
        lag, rho = [], []
        for a, b in zip(bins[:-1], bins[1:]):
            s = (dd >= a) & (dd < b)
            c = pp[s].mean() / ss2
            rows.append(dict(direction=d, gateway=g, lag_m=f"[{a},{b})", lag_mid_m=(a + b) / 2, pairs=int(s.sum()),
                             rho_shadow=round(c, 3), sigma_shadow_db=round(np.sqrt(ss2), 2), sigma_fading_db=round(np.sqrt(sn2), 2)))
            if b <= 1500: lag.append((a + b) / 2); rho.append(c)
        (c0, L), _ = curve_fit(lambda h, c0, L: c0 * np.exp(-h / L), lag, rho, p0=[0.7, 200], bounds=([0, 1], [1, 1e4]))
        fits.append(dict(direction=d, gateway=g, c0=round(c0, 3), L_m=round(L, 1),
                         d_rho_below_0p1_m=round(L * np.log(c0 / 0.1), 0) if c0 > 0.1 else 0.0,
                         sigma_shadow_db=round(np.sqrt(ss2), 2)))
pd.DataFrame(rows).to_csv(R / "E1_shadowing_correlogram.csv", index=False)
pd.DataFrame(fits).to_csv(R / "E1_gudmundson_fit.csv", index=False)
print(pd.DataFrame(fits).to_string(index=False))

# ---------- bootstrap (identical construction to 07_analysis.py)
rng = np.random.default_rng(SEED); BOOT = {}
base = {d: load(d, 0) for d in DIRECTIONS}
for d in DIRECTIONS:
    codes, uniq = pd.factorize(base[d]["block500"])
    BOOT[d] = (codes, len(uniq), rng.multinomial(len(uniq), np.full(len(uniq), 1 / len(uniq)), size=NBOOT), base[d].index)


def paired(d, ea, eb, mask):
    codes, nb, cnt, _ = BOOT[d]
    def bm(e2):
        S = np.bincount(codes, weights=e2 * mask, minlength=nb); N = np.bincount(codes, weights=mask.astype(float), minlength=nb)
        return np.sqrt((cnt @ S) / (cnt @ N))
    pt = np.sqrt(np.mean(ea[mask] ** 2)) - np.sqrt(np.mean(eb[mask] ** 2))
    lo, hi = np.percentile(bm(ea ** 2) - bm(eb ** 2), [2.5, 97.5])
    return round(pt, 3), round(lo, 3), round(hi, 3)


# ---------- E2 gain by separation band (pooled over buffers, descriptive) and E3 paired ablation
COMP = [("rf_loc", "rf_dist"), ("rf_bear", "rf_dist"), ("rf_xy", "rf_dist"), ("rf_bear", "rf_loc"), ("rf_bear", "rf_xy"), ("blend", "rf_loc"), ("blend", "krige"), ("blend", "rf_bear"), ("blend", "logdist"), ("aniso", "krige"), ("blend", "aniso"), ("aniso", "rf_bear"),
        ("krige", "logdist"), ("krige", "rf_dist"), ("rf_loc", "krige"), ("rf_bear", "krige")]
e2rows, e3rows = [], []
sepbins = [0, 50, 100, 200, 300, 500, 750, 1000, 1500, 3000]
for b in (0, 500, 1000):
    for d in DIRECTIONS:
        o = load(d, b).loc[BOOT[d][3]]
        avail = [c for c in COMP if c[0] in o and c[1] in o and o[c[0]].notna().all() and o[c[1]].notna().all()]
        for subset, mk in [("all", np.ones(len(o), bool)), ("B1000_supported", o.supported.values if b == 1000 else None)]:
            if mk is None: continue
            for g in ["all"] + GATEWAYS:
                m = mk & ((o.gateway == g).values if g != "all" else True)
                for a, c in avail:
                    pt, lo, hi = paired(d, (o[a] - o.snr_db).values, (o[c] - o.snr_db).values, m)
                    e3rows.append(dict(buffer_m=b, direction=d, subset=subset, gateway=g, comparison=f"{a} - {c}",
                                       diff_db=pt, ci95_low=lo, ci95_high=hi, packets=int(m.sum())))
        o["band"] = pd.cut(o.sep_m, sepbins, right=False)
        for (g, band), G in o.groupby(["gateway", "band"], observed=True):
            if len(G) < 300: continue
            e = lambda c: np.sqrt(np.mean((G[c] - G.snr_db) ** 2))
            row = dict(buffer_m=b, direction=d, gateway=g, sep_band_m=str(band), packets=len(G), rmse_rf_dist=round(e("rf_dist"), 3))
            for mdl in ["rf_loc", "rf_bear", "rf_xy", "krige"]:
                if mdl in G and G[mdl].notna().all(): row["gain_" + mdl] = round(e(mdl) - e("rf_dist"), 3)
            e2rows.append(row)
pd.DataFrame(e2rows).to_csv(R / "E2_gain_by_separation.csv", index=False)
E3 = pd.DataFrame(e3rows); E3.to_csv(R / "E3_ablation_paired.csv", index=False)
print(E3[E3.gateway == "all"].to_string(index=False))

# ---------- E4 azimuthal structure of shadowing (descriptive): rf_dist residual (LOBO-B0, out of fold),
# location means, grouped in 30-degree bearing sectors per gateway. eta2 = share of shadowing variance
# explained by sector (between-sector variance / total variance of location-mean residuals).
pk = pd.read_csv(PROC / "packets.csv", dtype={"location_id": str})
brg = pk.drop_duplicates(["location_id", "gateway"]).set_index(["location_id", "gateway"]).bearing_deg
rows = []
for d in DIRECTIONS:
    f = load(d, 0); f["r"] = f.snr_db - f.rf_dist
    m = f.groupby(["location_id", "gateway"]).r.mean().reset_index()
    m["bearing"] = brg.reindex(pd.MultiIndex.from_frame(m[["location_id", "gateway"]])).values
    m["sector"] = (m.bearing // 30 * 30).astype(int)
    for g, G in m.groupby("gateway"):
        s = G.groupby("sector").r.agg(["mean", "size"])
        eta2 = float((s["size"] * (s["mean"] - G.r.mean()) ** 2).sum() / ((G.r - G.r.mean()) ** 2).sum())
        for sec, r_ in s.iterrows():
            rows.append(dict(direction=d, gateway=g, sector_deg=sec, locations=int(r_["size"]),
                             mean_residual_db=round(r_["mean"], 2), eta2_sector=round(eta2, 3)))
E4 = pd.DataFrame(rows); E4.to_csv(R / "E4_azimuth_sector_residuals.csv", index=False)
print(E4.groupby(["direction", "gateway"]).agg(eta2=("eta2_sector", "first"), min_sector=("mean_residual_db", "min"),
                                                max_sector=("mean_residual_db", "max")).to_string())
