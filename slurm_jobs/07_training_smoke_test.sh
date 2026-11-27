#!/usr/bin/env bash
#SBATCH --job-name=dp_07_train_smoke
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:45:00
#SBATCH --output=logs/slurm/%x_%j.out
# A few hundred GPU steps of the SMOKE profile + a short inference: proves the GPU path works.
source slurm_jobs/_common.sh
python scripts/train_seismic.py --profile smoke_test --set training.amp=bf16 --set training.max_steps=200
python scripts/run_inference.py --profile smoke_test
job_done
