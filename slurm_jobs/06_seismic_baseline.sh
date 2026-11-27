#!/usr/bin/env bash
#SBATCH --job-name=dp_06_baselines
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=logs/slurm/%x_%j.out
source slurm_jobs/_common.sh
python scripts/run_baselines.py --profile "$PROFILE"
job_done
