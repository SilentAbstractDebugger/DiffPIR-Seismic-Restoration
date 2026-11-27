# Troubleshooting

Find your error message with `Ctrl+F`. Every entry has: **Recognise** · **Meaning** · **Causes** · **Diagnose** · **Fix** · **Verify** · **Continue**.
Labels: **[WIN]** = Windows PowerShell, **[LOGIN]** = remote Linux login node (project folder `~/DiffPIR_Seismic_Project`), **[SRUN]** = interactive Slurm session.

Nothing here uses `sudo`, deletes your results, changes system settings or restarts the server. When in doubt, **move** files instead of deleting them, and ask the administrator about anything that concerns the server itself.

Universal first step on the server: **[LOGIN]** `bash check_progress.sh` — it shows the failed stage, its error and the suggested next command.

---

## Windows / VS Code

### VS Code not installed
* Recognise: Start menu search finds nothing. · Fix: install from https://code.visualstudio.com/ (START_HERE step 12, tick "Add to PATH"). · Verify: VS Code opens. · Continue: START_HERE step 13.

### Incorrect project directory
* Recognise: `Test-Path .\START_HERE.md` prints `False`; scripts say "missing … are you in the extracted folder?"; VS Code shows only one folder `DiffPIR_Seismic_Project` in the file list (you opened the parent).
* Fix: **File → Open Folder** and select the inner `DiffPIR_Seismic_Project` folder, or [WIN] `cd "$env:USERPROFILE\Downloads\DiffPIR_Seismic_Project_READY_TO_RUN\DiffPIR_Seismic_Project"`. · Verify: `Test-Path .\START_HERE.md` → `True`.

