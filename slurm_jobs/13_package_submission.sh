#!/usr/bin/env bash
#SBATCH --job-name=dp_13_package
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/slurm/%x_%j.out
source slurm_jobs/_common.sh
python scripts/package_submission.py --profile "$PROFILE" ${DIFFPIR_PACKAGE_ARGS:-}
job_done
