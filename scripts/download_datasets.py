#!/usr/bin/env python
"""Download the six seismic datasets (resumable, verified, provenance recorded).

Examples
  python scripts/download_datasets.py --check-urls            # quick reachability test, no download
  python scripts/download_datasets.py                          # everything in data.datasets
  python scripts/download_datasets.py --datasets marmousi2     # one dataset
  python scripts/download_datasets.py --use-fallback marmousi2 # official SEG tarball instead of mirror
  python scripts/download_datasets.py --download-only / --extract-only
"""
import _bootstrap  # noqa: F401
import os
import sys
import time

from src.datasets.download import check_url, download, extract, file_hash, gunzip
from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import load_json, save_json
from src.utils.progress import Progress, tracked_stage
from src.utils.storage import GB, ensure_space, human

# Planning estimates of RAW download size (GB) used only for the pre-download quota check.
# Real sizes are measured and written to datasets/dataset_manifest.json.
EST_GB = {"marmousi2": 0.35, "bp2004": 0.3, "alaska_31_81": 1.0, "viking_graben": 0.8,
          "teapot_dome": 1.0, "f3_netherlands": 3.5}


def main():
    ap = common_argparser(__doc__)
    ap.add_argument("--check-urls", action="store_true")
    ap.add_argument("--use-fallback", nargs="*", default=[])
    ap.add_argument("--download-only", action="store_true")
    ap.add_argument("--extract-only", action="store_true")
    args = ap.parse_args()
    cfg = config_from_args(args)
    keys = cfg["data"]["datasets"]
    man_path = path(cfg, "datasets") / "dataset_manifest.json"
    manifest = load_json(man_path) if man_path.exists() else {"datasets": {}}

    if args.check_urls:
        bad = 0
        for k in keys:
            for f in cfg["datasets"][k]["files"] + cfg["datasets"][k].get("fallback_files", []):
                r = check_url(f["url"])
                size = human(r["bytes"]) if r["bytes"] else "size unknown"
                flag = "OK  " if r["ok"] else "FAIL"
                print(f"[{flag}] {k:15s} {f['name']:40s} {size:>12s}  HTTP {r['status']}  {r['error'] or ''}")
                bad += (not r["ok"]) and not f.get("optional")
        print("\nAll required URLs reachable." if not bad else f"\n{bad} required URL(s) unreachable - see TROUBLESHOOTING.md 'Dataset download failure'.")
        return 1 if bad else 0

    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "download_datasets", cfg["profile"], {"datasets": keys}) as rec:
        need = sum(EST_GB.get(k, 1.0) for k in keys) * (2.2 if not args.download_only else 1.0) * GB
        if not args.extract_only:
            ensure_space(cfg, ROOT, int(need), "dataset download + extraction")
        failures = []
        for k in keys:
            d = cfg["datasets"][k]
            raw = path(cfg, "datasets") / d["folder"]
            raw.mkdir(parents=True, exist_ok=True)
            files = d.get("fallback_files", []) if k in args.use_fallback else d["files"]
            entry = manifest["datasets"].setdefault(k, {"files": {}})
            entry.update({k2: d.get(k2) for k2 in ["display_name", "category", "provider", "official_page", "license",
                                                   "redistribution", "citation", "data_type", "known_geometry"]})
            print(f"\n=== {k}: {d['display_name']} -> {raw}")
            for f in files:
                dest = raw / f["name"]
                try:
                    if not args.extract_only:
                        download(f["url"], dest, f.get("expected_bytes"), f.get("md5"), f.get("sha256"))
                    if args.download_only:
                        continue
                    if not dest.exists():
                        raise FileNotFoundError(f"{dest} missing; run without --extract-only first")
                    rec_f = entry["files"].setdefault(f["name"], {})
                    if rec_f.get("bytes") != dest.stat().st_size or "sha256" not in rec_f:
                        rec_f.update({"url": f["url"], "bytes": dest.stat().st_size, "sha256": file_hash(dest),
                                      "md5_published": f.get("md5"), "md5_verified": bool(f.get("md5")),
                                      "downloaded": time.strftime("%Y-%m-%d %H:%M:%S")})
                    if f.get("gunzip"):
                        out = gunzip(dest, dest.with_suffix(""))
                        rec_f["decompressed"] = {"name": out.name, "bytes": out.stat().st_size}
                    if f.get("extract") or f.get("role") == "archive":
                        extract(dest, raw / "extracted")
                        rec_f["extracted_to"] = os.path.relpath(raw / "extracted", ROOT)
                    rec["outputs"].append(os.path.relpath(dest, ROOT))
                except Exception as exc:
                    msg = f"{k}/{f['name']}: {exc}"
                    if f.get("optional"):
                        print(f"  (optional file skipped) {msg}")
                        continue
                    print(f"  ERROR {msg}")
                    failures.append(msg)
            entry["status"] = "downloaded" if not any(m.startswith(k + "/") for m in failures) else "incomplete"
            save_json(manifest, man_path)
        if failures:
            raise RuntimeError("Some downloads failed:\n  " + "\n  ".join(failures) +
                               "\nRerun the same command to resume; see TROUBLESHOOTING.md.")
    print("\nDownloads complete. Manifest:", man_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
