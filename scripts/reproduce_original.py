#!/usr/bin/env python
"""Reproduce the original DiffPIR experiments by running the UNMODIFIED official
`original_diffpir/main_ddpir.py` with generated YAML configs.

Modes
  demo       : the 5 FFHQ images shipped in the official repo (testsets/demo_test).
               = OFFICIAL DEMO REPRODUCTION (not a benchmark reproduction).
  benchmark  : the 100-image FFHQ validation subset listed in testsets/ffhq_val_100/ffhq_val_100.txt.
               The images themselves are NOT in the repo; prepare them once with
                 python scripts/reproduce_original.py --prepare-ffhq /path/to/ffhq/images1024x1024
               = BENCHMARK REPRODUCTION on the paper's FFHQ subset (FID needs --fid).

Examples
  python scripts/reproduce_original.py --mode demo
  python scripts/reproduce_original.py --mode demo --tasks deblur_gaussian inpaint_box
  python scripts/reproduce_original.py --mode benchmark --fid
"""
import _bootstrap  # noqa: F401
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import environment_info, load_json, save_json
from src.utils.progress import Progress, tracked_stage

ORIG = ROOT / "original_diffpir"
FFHQ_DIR = ROOT / "datasets" / "original_paper" / "ffhq_val_100"


def prepare_ffhq(src_dir: Path) -> int:
    from PIL import Image
    names = (ORIG / "testsets" / "ffhq_val_100" / "ffhq_val_100.txt").read_text().split()
    FFHQ_DIR.mkdir(parents=True, exist_ok=True)
    found = 0
    for n in names:
        hits = list(Path(src_dir).rglob(n))
        if not hits:
            print("  missing", n); continue
        im = Image.open(hits[0]).convert("RGB")
        if im.size != (256, 256):
            im = im.resize((256, 256), Image.LANCZOS)
        im.save(FFHQ_DIR / n); found += 1
    print(f"Prepared {found}/{len(names)} images in {FFHQ_DIR} (resized to 256x256 with Lanczos;"
          f" the exact resizing used by the authors is not documented).")
    return 0 if found == len(names) else 1


def parse_log(text: str):
    runs, cur = [], {}
    for line in text.splitlines():
        m = re.search(r"eta:([\d.]+), zeta:([\d.]+), lambda:([\d.]+)", line)
        if m:
            cur = {"eta": float(m.group(1)), "zeta": round(float(m.group(2)), 6), "lambda": round(float(m.group(3)), 6)}
            runs.append(cur)
        m = re.search(r"Average PSNR\(RGB\) of .*?: ([\d.]+) dB", line)
        if m and cur is not None:
            cur["psnr"] = float(m.group(1))
        m = re.search(r"Average PSNR\(Y\) of .*?: ([\d.]+) dB", line)
        if m and cur is not None:
            cur["psnr_y"] = float(m.group(1))
        m = re.search(r"Average LPIPS of \(.*?\) scale factor.*?: ([\d.]+)$", line)
        if m and cur is not None:
            cur["lpips"] = float(m.group(1))
    return [r for r in runs if "psnr" in r]


def compute_fid(gt_dir: Path, est_dir: Path, device: str):
    from pytorch_fid.fid_score import calculate_fid_given_paths
    return float(calculate_fid_given_paths([str(gt_dir), str(est_dir)], 50, device, 2048, num_workers=0))


