#!/usr/bin/env python
"""Conventional baselines only (CPU; no trained model needed). Useful before training
finishes. Writes into the same result folders as run_inference.py; a later
run_inference.py call recomputes and overwrites them together with the DiffPIR outputs."""
import _bootstrap  # noqa: F401
import sys

from src.inference.runner import run_experiments
from src.utils.config import common_argparser, config_from_args, path
from src.utils.progress import Progress, tracked_stage


def main():
    args = common_argparser(__doc__, stage="seismic_inference").parse_args()
    cfg = config_from_args(args)
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "baselines", cfg["profile"]) as rec:
        s = run_experiments(cfg, ["degraded", "baseline"], only_baselines=True)
        rec["outputs"] = s["runs"]
    return 0


if __name__ == "__main__":
    sys.exit(main())
