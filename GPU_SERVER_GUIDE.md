# GPU server guide (department MFS GPU cluster)

Before this: WINDOWS_BEGINNER_GUIDE.md parts A–C (project uploaded) and B1 (you are logged in; prompt `ankur_d@...:~$`).

**Server rules this guide follows (from the department GPU User Guide):** 1 GPU per job and per user · ≤ 40 CPU threads per job · ≤ 4 GB RAM per requested CPU · ≤ 24 h per job · 220 GB storage · heavy work only through Slurm · no sudo, no updates, no restarts.

Contents
1. Go to the project and look around
2. SSH session vs. interactive GPU session vs. batch job (read once)
3. First GPU check (job 00)
4. Create the Python environment (job 01)
5. Smoke test
6. Quick experiment (all six datasets + original demo)
7. Original paper reproduction (demo and benchmark)
8. Training, resuming, and the full experiment
9. Monitoring, logs, cancelling, recovering
10. Re-running inference / evaluation / figures / tables
11. Your manuscript and the final submission ZIP
12. Inference-only reproduction (for the reproducibility demo)
13. Manual dataset download (only if an automatic download fails)

---

## 1. Go to the project and look around

> **REMOTE LINUX LOGIN NODE** · folder: home
> ```bash
> cd ~/DiffPIR_Seismic_Project && ls
> ```
> Press **Enter**. You see `START_HERE.md  README.md  configs  scripts  slurm_jobs  setup ...`. If you see `No such file or directory`, the upload did not happen: WINDOWS_BEGINNER_GUIDE.md part C. **All later commands assume you are in this folder** (prompt shows `~/DiffPIR_Seismic_Project$`).

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash setup/check_environment.sh
> ```
> * Press **Enter**. Takes ~5 s. Cheap checks only (allowed on the login node).
> * Shows: project files `[PASS]`, line endings, the Slurm partitions (`sinfo`), your storage quota, whether `.venv` exists (it does not yet – `[WARN]` is expected), and data/checkpoints (`[WARN]` expected now).
> * The **default partition** is printed. If Slurm needs an explicit partition on your cluster, put its name in `configs/project.yaml` → `slurm: partition: "name"` (then all scripts use it).
> * Next: read part 2 once, then part 3.

Storage and queue at any time:

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> quota ; sinfo ; squeue -u $USER ; bash setup/check_storage.sh
> ```

## 2. Three different things (important)

| | What it is | Survives closing your laptop? | Use it for |
|---|---|---|---|
| **SSH session** | your terminal on the *login node* | **No** – ends when you disconnect | typing commands, submitting jobs, reading logs |
| **Interactive GPU session** (`srun --gres=gpu:1 --cpus-per-task=4 --mem=16G --pty sh -i`) | a shell on a GPU node | **No** – ends with the SSH session | short manual tests only |
| **Batch job** (`sbatch script.sh`) | a job that runs by itself on a compute node | **Yes** | everything heavy: setup, downloads, training, inference |

This project uses **batch jobs** for everything, so you can disconnect any time. The orchestration scripts submit jobs in a chain where each waits for the previous one to succeed → you never hold more than one GPU, and a failure stops the later stages.

