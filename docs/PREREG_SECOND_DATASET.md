# Pre-registration: confirmatory test of correlation-weighted fusion on second datasets

**Written 17 Dec 2026, before any second-dataset file was downloaded or opened.** This file must be committed and
pushed to GitHub **before** the data files are placed in the project. The commit time is the public timestamp.
Every deviation from this text needs a dated amendment (`docs/PREREG_AMENDMENTS.md`) written before the affected
result is computed.

The exploratory finding being confirmed was found post hoc on Madeira; see `exploratory/NOVELTY.md`, C2–C4.

## 1. Datasets (both CC BY 4.0, Zenodo)

| Role | Dataset | Files used |
| --- | --- | --- |
| **Primary** | Antwerp LoRaWAN (Aernouts et al.), Zenodo record 3904158, v1.3 | `lorawan_antwerp_2019_dataset.json.txt`, `lorawan_antwerp_gateway_locations.json.txt` |
| Secondary | Sálvora Archipelago LoRa (Zenodo 10.5281/zenodo.13835720) | `dataset.csv` (3 gateways; coordinates in the record description) |

The confirmatory claim rests on the primary dataset. The secondary dataset is reported as a supporting replication
whatever its result.

## 2. Data preparation rules (fixed now; geometry/counts only, no SNR inspection before splitting)

1. **Unit.** One received (message, gateway) pair with a non-missing SNR is a packet. The target is SNR (dB), the
   same as Madeira.
2. **Positions.**
   - Transmitter positions come from the dataset's ground-truth GPS fields.
   - Antwerp: drop messages with HDOP > 5 if HDOP is present.
   - Positions are projected to a local metric x/y plane (equirectangular around the dataset centroid, as in
     `common.py`).
3. **"Location".** Devices move, so a location is a **25 m × 25 m grid cell**: packets in the same cell form one
   location. This plays the role of Madeira's fixed location (grouping, floor, kriging units).
4. **Gateways.**
   - Keep gateways that have known coordinates and **≥ 500 received packets** after rules 1–3.
   - Distance = horizontal distance from the gateway to the cell's packet position. log10 d uses the packet's own
     position.
   - Bearing = gateway → packet.
5. **Spreading factor (Antwerp).** Keep only the most frequent SF if it holds ≥ 50 % of packets. Otherwise keep
   all SFs and add an SF one-hot to every model's features, and to the kriging/log-distance trend as a per-SF
   intercept.
6. **Sálvora.** All three gateways are kept, with the coordinates from the Zenodo description. Rules 2, 3 and 5
   apply.

## 3. Splits

- **250 m grid blocks**, leave-one-block-out (LOBO) with point buffers b ∈ {0, 500, 1000} m. These are the same
  definitions as `02_splits.py` / `04b_buffered.py`: training excludes every cell within b of any test cell.
- **Antwerp (compute bound).** The test blocks are a random sample of **150 blocks** that contain ≥ 1 cell,
  drawn with `numpy.random.default_rng(20251028)` from the sorted block list. Training always uses all other
  eligible cells.
- **Sálvora.** All blocks.
- **Primary far buffer: 500 m.** 1,000 m is secondary and is reported on distance-supported packets
  (|Δlog10 d| ≤ 0.1, as amendment A4).

## 4. Models (exactly as in the Madeira scripts; no tuning on the new data)

- **logdist:** per-gateway OLS of SNR on log10 d.
- **rf_dist:** RF on log10 d + gateway one-hot. 200 trees, min_samples_leaf 50, max_features 1.0.
- **rf_loc:** RF on log10 d, sin/cos bearing, gateway one-hot, x, y. 200 trees, min_samples_leaf 20,
  max_features 0.5.
- **rf_bear:** RF on log10 d, sin/cos bearing, gateway one-hot, with the rf_loc hyperparameters.
- **krige:**
  - `x02_kriging_baseline.py`: logdist trend + simple kriging of the cell-mean residual.
  - Covariance: exponential plus nugget, with per-cell noise σ_n²/K. Fitted by GP marginal likelihood on the
    training cells only.
  - Antwerp compute cap: at most **1,500** training cells per gateway, chosen as the nearest to the test block's
    centroid (local kriging).
- **fusion (the rule under test):** ŷ = ρ·ŷ_krige + (1 − ρ)·ŷ_rf_bear.
  - ρ = exp(−s / L).
  - s: distance from the test cell to the nearest training cell.
  - L: the kriging range fitted on that block's training data, for that gateway.
  - Nothing is tuned.

## 5. Inference

- **Paired block bootstrap.** 2,000 replicates, resampling 500 m blocks of the test cells. The same draws are used
  for all models within a dataset.
- **Seed.** 20251028.
- **Uplink only.** Both datasets are uplink. Madeira downlink is not part of this test.

## 6. Confirmatory hypotheses (primary dataset; α = 0.05 two-sided CIs; no multiplicity correction claimed)

| ID | Statement | Supported if |
| --- | --- | --- |
| **HF1** | Near regime: fusion beats the location-aware RF | 95 % CI of RMSE(fusion) − RMSE(rf_loc) at **B0** lies entirely below 0 |
| **HF2** | Far regime: fusion is non-inferior to the location-aware RF | Upper 95 % CI of RMSE(fusion) − RMSE(rf_loc) at **B500** < **+0.25 dB** |
| **HF3** | Fusion beats kriging when extrapolating | 95 % CI of RMSE(fusion) − RMSE(krige) at **B500** entirely below 0 |
| HF4 (secondary) | Crossover: kriging better than rf_loc at B0 and worse at B500 | CI of RMSE(rf_loc) − RMSE(krige) > 0 at B0 and < 0 at B500 |

- **The fusion claim** ("best or tied-best across regimes") is confirmed only if **HF1, HF2 and HF3 are all
  supported** on Antwerp.
- **Anything else** is reported as is: partial support, or not confirmed.
- **Sálvora** results are reported for HF1–HF4 with the same rules, as supporting evidence only.

## 7. Reporting rules

- All four buffers' RMSE tables are reported, together with per-gateway results for gateways with ≥ 2,000 test
  packets.
- Negative or partial results are reported in the paper.
- No change to the fusion rule, models, buffers or thresholds after seeing second-dataset results. Changes would
  only be allowed as clearly labelled exploratory analyses.
