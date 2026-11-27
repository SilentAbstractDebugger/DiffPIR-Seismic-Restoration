#!/usr/bin/env python
"""Raw files -> normalised 2D sections + leakage-free splits + dataset summary.

  python scripts/preprocess_datasets.py                    # all datasets in the profile
  python scripts/preprocess_datasets.py --datasets f3_netherlands --force
  python scripts/preprocess_datasets.py --fixture          # build ONLY the labelled pipeline test fixture
"""
import _bootstrap  # noqa: F401
import shutil
import sys
import traceback

import numpy as np

from src.datasets.seismic_dataset import FIXTURE_KEY, is_processed
from src.preprocessing.builders import BUILDERS, build_fixture
from src.preprocessing.splits import check_no_leakage, make_split, patch_index
from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import load_json, save_json
from src.utils.progress import Progress, tracked_stage
from src.utils.storage import GB, ensure_space


def write(cfg, key, secs, scales, meta):
    out = path(cfg, "processed") / key
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "sections.tmp.npy"
    np.save(tmp, secs.astype(np.float32)); shutil.move(tmp, out / "sections.npy")
    np.save(out / "scales.npy", scales)
    S, T, X = secs.shape
    split = make_split(meta, S, X, cfg["data"])
    check_no_leakage(split, cfg["data"]["patch_size"])
    P, st = cfg["data"]["patch_size"], cfg["data"]["patch_stride"]
    counts = {s: int(len(patch_index(split[s], T, P, st))) for s in ("train", "val", "test")}
    split["patch_counts_uncapped"] = counts
    split["patch_size"], split["patch_stride"] = P, st
    save_json(split, path(cfg, "splits") / f"{key}.json")
    meta.update({"key": key, "shape_S_T_X": [S, T, X], "scales_summary": {"min": float(scales.min()), "max": float(scales.max())},
                 "normalization": cfg["data"]["normalization"], "norm_percentile": cfg["data"]["norm_percentile"],
                 "split_method": split["method"], "split_ranges": split["ranges"], "patch_counts": counts,
                 "processed_bytes": int((out / "sections.npy").stat().st_size)})
    save_json(meta, out / "meta.json")
    return meta


def main():
    ap = common_argparser(__doc__)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--fixture", action="store_true")
    args = ap.parse_args()
    cfg = config_from_args(args)
    prog = Progress(path(cfg, "progress_manifest"))
    summary_path = path(cfg, "processed") / "dataset_summary.json"
    summary = load_json(summary_path) if summary_path.exists() else {}
    if args.fixture:
        secs, scales, meta = build_fixture(cfg["project"]["seed"])
        summary[FIXTURE_KEY] = write(cfg, FIXTURE_KEY, secs, scales, meta)
        save_json(summary, summary_path)
        print(f"Test fixture written ({secs.shape}). It is NOT one of the six research datasets.")
        return 0
    with tracked_stage(prog, "preprocess", cfg["profile"], {"datasets": cfg["data"]["datasets"]}) as rec:
        ensure_space(cfg, ROOT, int(4 * GB), "preprocessing outputs")
        errors = []
        for key in cfg["data"]["datasets"]:
            if is_processed(cfg, key) and not args.force:
                print(f"[skip] {key} already processed (use --force to rebuild)")
                summary.setdefault(key, load_json(path(cfg, "processed") / key / "meta.json"))
                continue
            d = cfg["datasets"][key]
            raw = path(cfg, "datasets") / d["folder"]
            print(f"\n=== preprocessing {key} from {raw}")
            try:
                secs, scales, meta = BUILDERS[d["preprocessing"]["kind"]](key, d, raw, cfg["data"]["norm_percentile"])
                meta["category"] = d["category"]
                summary[key] = write(cfg, key, secs, scales, meta)
                print(f"  sections {secs.shape} | patches {summary[key]['patch_counts']} | split {summary[key]['split_ranges']}")
                rec["outputs"].append(f"datasets/processed/{key}")
            except Exception as exc:
                traceback.print_exc()
                errors.append(f"{key}: {exc}")
            save_json(summary, summary_path)
        if errors:
            rec["partial"] = True
            rec["info"]["errors"] = errors
            print("\nSome datasets could not be processed:\n  " + "\n  ".join(errors))
            print("The others are usable. Fix the cause (TROUBLESHOOTING.md) and rerun - finished ones are skipped.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
