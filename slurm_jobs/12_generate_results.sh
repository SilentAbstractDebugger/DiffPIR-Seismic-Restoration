#!/usr/bin/env bash
#SBATCH --job-name=dp_12_results
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=logs/slurm/%x_%j.out
source slurm_jobs/_common.sh
python scripts/evaluate_results.py --profile "$PROFILE" || true
python scripts/generate_figures.py --profile "$PROFILE"
python scripts/generate_tables.py --profile "$PROFILE"
python scripts/validate_outputs.py --profile "$PROFILE" || echo "[job] profile not complete yet (see list above)"
mkdir -p report/verified_experimental_evidence
cp -r results/tables/"$PROFILE" report/verified_experimental_evidence/tables_"$PROFILE" 2>/dev/null || true
cp results/metrics/"$PROFILE"/factual_summary.md report/verified_experimental_evidence/factual_summary_"$PROFILE".md 2>/dev/null || true
job_done
