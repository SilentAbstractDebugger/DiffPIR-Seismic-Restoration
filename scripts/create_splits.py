#!/usr/bin/env python
"""(Re)create leakage-free spatial splits for already-processed datasets (e.g. after changing
data.split_fractions or data.guard_band_traces). Preprocessing already calls this logic."""
import _bootstrap  # noqa: F401
import sys

import numpy as np

from src.preprocessing.splits import check_no_leakage, make_split, patch_index
from src.utils.config import common_argparser, config_from_args, path
from src.utils.misc import load_json, save_json


def main():
    args = common_argparser(__doc__).parse_args()
    cfg = config_from_args(args)
    keys = cfg["data"]["datasets"] + ["test_fixture"]
    for key in keys:
        d = path(cfg, "processed") / key
        if not (d / "meta.json").exists():
            continue
        meta = load_json(d / "meta.json")
        S, T, X = np.load(d / "sections.npy", mmap_mode="r").shape
        sp = make_split(meta, S, X, cfg["data"])
        check_no_leakage(sp, cfg["data"]["patch_size"])
        P, st = cfg["data"]["patch_size"], cfg["data"]["patch_stride"]
        sp["patch_counts_uncapped"] = {s: int(len(patch_index(sp[s], T, P, st))) for s in ("train", "val", "test")}
        sp["patch_size"], sp["patch_stride"] = P, st
        save_json(sp, path(cfg, "splits") / f"{key}.json")
        print(f"{key}: {sp['method']} {sp['ranges']} patches {sp['patch_counts_uncapped']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
