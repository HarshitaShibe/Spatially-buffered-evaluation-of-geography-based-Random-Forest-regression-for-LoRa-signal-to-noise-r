# Novelty for the conference version (exploratory, post hoc — updated 17 Dec 2026)

Everything in `exploratory/` is **post hoc**. It changes no frozen output, verdict or number. The frozen H1
verdict (inconclusive, hyperparameter-sensitive) stays as reported. All numbers below come from
`exploratory/results/*.csv`. `x03_analysis.py` rebuilds the frozen bootstrap with the same seed and reproduces
the frozen Δloc exactly (−1.517 / −0.818 uplink at B0 / B500), so every new comparison uses the frozen pairing.

## Novelty in one sentence

Kriging (a classical shadowing model) is the best LoRa SNR predictor near measured locations, and a
distance-and-bearing Random Forest is the best far from them. A fusion of the two, weighted by the shadowing
correlation at the test point's distance from the training data and with no tuned parameter, is best or
tied-best at every distance from the training data.

## Proposed title

**Correlation-Weighted Fusion of Kriging and Random Forests for LoRa SNR Prediction at Measured and Unmeasured
Locations**

(Alternative: *Shadowing Memory or Transferable Structure? A Spatially Buffered Study of LoRa SNR Prediction*.)

## What the literature already has (IEEE Xplore, Springer/Nature, Consensus searches, 17 Dec 2026)

| Already published | Source (abstract / summary read) | What we must not claim |
| --- | --- | --- |
| ML vs ordinary kriging for coverage / REM | García et al., *IEEE Access* 2023 (k-fold CV) | "first ML vs kriging comparison" |
| Kriging/GPR shadow-fading gain shrinks once held-out segments exceed the decorrelation distance | Rifo et al., *Sci. Rep.* 2026, 18 GHz, one 70 m LoS street canyon, blocked CV | "first to link the gain to the decorrelation distance" |
| Spatially blocked validation for received-signal ML | "Roads", *Telecommun. Syst.* (Springer) 2026; Rifo 2026 | "first spatial CV in radio ML" |
| Anisotropic (azimuth-dependent) shadowing correlation improves kriging | Sasaki et al., PIMRC 2024 | "first to use azimuth" |
| RF for LoRaWAN SNR with unseen-device / unseen-distance holdouts | Bodapati et al., *IEEE Access* 2026 | "first robust LoRa SNR ML" |
| RF + residual kriging hybrids, spatial CV | Geoscience: Hengl 2018 (*PeerJ*), Sekulić 2020 (*Remote Sensing*), Springer/Nature RF-RK papers | "first RF-kriging hybrid" |

**What we did not find (a "not found", not a "first"):**
- a city-scale LoRa study that compares ML and geostatistical channel models as a function of the distance to
  the nearest training location;
- one that identifies what transfers beyond the decorrelation distance;
- one that proposes a fusion that is best in both regimes.

## Contributions

**C1. Spatially buffered evaluation** (frozen work). Random splits are optimistic (RF-loc RMSE 3.61 → 6.92 dB
uplink at a 500 m buffer). Δloc shrinks from −1.52 to −0.82 dB.

**C2. Regime crossover between the channel model and ML** (`E3`, `figE3`). The geostatistical baseline is the
log-distance trend plus exponential (Gudmundson) kriging, fitted on the training locations of each block only.

| RF-loc − kriging (dB) [95% CI] | B0 | B500 | B1000 (supported) |
| --- | --- | --- | --- |
| Uplink | +0.16 [+0.05, +0.25] (kriging better) | −0.49 [−0.89, −0.11] (RF better) | −0.43 [−0.87, −0.03] |
| Downlink | +0.11 [+0.04, +0.18] (kriging better) | −0.39 [−0.82, +0.04] | −0.34 [−0.88, +0.13] |

**C3. What transfers is gateway-specific directional structure, and a smooth parametric anisotropy does not
capture it** (`x01`, `x05`, `E3`, `E4`, `figE1`, `figE2`).
- **Correlation lengths.** Disattenuated shadowing correlation lengths are 96–215 m at GA/GB and 362–395 m at GC.
  At GA/GB the location gain is ≈ 0 from 500 m on; at GC it stays at −1.9 to −2.3 dB at 500–1,000 m.
