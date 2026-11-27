<#
.SYNOPSIS
  Upload the project ZIP to the GPU server, verify it, and install/update it there.
.USAGE (Windows PowerShell, inside the extracted project folder)
  powershell -ExecutionPolicy Bypass -File .\setup\transfer_project.ps1
  powershell -ExecutionPolicy Bypass -File .\setup\transfer_project.ps1 -User your_username
  powershell -ExecutionPolicy Bypass -File .\setup\transfer_project.ps1 -ZipPath "C:\path with spaces\DiffPIR_Seismic_Project_READY_TO_RUN.zip"
  You will type your server password up to 2 times (once for scp, once for ssh). Nothing is stored.
#>
param(
    [string]$User = "",
    [string]$Server = "",
    [string]$ZipPath = "",
    [string]$RemoteDir = ""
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
Require-Command "ssh" "Install 'OpenSSH Client': Settings > Apps > Optional features > Add a feature > OpenSSH Client."
Require-Command "scp" "It comes with the OpenSSH Client (see above)."

Write-Host "Project folder : $root"
Write-Host "Server         : $User@$Server"
Write-Host "Remote folder  : ~/$RemoteDir"

# 1. Find the ZIP to send (the original download is best: it is byte-identical to what was tested)
if (-not $ZipPath) {
    $cands = @(
        (Join-Path (Split-Path -Parent $root) "DiffPIR_Seismic_Project_READY_TO_RUN.zip"),
        (Join-Path $env:USERPROFILE "Downloads\DiffPIR_Seismic_Project_READY_TO_RUN.zip")
    )
    foreach ($c in $cands) { if (Test-Path -LiteralPath $c) { $ZipPath = $c; break } }
}
if (-not $ZipPath) {
    $ZipPath = Join-Path $env:TEMP "DiffPIR_Seismic_Project_upload.zip"
    Write-Host "Original ZIP not found - packing the current project folder into $ZipPath"
    if (Test-Path -LiteralPath $ZipPath) { Remove-Item -LiteralPath $ZipPath }
    $tmpDir = Join-Path $env:TEMP "DiffPIR_pack"
    if (Test-Path -LiteralPath $tmpDir) { Remove-Item -LiteralPath $tmpDir -Recurse -Force }
    New-Item -ItemType Directory -Path (Join-Path $tmpDir "DiffPIR_Seismic_Project") | Out-Null
    Get-ChildItem -LiteralPath $root -Force | Where-Object { $_.Name -notin @(".venv", "datasets", "checkpoints", "results", "logs", ".cache") } |
        Copy-Item -Destination (Join-Path $tmpDir "DiffPIR_Seismic_Project") -Recurse -Force
    foreach ($d in @("datasets", "checkpoints", "results", "logs")) {
        $s = Join-Path $root $d
        if (Test-Path -LiteralPath $s) {
            Get-ChildItem -LiteralPath $s -Recurse -File -Include *.md, *.json -ErrorAction SilentlyContinue | ForEach-Object {
                $rel = $_.FullName.Substring($root.Length).TrimStart('\')
                $dst = Join-Path (Join-Path $tmpDir "DiffPIR_Seismic_Project") $rel
                New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
                Copy-Item -LiteralPath $_.FullName -Destination $dst
            }
        }
    }
    Compress-Archive -Path (Join-Path $tmpDir "DiffPIR_Seismic_Project") -DestinationPath $ZipPath
    Remove-Item -LiteralPath $tmpDir -Recurse -Force
}
$ZipPath = (Resolve-Path -LiteralPath $ZipPath).Path
$hash = (Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256).Hash.ToLower()
$sizeMB = [math]::Round((Get-Item -LiteralPath $ZipPath).Length / 1MB, 1)
Write-Host "ZIP            : $ZipPath ($sizeMB MB)"
Write-Host "SHA256         : $hash"

# 2. Upload ZIP + installer (scp keeps going byte-exact; on failure just run this script again)
$installer = Join-Path $root "setup\remote_install.py"
Write-Host "`n[1/2] Uploading (password prompt #1) ..." -ForegroundColor Cyan
& scp -o ServerAliveInterval=30 -o ServerAliveCountMax=10 "$ZipPath" "$installer" "${User}@${Server}:~/"
if ($LASTEXITCODE -ne 0) { Write-Host "scp failed (exit $LASTEXITCODE). See TROUBLESHOOTING.md 'SCP transfer failure'." -ForegroundColor Red; exit 1 }
$zipName = Split-Path -Leaf $ZipPath

# 3. Verify + install on the server (lightweight: hashing and unzipping a ~50 MB file)
Write-Host "`n[2/2] Verifying and installing on the server (password prompt #2) ..." -ForegroundColor Cyan
$remoteCmd = "python3 ~/remote_install.py ~/'$zipName' $hash ~/$RemoteDir && rm -f ~/remote_install.py"
& ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=10 "${User}@${Server}" $remoteCmd
if ($LASTEXITCODE -ne 0) { Write-Host "Remote install failed (exit $LASTEXITCODE). See TROUBLESHOOTING.md 'Archive extraction failure'." -ForegroundColor Red; exit 1 }
Write-Host "`nDONE. The project is in ~/$RemoteDir on $Server." -ForegroundColor Green
Write-Host "Next: ssh $User@$Server   then   cd ~/$RemoteDir   and   bash setup/check_environment.sh"
