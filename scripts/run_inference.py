#!/usr/bin/env python
"""Run all restoration experiments (baselines + DiffPIR seismic + DiffPIR zero-shot) on the
test sections and save arrays + metrics.  python scripts/run_inference.py --profile quick_experiment
Use --methods to restrict, e.g. --methods degraded baseline diffpir_seismic"""
import _bootstrap  # noqa: F401
import sys

from src.inference.runner import run_experiments
from src.utils.config import common_argparser, config_from_args, dump_config, path, profile_dir
from src.utils.progress import Progress, tracked_stage


def main():
    ap = common_argparser(__doc__, stage="seismic_inference")
    ap.add_argument("--methods", nargs="*", default=None)
    args = ap.parse_args()
    cfg = config_from_args(args)
    dump_config(cfg, profile_dir(cfg, "logs") / "inference_config_resolved.yaml")
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "inference", cfg["profile"]) as rec:
        s = run_experiments(cfg, args.methods)
        rec["outputs"] = s["runs"]
        if s["skipped"]:
            rec["partial"] = True
            rec["info"]["skipped"] = s["skipped"]
            print("\nSome methods were skipped:", *[f"  {x['method']}: {x['reason']}" for x in s["skipped"]], sep="\n")
    print(f"\n{len(s['runs'])} experiment folders written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
