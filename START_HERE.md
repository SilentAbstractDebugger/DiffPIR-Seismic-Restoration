# START HERE

This folder is a complete, ready-to-run research project:

**"Denoising Diffusion Models for Plug-and-Play Image Restoration" (DiffPIR, Zhu et al., CVPRW 2023), reproduced and adapted to seismic data.**

It contains the official DiffPIR code (unchanged), a seismic version of the method, six seismic datasets (downloaded automatically), training, testing, evaluation, figures, Slurm jobs for the department GPU, and step-by-step guides.

You do **not** need to know anything about Linux, SSH, Slurm or diffusion models. Follow the guides in order and copy-paste the commands.

---

## What happens, in one picture

```
Your Windows laptop                         Department GPU server (10.13.1.162)
-------------------                         -----------------------------------
1. Download + extract this ZIP
2. Open it in VS Code
3. setup\transfer_project.ps1  ─────────►  ~/DiffPIR_Seismic_Project
                                            4. bash run_smoke_test.sh        (≈1 h, checks everything works)
                                            5. bash run_quick_experiment.sh  (real, preliminary results)
                                            6. bash check_progress.sh        (see what is running)
7. setup\download_results.ps1  ◄─────────  figures, tables, metrics
8. Write YOUR report (no AI), put it in report/manuscript/
9. bash package_final_submission.sh  ───►  DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip
10. setup\download_results.ps1 -FinalZip ◄─ final ZIP on your laptop
```

## Which guide do I read?

| Order | File | What it covers |
|---|---|---|
| 1 | **START_HERE.md** (this file) | Steps 1–23: download, extract, open in VS Code, open the terminal |
| 2 | **WINDOWS_BEGINNER_GUIDE.md** | Everything on your laptop: checking tools, connecting with SSH, uploading the project, downloading results |
| 3 | **GPU_SERVER_GUIDE.md** | Everything on the server: environment, smoke test, experiments, monitoring, recovery, final ZIP |
| any time | **TROUBLESHOOTING.md** | Every error we could think of, with exact fixes |
| short version | **QUICK_START.md** | The same commands without explanations (once you know the ropes) |
| alternative | **COLAB_GUIDE.md** | Running the small smoke test on Google Colab |
| understanding | `documentation/` | Theory, maths, architecture, code walkthrough, results interpretation |
| report & seminar | `report/`, `presentation/` | Empty IEEE TGRS structure, checklists, viva questions |
| status | **PROJECT_STATUS.md**, **TEST_REPORT.md**, **KNOWN_LIMITATIONS.md** | What is done, what was tested, what is not |

## How to read the command boxes

Every command in every guide has a label that tells you **where** to type it:

* **WINDOWS POWERSHELL** – the terminal inside VS Code on your laptop (prompt looks like `PS C:\Users\...>`)
* **REMOTE LINUX LOGIN NODE** – after you connected with `ssh` (prompt looks like `ankur_d@hostname:~$`)
* **SLURM COMPUTE SESSION** – only inside an interactive GPU session started with `srun` (rarely needed)

Never type a command in the wrong place. If you are unsure where you are, look at the prompt.

To copy a command: select it with the mouse, press `Ctrl+C`, click in the terminal, press `Ctrl+V` (or right-click), then press `Enter`.

## If you are short on time

The original deadline has passed, so get a **working minimum** first:

1. Steps 1–23 below, then WINDOWS_BEGINNER_GUIDE.md parts A–D (≈ 30 min).
2. GPU_SERVER_GUIDE.md parts 1–5: environment + smoke test (≈ 1 h, mostly waiting in the queue).
3. GPU_SERVER_GUIDE.md part 6: `bash run_quick_experiment.sh` – original-paper demo + all six seismic datasets with real (preliminary) numbers (≈ half a day, estimate).
4. Download the figures and tables. You can present these as **preliminary** results while the full experiment runs.

---

## Steps 1–23: from the download to an open terminal

**Step 1.** Click the download link of `DiffPIR_Seismic_Project_READY_TO_RUN.zip` that was given to you.

**Step 2.** Wait until the download finishes. In Chrome/Edge the download icon at the top right stops spinning and shows the file name.

**Step 3.** Open **Windows File Explorer**: press the `Windows` key and `E` together, or click the yellow folder icon in the taskbar.

**Step 4.** Click **Downloads** in the left sidebar.

**Step 5.** Find `DiffPIR_Seismic_Project_READY_TO_RUN.zip`. (If you see several copies like `(1)`, take the newest – sort by *Date modified*.)

