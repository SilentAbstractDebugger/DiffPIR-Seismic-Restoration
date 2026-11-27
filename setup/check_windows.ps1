<#
.SYNOPSIS
  Checks your Windows computer is ready: PowerShell, OpenSSH, VS Code, project files, network.
.USAGE  powershell -ExecutionPolicy Bypass -File .\setup\check_windows.ps1
#>
param([string]$Server = "")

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
if (-not $Server) { $Server = Get-ServerSetting $root "host" "10.13.1.162" }
$ok = 0; $bad = 0
function Pass($m) { Write-Host "  [PASS] $m" -ForegroundColor Green; $script:ok++ }
function Fail($m) { Write-Host "  [FAIL] $m" -ForegroundColor Red; $script:bad++ }
Write-Host "== Windows readiness check"
Write-Host "  PowerShell $($PSVersionTable.PSVersion) on $([System.Environment]::OSVersion.VersionString)"
if (Get-Command ssh -ErrorAction SilentlyContinue) { Pass "ssh: $((Get-Command ssh).Source)" } else { Fail "ssh missing -> Settings > Apps > Optional features > OpenSSH Client" }
if (Get-Command scp -ErrorAction SilentlyContinue) { Pass "scp available" } else { Fail "scp missing (comes with OpenSSH Client)" }
if (Get-Command code -ErrorAction SilentlyContinue) { Pass "VS Code 'code' command available" } else { Write-Host "  [INFO] 'code' command not on PATH (fine if you opened VS Code from the Start menu)" }
foreach ($f in @("START_HERE.md", "configs\project.yaml", "run_pipeline.sh", "setup\transfer_project.ps1", "setup\remote_install.py")) {
    if (Test-Path -LiteralPath (Join-Path $root $f)) { Pass "found $f" } else { Fail "missing $f - are you in the extracted DiffPIR_Seismic_Project folder?" }
}
$crlf = Get-ChildItem -LiteralPath $root -Recurse -Filter *.sh -ErrorAction SilentlyContinue | Where-Object { (Get-Content -LiteralPath $_.FullName -Raw) -match "`r`n" }
if ($crlf) { Write-Host "  [INFO] $($crlf.Count) .sh file(s) have Windows line endings locally; they are fixed automatically on the server." } else { Pass "shell scripts have Unix line endings" }
Write-Host "  Testing network path to ${Server}:22 (needs institute network or VPN) ..."
try {
    $t = Test-NetConnection -ComputerName $Server -Port 22 -WarningAction SilentlyContinue
    if ($t.TcpTestSucceeded) { Pass "port 22 on $Server reachable" } else { Fail "cannot reach ${Server}:22 -> connect to the institute network/VPN (TROUBLESHOOTING.md 'SSH connection timeout')" }
} catch { Write-Host "  [INFO] Test-NetConnection not available; try: ssh $Server" }
Write-Host "== $ok passed, $bad failed"
if ($bad -gt 0) { exit 1 }
