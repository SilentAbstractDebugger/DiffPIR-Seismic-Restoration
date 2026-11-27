#!/usr/bin/env bash
#SBATCH --job-name=dp_11_eval
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/slurm/%x_%j.out
source slurm_jobs/_common.sh
python scripts/evaluate_results.py --profile "$PROFILE"
job_done
