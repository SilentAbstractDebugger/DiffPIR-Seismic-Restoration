#!/usr/bin/env bash
#SBATCH --job-name=dp_09_resume
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=23:30:00
#SBATCH --signal=B:USR1@900
#SBATCH --output=logs/slurm/%x_%j.out
# Manual resume (same behaviour as 08, which already resumes automatically from latest.pt).
source slurm_jobs/_common.sh
python scripts/resume_training.py --profile "$PROFILE" --status-only
exec bash slurm_jobs/08_seismic_training.sh
