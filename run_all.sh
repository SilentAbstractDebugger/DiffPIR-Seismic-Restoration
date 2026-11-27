#!/usr/bin/env bash
# Everything in order: the quick experiment (with original-paper demo). Afterwards, when the quick
# results look sensible, start the full experiment with: bash run_full_experiment.sh
#   bash run_all.sh [quick_experiment|full_experiment] [--dry-run]
cd "$(dirname "${BASH_SOURCE[0]}")"
P="${1:-quick_experiment}"; shift || true
exec bash run_pipeline.sh "$P" "$@"