- **Bearing vs coordinates.** An RF with distance + bearing only (no coordinates) matches the full RF-loc at
  B500: rf_bear − rf_loc = −0.09 [−0.19, +0.02] uplink. It beats coordinates-only at B500 uplink: −0.49
  [−0.68, −0.28].
- **Sector structure.** 30° bearing sectors explain 35–37 % of shadowing variance at GC.
- **Negative result.** Kriging with a harmonic bearing trend (log-distance + sin/cos of bearing and of twice the
  bearing, then kriging; cf. Sasaki 2024) is no better than isotropic kriging at B0 (−0.00 / −0.01 dB). It is
  **much worse when extrapolating**: +1.81 [+0.91, +2.80] uplink and +2.36 [+0.98, +3.92] downlink vs isotropic
  kriging at B1000. The transferable structure is sharp and distance-dependent, and the RF captures it where a
  smooth trend does not.
- **Wording.** We do not attribute this to terrain or buildings (no terrain data). Caveat: GA also has sector
  structure (η² ≈ 0.25) but no transferable gain.

**C4. Correlation-weighted fusion: best or tied-best at every distance** (method contribution; `x03`, `figE3`).
- **Rule.** ŷ = ρ·ŷ_krige + (1 − ρ)·ŷ_RF-bear, with ρ = exp(−s / L).
  - s: distance from the test location to the nearest training location (geometry only, known at prediction time).
  - L: the kriging range fitted on the training data of that block.
- **No tuned parameter**, so there is no selection bias.

| Fusion minus … (dB) [95% CI] | B0 | B500 | B1000 (supported) |
| --- | --- | --- | --- |
| RF-loc, uplink | **−0.21 [−0.29, −0.12]** | −0.10 [−0.21, +0.01] | +0.01 [−0.16, +0.22] |
| RF-loc, downlink | **−0.15 [−0.21, −0.10]** | −0.05 [−0.27, +0.15] | +0.01 [−0.18, +0.19] |
| Kriging, uplink | **−0.05 [−0.09, −0.01]** | **−0.60 [−0.95, −0.23]** | **−0.42 [−0.78, −0.07]** |
| Kriging, downlink | **−0.04 [−0.07, −0.01]** | **−0.44 [−0.83, −0.07]** | −0.33 [−0.81, +0.07] |

RMSE, uplink:

| | B0 | B500 | B1000 |
| --- | --- | --- | --- |
| Fusion | 5.37 | 6.81 | 7.80 |
| RF-loc | 5.58 | 6.92 | 7.79 |
| Kriging | 5.43 | 7.41 | 8.23 |
| Log-distance | 7.03 | 7.71 | 8.11 |

The fusion is never significantly worse than any baseline in any direction or buffer (all-gateway rows). Per
gateway, GC at B1000 is +0.24 / +0.25 vs RF-loc (n.s.).

Honest size check: the gains are modest (0.05–0.6 dB). The contribution is a regime-robust model with a
physical rule, not a large accuracy jump.

**C6. The same regime crossover and fusion result hold for path loss** (`x06_pathloss_target.py`, `E5`,
`figE4`).
- **Target.** Per-location path loss from linear-mean ESP (same method as `09`, which reproduces the base paper's
  Table 3). 2,903 location × gateway rows per direction; the 13 packets without RSSI are dropped.
- **Splits.** The same LOBO splits and bootstrap.
- **One declared difference.** RF min_samples_leaf = 5, because each row is a location, not a packet.
- **Sanity check.** Log-distance RMSE at 0 m is 11.9 dB (uplink), matching the base paper's ≈ 12 dB.

