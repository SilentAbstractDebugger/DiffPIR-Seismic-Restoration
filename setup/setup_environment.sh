#!/usr/bin/env bash
# =====================================================================
# Create the isolated Python environment for this project (user level, no sudo).
# Safe to rerun: an existing, working environment is reused.
#
#   Where   : run INSIDE A SLURM JOB (slurm_jobs/01_environment_test.sh does this for you)
#   Creates : <project>/.venv   (conda prefix env or python venv)
#   Order   : 1) existing conda/mamba  2) system python3.10 venv  3) user Miniforge in ~/miniforge3
# Variables you may set beforehand (optional):
#   DIFFPIR_TORCH_INDEX  pip index for PyTorch (default CUDA 12.1 wheels)
#   DIFFPIR_MODULES      environment modules to load first, e.g. "anaconda3"
# =====================================================================
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_DIR="$ROOT/.venv"
TORCH_INDEX="${DIFFPIR_TORCH_INDEX:-https://download.pytorch.org/whl/cu121}"
PY_WANT="3.10"
export PIP_CACHE_DIR="$ROOT/.cache/pip"
mkdir -p "$ROOT/logs" "$PIP_CACHE_DIR"
LOG="$ROOT/logs/setup_environment_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1
say() { echo -e "\n[setup] $*"; }
die() { echo -e "\n[setup] ERROR: $*\n[setup] Full log: $LOG\n[setup] See TROUBLESHOOTING.md" >&2; exit 1; }

say "Project root : $ROOT"
say "OS           : $(uname -srm) | $(grep -m1 PRETTY_NAME /etc/os-release 2>/dev/null | cut -d= -f2)"
say "Host         : $(hostname)   Slurm job: ${SLURM_JOB_ID:-none}"
if [[ -z "${SLURM_JOB_ID:-}" ]] && command -v sbatch >/dev/null 2>&1; then
  echo "[setup] NOTE: you are not inside a Slurm job. The department guide asks for heavy installs to run"
  echo "        through Slurm:  sbatch slurm_jobs/01_environment_test.sh"
  if [[ "${DIFFPIR_ALLOW_LOGIN_NODE:-0}" != "1" ]]; then
    die "Refusing to install on the login node. (Override only with permission: DIFFPIR_ALLOW_LOGIN_NODE=1)"
  fi
fi

if command -v module >/dev/null 2>&1; then
  say "Environment modules available (python/cuda/conda related):"
  (module -t avail 2>&1 | grep -Ei 'python|cuda|conda|anaconda|miniforge' | head -20) || true
  for m in ${DIFFPIR_MODULES:-}; do say "module load $m"; module load "$m" || die "module load $m failed"; done
fi

if command -v nvidia-smi >/dev/null 2>&1; then
  say "GPU / driver: $(nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader | head -1)"
  DRV=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1 | cut -d. -f1)
  if [[ -n "$DRV" && "$DRV" -lt 530 ]]; then
    say "Driver $DRV < 530: switching PyTorch wheels to CUDA 11.8"; TORCH_INDEX="https://download.pytorch.org/whl/cu118"
  fi
else
  say "nvidia-smi not found here (normal on CPU nodes). PyTorch CUDA wheels still install; GPU is tested later."
fi

PY=""
if [[ -x "$ENV_DIR/bin/python" ]] && "$ENV_DIR/bin/python" -c "import torch, segyio, yaml" 2>/dev/null; then
  say "Existing environment works: $ENV_DIR (reusing; delete .venv to rebuild)"
  PY="$ENV_DIR/bin/python"
