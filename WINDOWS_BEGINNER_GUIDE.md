# Windows beginner guide (your laptop)

You finished START_HERE.md steps 1–23: VS Code is open on the project folder and a **PowerShell** terminal is open at the bottom.

Every command box tells you: **where** to type it, **which folder** you must be in, the command, whether to press Enter, what it does, what you should see, how long to wait, how you know it finished, common errors, and the next step.

Contents
* A. Check your laptop (PowerShell, OpenSSH, network)
* B. Connect to the server with SSH (first time + every time)
* C. Upload the project to the server
* D. Leave the server and come back
* E. Download results to your laptop
* F. Download the final submission ZIP
* G. Optional: log in without typing the password every time (SSH key)
* H. Useful PowerShell basics (moving between folders, checking files)

---

## A. Check your laptop

### A1. Allow the project's PowerShell scripts to run (only for this terminal window)

> **WINDOWS POWERSHELL** · folder: the project folder (prompt ends with `DiffPIR_Seismic_Project>`)
> ```powershell
> Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
> ```
> * Press **Enter**.
> * What it does: allows `.ps1` scripts to run **in this terminal window only** (closing the window undoes it; nothing is changed permanently, no admin rights needed).
> * You should see: nothing (a new prompt line). That is success.
> * Error *"…is not recognized"*: you are not in PowerShell – see START_HERE step 22.
> * Next: A2.

Files downloaded from the internet can be "blocked" by Windows. Unblock the three scripts once:

> **WINDOWS POWERSHELL** · project folder
> ```powershell
> Get-ChildItem .\setup\*.ps1 | Unblock-File
> ```
> Press **Enter**. No output = success. Next: A2.

### A2. Run the readiness check

> **WINDOWS POWERSHELL** · project folder
> ```powershell
> .\setup\check_windows.ps1
> ```
> * Press **Enter**. Takes 5–25 seconds (the network test waits a bit).
> * What it does: checks PowerShell, the `ssh` and `scp` programs, the project files, and whether the server's SSH port is reachable.
> * Success looks like:
>   ```
>   == Windows readiness check
>     [PASS] ssh: C:\Windows\System32\OpenSSH\ssh.exe
>     [PASS] scp available
>     [PASS] found START_HERE.md
>     ...
>     [PASS] port 22 on 10.13.1.162 reachable
>   == 8 passed, 0 failed
>   ```
> * `[FAIL] ssh missing`: open **Settings → Apps → Optional features → Add a feature (View features)**, search **OpenSSH Client**, tick it, **Install**, wait, then close and reopen VS Code and repeat A1–A2.
> * `[FAIL] cannot reach 10.13.1.162:22`: your laptop is not on the institute network. Connect to the campus Wi-Fi/LAN, or start the institute VPN if you are off campus (ask your department/IT which VPN to use – this project cannot know it). Then repeat A2.
> * Next: B.

---

## B. Connect to the server with SSH

### B1. Connect

Your login name is configured as `ankur_d` (in `configs/project.yaml`, key `server: user:`). **Use only your own authorised account.** If your username is different, replace `ankur_d` everywhere below, and change it in `configs/project.yaml` (open the file in VS Code, edit the line `user: ankur_d`, press `Ctrl+S`).

