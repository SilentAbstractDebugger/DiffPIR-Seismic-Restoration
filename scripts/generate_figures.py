#!/usr/bin/env python
"""Generate every figure from SAVED outputs (arrays.npz, metrics.json, training CSV logs).
Nothing is simulated here: if an input does not exist, the figure is listed as pending."""
import _bootstrap  # noqa: F401
import os
import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np

from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import save_json
from src.utils.progress import Progress, tracked_stage
from src.visualization import plots

CATS = ["synthetic", "real_2d_land", "real_2d_marine", "real_3d_land", "real_3d_marine"]
MAIN = ["degraded", "bandpass", "fx_decon", "linear_interp", "pocs", "wiener", "diffpir_zeroshot", "diffpir_seismic"]


def main():
    args = common_argparser(__doc__).parse_args()
    cfg = config_from_args(args)
    prof = cfg["profile"]
    res = path(cfg, "results")
    fig_root = res / "figures" / prof
    made, pending = [], []
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "figures", prof) as rec:
        # ---- per-experiment figures
        for cat in CATS:
            for npz in sorted((res / cat / prof).glob("*/*/sec*/arrays.npz")):
                run = npz.parent
                m = json.loads((run / "metrics.json").read_text())
                a = np.load(npz)
                outs = {k[4:]: a[k] for k in a.files if k.startswith("out_")}
                dt = m.get("dt_s", 0.004)
                d = fig_root / m["dataset"]
                stem = f"{m['task']}_{run.name}"
                if m["task"] == "field_denoise":
                    made += plots.field_figure(a["observed"], outs, dt, f"{m['dataset']} field denoising", d / f"{stem}_field")
                    made += plots.spectrum_comparison(a["observed"], a["observed"], outs, dt,
                                                      f"{m['dataset']} field spectra (black = raw)", d / f"{stem}_spectrum")
                    continue
                ref, obs, mask = a["reference"], a["observed"], a["mask"]
                main = {k: outs[k] for k in MAIN if k in outs and k != "degraded"}
                rl = "Clean synthetic" if m["reference_kind"] == "clean_synthetic" else "Field section (reference for controlled test)"
                title = f"{m['dataset']} | {m['task']} | {run.name}"
                made += plots.section_comparison(ref, obs, main, dt, title, d / f"{stem}_sections", m["metrics"], rl)
                made += plots.zoom_comparison(ref, main, dt, title, d / f"{stem}_zoom")
                miss = np.where(mask[0] < 0.5)[0]
                col = int(miss[len(miss) // 2]) if len(miss) else ref.shape[1] // 2
                made += plots.trace_comparison(ref, obs, main, dt, col, title + (" (missing trace)" if len(miss) else ""), d / f"{stem}_trace")
                made += plots.spectrum_comparison(ref, obs, main, dt, title, d / f"{stem}_spectrum")
                # ablations (if present)
                for kind in ("nfe", "lambda"):
                    ab = {k: outs[k] for k in outs if k.startswith(f"diffpir_seismic_{kind}")}
                    if ab:
                        vals = sorted(ab, key=lambda s: float(s.split(kind)[-1]))
                        snrs = [m["metrics"][v]["full"]["snr"] for v in vals]
                        import matplotlib.pyplot as plt
                        fig, ax = plt.subplots(figsize=(3.5, 2.6))
                        ax.plot([float(v.split(kind)[-1]) for v in vals], snrs, "o-")
                        ax.set_xlabel("NFE" if kind == "nfe" else "lambda"); ax.set_ylabel("SNR (dB)")
                        ax.set_title(f"Ablation: {kind} ({m['dataset']}, {m['task']})")
                        made += plots.save(fig, d / f"{stem}_ablation_{kind}")
                # failure cases: DiffPIR worse than the best conventional baseline
                if "diffpir_seismic" in m["metrics"]:
                    base = [v["full"]["snr"] for k, v in m["metrics"].items() if k in ("bandpass", "fx_decon", "linear_interp", "pocs", "wiener")]
                    ds = m["metrics"]["diffpir_seismic"]["full"]["snr"]
                    if base and ds < max(base):
                        fc = res / "failure_cases" / prof
                        fc.mkdir(parents=True, exist_ok=True)
                        src = d / f"{stem}_sections.png"
                        shutil.copy(src, fc / f"{m['dataset']}_{stem}_sections.png")
                        save_json({"reason": "DiffPIR (seismic prior) SNR below best conventional baseline",
                                   "diffpir_snr": ds, "best_baseline_snr": max(base), "run": os.path.relpath(run, ROOT)},
                                  fc / f"{m['dataset']}_{stem}.json")
        # ---- training curves
        tl = path(cfg, "logs") / prof / "train_log.csv"
        if tl.exists():
            made += plots.training_curves(tl, path(cfg, "logs") / prof / "val_log.csv",
                                          res / "training_curves" / prof / "training_curves", f"Seismic prior training ({prof})")
        else:
            pending.append("training curves (no logs/<profile>/train_log.csv yet)")
        # ---- dataset-level bars and runtime
        agg_csv = res / "metrics" / prof / "dataset_level_metrics.csv"
        if agg_csv.exists():
            rows = list(csv.DictReader(open(agg_csv)))
            for task in sorted({r["task"] for r in rows}):
                for metric in ("snr_mean", "ssim_mean"):
                    tab = {}
                    for r in rows:
                        if r["task"] == task and r["region"] == "full" and r.get(metric) and r["method"] in MAIN:
                            tab.setdefault(r["dataset"], {})[r["method"]] = float(r[metric])
                    if tab:
                        made += plots.metric_bars(tab, metric.replace("_mean", "").upper(), fig_root / "summary" / f"{task}_{metric}",
                                                  f"{task}: {metric.replace('_mean', '').upper()} by dataset (mean over test sections)")
            tab = {}
            for r in rows:
                if r["region"] == "full" and r.get("seconds_mean") and r["method"] in ("diffpir_seismic", "diffpir_zeroshot"):
                    tab.setdefault(r["dataset"], {})[r["method"]] = float(r["seconds_mean"])
            if tab:
                made += plots.metric_bars(tab, "seconds per section", fig_root / "summary" / "runtime", "DiffPIR runtime per test section")
        else:
            pending.append("metric bar charts (run scripts/evaluate_results.py first)")
        # ---- original reproduction image grid
        for mode in ("demo", "benchmark"):
            base = res / "original_paper" / mode
            if not base.exists():
                pending.append(f"original reproduction ({mode}) figure"); continue
            import matplotlib.image as mpimg
            gt_dir = ROOT / "original_diffpir" / "testsets" / ("demo_test" if mode == "demo" else "ffhq_val_100_images")
            rows, labels = [], []
            for task_dir in sorted(p for p in base.iterdir() if (p / "official_output").exists()):
                out = task_dir / "official_output"
                ests = sorted(out.glob("diffusion_*.png"))
                lows = sorted(out.glob("LR_*.png"))
                if not ests:
                    continue
                name = ests[0].name.split("_")[-1]
                gt = gt_dir / name
                low = next((l for l in lows if l.name.endswith(name)), None)
                imgs = [mpimg.imread(gt)] if gt.exists() else []
                if low is not None:
                    imgs.append(mpimg.imread(low))
                imgs.append(mpimg.imread(ests[0]))
                if len(imgs) == 3:
                    rows.append(imgs); labels.append(task_dir.name)
            if rows:
                made += plots.image_grid(rows, labels, ["Ground truth", "Degraded", "DiffPIR (official code)"],
                                         res / "figures" / "original_paper" / f"original_{mode}_grid",
                                         f"Original DiffPIR - {mode} reproduction (official code, FFHQ model)")
        save_json({"made": made, "pending": pending}, fig_root / "figure_index.json")
        rec["outputs"] = [os.path.relpath(Path(p), ROOT) for p in made[:200]]
    print(f"{len(made)} figure files written under {fig_root}")
    for p in pending:
        print("PENDING:", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
