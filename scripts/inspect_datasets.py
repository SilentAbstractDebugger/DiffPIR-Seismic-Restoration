#!/usr/bin/env python
"""Inspect raw files (SEG-Y headers, geometry, sample interval, amplitude stats) and record the
REAL dimensions in datasets/dataset_manifest.json (fields marked 'runtime' in configs/datasets.yaml)."""
import _bootstrap  # noqa: F401
import sys

import numpy as np

from src.datasets import segy_io
from src.utils.config import common_argparser, config_from_args, path
from src.utils.misc import load_json, save_json


def main():
    args = common_argparser(__doc__).parse_args()
    cfg = config_from_args(args)
    man_path = path(cfg, "datasets") / "dataset_manifest.json"
    man = load_json(man_path) if man_path.exists() else {"datasets": {}}
    report = {}
    for k in cfg["data"]["datasets"]:
        raw = path(cfg, "datasets") / cfg["datasets"][k]["folder"]
        items = []
        for p in sorted(raw.rglob("*")):
            if p.suffix.lower() in (".sgy", ".segy") and p.is_file():
                try:
                    items.append(segy_io.inspect_segy(p))
                except Exception as exc:
                    items.append({"file": p.name, "error": str(exc)})
            elif p.suffix == ".npy" and "seismic" in p.name:
                a = np.load(p, mmap_mode="r")
                items.append({"file": str(p.relative_to(raw)), "shape": list(a.shape), "dtype": str(a.dtype),
                              "bytes": p.stat().st_size})
        report[k] = items
        man["datasets"].setdefault(k, {})["inspection"] = items
        print(f"\n=== {k}")
        for it in items:
            print("  ", {kk: it[kk] for kk in it if kk in ("file", "n_traces", "n_samples", "dt_ms", "shape", "error", "endian")})
        if not items:
            print("   (no data files found - download first)")
    save_json(man, man_path)
    save_json(report, path(cfg, "datasets") / "inspection_report.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
