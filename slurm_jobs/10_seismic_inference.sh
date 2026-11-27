#!/usr/bin/env bash
#SBATCH --job-name=dp_10_inference
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=logs/slurm/%x_%j.out
source slurm_jobs/_common.sh
python scripts/run_inference.py --profile "$PROFILE"
job_done
