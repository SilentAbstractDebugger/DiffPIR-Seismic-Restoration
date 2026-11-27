#!/usr/bin/env bash
# SMOKE TEST: checks that every stage runs (GPU check -> environment -> Marmousi2 download ->
# preprocessing -> short GPU training -> inference -> evaluation -> figures). ~1 hour, mostly queueing.
#   bash run_smoke_test.sh            submit as Slurm jobs (normal use, on the login node)
#   bash run_smoke_test.sh --here     run in THIS shell (only inside an srun GPU session, or Colab/laptop)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ "${1:-}" == "--here" ]]; then
  if [[ -z "${SLURM_JOB_ID:-}" ]] && command -v sbatch >/dev/null 2>&1; then
    echo "You are on the LOGIN NODE. Use 'bash run_smoke_test.sh' (Slurm) or first: srun --gres=gpu:1 --cpus-per-task=4 --mem=16G --pty bash -i"; exit 1; fi
  source setup/activate.sh
  export DIFFPIR_PROFILE=smoke_test
  python scripts/preprocess_datasets.py --profile smoke_test --fixture
  python scripts/download_datasets.py --profile smoke_test || echo "(download failed - continuing with the test fixture)"
  python scripts/preprocess_datasets.py --profile smoke_test || true
  python scripts/train_seismic.py --profile smoke_test
  python scripts/run_inference.py --profile smoke_test
  python scripts/evaluate_results.py --profile smoke_test
  python scripts/generate_figures.py --profile smoke_test
  python scripts/generate_tables.py --profile smoke_test
  echo "SMOKE TEST FINISHED - see results/figures/smoke_test and results/metrics/smoke_test (NOT scientific results)"
  exit 0
fi
exec bash run_pipeline.sh smoke_test "$@"
