# Requirements audit (against the full project request)

✅ done and tested here · 🟡 implemented, must be executed on the server · ⛔ not possible from the build environment (reason given) · ✍️ your task

| Requirement | Status | Where / note |
|---|---|---|
| Correct paper identified (arXiv 2305.08995, CVPRW 2023 NTIRE) | ✅ | README; official README/citation inside `original_diffpir/` |
| Official repository included, commit recorded | ✅ | `original_diffpir/`, commit `2a9898129a1b274131b98746e5b364bc20adc1e1`, SHA256 manifest |
| Original implementation preserved, modifications documented | ✅ | unmodified (test); changes listed in `documentation/code_walkthrough.md` §D |
| Paper read; settings cross-checked | ✅ | arXiv v1 experimental setup + hyper-parameter tables read; reproduction configs set so the official script's effective λ/ζ equal the paper's (`configs/original_reproduction.yaml`); code-vs-paper differences documented (Gaussian-blur std, SR λ sweep). Supplementary material not separately available. Equation numbers are not cited in code. |
| Original reproduction implemented (SR, deblur, inpaint) | ✅ code / 🟡 run | `scripts/reproduce_original.py`, job 04 (demo) / 05 (benchmark); demo vs benchmark clearly labelled |
| 2 synthetic datasets | ✅ selected / 🟡 download | Marmousi2, BP 2004 |
| Real 2D land / 2D marine / 3D land / 3D marine | ✅ selected / 🟡 download | Alaska 31-81 / Viking Graben / Teapot Dome / F3 |
| Sources, licences, citations, redistribution documented | ✅ | `configs/datasets.yaml`, `datasets/README.md`, `LICENSES.md`, `references.bib` |
| URLs verified | 🟡 | taken from official pages; live check `download_datasets.py --check-urls` (build machine blocked) |
| Exact dimensions/sizes | 🟡 | known values documented where published; others measured at runtime (`inspect_datasets.py`), never guessed |
| Automated download, resume, integrity, extraction, validation | ✅ | `src/datasets/download.py` + tests |
| Velocity model ≠ seismic data; forward modelling | ✅ | `forward_model.py`, dataset guide |
| Preprocessing (SEG-Y, slicing, normalisation, patches, reconstruction, splits w/o leakage) | ✅ | `src/preprocessing/`, tests |
| Slice-wise 2D vs volumetric 3D stated | ✅ | everywhere |
| Seismic restoration (denoise, missing traces, blur) + consistency tests | ✅ | `src/degradation`, `src/restoration`, tests |
| Distinguish original / zero-shot / seismic-trained / new operators | ✅ | methods `diffpir_zeroshot`, `diffpir_seismic`; docs |
| Training/fine-tuning pipeline (all listed features) | ✅ CPU / 🟡 GPU | `src/training/trainer.py`; resume + signal tests |
| Three profiles with estimates | ✅ | `configs/*`, `documentation/experiment_guide.md` (estimates labelled) |
| Baselines | ✅ | `src/baselines/classical.py` |
| Evaluation incl. field-data rules | ✅ | `src/metrics`, runner; no fabricated ground truth |
| Figures & tables from real outputs only, pending marked | ✅ | `generate_figures.py`, `generate_tables.py` |
| Slurm jobs within limits, dependencies, resubmission, monitoring, cancel, recovery | ✅ logic / 🟡 real Slurm | `slurm_jobs/`, `run_pipeline.sh`, `check_progress.sh`, `resume_pipeline.sh`; limits test |
| No sudo / no login-node heavy work / ≤1 GPU | ✅ | enforced in scripts; setup refuses on login node |
| Windows transfer + download scripts | ✅ written / 🟡 run | `setup/*.ps1` (manually reviewed; no PowerShell here) |
| SSH recovery instructions | ✅ | WINDOWS guide B/D, TROUBLESHOOTING |
| Micro-step manuals | ✅ | START_HERE, WINDOWS_BEGINNER_GUIDE, GPU_SERVER_GUIDE, QUICK_START |
| Troubleshooting (all listed problems) | ✅ | TROUBLESHOOTING.md |
| Tests & test report | ✅ | `tests/` (61 tests), TEST_REPORT.md |
| Theory, maths, architecture, code walkthrough, results guide | ✅ | `documentation/` |
| IEEE TGRS support without AI-written prose | ✅ | `report/` (empty skeleton, checklists); packaging checks your manuscript + declaration |
| Seminar + viva | ✅ / ✍️ slides | `presentation/` |
| Reproducibility guide + inference-only mode | ✅ | REPRODUCIBILITY.md |
| Status tracking | ✅ | PROJECT_STATUS.md/.json, `logs/progress_manifest.json`, `scripts/show_progress.py` |
| Storage within 220 GB | ✅ planned (< 30 GB est.) | storage checks before downloads/preprocessing |
| No credentials, no hard-coded personal paths | ✅ | username only as a configurable default |
| No fabricated results | ✅ | no results shipped |
| READY_TO_RUN ZIP created, extracted, verified | ✅ | see final message / TEST_REPORT §6 |
| FINAL_SUBMISSION ZIP generator | ✅ | `package_submission.py` (tested with a dummy manuscript, `--allow-incomplete`) |
| Datasets/checkpoints inside the ZIP | ⛔ | not downloadable from the build machine and partly not redistributable; automated acquisition provided instead (download scripts are not the data) |
| Experiments run, results interpreted | 🟡 / ✍️ | run the pipeline; interpretation is yours |
| Manuscript | ✍️ | professor's no-AI rule |
