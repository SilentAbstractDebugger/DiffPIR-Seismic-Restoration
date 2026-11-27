#!/usr/bin/env python
"""Re-verify downloaded files against datasets/dataset_manifest.json and check they open as SEG-Y/NumPy."""
import _bootstrap  # noqa: F401
import sys

from src.datasets.download import file_hash
from src.utils.config import common_argparser, config_from_args, path
from src.utils.misc import load_json


def main():
    ap = common_argparser(__doc__)
    ap.add_argument("--quick", action="store_true", help="size check only (skip SHA256)")
    args = ap.parse_args()
    cfg = config_from_args(args)
    man_path = path(cfg, "datasets") / "dataset_manifest.json"
    if not man_path.exists():
        print("No dataset manifest yet - run scripts/download_datasets.py"); return 1
    man = load_json(man_path)["datasets"]
    bad = 0
    for k in cfg["data"]["datasets"]:
        if k not in man:
            print(f"[MISSING] {k}: not downloaded"); bad += 1; continue
        raw = path(cfg, "datasets") / cfg["datasets"][k]["folder"]
        for name, rec in man[k]["files"].items():
            p = raw / name
            if not p.exists():
                print(f"[MISSING] {k}/{name}"); bad += 1; continue
            if p.stat().st_size != rec["bytes"]:
                print(f"[SIZE  ] {k}/{name}: {p.stat().st_size} != {rec['bytes']}"); bad += 1; continue
            if not args.quick and file_hash(p) != rec["sha256"]:
                print(f"[HASH  ] {k}/{name}: SHA256 differs from manifest"); bad += 1; continue
            print(f"[OK    ] {k}/{name} ({rec['bytes'] / 1e6:.1f} MB)")
    if not bad:
        try:
            from src.datasets import segy_io
            for k in cfg["data"]["datasets"]:
                raw = path(cfg, "datasets") / cfg["datasets"][k]["folder"]
                for p in list(raw.glob("*.sgy")) + list(raw.glob("*.SGY")) + list(raw.glob("*.segy")):
                    info = segy_io.inspect_segy(p)
                    print(f"[SEGY  ] {k}/{p.name}: {info['n_traces']} traces x {info['n_samples']} samples, dt={info['dt_ms']} ms")
        except Exception as exc:
            print(f"[SEGY  ] read error: {exc}"); bad += 1
    print("\nAll datasets verified." if not bad else f"\n{bad} problem(s) - see TROUBLESHOOTING.md 'Corrupted dataset files'.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
