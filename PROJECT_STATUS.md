# Project status (at delivery, 26 Nov 2026)

**Summary:** all code, automation and documentation are implemented and tested on CPU in the build environment. **No experiment has run on the department GPU yet; no dataset or checkpoint has been downloaded; no scientific result exists.** Live status after you start: `bash check_progress.sh` (reads `logs/progress_manifest.json`). Machine-readable version of this table: `PROJECT_STATUS.json`.

Legend: **IT** implemented and tested (CPU, build machine) · **IU** implemented, needs user execution on the server · **BD** blocked by data/network not reachable from the build machine · **BS** blocked by server access (not available to the builder)

| Component | Status | Evidence / next action |
|---|---|---|
| Official DiffPIR code copied unmodified + commit recorded | IT | `original_diffpir/ORIGIN.txt`, SHA256 check test |
| Official script driver (`reproduce_original.py`) | IT (CPU, random weights, 2 steps — wiring only) | TEST_REPORT §3 · real run: job 04 (IU, needs FFHQ checkpoint) |
| Original demo reproduction results | BS | job 04 |
| FFHQ-100 benchmark reproduction | IU + manual data | GPU_SERVER_GUIDE §7 |
| Dataset definitions (6, verified sources) | IT (config parse) / BD (URLs not reachable here) | `--check-urls` in job 02 |
| Download/resume/verify/extract | IT (local HTTP server, interruption + MD5 test) | job 02 |
| SEG-Y readers (2D model, prestack, 3D) + builders | IT on synthetic SEG-Y/NumPy files with the real layouts | real files: job 03 |
| Forward modelling, normalisation, patches, splits, leakage check | IT | unit tests |
| Seismic U-Net (official class), training, EMA, resume, time-budget stop, signal handling | IT (CPU) | job 07/08 on GPU (BS) |
| DiffPIR sampler (seismic operators) | IT: prior step = official to 6e-8; schedule/sequence identical; FFT solver = official; oracle tests | – |
| Zero-shot natural-image prior path | IT (channel handling; random-weight checkpoint) | needs FFHQ checkpoint |
| Baselines (band-pass, f-x, linear, POCS, Wiener) | IT | – |
| Metrics (+ no-reference field diagnostics) | IT (known values) | – |
| Experiment runner, evaluation, figures, tables | IT end-to-end on the labelled test fixture | real data: jobs 10–12 |
| Slurm jobs + orchestration (chain, skip completed, resubmission, post-training hand-off) | IT with simulated `sbatch` (logic) + `bash -n`; resources checked against limits | real Slurm: BS |
| Environment setup script | IU (logic reviewed; not executable here: no Slurm/conda/GPU) | job 01 |
| Windows PowerShell scripts | IU (reviewed manually; no PowerShell on the build machine) | WINDOWS guide A–C |
| Remote installer / results packer / final ZIP packager | IT | – |
| Seismic training results | BS | job 08 |
| Seismic restoration results (6 datasets) | BS | jobs 10–12 |
| Manuscript | not started — **must be written by you** (no AI) | `report/` |
| Presentation | outline + viva bank ready; slides to be made by you | `presentation/` |

Required next actions: GPU_SERVER_GUIDE.md parts 3 → 5 → 6.
