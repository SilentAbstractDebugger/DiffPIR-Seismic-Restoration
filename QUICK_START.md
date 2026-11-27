# Quick start (commands only — explanations in START_HERE / WINDOWS_BEGINNER_GUIDE / GPU_SERVER_GUIDE)

**WINDOWS POWERSHELL** (project folder)
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
Get-ChildItem .\setup\*.ps1 | Unblock-File
.\setup\check_windows.ps1
.\setup\transfer_project.ps1                 # -User <name> if not ankur_d
ssh -o ServerAliveInterval=30 ankur_d@10.13.1.162
```
**REMOTE LINUX LOGIN NODE**
```bash
cd ~/DiffPIR_Seismic_Project
bash setup/check_environment.sh
bash run_smoke_test.sh                       # wait ~1 h; bash check_progress.sh smoke_test
bash run_quick_experiment.sh                 # bash check_progress.sh quick_experiment
bash run_full_experiment.sh                  # optional, multi-day
bash resume_pipeline.sh quick_experiment     # after any failure
# put your manuscript PDF + .tex/.docx + DECLARATION.txt in report/manuscript/ then:
bash package_final_submission.sh quick_experiment
exit
```
**WINDOWS POWERSHELL**
```powershell
.\setup\download_results.ps1 -RunProfile quick_experiment
.\setup\download_results.ps1 -FinalZip
```