## 3. First GPU check

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> sbatch slurm_jobs/00_gpu_check.sh
> ```
> * Press **Enter**. Prints `Submitted batch job 12345` (your number differs). Write it down.
> * What it does: asks Slurm for 1 GPU, 2 CPUs, 8 GB for 15 minutes and runs `nvidia-smi`.
> * Check the queue: `squeue -u $USER` – state `PD` = waiting, `R` = running; when the job no longer appears, it finished.
> * Read the result (replace 12345):
>   ```bash
>   cat logs/slurm/dp_00_gpu_check_12345.out
>   ```
>   You should see a table with **NVIDIA RTX 6000 Ada Generation**, the driver version and CUDA version.
> * `sbatch: error: Batch job submission failed: Invalid ...` → TROUBLESHOOTING.md "Invalid Slurm resource requests" (usually: set `slurm: partition:`).
> * Next: 4.

## 4. Create the Python environment

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> sbatch slurm_jobs/01_environment_test.sh
> ```
> * Press **Enter** → `Submitted batch job <id>`.
> * What it does (inside a GPU job, so nothing heavy runs on the login node): detects the OS, Python, conda and environment modules; creates an isolated environment in `~/DiffPIR_Seismic_Project/.venv` (conda if available, else Python 3.10 venv, else a user-level Miniforge in `~/miniforge3`); installs PyTorch 2.3.1 (CUDA 12.1 build) and the packages in `requirements.txt`; fetches the small `motionblur` helper of the official code; tests imports, CUDA, GPU memory; checks that the official code is unmodified; runs the 61 automated tests; records versions in `logs/environment_manifest.txt`. Never touches other environments; safe to rerun.
> * Wait: ~10–25 min (estimate; mostly downloading ~3 GB of packages).
> * Follow it live: `tail -f logs/slurm/dp_01_env_<id>.out` (press `Ctrl+C` to stop *watching*; the job continues).
> * Success: the log ends with `== N passed, 0 failed`, `61 passed` and `[job] SUCCESS`.
> * If it fails: read the last 30 lines `tail -n 30 logs/slurm/dp_01_env_<id>.out`, find the message in TROUBLESHOOTING.md ("Package installation failure", "PyTorch CUDA mismatch", "No internet on compute nodes"), fix, and submit the same command again.
> * Python and CUDA versions used are written to `logs/environment_manifest.json`.
> * Next: 5.

To use the environment yourself (e.g. to run a small command):

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> source setup/activate.sh
> ```
> The prompt gets a `(.venv)` prefix. Only light commands on the login node (e.g. `python scripts/show_progress.py`).

## 5. Smoke test

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash run_smoke_test.sh
> ```
> * Press **Enter**. Prints one `[submitted] stage NN ... -> job <id>` line per stage: 00 GPU check, 01 environment, 02 download (Marmousi2 ≈ 311 MB + FFHQ checkpoint), 03 preprocessing, 07 short GPU training + inference, 11 evaluation, 12 figures/tables. Each waits for the previous one.
> * Wait: ≈ 1 h in total (estimate, depends on the queue).
> * Watch: `bash check_progress.sh smoke_test` (any time; cheap).
> * Success: `check_progress.sh` lists `train`, `inference`, `evaluate`, `figures`, `tables` as `completed`, and `results/figures/smoke_test/` contains PNG/PDF files.
> * **The smoke-test numbers are not scientific results** (tiny model, minutes of training). Do not report them.
> * If a stage fails, `check_progress.sh` prints the error and the NEXT command. Typical: download blocked on compute nodes → part 13 / TROUBLESHOOTING.md "No internet on compute nodes".
> * Next: 6.

## 6. Quick experiment (the first real results)

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash run_quick_experiment.sh
> ```
> * Press **Enter**. Submits: 01 environment check → 02 download all six datasets + checkpoints (resumable, verified, ≈ 7 GB) → 03 preprocessing (sections, normalisation, leakage-free splits, dataset summary) → 04 original DiffPIR demo (5 FFHQ images, 5 tasks) → 06 conventional baselines → 07 GPU training smoke test → 08 seismic prior training (30 000 steps). When 08 finishes it automatically submits 10 inference → 11 evaluation → 12 figures and tables.
> * `--dry-run` shows the `sbatch` commands without submitting. `--no-original` skips the original-paper demo.
> * Already-completed stages are skipped automatically (see `logs/progress_manifest.json`).
> * Wait (estimates): downloads 0.5–2 h, preprocessing < 30 min, demo ≈ 30–60 min, training 1–4 h, inference + figures < 1 h.
> * Disconnect whenever you like: `exit`. Come back later and run `bash check_progress.sh quick_experiment`.
> * When done: download with WINDOWS_BEGINNER_GUIDE.md part E. Read `results/metrics/quick_experiment/factual_summary.md` and `documentation/results_interpretation_guide.md`.

## 7. Original paper reproduction

**Demo (automatic in the quick/full experiment):** 5 FFHQ test images shipped in the official repo, FFHQ model, σ = 0.05 noise for deblurring/SR as in the paper, noise-free inpainting, the official `main_ddpir.py` run unmodified with generated configs. Results: `results/original_paper/demo/<task>/`, summary `results/original_paper/demo/reproduction_summary.json`, comparison CSV `results/metrics/original_reproduction_demo.csv`, figure `results/figures/original_paper/original_demo_grid.png`.

Run it alone:

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash run_pipeline.sh quick_experiment --stages "04"
> ```

