#!/usr/bin/env bash
#SBATCH --job-name=dp_03_preprocess
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=logs/slurm/%x_%j.out
source slurm_jobs/_common.sh
python scripts/preprocess_datasets.py --fixture --profile "$PROFILE"
python scripts/preprocess_datasets.py --profile "$PROFILE" || {
  rc=$?; [[ "$PROFILE" == "smoke_test" ]] && echo "[job] smoke test: continuing with available data/fixture" || exit $rc; }
python scripts/visualize_datasets.py --profile "$PROFILE"
job_done