> **WINDOWS POWERSHELL** · any folder
> ```powershell
> ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=10 ankur_d@10.13.1.162
> ```
> * Press **Enter**.
> * What it does: opens a secure terminal session on the server. `ServerAliveInterval=30` sends a small "I am still here" message every 30 s so idle connections are not dropped (this helps against `client_loop: send disconnect: Connection reset`).
> * **First time only** you see:
>   ```
>   The authenticity of host '10.13.1.162 (10.13.1.162)' can't be established.
>   ED25519 key fingerprint is SHA256:xxxxxxxxxxxxxxxxxxxxxxxxxxxx.
>   Are you sure you want to continue connecting (yes/no/[fingerprint])?
>   ```
>   This is the server's "ID card". Ideally compare the fingerprint with the one published by your department (GPU User Guide, lab notice board or the administrator). If it matches – or if your department does not publish one and you are on the institute network – type `yes` and press **Enter**. If you ever see **"WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!"**, do **not** continue; ask the administrator (see TROUBLESHOOTING.md "SSH host verification problems").
> * Then: `ankur_d@10.13.1.162's password:` – type your password and press **Enter**. **Nothing appears while you type** (no dots, no stars). That is normal Linux behaviour to hide the password length. If you make a mistake, press Enter and you will be asked again.
> * If the GPU User Guide says you must change the initial password at first login, the server asks for the *current* password, then the *new* one twice. Follow the prompts; afterwards it may disconnect – just run the `ssh` command again with the new password.
> * Success looks like (approximately):
>   ```
>   Welcome to Ubuntu 22.04.5 LTS (GNU/Linux ...)
>   ...  updates can be applied ... *** System restart required ***
>   ankur_d@<hostname>:~$
>   ```
>   The `$` prompt means you are now on the **REMOTE LINUX LOGIN NODE**. The "updates"/"restart required" lines are messages for the administrators – **ignore them; never try to update or restart the server.**
> * `Permission denied, please try again.`: wrong password or wrong username. After 3 tries it stops; run the command again. See TROUBLESHOOTING.md "Permission denied".
> * `Connection timed out`: network/VPN problem (part A2).
> * Next: B2.

### B2. Look around (optional but recommended)

> **REMOTE LINUX LOGIN NODE** · folder: your home (`~`)
> ```bash
> pwd && whoami && hostname && ls
> ```
> Press **Enter**. You see your home directory (`/mnt/home2/home/ankur_d` according to the GPU guide), your username, the machine name and your files. Next: B3.

### B3. Leave the server

> **REMOTE LINUX LOGIN NODE**
> ```bash
> exit
> ```
> Press **Enter**. You see `Connection to 10.13.1.162 closed.` and the `PS C:\...>` prompt again: you are back on **WINDOWS POWERSHELL**. Jobs you submitted with `sbatch` keep running after you leave. Next: C.

---

## C. Upload the project to the server

