#!/usr/bin/env bash
#SBATCH --job-name=dp_05_orig_bench
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=logs/slurm/%x_%j.out
# FFHQ 100-image benchmark (needs the images prepared once, see GPU_SERVER_GUIDE.md).
source slurm_jobs/_common.sh
python scripts/reproduce_original.py --mode benchmark --fid
job_done