| Path loss (dB) [95% CI] | B0 | B500 | B1000 (supported) |
| --- | --- | --- | --- |
| RF-loc − kriging, uplink | **+1.03 [+0.53, +1.46]** (kriging better) | **−1.73 [−2.82, −0.54]** | **−1.21 [−2.32, −0.23]** |
| RF-loc − kriging, downlink | **+0.99 [+0.53, +1.42]** | **−1.61 [−2.60, −0.50]** | **−1.18 [−2.34, −0.14]** |
| Fusion − RF-loc, uplink | **−1.02 [−1.41, −0.57]** | −0.13 [−0.39, +0.14] | −0.01 [−0.40, +0.36] |
| Fusion − RF-loc, downlink | **−0.96 [−1.36, −0.57]** | −0.08 [−0.35, +0.15] | −0.08 [−0.48, +0.29] |
| Fusion − kriging, uplink | +0.02 [−0.09, +0.11] | **−1.86 [−2.87, −0.72]** | **−1.22 [−2.24, −0.34]** |
| Fusion − kriging, downlink | +0.03 [−0.06, +0.11] | **−1.69 [−2.58, −0.64]** | **−1.26 [−2.36, −0.35]** |

RMSE, uplink:

| | B0 | B500 | B1000 |
| --- | --- | --- | --- |
| Fusion | 7.82 | 11.27 | 11.50 |
| RF-loc | 8.84 | 11.40 | 11.51 |
| Kriging | 7.81 | 13.13 | 12.72 |
| Log-distance | 11.90 | 14.12 | 12.90 |

In figE4, B1000 uses only the distance-supported subset, so its absolute values are not directly comparable
with B0/B500.

What the path-loss results add:
- **Larger effects than SNR.** For path loss the regime effects are about 1–2 dB, against 0.05–0.6 dB for SNR.
- **The fusion is never significantly worse than any baseline**, for both targets.
- **The location gain for path loss persists at all gateways** (rf_loc − rf_dist ≈ −1.8 to −2.0 dB at 1,000 m).
  For SNR it was GC only, so this part of C3 is target-specific.

**C5. Practical planning rule.** Compute the shadowing correlation length from the measurements:
- near measured points, trust kriging;
- far from them, trust a compact distance + bearing model;
- in between, blend by ρ(s).

## Also tried (report briefly as negative results)

- **RF trend + residual kriging hybrid** (`x05_hybrid_models.py rfrk`, grouped out-of-fold residuals). It sits
  between the two specialists and is not best anywhere: uplink B0 5.52 (vs kriging 5.43); B500 6.95 uplink and
  6.25 downlink (vs RF-bear 6.83 / 6.11). The run was stopped after uplink B0 / B500 and downlink B500, because
  the fusion dominated.
- **Harmonic-bearing (anisotropic-trend) kriging:** see C3.

## Before submission

0. **Confirmatory protocol written:** `docs/PREREG_SECOND_DATASET.md` (17 Dec 2026). It covers Antwerp (primary)
   and Sálvora (secondary), with hypotheses HF1–HF4 and a fixed fusion rule. Push it to GitHub before downloading
   the data.
1. **Second dataset** (biggest weakness). Zenodo/Mendeley/MDPI are blocked from the analysis workspace, so it
   must be downloaded on the laptop, e.g. Brno LoRaWAN (Mašek et al., *Data* 2021: 303 locations, 20 gateways,
   868 MHz). Check that C2–C4 replicate.
2. **Full-text check** of Rifo 2026, the "Roads" 2026 paper (page fetch failed), Bodapati 2026, García 2023 and
   Sasaki 2024 before citing. Add them to the .bib with verification levels.
3. Report all of the above as exploratory. A confirmatory claim needs the second dataset with the fusion rule
   fixed in advance.

## Files (exploratory/)

| File | What it does |
| --- | --- |
| `x01_feature_ablation.py` | RF with bearing-only / xy-only features, same LOBO splits and hyperparameters |
| `x02_kriging_baseline.py` | Log-distance + exponential kriging, fitted on training locations only |
| `x05_hybrid_models.py` | `aniso`: harmonic-bearing trend + kriging; `rfrk`: RF-bear trend + residual kriging |
| `x03_analysis.py` | Correlogram + Gudmundson fit (E1), gain vs separation (E2), paired bootstrap incl. fusion (E3), bearing sectors (E4) |
| `x04_figures.py` | figE1 (correlation vs gain), figE2 (bearing sectors), figE3 (all models vs buffer, incl. fusion) |
| `results/E1–E4*.csv` | All numbers above |
