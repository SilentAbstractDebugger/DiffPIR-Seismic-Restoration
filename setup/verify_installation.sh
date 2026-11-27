#!/usr/bin/env bash
# Runs the automated test-suite with the project environment (CPU tests; GPU tests auto-skip without CUDA).
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
source setup/activate.sh || exit 1
python scripts/validate_outputs.py --check-original
python -m pytest -q tests "$@"
