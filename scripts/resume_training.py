#!/usr/bin/env python
"""Show the saved training state and continue training from it (same as train_seismic.py,
but refuses to start from scratch if no state exists)."""
import _bootstrap  # noqa: F401
import subprocess
import sys

import torch

from src.utils.config import ROOT, common_argparser, config_from_args, path


def main():
    ap = common_argparser(__doc__, stage="seismic_training")
    ap.add_argument("--status-only", action="store_true")
    args, rest = ap.parse_known_args()
    cfg = config_from_args(args)
    latest = path(cfg, "checkpoints") / "training_state" / cfg["profile"] / "latest.pt"
    if not latest.exists():
        print(f"No training state at {latest}. Start training with slurm_jobs/08_seismic_training.sh first.")
        return 1
    ck = torch.load(latest, map_location="cpu", weights_only=False)
    print(f"Saved state: step {ck['step']} / {cfg['training']['max_steps']}, best val loss {ck.get('best_val')}")
    if args.status_only:
        return 0
    cmd = [sys.executable, str(ROOT / "scripts" / "train_seismic.py"), "--profile", cfg["profile"]]
    for o in args.overrides:
        cmd += ["--set", o]
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
