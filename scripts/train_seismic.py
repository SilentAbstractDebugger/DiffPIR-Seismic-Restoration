#!/usr/bin/env python
"""Train (or automatically resume) the seismic diffusion prior.

  python scripts/train_seismic.py --profile quick_experiment
Exit codes: 0 finished | 3 stopped cleanly at the time budget -> resume needed | 1 error
"""
import _bootstrap  # noqa: F401
import sys

from src.training.trainer import EXIT_NEEDS_RESUME, train
from src.utils.config import common_argparser, config_from_args, dump_config, path, profile_dir
from src.utils.progress import Progress, tracked_stage


def main():
    ap = common_argparser(__doc__, stage="seismic_training")
    ap.add_argument("--fresh", action="store_true", help="ignore existing training state (does not delete it)")
    args = ap.parse_args()
    cfg = config_from_args(args)
    if args.fresh:
        cfg["training"]["resume"] = "never"
    dump_config(cfg, profile_dir(cfg, "logs") / "train_config_resolved.yaml")
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "train", cfg["profile"]) as rec:
        code = train(cfg)
        if code == EXIT_NEEDS_RESUME:
            rec["partial"] = True
            rec["info"]["note"] = "time budget reached; resume with slurm_jobs/09_resume_training.sh"
        rec["outputs"].append(f"checkpoints/seismic/{cfg['profile']}/ema_best.pt")
    return code


if __name__ == "__main__":
    sys.exit(main())
