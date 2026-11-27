#!/usr/bin/env bash
# Build DiffPIR_Seismic_Project_FINAL_SUBMISSION.zip (after adding your manuscript to report/manuscript/).
#   bash package_final_submission.sh quick_experiment               # submits a small Slurm job
#   bash package_final_submission.sh quick_experiment --allow-incomplete
cd "$(dirname "${BASH_SOURCE[0]}")"
P="${1:-quick_experiment}"; shift || true
export DIFFPIR_PACKAGE_ARGS="$*"
if command -v sbatch >/dev/null 2>&1 && [[ -z "${SLURM_JOB_ID:-}" ]]; then
  id=$(sbatch --parsable --export=ALL,DIFFPIR_PROFILE="$P",DIFFPIR_PACKAGE_ARGS="$*" slurm_jobs/13_package_submission.sh)
  echo "Packaging job $id submitted. Follow it with: tail -f logs/slurm/dp_13_package_${id}.out"
else
  source setup/activate.sh && python scripts/package_submission.py --profile "$P" "$@"
fi
