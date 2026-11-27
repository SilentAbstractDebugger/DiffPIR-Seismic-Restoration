#!/usr/bin/env python3
"""Server-side helper for setup/download_results.ps1 (standard library only, light work).
  python3 setup/pack_results.py <profile> <out.zip> [--arrays] [--checkpoints]"""
import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    prof, out = sys.argv[1], Path(sys.argv[2]).expanduser()
    arrays, ckpt = "--arrays" in sys.argv, "--checkpoints" in sys.argv
    files = []
    for p in (ROOT / "results").rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if prof not in rel.parts and "original_paper" not in rel.parts and rel.parts[1] not in ("tables", "metrics"):
            continue
        if p.suffix == ".npz" and not arrays:
            continue
        files.append(p)
    for d in [ROOT / "logs" / prof, ROOT / "report" / "verified_experimental_evidence"]:
        files += [p for p in d.rglob("*") if p.is_file()] if d.exists() else []
    for f in ["logs/progress_manifest.json", "logs/environment_manifest.txt", "datasets/dataset_manifest.json",
              "datasets/processed/dataset_summary.json", "checkpoints/checkpoint_manifest.json"]:
        if (ROOT / f).exists():
            files.append(ROOT / f)
    if ckpt:
        files += list((ROOT / "checkpoints" / "seismic" / prof).glob("ema_best.pt"))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(set(files)):
            zf.write(p, p.relative_to(ROOT).as_posix())
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    Path(str(out) + ".sha256").write_text(f"{h}  {out.name}\n")
    print(f"packed {len(set(files))} files into {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
