#!/usr/bin/env bash
# Preflight diagnostics. Cheap: safe on the login node (no GPU work); full GPU test inside Slurm.
#   bash setup/check_environment.sh            # login node: Slurm, storage, files, environment
#   (inside a GPU job it also runs a CUDA test)
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
pass=0; fail=0; warn=0
ok()   { echo "  [PASS] $*"; pass=$((pass+1)); }
bad()  { echo "  [FAIL] $*"; fail=$((fail+1)); }
note() { echo "  [WARN] $*"; warn=$((warn+1)); }
echo "== Preflight check: $(date) on $(hostname) (Slurm job: ${SLURM_JOB_ID:-none})"
echo "-- project files"
for f in configs/project.yaml configs/datasets.yaml requirements.txt original_diffpir/main_ddpir.py src/restoration/diffpir.py; do
  [[ -f "$f" ]] && ok "$f" || bad "$f missing (incomplete transfer? re-run setup/transfer_project.ps1)"; done
if grep -l $'\r' setup/*.sh slurm_jobs/*.sh ./*.sh >/dev/null 2>&1; then
  bad "Windows CRLF line endings in shell scripts -> run: python3 setup/fix_line_endings.py"; else ok "Unix line endings"; fi
echo "-- Slurm"
if command -v sinfo >/dev/null 2>&1; then
  ok "sinfo found"; sinfo -o "%P %a %l %D %G %t" 2>/dev/null | head -8 | sed 's/^/        /'
  DEF=$(sinfo -h -o "%P" 2>/dev/null | grep '\*' | tr -d '*' | head -1); echo "        default partition: ${DEF:-unknown}"
else bad "Slurm commands not found (are you on the cluster login node?)"; fi
echo "-- storage"
if command -v quota >/dev/null 2>&1; then quota -s 2>/dev/null | sed 's/^/        /' || true; fi
USED=$(du -sh "$ROOT" 2>/dev/null | cut -f1); echo "        project folder uses: $USED"
FREE=$(df -h "$ROOT" | awk 'NR==2{print $4}'); echo "        filesystem free: $FREE"
echo "-- python environment"
if [[ -x .venv/bin/python ]]; then
  ok ".venv present: $(.venv/bin/python --version 2>&1)"
  .venv/bin/python -c "import torch, segyio, yaml, lpips; print('        torch', torch.__version__, 'cuda build', torch.version.cuda)" && ok "core imports" || bad "core imports failed -> rerun setup"
else note ".venv not created yet -> sbatch slurm_jobs/01_environment_test.sh"; fi
command -v python3 >/dev/null && echo "        system python3: $(python3 --version 2>&1)"
command -v conda >/dev/null && echo "        conda: $(conda --version 2>&1)" || echo "        conda: not on PATH"
echo "-- data and checkpoints"
[[ -f datasets/dataset_manifest.json ]] && ok "dataset manifest exists" || note "datasets not downloaded yet"
[[ -f checkpoints/pretrained/diffusion_ffhq_10m.pt ]] && ok "FFHQ checkpoint present" || note "FFHQ checkpoint not downloaded yet"
echo "-- GPU (only meaningful inside a GPU job)"
if [[ -n "${SLURM_JOB_ID:-}" ]] && command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=index,name,driver_version,memory.total,memory.used --format=csv | sed 's/^/        /'
  if [[ -x .venv/bin/python ]]; then
    .venv/bin/python - <<'PY' && ok "CUDA tensor test" || bad "CUDA test failed (TROUBLESHOOTING.md 'CUDA unavailable')"
import torch, time
assert torch.cuda.is_available(), "torch.cuda.is_available() is False"
d = torch.device("cuda"); p = torch.cuda.get_device_properties(0)
print(f"        {p.name} | {p.total_memory/1024**3:.1f} GB | capability {p.major}.{p.minor} | torch CUDA {torch.version.cuda}")
a = torch.randn(4096, 4096, device=d); torch.cuda.synchronize(); t = time.time()
for _ in range(10): b = a @ a
torch.cuda.synchronize(); print(f"        matmul 10x4096^3: {time.time()-t:.3f}s; bf16 supported: {torch.cuda.is_bf16_supported()}")
free, total = torch.cuda.mem_get_info(); print(f"        free GPU memory {free/1024**3:.1f}/{total/1024**3:.1f} GB")
PY
  fi
else note "not in a GPU job - GPU not tested (sbatch slurm_jobs/00_gpu_check.sh)"; fi
echo "== $pass passed, $fail failed, $warn warnings"
[[ $fail -eq 0 ]]
