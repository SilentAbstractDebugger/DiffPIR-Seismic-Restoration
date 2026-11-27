# Dataset guide

Requirement: 2 synthetic + one each of real 2D land, 2D marine, 3D land, 3D marine. Selection criteria: publicly downloadable without registration, documented licence, manageable size (< 4 GB each), widely used in seismic processing/ML literature, and a clear role in the experiments. Sources and licences: `datasets/README.md`. Measured shapes are written by the pipeline to `datasets/processed/dataset_summary.json` — use those numbers in your report, not the planning values below.

| Key | Type of data | Ground truth? | How it becomes 2D sections | Experiments |
|---|---|---|---|---|
| `marmousi2` | **earth model** (Vp, ρ in depth; 13601 × 2801 grid, 1.25 m) | yes – noise-free synthetic | convolutional modelling: lateral 4× block-average → 3401 traces at 5 m; 1024 samples at 2 ms; 25 Hz Ricker | controlled denoising + trace reconstruction (true clean reference) |
| `bp2004` | **earth model** (velocity + density; 6.25 m × 12.5 m) | yes | convolutional modelling at 4 ms, 1024 samples, 15 Hz Ricker; salt bodies give very strong, complex reflectors | same; tests generalisation to salt geology |
| `alaska_31_81` | **recorded 2D land shot gathers** (1981 vibroseis/dynamite line, USGS) | no | traces grouped into shots (FieldRecord header), sorted by channel; t² gain; **common-offset sections** at 24 channels (time × shot) | controlled corruption of the field section; held-out trace reconstruction; genuine field denoising (no-reference) |
| `viking_graben` | **recorded 2D marine shot gathers** (1001 shots × 120 ch, 4 ms) | no | same as above (common-offset sections, t² gain) | same |
| `teapot_dome` | **recorded 3D land post-stack migrated volume** | no | inline slices (time × crossline), up to 1024 samples | same, slice-wise 2D |
| `f3_netherlands` | **recorded 3D marine post-stack volume** (benchmark `.npy`) | no | inline slices (time × crossline) | same, slice-wise 2D |

## Preprocessing decisions (and why)
* **Time first, traces second** in every array (display convention; the network sees time × space images).
* **Normalisation**: divide by the 99.5th percentile of |amplitude| and clip to [−1, 1] – robust to a few huge spikes, symmetric (polarity kept), reversible (scale stored in `scales.npy`). The clipped fraction is recorded per section.
* **Gain for raw shot data**: `t²` before scaling (spherical-divergence compensation), recorded in `meta.json`; not applied to migrated volumes or synthetics.
* **Grayscale → model**: native single-channel model for the seismic prior; grey→RGB replication only for the zero-shot natural-image prior.
* **Common-offset sections** (not single shot gathers) for prestack lines: they are wide images (one trace per shot) that look like stacked sections, and splitting by shot range keeps the same subsurface out of different splits.
* **Splits**: 70/15/15 % contiguous spatial blocks with a guard band of 128 traces (one patch) – or 8 inlines for 3D volumes – between them. `check_no_leakage` asserts no overlap. The same column ranges are used for all offset sections of a line.
* **Patches**: 128 × 128, stride 64 (overlapping inside a split only), optional left-right flip augmentation (time is never flipped: causality and wavelet shape matter).
* **Subsets**: quick profile caps training patches at 20 000 per dataset (random but seeded); full profile uses all. Test windows: deterministic, inside the test block, the most energetic time window (recorded in every `metrics.json` as `window`).
* **Missing values**: NaN/Inf set to 0; zero (dead) traces are counted in `meta.json`.

## Synthetic vs. field results
Synthetic: metrics against the true clean section. Field: two different questions — (a) **controlled**: we corrupt the observed field section ourselves (add noise / remove traces) and measure how well it is recovered; the field section's own noise is part of the "reference", so these numbers measure consistency, not absolute truth; (b) **genuine**: DiffPIR applied to the raw field section, judged only by no-reference diagnostics and visual inspection. Never mix the two in one table.
