#!/usr/bin/env bash
# FULL EXPERIMENT (multi-day: training resubmits itself across 24 h jobs).
#   bash run_full_experiment.sh [--dry-run]
cd "$(dirname "${BASH_SOURCE[0]}")" && exec bash run_pipeline.sh full_experiment "$@"
