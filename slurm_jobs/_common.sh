#!/usr/bin/env bash
# Sourced by every Slurm job. Moves to the project root, activates the environment,
# prints job information and makes every failure visible.
set -euo pipefail
ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
if [[ ! -f "$ROOT/configs/project.yaml" ]]; then
  ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi
cd "$ROOT"
mkdir -p logs/slurm
PROFILE="${DIFFPIR_PROFILE:-quick_experiment}"
export DIFFPIR_PROFILE="$PROFILE"
echo "================================================================"
echo " job      : ${SLURM_JOB_NAME:-local} (${SLURM_JOB_ID:-no-slurm})"
echo " node     : $(hostname)   start: $(date)"
echo " cpus     : ${SLURM_CPUS_PER_TASK:-?}   mem: ${SLURM_MEM_PER_NODE:-?} MB   gpus: ${SLURM_GPUS_ON_NODE:-${CUDA_VISIBLE_DEVICES:-none}}"
echo " profile  : $PROFILE"
echo " project  : $ROOT"
echo "================================================================"
trap 'rc=$?; echo "[job] FAILED with exit code $rc at line $LINENO ($(date)). Log: logs/slurm/"; exit $rc' ERR
if [[ "${DIFFPIR_SKIP_ACTIVATE:-0}" != "1" ]]; then
  # shellcheck disable=SC1091
  source setup/activate.sh
fi
# Real interpreter binary (not a shell function) - needed when a job backgrounds python and signals it.
PYBIN="${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}"
[[ -x "${PYBIN:-}" ]] || PYBIN="$(command -v python3)"
job_done() { echo "[job] SUCCESS $(date)"; }
