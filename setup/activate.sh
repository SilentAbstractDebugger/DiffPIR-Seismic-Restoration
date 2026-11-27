#!/usr/bin/env bash
# Usage (from the project folder):  source setup/activate.sh
_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "$_ROOT/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$_ROOT/.venv/bin/activate"
elif [[ -d "$_ROOT/.venv/conda-meta" ]]; then
  _CONDA="$(command -v conda || echo "$HOME/miniforge3/bin/conda")"
  eval "$("$_CONDA" shell.bash hook)" && conda activate "$_ROOT/.venv"
elif python3 -c "import torch, segyio, yaml" 2>/dev/null; then
  echo "[activate] No .venv - using the current Python ($(command -v python3)), which has the packages (e.g. Colab)."
  python() { python3 "$@"; }
else
  echo "[activate] No environment at $_ROOT/.venv - run: sbatch slurm_jobs/01_environment_test.sh" >&2
  return 1 2>/dev/null || exit 1
fi
export DIFFPIR_ROOT="$_ROOT"
export TORCH_HOME="$_ROOT/checkpoints/torch_cache"
export MPLCONFIGDIR="$_ROOT/logs/.mplconfig"
export PIP_CACHE_DIR="$_ROOT/.cache/pip"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
cd "$_ROOT" || true
