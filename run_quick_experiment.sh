#!/usr/bin/env bash
# QUICK EXPERIMENT on all six datasets + original-paper demo (preliminary but real results).
#   bash run_quick_experiment.sh [--dry-run] [--no-original]
cd "$(dirname "${BASH_SOURCE[0]}")" && exec bash run_pipeline.sh quick_experiment "$@"
