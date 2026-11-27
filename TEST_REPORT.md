# Test report

Build/test machine: Linux x86-64 container, 2 CPU cores, **no GPU**, Python 3.13, PyTorch 2.x CPU build, outbound network restricted to package indexes and GitHub (dataset/checkpoint hosts, the GPU server and Slurm were **not** reachable). Date: 26 Nov 2026.

## 1. Automated test-suite (`pytest -q tests`) — 61 passed, 0 failed
| File | What is verified |
|---|---|
| `test_environment.py` | imports; all profiles/stage configs parse and are consistent (image size = patch size, tasks exist, Slurm resources within department limits); exactly 2 synthetic + one of each field category; **official code unmodified** (SHA256 of all 49 files) |
| `test_dataset_loading.py` | SEG-Y readers on generated files: 2D model orientation/dt, 3D inline/crossline binning, shot grouping + channel sorting; patch dataset; **resumable download** (interrupted `.part` resumed via HTTP Range from a local server) + MD5 verification + corrupt-file quarantine; zip path-traversal rejected |
| `test_preprocessing.py` | normalisation exact inverse + polarity; tile/merge round trip (incl. inputs smaller than a tile); lateral and slice splits with guard bands; leakage detector; **forward model** (interface at 1000 m / 2000 m/s → peak at 1.0 s, r = 0.2); velocity-unit detection; **every dataset builder** on files with the real names/layouts (Marmousi2 SEG-Y, Viking prestack SEG-Y, Teapot 3D SEG-Y, F3 `.npy`) |
| `test_model_loading.py` | seismic U-Net shapes (learned σ doubles channels); quick/full configs build; our pretrained builder has **exactly the official state-dict keys and shapes**; seismic checkpoint save/load round trip |
| `test_diffusion.py` | schedule **bit-identical** to the official float32 arithmetic; quad timestep sequence identical; q_sample statistics; **our denoiser = official `utils_model.model_fn` (pred_xstart)** to 1e-5 (measured 6e-8); loss backward |
| `test_degradation.py` | noise level/determinism; band-limited noise spectrum; trace masks (whole traces, gap contiguity); trace-mask data step honours observed traces; denoise closed form; **vertical-blur FFT data step = official `utils_sisr.data_solution`** |
| `test_metrics.py` | PSNR/SNR/RMSE/MAE/relative error/SNR-gain on hand-computable cases; SSIM identity; region metrics; field diagnostic detects signal leakage; baselines improve known cases (f-x > +3 dB, linear interp > +10 dB, POCS > +5 dB) |
| `test_inference.py` | DiffPIR with an **oracle prior** beats the observation by > 10 dB, honours observed traces exactly; official final-output mode also consistent; tiling shapes; zero-shot 1↔3 channel handling; test windows inside the test split |
| `test_checkpoint_resume.py` | train → stop → resume continues from the saved step (6 → 9) with monotonic logs; time-budget stop returns exit code 3; changed model config is refused |
| `test_end_to_end.py` | fixture → train → inference (baselines + DiffPIR) → metrics files; every script's `--help`; **remote installer** (checksum refusal, fresh install, update that preserves results, CRLF fix); all shell scripts `bash -n` + no CRLF; every `#SBATCH` request ≤ 40 CPUs, ≤ 4 GB/CPU, ≤ 1 GPU, < 24 h |

