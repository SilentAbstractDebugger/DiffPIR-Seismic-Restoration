#!/usr/bin/env bash
# What finished, what is running, what failed, and what to do next. Cheap - fine on the login node.
#   bash check_progress.sh [profile]
cd "$(dirname "${BASH_SOURCE[0]}")"
P="${1:-}"
echo "=================== Slurm jobs of $USER ==================="
squeue -u "$USER" -o "%.10i %.26j %.9T %.10M %.10l %R" 2>/dev/null || echo "(squeue not available here)"
echo
echo "=================== recently finished (last 2 days) ==================="
sacct -u "$USER" -S "$(date -d '2 days ago' +%F 2>/dev/null || date +%F)" -X -o JobID,JobName%26,State,Elapsed,ExitCode 2>/dev/null | grep -E 'dp_|JobID' | tail -15 || echo "(sacct not available)"
echo
PY=python3; [[ -x .venv/bin/python ]] && PY=.venv/bin/python
$PY scripts/show_progress.py ${P:+--profile "$P"}
echo
echo "=================== newest Slurm log (last 15 lines) ==================="
L=$(ls -t logs/slurm/*.out 2>/dev/null | head -1)
[[ -n "$L" ]] && { echo "$L"; tail -n 15 "$L"; } || echo "(no Slurm logs yet)"
