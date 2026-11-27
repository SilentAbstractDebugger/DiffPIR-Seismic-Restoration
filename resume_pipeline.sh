#!/usr/bin/env bash
# Continue a profile after a failure, a cancellation or a disconnection.
# Completed stages are skipped (progress manifest); training resumes from its last checkpoint.
#   bash resume_pipeline.sh quick_experiment
#   bash resume_pipeline.sh quick_experiment --stages "10 11 12"     # only re-run some stages
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
P="${1:?usage: bash resume_pipeline.sh <profile> [--stages \"..\"]}"; shift || true
if squeue -h -u "$USER" -o "%j" 2>/dev/null | grep -q '^dp_'; then
  echo "You still have pipeline jobs queued/running:"; squeue -u "$USER" -o "%.10i %.24j %.8T %.10M %R"
  echo "Not submitting duplicates. Cancel them first (scancel JOBID) if they are stuck."; exit 1; fi
exec bash run_pipeline.sh "$P" "$@"