**Step 6.** Right-click the ZIP file. (Windows 11: if you do not see "Extract All", click **Show more options** first.)

**Step 7.** Click **Extract All…**.

**Step 8.** Keep the suggested location, which is `C:\Users\<your name>\Downloads\DiffPIR_Seismic_Project_READY_TO_RUN`. Make sure **"Show extracted files when complete"** is ticked.

**Step 9.** Click **Extract**.

**Step 10.** Wait until the progress window closes (a few seconds). A new Explorer window opens. Inside it you see **one** folder: `DiffPIR_Seismic_Project`. That folder is "the project folder" in all guides.
*Keep the ZIP file in Downloads* – the upload script uses it (it is byte-identical to what was tested).

**Step 11.** Open the Windows **Start** menu (Windows key).

**Step 12.** Type `Visual Studio Code`.
*Not installed?* Go to https://code.visualstudio.com/, click **Download for Windows**, run the downloaded `VSCodeUserSetup-x64-….exe`, accept the licence, keep all defaults but **tick "Add to PATH"**, click **Install**, then **Finish**. Then repeat Step 11–12.

**Step 13.** Click **Visual Studio Code** to open it. (First start: you may see a "Welcome" tab – you can close it.)

**Step 14.** Click **File** in the top menu bar.

**Step 15.** Click **Open Folder…**.

**Step 16.** In the window that opens, click **Downloads** on the left, then double-click `DiffPIR_Seismic_Project_READY_TO_RUN`.

**Step 17.** Click **once** on the folder `DiffPIR_Seismic_Project` (do not double-click into it).

**Step 18.** Click **Select Folder**.

**Step 19.** VS Code asks **"Do you trust the authors of the files in this folder?"**
* The files are plain text scripts you can read. You may first look at what will run on your laptop: the only Windows scripts are in `setup\` and end in `.ps1` (`check_windows.ps1`, `transfer_project.ps1`, `download_results.ps1`). They only use `ssh`, `scp`, hashing and unzipping – no installation, no passwords stored.
* Click **"Yes, I trust the authors"**. (If you click "No", VS Code opens in Restricted Mode: you can still read files, but the terminal may be limited. You can change it later via the shield icon in the bottom-left.)

**Step 20.** Click **Terminal** in the top menu bar. (If you do not see the menu bar, press `Alt` once.)

**Step 21.** Click **New Terminal**. A panel opens at the bottom of the window.

**Step 22.** Check that it is **PowerShell**: at the top-right of the terminal panel there is a drop-down that says `powershell`. If it says `bash`, `cmd` or something else, click the small `˅` arrow next to the `+`, choose **PowerShell**.

**Step 23.** Check that the terminal is inside the project folder. The prompt must end with `DiffPIR_Seismic_Project>`, for example

```
PS C:\Users\Ankur\Downloads\DiffPIR_Seismic_Project_READY_TO_RUN\DiffPIR_Seismic_Project>
```

To be sure, type this and press Enter:

> **WINDOWS POWERSHELL** · in the project folder
> ```powershell
> Test-Path .\START_HERE.md
> ```
> You should see `True`. If you see `False`, you are in the wrong folder: type `cd "$env:USERPROFILE\Downloads\DiffPIR_Seismic_Project_READY_TO_RUN\DiffPIR_Seismic_Project"` and press Enter, then try again.

**Continue with `WINDOWS_BEGINNER_GUIDE.md`, part A.** (Open it in VS Code: click it in the file list on the left. Press `Ctrl+Shift+V` to see it nicely formatted.)

---

## The three main commands on the server (after setup)

```bash
bash run_smoke_test.sh          # does everything work? (pipeline check, not science)
bash run_quick_experiment.sh    # all six datasets + original demo, preliminary results
bash run_full_experiment.sh     # the complete study (training spans several 24 h jobs automatically)
bash check_progress.sh          # what is done / running / failed, and what to do next
bash resume_pipeline.sh quick_experiment      # continue after any failure or disconnection
bash package_final_submission.sh quick_experiment   # final ZIP (after you add your report)
```

## Rules this project follows for you

* Heavy work only through Slurm (`sbatch`), never on the login node; at most **one GPU** at a time (jobs are chained); ≤ 40 CPUs, ≤ 4 GB RAM per CPU, < 24 h per job; storage kept far below 220 GB.
* No `sudo`, no system changes, no restart of the server, no passwords stored anywhere.
* No invented results: every number and figure is produced by code from real outputs; anything not run is shown as **pending**.
* The professor does not allow AI-written manuscripts: the `report/` folder contains only an empty structure, checklists and your verified experimental evidence. **You write the text.**
