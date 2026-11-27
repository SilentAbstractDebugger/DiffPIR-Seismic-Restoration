<#
.SYNOPSIS
  Download results (figures, tables, metrics, logs; optionally arrays/checkpoints/final ZIP) from the server.
.USAGE (Windows PowerShell, inside the extracted project folder)
  powershell -ExecutionPolicy Bypass -File .\setup\download_results.ps1
  powershell -ExecutionPolicy Bypass -File .\setup\download_results.ps1 -RunProfile full_experiment -IncludeArrays
  powershell -ExecutionPolicy Bypass -File .\setup\download_results.ps1 -FinalZip
  Files land in  %USERPROFILE%\Downloads\DiffPIR_results\<date-time>\
#>
param(
    [string]$User = "",
    [string]$Server = "",
    [string]$RemoteDir = "",
    [string]$RunProfile = "quick_experiment",
    [switch]$IncludeArrays,
    [switch]$IncludeCheckpoints,
    [switch]$FinalZip
)
$ErrorActionPreference = "Stop"

function Get-ProjectRoot {
    $here = Split-Path -Parent $PSCommandPath
    return (Resolve-Path (Join-Path $here "..")).Path
}
function Get-ServerSetting([string]$root, [string]$key, [string]$fallback) {
    $cfg = Join-Path $root "configs\project.yaml"
    if (Test-Path -LiteralPath $cfg) {
        $inServer = $false
        foreach ($line in Get-Content -LiteralPath $cfg) {
            if ($line -match '^server:') { $inServer = $true; continue }
            if ($inServer -and $line -match '^\S') { break }
            if ($inServer -and $line -match "^\s+$key\s*:\s*([^#]+)") { return $Matches[1].Trim().Trim('"') }
        }
    }
    return $fallback
}
function Require-Command([string]$name, [string]$hint) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        Write-Host "ERROR: '$name' is not available. $hint" -ForegroundColor Red
        exit 1
    }
}

$root = Get-ProjectRoot
if (-not $User)      { $User = Get-ServerSetting $root "user" "ankur_d" }
if (-not $Server)    { $Server = Get-ServerSetting $root "host" "10.13.1.162" }
if (-not $RemoteDir) { $RemoteDir = Get-ServerSetting $root "remote_dir" "DiffPIR_Seismic_Project" }
Require-Command "ssh" "Install the OpenSSH Client (Settings > Apps > Optional features)."
Require-Command "scp" "Install the OpenSSH Client."
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$dest = Join-Path $env:USERPROFILE "Downloads\DiffPIR_results\$stamp"
New-Item -ItemType Directory -Force -Path $dest | Out-Null

if ($FinalZip) {
    Write-Host "Downloading the final submission ZIP (password prompt) ..." -ForegroundColor Cyan
    & scp "${User}@${Server}:~/$RemoteDir/DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip" "${User}@${Server}:~/$RemoteDir/DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip.sha256" "$dest"
    if ($LASTEXITCODE -ne 0) { Write-Host "Download failed. Did package_final_submission.sh finish?" -ForegroundColor Red; exit 1 }
    $want = (Get-Content -LiteralPath (Join-Path $dest "DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip.sha256")).Split(" ")[0].ToLower()
    $got = (Get-FileHash -LiteralPath (Join-Path $dest "DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip") -Algorithm SHA256).Hash.ToLower()
    if ($want -ne $got) { Write-Host "CHECKSUM MISMATCH - download again." -ForegroundColor Red; exit 1 }
    Write-Host "Verified. Final ZIP: $dest\DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip" -ForegroundColor Green
    explorer.exe $dest
    exit 0
}

$flags = ""
if ($IncludeArrays) { $flags += " --arrays" }
if ($IncludeCheckpoints) { $flags += " --checkpoints" }
$archive = "diffpir_results_${RunProfile}_$stamp.zip"
Write-Host "[1/2] Packing results on the server (password prompt #1) ..." -ForegroundColor Cyan
& ssh "${User}@${Server}" "cd ~/$RemoteDir && python3 setup/pack_results.py $RunProfile ~/$archive$flags"
if ($LASTEXITCODE -ne 0) { Write-Host "Packing failed (exit $LASTEXITCODE)." -ForegroundColor Red; exit 1 }
Write-Host "[2/2] Downloading (password prompt #2) ..." -ForegroundColor Cyan
& scp "${User}@${Server}:~/$archive" "${User}@${Server}:~/$archive.sha256" "$dest"
if ($LASTEXITCODE -ne 0) { Write-Host "scp failed - run the script again (nothing is lost)." -ForegroundColor Red; exit 1 }
$want = (Get-Content -LiteralPath (Join-Path $dest "$archive.sha256")).Split(" ")[0].ToLower()
$got = (Get-FileHash -LiteralPath (Join-Path $dest $archive) -Algorithm SHA256).Hash.ToLower()
if ($want -ne $got) { Write-Host "CHECKSUM MISMATCH - run the script again." -ForegroundColor Red; exit 1 }
Expand-Archive -LiteralPath (Join-Path $dest $archive) -DestinationPath $dest -Force
Write-Host "`nVerified and extracted to: $dest" -ForegroundColor Green
Write-Host "(The archive stays on the server as ~/$archive; delete it there with: rm ~/$archive*)"
explorer.exe $dest
