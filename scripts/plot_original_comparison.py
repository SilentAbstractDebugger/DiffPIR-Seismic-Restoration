
import json
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]

source = ROOT / (
    "results/original_paper/benchmark/"
    "reproduction_summary.json"
)

out = ROOT / "results/figures/original_paper"
out.mkdir(parents=True, exist_ok=True)

summary = json.loads(source.read_text())

names = {
    "deblur_gaussian": "Gaussian deblur",
    "deblur_motion": "Motion deblur",
    "sr_x4": "Super-resolution x4",
    "inpaint_box": "Box inpainting",
    "inpaint_random": "Random inpainting"
}

rows = []

for key, label in names.items():
    task = summary["tasks"][key]

    assert task["status"] == "completed"
    assert task["n_images"] == 100

    published = task["published"]
    reproduced = task["best_lambda_run"]

    rows.append({
        "task": label,
        "n_images": task["n_images"],
        "paper_psnr": published.get("psnr"),
        "our_psnr": reproduced["psnr"],
        "paper_lpips": published.get("lpips"),
        "our_lpips": reproduced["lpips"],
        "paper_fid": published.get("fid"),
        "our_fid": task["fid"]
    })

df = pd.DataFrame(rows)

df.to_csv(
    out / "original_benchmark_comparison.csv",
    index=False
)

for metric, ylabel, direction in [
    ("psnr", "PSNR (dB)", "Higher is better"),
    ("lpips", "LPIPS", "Lower is better"),
    ("fid", "FID", "Lower is better")
]:
    x = np.arange(len(df))
    width = 0.35

    fig, ax = plt.subplots(figsize=(11, 5))

    a = ax.bar(
        x - width / 2,
        df[f"paper_{metric}"],
        width,
        label="Published DiffPIR",
        color="#64748b"
    )

    b = ax.bar(
        x + width / 2,
        df[f"our_{metric}"],
        width,
        label="Our reproduction",
        color="#2563eb"
    )

    fmt = ".3f" if metric == "lpips" else ".2f"

    for bars in [a, b]:
        for bar in bars:
            h = bar.get_height()
            if np.isfinite(h):
                ax.annotate(
                    format(h, fmt),
                    (bar.get_x() + bar.get_width()/2, h),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    fontsize=9
                )

    if metric == "psnr":
        ax.text(
            x[3] - width/2, 0.5,
            "N/A", ha="center", fontsize=9
        )

    ax.set_xticks(x)
    ax.set_xticklabels(df["task"], rotation=12)
    ax.set_ylabel(ylabel)
    ax.set_title(
        f"Original DiffPIR reproduction: {metric.upper()}\n"
        f"{direction} | FFHQ, 100 images per task"
    )

    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    ax.margins(y=0.18)

    fig.tight_layout()

    for ext in ["png", "pdf"]:
        fig.savefig(
            out / f"published_vs_reproduced_{metric}.{ext}",
            dpi=300,
            bbox_inches="tight"
        )

    plt.close(fig)

print(df.to_string(index=False))
print("\nAll comparison figures generated.")
print("Saved in:", out)
