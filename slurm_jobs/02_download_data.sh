#!/usr/bin/env bash
#SBATCH --job-name=dp_02_download
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#SBATCH --output=logs/slurm/%x_%j.out
# Downloads + verifies + extracts the datasets and the pretrained checkpoints (CPU job, no GPU).
# Resumable: just submit again if it was interrupted.
source slurm_jobs/_common.sh
python scripts/download_datasets.py --check-urls || echo "[job] some URLs failed the reachability test - trying anyway"
python scripts/download_datasets.py --profile "$PROFILE"
python scripts/verify_datasets.py --profile "$PROFILE" --quick
python scripts/inspect_datasets.py --profile "$PROFILE"
python scripts/download_checkpoints.py --profile "$PROFILE" ${DIFFPIR_CKPT_ARGS:-} || {
  echo "[job] WARNING: pretrained checkpoint download failed (Google Drive limits are common)."
  echo "      The seismic pipeline continues; the zero-shot method and the original-paper demo will be"
  echo "      skipped until you fix it: see TROUBLESHOOTING.md 'Missing pretrained checkpoints'."; }
job_done
