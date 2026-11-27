# Experiment guide

## Profiles
| | smoke_test | quick_experiment | full_experiment |
|---|---|---|---|
| purpose | does every stage run? | first legitimate (preliminary) results | complete study |
| datasets | Marmousi2 (or the labelled fixture) | all six | all six |
| model | 1.3 M params, 64 px | 20.7 M, 128 px | 103.9 M, 128 px |
| training | 60 steps CPU / 200 steps GPU | 30 000 steps, batch 32, ≤ 20 000 patches / dataset | 200 000 steps, all patches, auto-resubmitted jobs |
| DiffPIR NFE | 10 | 100 | 100 (+ ablations 20/50/100) |
| tasks | denoise (Gaussian σ=0.1), 50 % random missing traces | same | + band-limited noise, 15 % gap |
| test sections | 1 × (128×128) | 1 per dataset × (256×256) | 2 per dataset × (512×512) |
| methods | degraded, baselines, DiffPIR seismic | + zero-shot FFHQ prior | + λ ablation, official-final-output ablation |
| field denoising | no | yes | yes |
| original paper | – | 5-image demo, 5 tasks | demo (+ optional FFHQ-100 benchmark, job 05) |

## Resource estimates (ESTIMATES, not measurements; real values are logged)
| Stage | Time | GPU memory | Storage |
|---|---|---|---|
| environment setup | 10–25 min | – | ~6 GB (`.venv`) |
| dataset + checkpoint download | 0.5–2 h | – | ~7.5 GB raw (+0.4 GB FFHQ, +2 GB ImageNet optional) |
| preprocessing | 10–40 min | – | 1–2 GB |
| original demo (5 tasks × 5 images, SR sweeps 11 λ) | 0.5–1.5 h | ~10 GB | < 0.1 GB |
| smoke test | ~1 h incl. queue | < 2 GB | < 0.1 GB |
| quick training | 1–4 h | ~6–12 GB | ~0.5 GB checkpoints |
| full training | 1–3 days (several 23.5 h jobs) | ~15–30 GB | ~3–5 GB checkpoints |
| inference (quick / full) | minutes / ~1 h | < 10 GB | 0.1 / 1 GB |
| evaluation + figures | < 30 min | – | < 1 GB |
Total storage stays well under 30 GB (quota 220 GB). `bash setup/check_storage.sh` shows actual use.

## How the numbers are made fair
* Every method sees the **same** observed section, mask and noise realisation (seed = hash of seed, dataset, task, section).
* Baseline parameters are fixed in code (`src/baselines/classical.py`) — never tuned on test data.
* DiffPIR hyper-parameters (λ=1, ζ=0.3, NFE=100) are fixed in `configs/project.yaml`; ablations are reported separately.
* Metrics on the same normalised scale (data range 2) for all methods; missing-trace metrics on the missing traces.

## Reproducing a single number
Every `results/<category>/<profile>/<dataset>/<task>/sec<k>/metrics.json` contains the dataset, window coordinates, seed, σ, all restoration settings and the prior's checkpoint file/step. Rerunning `scripts/run_inference.py` with the same profile and checkpoint recreates it (up to GPU non-determinism, see REPRODUCIBILITY.md).
