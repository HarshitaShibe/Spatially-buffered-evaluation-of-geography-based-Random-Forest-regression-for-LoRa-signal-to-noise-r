"""EXPLORATORY figures. figE1: shadowing correlation vs lag (with exponential fit) and location gain vs distance
to the nearest training location (pooled LOBO B0/B500/B1000 predictions), per gateway and direction.
figE2: mean shadowing residual by 30-degree bearing sector, per gateway."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from common import *
X = Path(__file__).resolve().parent; R = X / "results"; FG = X / "figures"; FG.mkdir(exist_ok=True)
COL = {"GA": "#2a78d6", "GB": "#1baf7a", "GC": "#eb6834"}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
E1 = pd.read_csv(R / "E1_shadowing_correlogram.csv"); FIT = pd.read_csv(R / "E1_gudmundson_fit.csv")
bins = [0, 50, 100, 200, 300, 500, 750, 1000, 1500, 3000]
fig, ax = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True)
for j, d in enumerate(DIRECTIONS):
    F = pd.concat([pd.read_csv(PRED / f"oof_{d}_LOBO_B{b}.csv", usecols=["gateway", "sep_m", "snr_db", "rf_dist", "rf_loc"]) for b in (0, 500, 1000)])
    F["band"] = pd.cut(F.sep_m, bins, right=False)
    for g in GATEWAYS:
        e = E1[(E1.direction == d) & (E1.gateway == g) & (E1.lag_mid_m <= 2500)]
        f = FIT[(FIT.direction == d) & (FIT.gateway == g)].iloc[0]
        h = np.linspace(0, 2500, 200)
        ax[0, j].plot(e.lag_mid_m, e.rho_shadow, "o", color=COL[g], ms=5)
        ax[0, j].plot(h, f.c0 * np.exp(-h / f.L_m), color=COL[g], lw=1.5, label=f"{g}: L = {f.L_m:.0f} m")
        G = F[F.gateway == g].groupby("band", observed=True).apply(
            lambda z: pd.Series({"n": len(z), "mid": z.sep_m.median(),
                                 "gain": np.sqrt(np.mean((z.rf_loc - z.snr_db) ** 2)) - np.sqrt(np.mean((z.rf_dist - z.snr_db) ** 2))}))
        G = G[G.n >= 300]
        ax[1, j].plot(G["mid"], G["gain"], "o-", color=COL[g], lw=1.5, ms=5, label=g)
    ax[0, j].axhline(0.1, color="#999", ls="--", lw=0.8); ax[0, j].axhline(0, color="#666", lw=0.6)
    ax[1, j].axhspan(-0.5, 0.5, color="#efeee9", lw=0); ax[1, j].axhline(0, color="#666", lw=0.6)
    ax[0, j].set_title(d, loc="left"); ax[0, j].legend(frameon=False, fontsize=8)
    ax[1, j].set_xlabel("Distance (m): lag between locations (top) / to nearest training location (bottom)")
    ax[0, j].set_xlim(0, 2500)
ax[0, 0].set_ylabel("Shadowing correlation ρ(h)")
ax[1, 0].set_ylabel("Location gain (dB)\nRMSE(RF-loc) − RMSE(RF-dist)")
ax[1, 0].legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(FG / "figE1_correlation_vs_gain.png", dpi=170); plt.close(fig)

E4 = pd.read_csv(R / "E4_azimuth_sector_residuals.csv")
fig, ax = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
for j, d in enumerate(DIRECTIONS):
    for k, g in enumerate(GATEWAYS):
        e = E4[(E4.direction == d) & (E4.gateway == g) & (E4.locations >= 10)]
        ax[j].bar(e.sector_deg + 15 + (k - 1) * 8, e.mean_residual_db, width=8, color=COL[g],
                  label=f"{g} (η² = {e.eta2_sector.iloc[0]:.2f})")
    ax[j].axhline(0, color="#666", lw=0.6); ax[j].set_xticks(range(0, 361, 60)); ax[j].set_title(d, loc="left")
    ax[j].set_xlabel("Bearing from gateway (degrees, 30° sectors)"); ax[j].legend(frameon=False, fontsize=8)
ax[0].set_ylabel("Mean shadowing residual (dB)")
fig.tight_layout(); fig.savefig(FG / "figE2_azimuth_sectors.png", dpi=170); plt.close(fig)
print("ok")

# figE3: RMSE vs buffer for the physics, ML and fused models (B1000 on distance-supported packets)
NAMES = {"logdist": "Log-distance (OLS)", "krige": "Log-distance + kriging", "rf_loc": "RF-loc (frozen main model)",
         "rf_bear": "RF distance + bearing", "blend": "Correlation-weighted fusion"}
STY = {"logdist": ("#8f8d86", "s"), "krige": ("#2a78d6", "o"), "rf_loc": ("#eb6834", "^"), "rf_bear": ("#1baf7a", "D"), "blend": ("#1f1f1e", "o")}
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=False)
for j, d in enumerate(DIRECTIONS):
    rows = []
    for b in (0, 500, 1000):
        o = pd.read_csv(PRED / f"oof_{d}_LOBO_B{b}.csv")
        for k in ("x01", "x02"):
            o = o.merge(pd.read_csv(X / "predictions" / f"{k}_{d}_B{b}.csv"), on="packet_id")
        if b == 1000: o = o[o.supported]
        rho = np.exp(-o.sep_m / o.krige_L_m); o["blend"] = rho * o.krige + (1 - rho) * o.rf_bear
        rows.append({m: np.sqrt(np.mean((o[m] - o.snr_db) ** 2)) for m in NAMES} | {"b": b})
    T = pd.DataFrame(rows)
    for m, lab in NAMES.items():
        c, mk = STY[m]
        ax[j].plot(T.b, T[m], marker=mk, color=c, lw=2.2 if m == "blend" else 1.4, ms=6, label=lab)
    ax[j].set_xticks([0, 500, 1000]); ax[j].set_xlabel("Buffer around test block (m)"); ax[j].set_title(d, loc="left")
    ax[j].grid(axis="y", color="#e4e3de", lw=0.6)
ax[0].set_ylabel("RMSE (dB), lower is better")
h, l = ax[0].get_legend_handles_labels()
fig.legend(h, l, frameon=False, loc="lower center", ncol=5, fontsize=8, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(FG / "figE3_fusion_vs_buffer.png", dpi=170); plt.close(fig)
print("figE3 ok")
