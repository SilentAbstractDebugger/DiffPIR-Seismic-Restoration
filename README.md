# DiffPIR for seismic data restoration

Reproduction and seismic adaptation of **Zhu, Zhang, Liang, Cao, Wen, Timofte & Van Gool, "Denoising Diffusion Models for Plug-and-Play Image Restoration", CVPR Workshops (NTIRE) 2023** — [arXiv:2305.08995](https://arxiv.org/abs/2305.08995), [official code](https://github.com/yuanzhi-zhu/DiffPIR) (included unmodified in `original_diffpir/`, commit `2a9898129a1b274131b98746e5b364bc20adc1e1`, MIT licence), [project page](https://yuanzhi-zhu.github.io/DiffPIR/).

University project supervised by Prof. Simanchal Padhy (team of two). **New to all of this? Open `START_HERE.md`.**

## What is in here
| | |
|---|---|
| Original paper reproduction | official `main_ddpir.py` run unmodified via generated configs: Gaussian/motion deblurring, ×4 SR, box/random inpainting, FFHQ model; demo (5 images) and FFHQ-100 benchmark modes; PSNR/LPIPS (+FID) vs. published numbers |
| Seismic DiffPIR | same sampler (line-by-line port, verified against the official functions), seismic operators: denoising, missing-trace reconstruction, vertical blur |
| Priors compared | (1) single-channel seismic diffusion prior trained from scratch with the official guided-diffusion U-Net, (2) original pretrained FFHQ prior used zero-shot |
| Baselines | band-pass, f-x deconvolution, linear interpolation, POCS, (Wiener) |
| Six datasets | Marmousi2, BP 2004 (synthetic, forward-modelled) · USGS Alaska 31-81 (2D land) · Mobil AVO Viking Graben (2D marine) · Teapot Dome (3D land) · Netherlands F3 (3D marine) — see `datasets/README.md` |
| Evaluation | SNR, PSNR, SSIM, RMSE, MAE, relative error, SNR gain, missing-trace-only metrics; no-reference diagnostics for genuine field data |
| Automation | Slurm jobs within the department limits, chained (one GPU at a time), auto-resubmitting training, progress manifest, final-ZIP packaging with completeness checks |

## Layout
`configs/` single place for every setting · `src/` library code · `scripts/` command-line entry points · `slurm_jobs/` batch jobs · `setup/` environment + Windows transfer · `tests/` 61 automated tests · `documentation/` theory, maths, architecture, code walkthrough, results interpretation · `report/` empty IEEE TGRS structure + checklists · `presentation/` seminar outline and viva bank · `datasets/`, `checkpoints/`, `results/`, `logs/` filled by the pipeline.

## Main commands (on the GPU login node, in the project folder)
```bash
bash run_smoke_test.sh            # pipeline check (not science)
bash run_quick_experiment.sh      # all six datasets + original demo (preliminary results)
bash run_full_experiment.sh       # complete study
bash check_progress.sh            # status + next action
bash resume_pipeline.sh <profile> # continue after failures
bash package_final_submission.sh <profile>
```

## Status
Code complete and tested on CPU (see `TEST_REPORT.md`). **No experiment has been run on the GPU server yet** and no results are included; see `PROJECT_STATUS.md` and `KNOWN_LIMITATIONS.md`.

## Citation of the original work
```bibtex
@inproceedings{zhu2023denoising,
  title={Denoising Diffusion Models for Plug-and-Play Image Restoration},
  author={Zhu, Yuanzhi and Zhang, Kai and Liang, Jingyun and Cao, Jiezhang and Wen, Bihan and Timofte, Radu and Van Gool, Luc},
  booktitle={IEEE Conference on Computer Vision and Pattern Recognition Workshops (NTIRE)},
  year={2023}}
```


## Large Datasets and Model Checkpoints

Large datasets, trained checkpoints and complete experiment
artifacts are maintained separately.

See [ARTIFACT_ACCESS.md](ARTIFACT_ACCESS.md) for details.