## 2. Integration runs (beyond unit tests)
| Run | Result |
|---|---|
| `bash run_smoke_test.sh --here` in a clean copy (no venv, no data) | completed: download attempted (blocked → reported), fallback to labelled fixture, training 60 steps, inference, evaluation, 28 figures, tables |
| `run_pipeline.sh quick_experiment` with a simulated `sbatch` | 7 jobs in the correct strict `afterok` chain; stage 08 flagged for post-training hand-off |
| `slurm_jobs/08_seismic_training.sh`, time budget 0 | resumed from step 60, stopped at 61, exit 3, **resubmitted itself** with `afterany:<own id>` |
| same, `USR1` sent to the batch shell (Slurm's pre-timeout signal) | forwarded to Python, checkpoint at the current step, exit 3, resubmission, no orphan process |
| same, training finishing with `DIFFPIR_POST_TRAIN=1` | submitted stages 10 → 11 → 12 with correct dependencies |
| `reproduce_original.py --mode demo` with a **random-weight** FFHQ-architecture checkpoint, 2 steps, CPU, LPIPS off | the **unmodified official `main_ddpir.py`** ran all five tasks (incl. motion blur via fetched `motionblur`, SR 11-λ sweep); logs parsed; effective λ/ζ verified equal to the paper's (e.g. motion: λ 7, ζ 0.4); CSV + original-demo figure produced. Numbers meaningless by design (labelled "PIPELINE TEST ONLY") |
| `download_checkpoints.py --verify-only` on that file | SHA256 recorded, strict load into the official architecture (93.56 M params, 6 output channels), symlink into `model_zoo/` |
| `package_submission.py` | refuses: no manuscript; template marker still present; no declaration; incomplete experiments. With dummy manuscript + `--allow-incomplete`: 55 MB ZIP, integrity checked, `INCOMPLETE_STATUS.md` + `SUBMISSION_STATUS.json` inside |
| `setup/pack_results.py` | results ZIP + SHA256 file |
| static checks | `pyflakes` (only intentional `_bootstrap` imports), `compileall`, YAML/JSON/notebook JSON parse |

## 3. Errors found during testing and fixed
1. Validation split emptier than one patch for small sections → fixture widened; trainer error message explains it.
2. Global stop flag leaked between in-process training runs → reset at start.
3. Schedule computed in float64 differed from the official float32 at high t → now identical.
4. Result-path bug when data/results live outside the project (`DIFFPIR_DATA_DIR`) → relative paths fixed in runner, scripts and packager.
5. **Official final output (x_t at t = 1) caps seismic SNR** (oracle test: 12.7 dB) → seismic default returns x̂0 plus a final data step; official behaviour kept as an option/ablation.
6. x̂0 output alone lost observation consistency on observed traces → final data step added (test asserts exact consistency).
7. Downloads retried 8× on permanent HTTP 4xx → fail fast.
8. `USR1` forwarding failed when `python` was a shell function (no-venv fallback) and left an orphan trainer → jobs call the interpreter binary; DataLoader workers reset signal handlers.
9. Packager reported unprocessed datasets as licence exclusions → separate categories.
10. Overlapping titles in figures → constrained layout.
11. Official default configs ≠ paper λ/ζ → reproduction configs set to the paper's effective values; `matches_paper_setting` recorded per run.
12. POCS test used regular decimation (aliasing makes POCS fail by design) → test uses random decimation as in the literature.
13. Manual PowerShell review: Windows PowerShell 5.1 `Compress-Archive` (fallback upload path) stores backslashes in ZIP entry names → the remote installer now normalises them (tested with such a ZIP).
14. Manual PowerShell review: `"$dest\"` would break `scp.exe` argument parsing for Windows user names containing spaces → trailing backslash removed.

## 4. Not tested here (and why)
| Item | Reason | How to verify on the department server |
|---|---|---|
| GPU/CUDA execution, bf16 autocast, GPU memory | no GPU | job 00 (nvidia-smi) and job 01 (CUDA test + full pytest) |
| Python 3.10 + torch 2.3.1 pinned stack | build machine has Python 3.13 | job 01 runs all 61 tests in `.venv` |
| `setup_environment.sh` (conda/venv/Miniforge branches, pip from the CUDA index) | no Slurm/conda, restricted network | job 01 log `logs/setup_environment_*.log` |
| Real Slurm submission, partitions, dependencies, `--signal` delivery | no Slurm | `bash run_smoke_test.sh`, then `bash check_progress.sh smoke_test` |
| Dataset URLs and real files (sizes, headers, geometry) | hosts blocked | job 02 (`--check-urls`, MD5 for F3), `inspect_datasets.py`, `datasets/inspection_report.json` |
| Real pretrained checkpoints, LPIPS VGG download, FID | hosts blocked | job 02 (`download_checkpoints.py`), job 04 |
| PowerShell scripts | no PowerShell available (installation was not permitted in the build sandbox) | WINDOWS_BEGINNER_GUIDE parts A–C; `check_windows.ps1` first |
| Training quality / restoration quality on real data | requires GPU + data | quick experiment; read `results/metrics/quick_experiment/factual_summary.md` |

## 5. Remaining compatibility risks
* PyTorch CUDA wheels vs the server driver (handled: auto-switch to CUDA 11.8 wheels for drivers < 530; override documented).
* Compute nodes without internet (documented fallback).
* Non-standard SEG-Y headers in a field file (reader falls back to manual binning; geometry printed for checking).
* Google Drive download limits for the FFHQ checkpoint (manual fallback documented).

## 6. Delivery ZIP check
The READY_TO_RUN ZIP is built from a clean export (no test outputs, no data, no checkpoints), extracted into a fresh directory with `python3 -m zipfile -e`, and then checked inside the extracted copy: `validate_outputs.py --check-original` (YES) and the full test-suite (61 passed). `bash run_smoke_test.sh --here` was also run to completion inside an extracted copy of the build. Size and SHA256 of the delivered ZIP are given in the delivery message (and can be recomputed with `Get-FileHash` on Windows).
