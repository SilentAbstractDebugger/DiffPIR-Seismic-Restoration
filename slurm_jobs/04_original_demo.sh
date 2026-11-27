#!/usr/bin/env bash
#SBATCH --job-name=dp_04_orig_demo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --output=logs/slurm/%x_%j.out
# Official DiffPIR demo (5 FFHQ images): deblur Gaussian/motion, SR x4, inpaint box/random.
source slurm_jobs/_common.sh
python scripts/reproduce_original.py --mode demo || {
  echo "[job] WARNING: original demo reproduction failed (recorded as 'failed' in the progress manifest)."
  echo "      Later seismic stages still run. Fix and rerun with: bash run_pipeline.sh $PROFILE --stages 04"; }
job_done
