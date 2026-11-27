# Reproducibility (incl. the demonstration on Ms. Ekta Yadav's system)

## What is fixed and recorded
| Item | Where |
|---|---|
| Original code | `original_diffpir/` = commit `2a9898129a1b274131b98746e5b364bc20adc1e1`, unmodified (`python scripts/validate_outputs.py --check-original`) |
| Environment | Python 3.10, torch 2.3.1 (CUDA 12.1 wheels), pinned `requirements.txt`; actual installed versions in `logs/environment_manifest.txt/.json` |
| Datasets | URLs + licences in `configs/datasets.yaml`; downloaded sizes + SHA256 in `datasets/dataset_manifest.json`; measured geometry in `datasets/inspection_report.json`; preprocessing parameters + splits in `datasets/processed/*/meta.json`, `datasets/splits/*.json` |
| Checkpoints | `checkpoints/checkpoint_manifest.json` (source, SHA256, load test); trained prior `checkpoints/seismic/<profile>/ema_best.pt` (contains its model config) |
| Configuration | resolved configs saved per run: `logs/<profile>/train_config_resolved.yaml`, `inference_config_resolved.yaml`; each result `metrics.json` stores the restoration settings, window, seed |
| Seeds | `project.seed: 42`; per-experiment seeds derived deterministically from (seed, dataset, task, section); official demo uses its own `seed: 42` |
| Commands | this file + `GPU_SERVER_GUIDE.md`; every stage logs to `logs/` |

No path depends on a Windows username, an SSH account or an absolute location: everything is relative to the project folder (data can be moved with `DIFFPIR_DATA_DIR`). No credentials are stored anywhere.

## Another authorised user (e.g. Ms. Ekta Yadav)
1. **Receive** `DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip` (contains code, configs, permitted processed datasets, trained checkpoint, results, logs, report).
2. **Extract**: on Linux `python3 -m zipfile -e DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip ~/` → `~/DiffPIR_Seismic_Project`. (On a Windows laptop first: Explorer → Extract All; to use a GPU server, upload with `setup\transfer_project.ps1 -User <their_account> -ZipPath <zip>`.)
3. **Environment**: `sbatch slurm_jobs/01_environment_test.sh` on a Slurm cluster, or `DIFFPIR_ALLOW_LOGIN_NODE=1 bash setup/setup_environment.sh` on a workstation with a GPU.
4. **Datasets**: included processed data are used directly. For datasets left out for licence reasons (listed in `SUBMISSION_STATUS.json`): `python scripts/download_datasets.py --datasets <keys>` then `python scripts/preprocess_datasets.py --datasets <keys>` – the manifest SHA256 values confirm identical files.
5. **Checkpoints**: the trained seismic prior is in `checkpoints/seismic/<profile>/`; the zero-shot/original prior: `python scripts/download_checkpoints.py` (compare SHA256 with the manifest).
6. **Inference-only reproduction (no training)**:
   ```bash
   bash run_pipeline.sh quick_experiment --stages "10 11 12" --rerun
   ```
   (Slurm) or, inside a GPU session, `source setup/activate.sh && python scripts/run_inference.py --profile quick_experiment && python scripts/evaluate_results.py --profile quick_experiment && python scripts/generate_figures.py --profile quick_experiment && python scripts/generate_tables.py --profile quick_experiment`.
7. **Reproduce metrics**: compare the new `results/metrics/<profile>/dataset_level_metrics.csv` with the submitted one.
8. **Regenerate figures**: `python scripts/generate_figures.py --profile <profile>` (works from saved arrays only; no GPU).
9. **Verify**: `python scripts/validate_outputs.py --profile <profile>` and `pytest -q tests`.
Original-paper demo: `python scripts/reproduce_original.py --mode demo` (needs the FFHQ checkpoint).

## Expected numerical differences
* GPU kernels (cuDNN convolution algorithms, bf16 autocast, atomic adds) are not bit-deterministic: retraining gives slightly different weights; re-running inference with the **same** checkpoint on the same GPU type typically agrees to within small fractions of a dB, on a different GPU/driver/library slightly more. The random numbers of DiffPIR are seeded per tile (`torch.Generator`), so remaining differences come from floating-point arithmetic.
* Colab uses different library versions (pipeline check only).
* The FFHQ-100 benchmark depends on how the 1024² FFHQ images are resized to 256² (Lanczos here; the authors' exact procedure is not documented).

## Storage budget (estimates)
raw datasets ~7.5 GB · processed ~2 GB · `.venv` ~6 GB · pretrained checkpoints 0.4 GB (+2 GB ImageNet) · training states ≤ 5 GB · results ≤ 3 GB · final ZIP ≤ 3 GB → < 30 GB of the 220 GB quota.
