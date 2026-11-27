#!/usr/bin/env python
"""Collect every metrics.json into per-sample and dataset-level CSV/JSON tables and write a
FACTUAL summary (numbers only, for your own understanding - not manuscript text)."""
import _bootstrap  # noqa: F401
import csv
import json
import sys
from collections import defaultdict

import numpy as np

from src.utils.config import ROOT, common_argparser, config_from_args, path
from src.utils.misc import save_json
from src.utils.progress import Progress, tracked_stage

CATS = ["synthetic", "real_2d_land", "real_2d_marine", "real_3d_land", "real_3d_marine"]


def write_csv(rows, out):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)


def main():
    args = common_argparser(__doc__, stage="evaluation").parse_args()
    cfg = config_from_args(args)
    prof = cfg["profile"]
    res = path(cfg, "results")
    out = res / "metrics" / prof
    out.mkdir(parents=True, exist_ok=True)
    prog = Progress(path(cfg, "progress_manifest"))
    with tracked_stage(prog, "evaluate", prof) as rec:
        per, field = [], []
        for cat in CATS:
            for mf in sorted((res / cat / prof).glob("*/*/sec*/metrics.json")):
                m = json.loads(mf.read_text())
                if m["task"] == "field_denoise":
                    for meth, vals in m["metrics_no_reference"].items():
                        field.append({"dataset": m["dataset"], "category": cat, "section": mf.parent.name,
                                      "method": meth, **vals})
                    continue
                for meth, regions in m["metrics"].items():
                    for region, vals in regions.items():
                        per.append({"dataset": m["dataset"], "category": cat, "task": m["task"],
                                    "section": m["section_index"], "method": meth, "region": region,
                                    "reference_kind": m["reference_kind"], "sigma": m["sigma"],
                                    "seconds": m["seconds"].get(meth, m["seconds"].get("baselines_total")),
                                    "nfe_per_tile": m["nfe_per_tile"].get(meth), **vals})
        if not per:
            raise SystemExit(f"No experiment results for profile '{prof}' yet. Run inference first.")
        write_csv(per, out / "per_sample_metrics.csv")
        write_csv(field, out / "field_no_reference_metrics.csv")
        grp = defaultdict(list)
        for r in per:
            grp[(r["dataset"], r["category"], r["task"], r["method"], r["region"])].append(r)
        agg = []
        for (d, c, t, meth, reg), rows in sorted(grp.items()):
            e = {"dataset": d, "category": c, "task": t, "method": meth, "region": reg, "n_sections": len(rows)}
            for k in ["psnr", "ssim", "snr", "snr_improvement", "rmse", "mae", "rel_error", "seconds"]:
                v = [r[k] for r in rows if r.get(k) is not None and np.isfinite(r[k])]
                if v:
                    e[f"{k}_mean"] = float(np.mean(v)); e[f"{k}_std"] = float(np.std(v))
            agg.append(e)
        write_csv(agg, out / "dataset_level_metrics.csv")
        save_json({"per_sample": per, "dataset_level": agg, "field": field,
                   "conventions": {"amplitude_domain": "normalised [-1,1] (robust percentile scaling)",
                                   "data_range": cfg["evaluation"]["data_range"],
                                   "aggregation": "mean and std over test sections",
                                   "snr": "10 log10(||ref||^2/||ref-est||^2)"}}, out / "all_metrics.json")
        lines = [f"# Factual summary of measured results - profile `{prof}`", "",
                 "Auto-generated from results/*/metrics.json. Numbers only; interpretation is yours.", ""]
        for (d, t) in sorted({(a["dataset"], a["task"]) for a in agg}):
            rows = [a for a in agg if a["dataset"] == d and a["task"] == t and a["region"] == "full" and "snr_mean" in a]
            rows.sort(key=lambda a: -a["snr_mean"])
            lines.append(f"## {d} / {t}  (reference: {per[[p['dataset'] for p in per].index(d)]['reference_kind']})")
            for a in rows:
                lines.append(f"- {a['method']}: SNR {a['snr_mean']:.2f} dB (sd {a['snr_std']:.2f}), "
                             f"PSNR {a.get('psnr_mean', float('nan')):.2f} dB, SSIM {a.get('ssim_mean', float('nan')):.3f}, n={a['n_sections']}")
            lines.append("")
        if field:
            lines.append("## Genuine field-data denoising (no-reference diagnostics)")
            for f in field:
                lines.append(f"- {f['dataset']} {f['section']} {f['method']}: residual-signal corr {f['residual_signal_correlation']:.3f}, "
                             f"removed energy {100 * f['removed_energy_fraction']:.1f}%, high-band spectrum ratio {f['spectrum_ratio_high']:.2f}")
        (out / "factual_summary.md").write_text("\n".join(lines))
        for mode in ["demo", "benchmark"]:
            sp = res / "original_paper" / mode / "reproduction_summary.json"
            if sp.exists():
                s = json.loads(sp.read_text())
                rows = []
                for task, e in s["tasks"].items():
                    if e.get("status") != "completed":
                        rows.append({"task": task, "status": e.get("status")}); continue
                    for r in e["runs"]:
                        rows.append({"task": task, "mode": mode, "lambda": r.get("lambda"), "zeta": r.get("zeta"),
                                     "matches_paper_setting": r.get("matches_paper_setting"),
                                     "psnr_reproduced": r.get("psnr"), "lpips_reproduced": r.get("lpips"),
                                     "fid_reproduced": e.get("fid"), "psnr_published": (e.get("published") or {}).get("psnr"),
                                     "lpips_published": (e.get("published") or {}).get("lpips"),
                                     "fid_published": (e.get("published") or {}).get("fid"),
                                     "n_images": e.get("n_images"), "seconds": e.get("seconds")})
                write_csv(rows, res / "metrics" / f"original_reproduction_{mode}.csv")
        rec["outputs"] = [str(p.relative_to(ROOT)) for p in out.glob("*")]
    print((out / "factual_summary.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