else
  if [[ -d "$ENV_DIR" ]]; then
    say "Found an incomplete $ENV_DIR; moving it to $ENV_DIR.broken_$(date +%s) (not deleted)"
    mv "$ENV_DIR" "$ENV_DIR.broken_$(date +%s)"
  fi
  CONDA_BIN="$(command -v mamba || command -v conda || true)"
  if [[ -z "$CONDA_BIN" && -x "$HOME/miniforge3/bin/conda" ]]; then CONDA_BIN="$HOME/miniforge3/bin/conda"; fi
  if [[ -n "$CONDA_BIN" ]]; then
    say "Using conda: $CONDA_BIN -> creating prefix env with Python $PY_WANT"
    "$CONDA_BIN" create -y -p "$ENV_DIR" "python=$PY_WANT" pip || die "conda create failed"
  elif command -v "python$PY_WANT" >/dev/null 2>&1 && "python$PY_WANT" -m venv --help >/dev/null 2>&1 \
       && "python$PY_WANT" -m venv "$ENV_DIR" 2>/dev/null; then
    say "Using system python$PY_WANT venv"
  else
    rm -rf "$ENV_DIR"
    say "No conda and no working python$PY_WANT venv -> installing Miniforge in $HOME/miniforge3 (user level, ~400 MB)"
    MF="$ROOT/.cache/Miniforge3.sh"
    curl -fL --retry 5 -o "$MF" "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh" \
      || die "Could not download Miniforge (no internet on this node?)"
    bash "$MF" -b -p "$HOME/miniforge3" || die "Miniforge install failed"
    "$HOME/miniforge3/bin/conda" create -y -p "$ENV_DIR" "python=$PY_WANT" pip || die "conda create failed"
  fi
  PY="$ENV_DIR/bin/python"
  say "Upgrading pip"; "$PY" -m pip install --upgrade "pip<25" wheel setuptools
  say "Installing PyTorch 2.3.1 / torchvision 0.18.1 from $TORCH_INDEX"
  "$PY" -m pip install "torch==2.3.1" "torchvision==0.18.1" --index-url "$TORCH_INDEX" \
    || die "PyTorch install failed (see TROUBLESHOOTING.md 'Package installation failure')"
  say "Installing project requirements"
  "$PY" -m pip install -r "$ROOT/requirements.txt" || die "requirements install failed"
fi

if [[ ! -f "$ROOT/original_diffpir/motionblur/motionblur.py" ]]; then
  say "Fetching motionblur helper required by the official deblurring code (pinned commit)"
  git clone -q https://github.com/LeviBorodenko/motionblur.git "$ROOT/original_diffpir/motionblur" \
    && git -C "$ROOT/original_diffpir/motionblur" checkout -q 578137887b2067c532bd4e422ff5afdcabfccebf \
    || say "WARNING: could not fetch motionblur (only the original motion-deblur reproduction needs it)"
fi

say "Verifying imports"
"$PY" - <<'PYEOF' || die "import verification failed"
import importlib, sys
mods = ["torch", "torchvision", "numpy", "scipy", "cv2", "PIL", "matplotlib", "skimage", "segyio", "yaml",
        "hdf5storage", "lpips", "requests", "gdown", "pandas", "tqdm", "pytest"]
bad = []
for m in mods:
    try:
        mod = importlib.import_module(m); print(f"  ok  {m:12s} {getattr(mod, '__version__', '')}")
    except Exception as e:
        bad.append(m); print(f"  BAD {m:12s} {e}")
import torch
x = torch.randn(64, 64); assert torch.isfinite(x @ x).all()
print("  torch CPU matmul ok | torch", torch.__version__, "| built for CUDA", torch.version.cuda,
      "| cuda available here:", torch.cuda.is_available())
sys.exit(1 if bad else 0)
PYEOF

say "Recording environment manifest"
"$PY" -m pip freeze > "$ROOT/logs/environment_manifest.txt"
(cd "$ROOT" && "$PY" -c "import sys; sys.path.insert(0,'.'); from src.utils.misc import environment_info, save_json; save_json(environment_info(), 'logs/environment_manifest.json')")
"$PY" -m pip cache purge >/dev/null 2>&1 || true
say "DONE. Activate with:  source setup/activate.sh"
