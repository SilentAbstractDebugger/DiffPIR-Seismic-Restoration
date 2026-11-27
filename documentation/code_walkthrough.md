# Code walkthrough

Execution flow: **dataset acquisition → preprocessing → DataLoader → model → diffusion → training loss → optimisation → checkpoint → restoration → evaluation → figures.**

## A. Original authors' code (`original_diffpir/`, unchanged, verified by SHA256)
| File | Role |
|---|---|
| `main_ddpir.py` | config-driven DiffPIR for SR / deblur / inpaint (used by `scripts/reproduce_original.py`) |
| `main_ddpir_sisr.py`, `main_ddpir_deblur.py`, `main_ddpir_inpainting.py` | older stand-alone versions of the same three tasks |
| `configs/{sisr,deblur,inpaint}.yaml` | official hyper-parameters (we copy them and change only test set / noise / mask type) |
| `guided_diffusion/` | OpenAI U-Net (`unet.py`), diffusion maths (`gaussian_diffusion.py`), constructors (`script_util.py`) — imported by our code |
| `utils/utils_model.py` | `model_fn` (prior step), `find_nearest`, `create_argparser` (official model defaults) |
| `utils/utils_sisr.py` | FFT closed-form data step (`pre_calculate`, `data_solution`) |
| `utils/utils_inpaint.py`, `utils_deblur.py`, `utils_image.py` | masks, blur kernels, image I/O and PSNR |

## B. Seismic project code (`src/`)
| File | Inputs → outputs | Key functions | Called by | Concept |
|---|---|---|---|---|
| `utils/config.py` | YAML files + `--set` → one dict | `load_config`, `path`, `profile_dir` | every script | central configuration |
| `utils/progress.py` | stage events → `logs/progress_manifest.json` | `Progress`, `tracked_stage` | scripts | completion tracking |
| `utils/storage.py` | quota/du → bytes | `ensure_space`, `storage_report` | download/preprocess | 220 GB budget |
| `datasets/download.py` | URL → verified file | `download` (resume, size/MD5), `extract` (safe), `gunzip`, `check_url` | `download_datasets.py`, `download_checkpoints.py` | acquisition |
| `datasets/segy_io.py` | SEG-Y → arrays | `inspect_segy`, `read_model_2d`, `read_prestack_2d` (shot grouping), `read_poststack_3d` (inline/xline binning) | builders, inspect | SEG-Y geometry |
| `preprocessing/forward_model.py` | v, ρ (depth) → section (time) | `synthesize`, `ricker`, `depth_to_time_reflectivity` | `build_synthetic` | convolutional modelling |
| `preprocessing/normalization.py` | section → [−1,1] + scale | `normalize_section`, `denormalize_section`, `time_gain` | builders | reversible, polarity-preserving scaling |
| `preprocessing/builders.py` | raw files → `(S,T,X)` sections + meta | `build_synthetic`, `build_prestack_2d` (common-offset), `build_poststack_3d` (inline slices), `build_fixture` | `preprocess_datasets.py` | data preparation |
| `preprocessing/splits.py` | sections → train/val/test blocks | `lateral_split`, `slice_split`, `patch_index`, `check_no_leakage` | preprocess, dataset | leakage control |
| `preprocessing/patches.py` | section ↔ tiles | `extract_tiles`, `merge_tiles` (Hann blending) | tiling | patch processing |
| `datasets/seismic_dataset.py` | processed data → `(1,P,P)` tensors | `SeismicPatchDataset`, `resolve_datasets` | trainer | DataLoader |
| `models/unet_factory.py` | config → `UNetModel` | `build_seismic_unet`, `build_pretrained_unet`, `load_pretrained`, `load_seismic` | trainer, runner | network |
| `diffusion/schedule.py` | — → β, ᾱ, σ̄ | `Schedule.q_sample`, `predict_x0`, `nearest_t`, `sampling_sequence` | trainer, sampler | DDPM schedule |
| `training/trainer.py` | patches → checkpoints + logs | `train`, `validate`, `EMA` | `train_seismic.py` | L_simple, AdamW, EMA, resume |
| `degradation/operators.py` | clean → observed; operator H | `degrade`, `Denoise`, `TraceMask`, `VerticalBlur`, noise generators | runner, tiling | forward models + data steps |
| `restoration/diffpir.py` | y, H, prior → restored | `make_denoiser` (prior step), `diffpir_restore` (Algorithm 1) | tiling | **DiffPIR** |
| `restoration/tiling.py` | full section → restored section | `restore_section_diffpir` | runner | tiled inference |
| `baselines/classical.py` | observed → baseline outputs | `bandpass`, `fx_decon`, `linear_interp`, `pocs`, `wiener`, `run_baseline` | runner | conventional methods |
| `metrics/metrics.py` | ref/est → numbers | `reference_metrics`, `field_metrics`, `snr`, `psnr`, `ssim` | runner, tests | evaluation |
| `inference/runner.py` | processed data + priors → results folders | `run_experiments`, `select_test_windows`, `Priors` | `run_inference.py`, `run_baselines.py` | experiments |
| `visualization/plots.py` | saved arrays → PNG/PDF | `section_comparison`, `trace_comparison`, `spectrum_comparison`, `training_curves`, `metric_bars`, ... | `generate_figures.py` | figures |

## C. Scripts (`scripts/`) — one per pipeline stage
`download_datasets` · `verify_datasets` · `inspect_datasets` · `download_checkpoints` · `preprocess_datasets` · `create_splits` · `visualize_datasets` · `reproduce_original` · `train_seismic` / `resume_training` · `run_baselines` · `run_inference` · `evaluate_results` · `generate_figures` · `generate_tables` · `validate_outputs` · `package_submission` · `show_progress`. Each has `--help`.

## D. List of changes relative to the original methodology
1. New operators for seismic (denoising H = I, whole-trace masks, vertical blur); the trace-mask data step is the official inpainting formula.
2. New prior: single-channel guided-diffusion U-Net trained from scratch on seismic patches (official architecture class, our hyper-parameters, ε-MSE loss without learned σ).
3. Zero-shot use of the official FFHQ prior on grey-to-RGB replicated seismic patches.
4. Sampler ported from `main_ddpir.py` into an operator-agnostic function; verified identical prior step, schedule, sequence and FFT solver.
5. Noise-level conversion `σ = σ_seis / 2` so `ρ_t` matches the official convention.
6. Final output: last `x̂_0` + one data step (official: `x_t` at t = 1); official behaviour available and run as an ablation.
7. Tiled processing of long sections with overlap blending (official code processes whole 256×256 images).
8. The official inpainting "recover conditional part" line has no effect on the saved output (it modifies `x` after `x_0` was computed); our version does not reproduce that line, the final data step plays its role.
