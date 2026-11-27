#!/usr/bin/env bash
#SBATCH --job-name=dp_00_gpu_check
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:15:00
#SBATCH --output=logs/slurm/%x_%j.out
# Verifies that Slurm gives you one GPU and reports driver/CUDA (works before the environment exists).
export DIFFPIR_SKIP_ACTIVATE=1
source slurm_jobs/_common.sh
nvidia-smi
echo "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"
bash setup/check_environment.sh || true
job_done