Do this from Windows (you must **not** be inside SSH – the prompt must start with `PS C:\`).

> **WINDOWS POWERSHELL** · project folder (prompt ends with `DiffPIR_Seismic_Project>`)
> ```powershell
> .\setup\transfer_project.ps1
> ```
> * Press **Enter**. If your username is not `ankur_d`: `.\setup\transfer_project.ps1 -User your_username`
> * What it does:
>   1. finds `DiffPIR_Seismic_Project_READY_TO_RUN.zip` in the parent folder or in Downloads (paths with spaces are fine),
>   2. computes its SHA256 checksum on your laptop,
>   3. uploads the ZIP and a small installer with `scp` (**password prompt #1**),
>   4. on the server: re-computes the checksum, compares it, extracts the project into `~/DiffPIR_Seismic_Project`, converts any Windows line endings, makes the scripts executable (**password prompt #2**).
>   If the project already exists on the server (second upload, e.g. after you edited a config), only code/docs/configs are updated – your `datasets/`, `checkpoints/`, `results/`, `logs/`, `.venv/` and `report/manuscript/` are never overwritten.
> * Wait: upload of ~40 MB takes seconds to a minute on the campus network. The progress bar shows `100%`.
> * Success ends with:
>   ```
>   [remote] SHA256 uploaded : 3f2a...
>   [remote] SHA256 expected : 3f2a...
>   [remote] installed new project at /mnt/home2/home/ankur_d/DiffPIR_Seismic_Project
>   [remote] SUCCESS. ...
>   DONE. The project is in ~/DiffPIR_Seismic_Project on 10.13.1.162.
>   ```
> * `MISMATCH`: the upload was damaged – simply run the same command again.
> * `scp failed` / `Connection reset`: run it again (the transfer restarts and the checksum guarantees correctness). See TROUBLESHOOTING.md "SCP transfer failure".
> * Next: open **GPU_SERVER_GUIDE.md** part 1 (connect with B1 first).

---

## D. Coming back later (after closing VS Code or shutting down the laptop)

Nothing on the server is lost when your laptop is off. To continue:

1. Open VS Code → **File → Open Recent** → `DiffPIR_Seismic_Project` (or START_HERE steps 11–18).
2. **Terminal → New Terminal** (PowerShell).
3. Connect: run the B1 command again.
4. On the server: `cd ~/DiffPIR_Seismic_Project` then `bash check_progress.sh` – it tells you what finished, what is running and what to do next.

---

## E. Download results to your laptop

Run this after `check_progress.sh` shows the `figures` stage as `completed`.

> **WINDOWS POWERSHELL** · project folder
> ```powershell
> .\setup\download_results.ps1 -RunProfile quick_experiment
> ```
> * Press **Enter**. Two password prompts (one to pack the results on the server, one to download).
> * What it does: on the server it zips the figures, tables, metrics, logs and manifests of that profile (small, fast), downloads the ZIP, checks its SHA256, extracts it to `C:\Users\<you>\Downloads\DiffPIR_results\<date_time>\` and opens that folder in Explorer.
> * Options: `-IncludeArrays` (also the raw restored sections, needed for the Results_Exploration notebook, larger), `-IncludeCheckpoints` (also the trained model), `-RunProfile full_experiment` / `smoke_test`.
> * Success ends with `Verified and extracted to: C:\Users\...\Downloads\DiffPIR_results\2026...` and an Explorer window.
> * Where to look first: `results\figures\<profile>\summary\` (bar charts), `results\figures\<profile>\<dataset>\` (sections, traces, spectra), `results\tables\<profile>\` (CSV and LaTeX), `results\metrics\<profile>\factual_summary.md`.
> * `CHECKSUM MISMATCH`: run it again.

---

## F. Download the final submission ZIP

After `bash package_final_submission.sh ...` finished on the server (GPU_SERVER_GUIDE.md part 11):

> **WINDOWS POWERSHELL** · project folder
> ```powershell
> .\setup\download_results.ps1 -FinalZip
> ```
> * Press **Enter**, type the password.
> * It downloads `DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip` and its `.sha256` file, verifies the checksum and opens the folder `Downloads\DiffPIR_results\<date_time>\`.
> * To check the contents: double-click the ZIP in Explorer – you should see `DiffPIR_Seismic_Project\` with `src`, `scripts`, `configs`, `original_diffpir`, `results`, `datasets`, `checkpoints`, `report\manuscript\` (your paper) and `SUBMISSION_STATUS.json`. If there is an `INCOMPLETE_STATUS.md`, some experiments were missing when you packaged.

---

## G. Optional: SSH key so you do not type the password each time

This is the standard, safe way; your **private** key never leaves your laptop and nothing is stored in the project.

> **WINDOWS POWERSHELL**
> ```powershell
> ssh-keygen -t ed25519
> ```
> Press **Enter** three times (default file, no passphrase – or type a passphrase you will remember). It creates `C:\Users\<you>\.ssh\id_ed25519` (private, keep secret) and `id_ed25519.pub` (public).

> **WINDOWS POWERSHELL**
> ```powershell
> type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh ankur_d@10.13.1.162 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
> ```
> Press **Enter**, type your password once. From now on `ssh ankur_d@10.13.1.162` logs in without a password. (Only do this if your department allows key-based login.)

---

## H. PowerShell basics

| You want to… | Type (then Enter) |
|---|---|
| see where you are | `pwd` |
| list files | `ls` |
| go into a folder | `cd setup` |
| go up one folder | `cd ..` |
| go to the project folder | `cd "$env:USERPROFILE\Downloads\DiffPIR_Seismic_Project_READY_TO_RUN\DiffPIR_Seismic_Project"` |
| check a file exists | `Test-Path .\configs\project.yaml` (shows True/False) |
| stop a running command | `Ctrl+C` |
| clear the screen | `cls` |

Paths with spaces must be in quotes: `cd "C:\My Folder"`.