def main():
    ap = common_argparser(__doc__, stage="original_reproduction")
    ap.add_argument("--mode", choices=["demo", "benchmark"], default="demo")
    ap.add_argument("--tasks", nargs="*", default=None)
    ap.add_argument("--prepare-ffhq", type=Path, default=None)
    ap.add_argument("--fid", action="store_true", help="compute FID (benchmark only; needs pytorch-fid)")
    args = ap.parse_args()
    if args.prepare_ffhq:
        return prepare_ffhq(args.prepare_ffhq)
    cfg = config_from_args(args)
    oc = cfg["original"]
    tasks = args.tasks or list(oc["tasks"])
    model_file = ORIG / "model_zoo" / f"{oc['model_name']}.pt"
    if not model_file.exists():
        raise SystemExit(f"{model_file} missing. Run: python scripts/download_checkpoints.py")
    if not (ORIG / "motionblur" / "motionblur.py").exists():
        raise SystemExit("original_diffpir/motionblur missing. Run: bash setup/setup_environment.sh")
    if args.mode == "benchmark":
        n = len(list(FFHQ_DIR.glob("*.png"))) if FFHQ_DIR.exists() else 0
        if n < 100:
            raise SystemExit(f"Benchmark needs the 100 FFHQ images in {FFHQ_DIR} (found {n}). "
                             "See GPU_SERVER_GUIDE.md section 'Original paper benchmark'.")
        # The official code builds its output folder name from testset_name, so it must be a plain
        # name: expose the prepared images through a symlink inside testsets/ (no file is edited).
        link = ORIG / "testsets" / "ffhq_val_100_images"
        if not link.exists():
            os.symlink(os.path.relpath(FFHQ_DIR, link.parent), link)
        testset = link.name
    else:
        testset = oc["demo_testset"]
    out_root = path(cfg, "results") / "original_paper" / args.mode
    prog = Progress(path(cfg, "progress_manifest"))
    summary_path = out_root / "reproduction_summary.json"
    summary = load_json(summary_path) if summary_path.exists() else {"tasks": {}}
    summary.update({"mode": args.mode, "official_commit": "2a9898129a1b274131b98746e5b364bc20adc1e1",
                    "model": oc["model_name"], "env": environment_info(),
                    "label": "OFFICIAL DEMO REPRODUCTION (5 images)" if args.mode == "demo"
                    else "BENCHMARK REPRODUCTION (FFHQ 100-image subset)"})
    with tracked_stage(prog, f"original_{args.mode}", "original", {"tasks": tasks}) as rec:
        for task in tasks:
            spec = oc["tasks"][task]
            base = yaml.safe_load((ORIG / "configs" / spec["base"]).read_text())
            base.update({"model_name": oc["model_name"], "testset_name": testset, "cwd": "",
                         "noise_level_img": oc["noise_level_img"], "batch_size": oc["batch_size"],
                         "calc_LPIPS": oc["calc_LPIPS"]})
            base.update(spec.get("set", {}))
            if oc.get("iter_num_override"):              # pipeline tests only - NOT a reproduction
                base["iter_num"] = int(oc["iter_num_override"])
                summary["label"] = "PIPELINE TEST ONLY (iter_num overridden) - not a reproduction"
            tdir = out_root / task
            tdir.mkdir(parents=True, exist_ok=True)
            cfg_file = tdir / "config_used.yaml"
            cfg_file.write_text(yaml.safe_dump(base, sort_keys=False))
            before = set((ORIG / "results").glob("*")) if (ORIG / "results").exists() else set()
            print(f"\n=== {task}: python main_ddpir.py --opt {cfg_file}")
            t0 = time.time()
            env = dict(os.environ, PYTHONPATH=str(ORIG))
            proc = subprocess.run([sys.executable, "main_ddpir.py", "--opt", str(cfg_file)], cwd=ORIG, env=env,
                                  capture_output=True, text=True)
            secs = time.time() - t0
            (tdir / "stdout.log").write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr)
            if proc.returncode != 0:
                print(proc.stderr[-3000:])
                summary["tasks"][task] = {"status": "failed", "returncode": proc.returncode,
                                          "log": os.path.relpath(tdir / "stdout.log", ROOT)}
                save_json(summary, summary_path)
                raise RuntimeError(f"official script failed for {task} (see {tdir / 'stdout.log'})")
            new = sorted(set((ORIG / "results").glob("*")) - before, key=lambda p: p.stat().st_mtime)
            if not new:
                raise RuntimeError("official script produced no results folder")
            dst = tdir / "official_output"
            if dst.exists():
                shutil.rmtree(dst)
            shutil.move(str(new[-1]), dst)
            logs = list(dst.glob("*.log"))
            runs = parse_log(logs[0].read_text() if logs else proc.stdout)
            entry = {"status": "completed", "seconds": round(secs, 1), "runs": runs, "config": base,
                     "n_images": len(list((ORIG / "testsets" / testset).glob("*.png"))),
                     "published": oc["published_ffhq"].get(task)}
            pap = spec.get("paper")
            if pap:
                entry["paper_hyperparameters"] = pap
                for r in runs:
                    r["matches_paper_setting"] = abs(r.get("lambda", -1) - pap["lambda"]) < 1e-6 and \
                        abs(r.get("zeta", -1) - pap["zeta"]) < 1e-6 and base.get("iter_num") == pap["nfe"]
            if runs:
                best = max(runs, key=lambda r: r["psnr"])
                entry["best_lambda_run"] = best
                if len(runs) > 1:
                    entry["note"] = (f"The official script sweeps lambda ({len(runs)} values) for this task; "
                                     f"all are reported, best-PSNR shown separately.")
            if args.fid and args.mode == "benchmark":
                try:
                    import torch
                    est = dst / "_fid_est"; est.mkdir(exist_ok=True)
                    for p in dst.glob(f"{oc['model_name']}*.png"):
                        shutil.copy(p, est / p.name)
                    entry["fid"] = compute_fid(FFHQ_DIR, est, "cuda" if torch.cuda.is_available() else "cpu")
                    entry["fid_note"] = "FID over 100 images is a high-variance estimate (same protocol size as the paper's subset)."
                except Exception as exc:
                    entry["fid_error"] = str(exc)
            summary["tasks"][task] = entry
            save_json(summary, summary_path)
            rec["outputs"].append(os.path.relpath(dst, ROOT))
            print(f"  done in {secs:.0f}s: {runs[-1] if runs else 'no metrics parsed'}")
    print("\nSummary:", summary_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