This is an **official demo reproduction (5 images)**, not a benchmark reproduction. Do not compare it 1:1 with the paper's 100-image averages.

**Benchmark (100 FFHQ validation images, optional, manual data step):** the official repo lists the image names (`original_diffpir/testsets/ffhq_val_100/ffhq_val_100.txt`, files `69007.png … `) but does not include the images. They are part of the FFHQ dataset (NVIDIA, https://github.com/NVlabs/ffhq-dataset → "images1024x1024" on Google Drive; licence CC BY-NC-SA 4.0 for the dataset, individual images under their Flickr licences). Steps:
1. On your laptop, from the FFHQ Google Drive folder `images1024x1024/69000/` download the 100 files named in `ffhq_val_100.txt` (they are all in the 69000 sub-folder).
2. Upload the folder: **WINDOWS POWERSHELL**: `scp -r "C:\path\to\69000" ankur_d@10.13.1.162:~/ffhq69000`
3. **REMOTE LINUX LOGIN NODE**: `source setup/activate.sh && python scripts/reproduce_original.py --prepare-ffhq ~/ffhq69000` (resizes to 256×256; light work).
4. **REMOTE LINUX LOGIN NODE**: `sbatch --export=ALL,DIFFPIR_PROFILE=quick_experiment slurm_jobs/05_original_reproduction.sh` (PSNR, LPIPS and FID, ≈ 2–8 h estimate).

## 8. Training, resuming, and the full experiment

Training (`slurm_jobs/08_seismic_training.sh`) handles the 24 h limit for you:
* it saves `checkpoints/training_state/<profile>/latest.pt` (model, EMA, optimiser, RNG, step) at every validation and every `ckpt_every` steps;
* Slurm warns the job 15 min before its time limit, the trainer saves and exits with code 3, and the job **resubmits itself** (the new job waits for the old one to end → still only one GPU);
* training continues from exactly the saved step; when it reaches `max_steps` it submits inference/evaluation/figures.

Check training: `bash check_progress.sh quick_experiment` (shows `training [quick_experiment]: step 12000/30000 ...`) and `tail -n 20 logs/quick_experiment/train.log`.

Resume manually (after a failure or `scancel`):

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash resume_pipeline.sh quick_experiment
> ```
> Skips completed stages and restarts training from `latest.pt`. Refuses to run if pipeline jobs are still queued (to avoid duplicates).

Full experiment (bigger model, 200 000 steps over several automatically chained jobs, all four tasks, two test sections per dataset, NFE/λ/final-output ablations, field-data denoising):

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash run_full_experiment.sh
> ```
> Estimated 2–4 days of wall-clock time depending on the queue (estimate only; measured times are recorded in `logs/full_experiment/train_log.csv`).

Change any setting in **one** place: `configs/project.yaml` (shared) or the profile file (`configs/quick_experiment.yaml` / `full_experiment.yaml`). Example: more training steps → edit `training: max_steps:` in `configs/quick_experiment.yaml`, save, `bash resume_pipeline.sh quick_experiment`.

## 9. Monitoring, logs, cancelling, recovering

| Want to | REMOTE LINUX LOGIN NODE command |
|---|---|
| overall status + next step | `bash check_progress.sh quick_experiment` |
| your jobs | `squeue -u $USER` (`PD` pending, `R` running) |
| why is it pending | `squeue -u $USER -o "%.10i %.25j %.8T %R"` (reason column: `Priority`, `Resources`, `Dependency` are normal) |
| finished jobs and exit codes | `sacct -u $USER -S today -X -o JobID,JobName%25,State,Elapsed,ExitCode` |
| the newest log | `ls -t logs/slurm/ | head` then `tail -n 50 logs/slurm/<file>` |
| follow a log live | `tail -f logs/slurm/<file>` (Ctrl+C stops watching only) |
| cancel ONE of your jobs | `scancel <jobid>` |
| cancel all your pipeline jobs | `squeue -h -u $USER -o "%i %j" | awk '$2 ~ /^dp_/ {print $1}' | xargs -r scancel` |
| rerun one stage | `bash run_pipeline.sh quick_experiment --stages "10" --rerun` |

After **any** problem (failed job, cancelled job, server maintenance, your laptop died): reconnect (WINDOWS guide B1), `cd ~/DiffPIR_Seismic_Project`, `bash check_progress.sh`, fix what it reports (TROUBLESHOOTING.md), then `bash resume_pipeline.sh <profile>`. Nothing that completed is redone.

## 10. Re-running inference, evaluation, figures, tables

Each is one Slurm stage of the same profile:

| Stage | Command (REMOTE LINUX LOGIN NODE, project folder) | Output |
|---|---|---|
| inference (GPU) | `bash run_pipeline.sh quick_experiment --stages "10" --rerun` | `results/<category>/<profile>/<dataset>/<task>/sec*/arrays.npz, metrics.json` |
| evaluation | `bash run_pipeline.sh quick_experiment --stages "11" --rerun` | `results/metrics/<profile>/*.csv, factual_summary.md` |
| figures + tables | `bash run_pipeline.sh quick_experiment --stages "12" --rerun` | `results/figures/<profile>/`, `results/tables/<profile>/` |

Check completeness at any time: `source setup/activate.sh && python scripts/validate_outputs.py --profile quick_experiment` (lists every missing item; prints `COMPLETE` only when everything exists).

## 11. Your manuscript and the final submission ZIP

1. Write your report yourselves (no AI – professor's rule) using `report/IEEE_TGRS_template/` and `report/report_writing_checklist.md`.
2. Put **your** files in `report/manuscript/` on the server: the PDF, its source (`.tex` or `.docx`), and `DECLARATION.txt` (your own statement of authorship; see the checklist). Upload from Windows: **WINDOWS POWERSHELL** `scp "C:\path\to\paper.pdf" "C:\path\to\paper.tex" "C:\path\to\DECLARATION.txt" ankur_d@10.13.1.162:~/DiffPIR_Seismic_Project/report/manuscript/`
3. Package:

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> bash package_final_submission.sh quick_experiment
> ```
> * Submits a small CPU job. It refuses to package if the manuscript or declaration is missing, or the experiments are incomplete (add `--allow-incomplete` to build a ZIP that is clearly marked incomplete inside).
> * Output: `~/DiffPIR_Seismic_Project/DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip` and `.zip.sha256`. Datasets whose licence does not clearly allow redistribution (Viking Graben) are left out and listed in `SUBMISSION_STATUS.json` with the download command – ask your supervisor whether that is acceptable (`--include-unconfirmed-licence` includes it if they approve).
> * Download it: WINDOWS_BEGINNER_GUIDE.md part F.

## 12. Inference-only reproduction (for the demonstration on another system)

See REPRODUCIBILITY.md. Short version on a machine that already has the project, the environment and the trained checkpoint: `bash run_pipeline.sh quick_experiment --stages "03 10 11 12" --rerun` (re-preprocesses the test data, recomputes all restorations and metrics, regenerates every figure; no training).

## 13. Manual dataset download (only if automatic download fails)

First test reachability (cheap):

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> source setup/activate.sh && python scripts/download_datasets.py --check-urls
> ```

If URLs fail **inside Slurm jobs but work on the login node**, the compute nodes probably have no internet. Downloading (network transfer only, no extraction) is lightweight; ask your administrator whether it is acceptable on the login node. If yes:

> **REMOTE LINUX LOGIN NODE** · project folder
> ```bash
> source setup/activate.sh && nice -n 19 python scripts/download_datasets.py --profile quick_experiment --download-only
> ```
> then extraction/verification in Slurm: `sbatch --export=ALL,DIFFPIR_PROFILE=quick_experiment slurm_jobs/02_download_data.sh` (it skips the finished downloads).

If a URL is dead, download in a browser on your laptop from the official page listed in `datasets/README.md`, upload with `scp "C:\path\file" ankur_d@10.13.1.162:~/DiffPIR_Seismic_Project/datasets/<folder>/` (the folder names are in `datasets/README.md`), then submit job 02 again (it verifies and records what you uploaded).