### PowerShell command not recognized
* Recognise: `… is not recognized as the name of a cmdlet, function, script file…`
* Causes: typing in `cmd`/bash instead of PowerShell; `ssh` not installed; running a script without `.\` in front.
* Fix: choose PowerShell in the terminal drop-down (START_HERE step 22); scripts must start with `.\setup\...`; install OpenSSH Client (WINDOWS guide A2).

### PowerShell execution policy restrictions
* Recognise: `…cannot be loaded because running scripts is disabled on this system` or `…is not digitally signed`.
* Fix: [WIN] `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force` then `Get-ChildItem .\setup\*.ps1 | Unblock-File`. Or run a script as `powershell -ExecutionPolicy Bypass -File .\setup\transfer_project.ps1`. (Process scope only: nothing permanent, no admin rights.)
* Verify: `.\setup\check_windows.ps1` runs.

### Windows/Linux path differences
* Windows uses `C:\Users\me\folder` (backslashes, drive letter); Linux uses `/mnt/home2/home/me/folder` and `~` for your home. Put Windows paths containing spaces in double quotes. In `scp`, the remote part is `user@10.13.1.162:~/path` (forward slashes). Never copy a Windows path into a Linux command or vice versa.

### Unix line-ending problems
* Recognise (server): `$'\r': command not found`, `bad interpreter: /usr/bin/env: 'bash\r'`, `syntax error near unexpected token $'\r'`.
* Meaning: a script was saved with Windows line endings (CRLF).
* Fix: [LOGIN] `python3 setup/fix_line_endings.py` (converts all text files to LF, marks scripts executable). The upload script and `run_pipeline.sh` also do this automatically. In VS Code you can see/change it in the status bar (`CRLF`/`LF`) – keep `LF` for `.sh`/`.py`.
* Verify: `bash setup/check_environment.sh` shows `[PASS] Unix line endings`.

### Shell script permission errors
* Recognise: `Permission denied` when running `./run_smoke_test.sh`.
* Fix: run with `bash` in front (`bash run_smoke_test.sh`) – all guides do this – or [LOGIN] `chmod +x *.sh setup/*.sh slurm_jobs/*.sh` (your own files only).

---

## SSH and file transfer

### SSH connection reset
* Recognise: `client_loop: send disconnect: Connection reset` or `Connection reset by 10.13.1.162 port 22`.
* Meaning: the network connection was interrupted (idle timeout, Wi-Fi change, VPN reconnect, laptop sleep, server-side limit). **Your submitted Slurm jobs are not affected.**
* Fix: reconnect with keep-alives: [WIN] `ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=10 ankur_d@10.13.1.162`. To make it permanent, create `C:\Users\<you>\.ssh\config` (no extension) with:
  ```
  Host mfsgpu
      HostName 10.13.1.162
      User ankur_d
      ServerAliveInterval 30
      ServerAliveCountMax 10
  ```
  then connect with `ssh mfsgpu`.
* Verify: you get the `ankur_d@...:~$` prompt. · Continue: `cd ~/DiffPIR_Seismic_Project && bash check_progress.sh`.
* If it resets immediately after login every time: tell the administrator (could be a server-side session limit); meanwhile everything you need can be done in short sessions because work runs as batch jobs.

### SSH connection timeout
* Recognise: `ssh: connect to host 10.13.1.162 port 22: Connection timed out`.
* Meaning: your laptop cannot reach the server at all. Causes: not on the institute network, VPN off, firewall, wrong IP, server down.
* Diagnose: [WIN] `Test-NetConnection 10.13.1.162 -Port 22` (`TcpTestSucceeded : False`).
* Fix: connect to campus Wi-Fi/LAN or the institute VPN (ask IT for the VPN name/instructions); check the IP in `configs/project.yaml`. If others in your lab also cannot connect, the server is down – wait and inform the admin.

### SSH host verification problems
* Recognise: `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!` or `Host key verification failed`.
* Meaning: the server's key differs from the one your laptop saved. This happens after a legitimate server reinstall – or if someone is intercepting the connection.
* Fix: **do not type yes blindly.** Ask the administrator whether the server was reinstalled and what the new fingerprint is. Only after confirmation: [WIN] `ssh-keygen -R 10.13.1.162` (removes the old saved key) and connect again, comparing the fingerprint shown with the one the admin gave you.

### Permission denied
* Recognise: `Permission denied, please try again.` / `Permission denied (publickey,password).`
* Causes: wrong password (remember: nothing is shown while typing), Caps Lock, wrong username, account expired/locked, initial password must be changed.
* Fix: retype carefully; check the username in `configs/project.yaml`; if your password expired, follow the prompts or contact the administrator. Use **only your own account**. Never ask anyone for theirs.

### Incorrect username
* Recognise: `Permission denied` although the password is right, or scripts use `ankur_d` but your account is different.
* Fix: edit `configs/project.yaml` → `server: user: your_name` (save with Ctrl+S) and use `-User your_name` with the PowerShell scripts.

### SCP transfer failure
* Recognise: `scp: … No such file or directory`, `lost connection`, `Connection reset`, or the upload script reports `scp failed`.
* Fix: rerun `.\setup\transfer_project.ps1` (it always verifies the checksum, so a partial upload can never be installed). Check free space on the server (`quota`). Make sure the local ZIP path exists (quotes around paths with spaces: `-ZipPath "C:\My Files\x.zip"`).

### Archive extraction failure
* Recognise (server): `MISMATCH`, `BadZipFile`, `unsafe path in zip`, `ZIP does not contain the project folder`.
* Fix: `MISMATCH`/`BadZipFile` → upload again. Not the project ZIP → use the original `DiffPIR_Seismic_Project_READY_TO_RUN.zip` (`-ZipPath`). If your Downloads copy is damaged, download it again from the original link.
* Windows "Extract All" fails: right-click the ZIP → Properties → tick **Unblock** → OK, then extract again; make sure the path is not too long (extract to `C:\DiffPIR`).

### File not found
* Recognise: `No such file or directory` (Linux) / `Cannot find path` (Windows).
* Fix: check you are in the project folder (`pwd` on Linux must end in `/DiffPIR_Seismic_Project`); use Tab completion; for result files, run the stage that produces them first (`bash check_progress.sh`).

---

## Python environment

### Python not found
* Recognise: `python: command not found`.
* Fix: on the server always `source setup/activate.sh` first (then `python` exists). If `.venv` does not exist yet: `sbatch slurm_jobs/01_environment_test.sh`. System Python is `python3`.

### Conda not found
* Not a problem: `setup/setup_environment.sh` falls back to Python 3.10 venv, then to a user-level Miniforge in `~/miniforge3`. If your cluster provides conda as a module, set it: `sbatch --export=ALL,DIFFPIR_MODULES=anaconda3 slurm_jobs/01_environment_test.sh` (use the module name that `module avail` shows).

### Virtual environment creation failure
* Recognise: `ensurepip is not available`, `The virtual environment was not created successfully`.
* Meaning: the system Python lacks the venv package (needs admin to install). The setup then installs Miniforge automatically. If that download fails (no internet on the node), see "No internet on compute nodes".
* A half-created environment is moved to `.venv.broken_<time>` (not deleted); when everything works you may remove it yourself: `rm -rf .venv.broken_*`.

### Package installation failure
* Recognise: `ERROR: Could not find a version that satisfies the requirement …`, `Failed building wheel`, `No space left on device`, network errors.
* Diagnose: `tail -n 60 logs/setup_environment_*.log`.
* Fix: network → see below; `No space` → "Disk quota exceeded"; `Could not find a version` for torch → the node cannot reach `download.pytorch.org`; wheels for Python 3.10 exist for every pinned package, so check that `.venv/bin/python --version` says 3.10 (if it does not, move `.venv` away: `mv .venv .venv.old` and rerun job 01).
* Verify / continue: resubmit `sbatch slurm_jobs/01_environment_test.sh`.

### No internet on compute nodes
* Recognise: downloads/pip fail only inside Slurm jobs (`Temporary failure in name resolution`, `Network is unreachable`) while `curl -I https://pypi.org` works on the login node.
* Fix: ask the administrator whether downloads/pip installs may run on the login node. If yes: `DIFFPIR_ALLOW_LOGIN_NODE=1 nice -n 19 bash setup/setup_environment.sh` and `nice -n 19 python scripts/download_datasets.py --download-only` there, then run the Slurm jobs again (they skip what exists). If not, ask whether a data-transfer node or proxy exists.

### Dependency version conflict
* Recognise: `ERROR: pip's dependency resolver …`, `ImportError: numpy.core.multiarray failed to import`, `A module compiled using NumPy 1.x cannot be run in NumPy 2.x`.
* Fix: you installed something extra into `.venv`. Rebuild cleanly: `mv .venv .venv.old_$(date +%s)` then `sbatch slurm_jobs/01_environment_test.sh` (exact pinned versions are reinstalled; NumPy is pinned to 1.26.4 on purpose).

---

## GPU / CUDA

### CUDA unavailable
* Recognise: `torch.cuda.is_available() is False`, log line `CUDA not available - training on CPU`.
* Causes: running on the login node or a CPU job (no `--gres=gpu:1`); CPU-only torch installed; driver problem.
* Diagnose [SRUN] (inside `srun --gres=gpu:1 --cpus-per-task=4 --mem=16G --pty sh -i`): `nvidia-smi` and `.venv/bin/python -c "import torch;print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"`.
* Fix: GPU work only via the GPU jobs (00, 01, 04, 07, 08, 10). If `torch.version.cuda` is `None`, the CPU wheel was installed → rebuild the environment (see "Dependency version conflict").

### NVIDIA driver incompatibility / PyTorch CUDA mismatch
* Recognise: `The NVIDIA driver on your system is too old (found version …)`, `CUDA error: no kernel image is available for execution on the device`.
* Meaning: the PyTorch CUDA build needs a newer driver, or the build does not support the GPU (RTX 6000 Ada = compute capability 8.9, supported by CUDA ≥ 11.8 builds).
* Fix: the setup chooses CUDA 12.1 wheels and switches to 11.8 if the driver is older than 530. Force a choice: `sbatch --export=ALL,DIFFPIR_TORCH_INDEX=https://download.pytorch.org/whl/cu118 slurm_jobs/01_environment_test.sh` after moving `.venv` away. Never try to update the driver yourself (admin task).

### GPU allocation failure
* Recognise: `srun: error: Unable to allocate resources`, job stays `PD` with reason `QOSMaxGRESPerUser`/`AssocGrpGRES`.
* Meaning: you already use a GPU (1-GPU-per-user rule) or the GPUs are busy. The pipeline never runs two GPU jobs at once; an interactive `srun` session you forgot can block it.
* Fix: `squeue -u $USER` → `scancel <id>` for anything you do not need. Otherwise just wait.

### CUDA out of memory
* Recognise: `torch.OutOfMemoryError: CUDA out of memory`.
* Fix: lower the batch size in the profile file, e.g. `configs/quick_experiment.yaml` → `training: batch_size: 16` (or `--set training.batch_size=16`), and for inference `restoration: tile_batch: 8`. Then `bash resume_pipeline.sh <profile>` (training resumes; the model is unchanged). Check nobody else's process shares the GPU: the job log prints free GPU memory.

---

## Slurm

### Slurm job pending
* Recognise: state `PD` in `squeue`. Reason column: `Priority`/`Resources` (waiting for a free GPU – normal), `Dependency` (waiting for the previous stage – normal), `DependencyNeverSatisfied` (a previous stage failed → see "Slurm job failed").
* Fix for `DependencyNeverSatisfied`: `scancel <id>` for the stuck job, fix the failed stage, `bash resume_pipeline.sh <profile>`.

### Slurm job failed
* Diagnose: `sacct -u $USER -S today -X -o JobID,JobName%25,State,ExitCode` and the log `logs/slurm/<jobname>_<id>.out` (last 50 lines: `tail -n 50 …`). Python errors also appear in `logs/progress_manifest.json` (shown by `check_progress.sh`).
* Fix: find the message in this file; then `bash resume_pipeline.sh <profile>` (completed stages are skipped).

### Slurm job timeout
* Recognise: `CANCELLED … DUE TO TIME LIMIT`.
* Training handles this itself (checkpoint + automatic resubmission). For other stages, increase the `#SBATCH --time=` line of that job script (max `24:00:00`) and rerun the stage.

### Invalid Slurm resource requests
* Recognise: `sbatch: error: Batch job submission failed: Requested node configuration is not available` / `Invalid partition name specified` / `Invalid generic resource (gres) specification` / `Memory required by task is not available`.
* Fix: check `sinfo` for the partition name and set `configs/project.yaml → slurm: partition:`; all jobs request ≤ 8 CPUs, ≤ 32 GB (≤ 4 GB per CPU), ≤ 1 GPU, < 24 h – within the department rules. If your account has lower limits, reduce `--cpus-per-task`/`--mem` in the `#SBATCH` lines of `slurm_jobs/*.sh` (keep mem ≤ 4 GB × cpus).

---

## Storage

### Disk quota exceeded
* Recognise: `Disk quota exceeded`, `No space left on device`, or our message `Not enough storage for …`.
* Diagnose: [LOGIN] `quota` and `bash setup/check_storage.sh`.
* Fix (largest safe items first): pip/conda caches `rm -rf ~/.cache/pip ~/DiffPIR_Seismic_Project/.cache/pip` and `~/miniforge3/bin/conda clean -a -y`; old broken environments `rm -rf .venv.broken_*`; extracted archives you no longer need after preprocessing (e.g. `datasets/real_3d_marine/data.zip` once `extracted/` exists); rolling training checkpoints `checkpoints/training_state/<profile>/step_*.pt` (keep `latest.pt` and everything in `checkpoints/seismic/`). Never delete `results/` you still need.
* Verify: `quota` shows usage below 200 GB. · Continue: `bash resume_pipeline.sh <profile>`.

---

## Data

### Dataset download failure
* Recognise: `HTTP 403/404 … permanent error`, `Download failed after 8 attempts`, `--check-urls` shows `[FAIL]`.
* Fix: rerun (downloads resume). If one URL is permanently dead, use the `fallback_files` (Marmousi2: `python scripts/download_datasets.py --datasets marmousi2 --use-fallback marmousi2`) or download manually (GPU_SERVER_GUIDE.md part 13, sources in `datasets/README.md`).

### Interrupted download
* Nothing to do: `.part` files are resumed automatically. Rerun `sbatch slurm_jobs/02_download_data.sh`.

### Corrupted dataset files
* Recognise: `Integrity check failed … moved to <file>.corrupt`, `MD5 mismatch`, `SHA256 differs from manifest`, segyio read errors.
* Fix: the bad file is renamed to `.corrupt` (kept for inspection). Rerun job 02 to download it again. Delete the `.corrupt` file yourself once the new copy verifies: `python scripts/verify_datasets.py`.

### Missing pretrained checkpoints
* Recognise: `Pretrained checkpoint missing`, `gdown could not fetch Google Drive id…`, the zero-shot method "skipped".
* Cause: Google Drive limits anonymous downloads of popular files.
* Fix: on your laptop open https://drive.google.com/drive/folders/1jElnRoFv7b31fG0v6pTSQkelbSX3xGZh (the official link from `original_diffpir/model_zoo/README.md`), download `ffhq_10m.pt`, upload it: [WIN] `scp "C:\path\ffhq_10m.pt" ankur_d@10.13.1.162:~/DiffPIR_Seismic_Project/checkpoints/pretrained/diffusion_ffhq_10m.pt` (note the new name, as the official README requires), then [LOGIN] `source setup/activate.sh && python scripts/download_checkpoints.py --verify-only` (hashes, test-loads and links it).

### Checkpoint architecture mismatch
* Recognise: `Error(s) in loading state_dict … Missing key(s) / size mismatch`, or `Checkpoint … was trained with a different model config`.
* Fix: pretrained: you have a different file than the official one → re-download. Seismic: you changed `model:` settings after training started. Either restore the old settings (they are saved in `logs/<profile>/train_config_resolved.yaml`) or start a fresh run by moving the old state away: `mv checkpoints/training_state/<profile> checkpoints/training_state/<profile>_old`.

### SEG-Y reading errors
* Recognise: `Could not read … as big- or little-endian SEG-Y`, `RuntimeError: unable to find sorting`.
* Fix: verify the file (`python scripts/verify_datasets.py`); if it verifies, inspect headers `python scripts/inspect_datasets.py --datasets <key>` and see `datasets/inspection_report.json`. For 3D volumes with non-standard header bytes set `segy_inline_byte`/`segy_crossline_byte` in `configs/datasets.yaml` (the reader also falls back to manual binning automatically).

### Incorrect seismic geometry
* Recognise: preprocessing prints an unexpected number of shots/channels/inlines, figures look scrambled, `n_shots_skipped_irregular` is large.
* Fix: open `datasets/inspection_report.json` and `datasets/processed/<key>/meta.json`; for shot gathers set `channels_per_shot` in `configs/datasets.yaml` if headers are wrong; rerun `python scripts/preprocess_datasets.py --datasets <key> --force` in a CPU job (`bash run_pipeline.sh <profile> --stages "03" --rerun`).

### Incorrect tensor dimensions
* Recognise: `RuntimeError: … size mismatch`, `model.image_size must equal data.patch_size`, `Empty split`.
* Fix: keep `model: image_size` equal to `data: patch_size`; patch size must be divisible by 2^(levels−1) (16 for the default 5-level model); a dataset narrower than the patch produces no patches (lower `patch_size` or `guard_band_traces`).

### CPU/GPU device mismatch
* Recognise: `Expected all tensors to be on the same device, but found at least two devices, cuda:0 and cpu`.
* Meaning: a code change moved only part of the data to the GPU. The shipped code passes all tests; if you edited code, compare with the original file. Report the full traceback otherwise.

---

## Training

### Training interrupted
* Any interruption (time limit, `scancel`, node failure) keeps `checkpoints/training_state/<profile>/latest.pt` from the last save. [LOGIN] `bash resume_pipeline.sh <profile>`. Check: `python scripts/resume_training.py --profile <profile> --status-only` (after `source setup/activate.sh`).

### NaN training loss
* Recognise: `non-finite loss … batch skipped`, or `Loss was NaN/Inf for >20 consecutive batches`.
* Fix: `--set training.amp=none` and/or a lower learning rate, e.g. in `configs/quick_experiment.yaml`: `training: {lr: 5.0e-5, amp: none}`; then `bash resume_pipeline.sh <profile>` (resumes from the last good checkpoint).

### Missing validation outputs
* Recognise: no `logs/<profile>/val_log.csv` rows, `Empty split … val=0`.
* Fix: the validation block is narrower than one patch. Lower `data.guard_band_traces` or `data.patch_size` (smoke) or check the dataset geometry; rerun preprocessing (`--force`) and training (fresh).

---

## Results and packaging

### Missing result files
* Run `source setup/activate.sh && python scripts/validate_outputs.py --profile <profile>`; it lists exactly what is missing. Run the stage that makes it (table in GPU_SERVER_GUIDE.md part 10). Methods skipped because a checkpoint was missing are listed in `results/metrics/<profile>/inference_summary.json`.

### Figure generation failure
* Recognise: errors in job 12. Usually an earlier stage produced nothing: run evaluation first (stage 11). Font/cache warnings from matplotlib are harmless. `MPLCONFIGDIR` is set to `logs/.mplconfig` automatically.

### Final ZIP generation failure
* `Cannot package yet: no PDF …` → add your manuscript PDF + source + `DECLARATION.txt` to `report/manuscript/`.
* `Experiments are incomplete` → finish them, or add `--allow-incomplete` (the ZIP then contains `INCOMPLETE_STATUS.md`).
* `ZIP integrity check failed` / disk errors → check `quota`, free space, rerun.
