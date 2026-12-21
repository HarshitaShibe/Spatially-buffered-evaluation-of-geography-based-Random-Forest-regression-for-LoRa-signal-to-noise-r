"""EXPLORATORY figure: figE4, path-loss RMSE vs buffer for all models (from results/E5_pathloss_rmse.csv)."""
from pathlib import Path
import pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
X = Path(__file__).resolve().parent
R = pd.read_csv(X / "results" / "E5_pathloss_rmse.csv")
R = R[(R.gateway == "all") & (((R.subset == "all") & (R.buffer_m < 1000)) | (R.subset == "B1000_supported"))]
NAMES = {"logdist": "Log-distance (OLS)", "krige": "Log-distance + kriging", "rf_loc": "RF-loc",
         "rf_bear": "RF distance + bearing", "blend": "Correlation-weighted fusion"}
STY = {"logdist": ("#8f8d86", "s"), "krige": ("#2a78d6", "o"), "rf_loc": ("#eb6834", "^"), "rf_bear": ("#1baf7a", "D"), "blend": ("#1f1f1e", "o")}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
for j, d in enumerate(["Uplink", "Downlink"]):
    T = R[R.direction == d].sort_values("buffer_m")
    for m, lab in NAMES.items():
        c, mk = STY[m]; ax[j].plot(T.buffer_m, T[m], marker=mk, color=c, lw=2.2 if m == "blend" else 1.4, ms=6, label=lab)
    ax[j].set_xticks([0, 500, 1000]); ax[j].set_xlabel("Buffer around test block (m)"); ax[j].set_title(f"Path loss, {d}", loc="left")
    ax[j].grid(axis="y", color="#e4e3de", lw=0.6)
ax[0].set_ylabel("Path-loss RMSE (dB), lower is better")
h, l = ax[0].get_legend_handles_labels()
fig.legend(h, l, frameon=False, loc="lower center", ncol=5, fontsize=8, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(X / "figures" / "figE4_pathloss_vs_buffer.png", dpi=170)
print("ok")
