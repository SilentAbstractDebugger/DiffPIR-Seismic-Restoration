#!/usr/bin/env bash
#SBATCH --job-name=dp_01_env
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:30:00
#SBATCH --output=logs/slurm/%x_%j.out
# Creates/reuses .venv, then runs the preflight check and the CPU+GPU test-suite on a GPU node.
export DIFFPIR_SKIP_ACTIVATE=1
source slurm_jobs/_common.sh
bash setup/setup_environment.sh
source setup/activate.sh
bash setup/check_environment.sh
python scripts/validate_outputs.py --check-original
python -m pytest -q tests -x
job_done
