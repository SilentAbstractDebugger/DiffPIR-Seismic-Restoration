#!/usr/bin/env python
"""Dataset overview figure + split illustration from the processed sections."""
import _bootstrap  # noqa: F401
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from src.datasets.seismic_dataset import load_sections, resolve_datasets  # noqa: E402
from src.utils.config import common_argparser, config_from_args, path  # noqa: E402
from src.visualization.plots import dataset_overview, save  # noqa: E402


def main():
    args = common_argparser(__doc__).parse_args()
    cfg = config_from_args(args)
    keys = resolve_datasets(cfg)
    out = path(cfg, "results") / "figures" / "datasets"
    items = []
    for k in keys:
        secs, meta, split = load_sections(cfg, k)
        s = len(secs) // 2
        a = np.asarray(secs[s, :, : min(secs.shape[2], 800)])
        items.append({"name": k, "section": a, "dt": meta.get("dt_s", 0.004),
                      "note": f"{meta['section_type']}\n{secs.shape[0]} sec x {secs.shape[1]} smp x {secs.shape[2]} tr"})
        fig, ax = plt.subplots(figsize=(7, 2.8))
        a = np.asarray(secs[0])
        clip = np.percentile(np.abs(a), 99) or 1
        ax.imshow(a, cmap="gray", vmin=-clip, vmax=clip, aspect="auto")
        colors = {"train": "tab:green", "val": "tab:orange", "test": "tab:red"}
        if split["method"] == "lateral_blocks":
            for nm, (c0, c1) in split["ranges"].items():
                ax.axvspan(c0, c1, color=colors[nm], alpha=0.18, label=nm)
            ax.set_title(f"{k}: lateral block split with {split['guard_traces']}-trace guard bands (section 0)")
        else:
            ax.set_title(f"{k}: slice split {split['ranges']} (guard {split['guard_slices']} slices); slice 0 shown")
        ax.legend(fontsize=6, loc="lower right")
        print("saved", save(fig, out / f"split_{k}"))
    print("saved", dataset_overview(items, out / "dataset_overview"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
