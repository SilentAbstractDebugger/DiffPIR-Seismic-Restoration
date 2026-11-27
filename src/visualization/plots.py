"""Publication-style figures generated ONLY from saved experiment outputs.

Conventions: time increases downwards, traces left-to-right, grey colour map,
one symmetric amplitude clip (99th percentile of |reference|) shared by every
panel of a figure, residual panels on a common (tighter) scale.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "figure.dpi": 100,
                     "savefig.bbox": "tight", "font.family": "DejaVu Sans"})

PRETTY = {"degraded": "Degraded input", "bandpass": "Band-pass", "fx_decon": "f-x decon",
          "linear_interp": "Linear interp.", "pocs": "POCS", "wiener": "Wiener",
          "diffpir_seismic": "DiffPIR (seismic prior)", "diffpir_zeroshot": "DiffPIR (zero-shot FFHQ prior)"}


def save(fig, out: Path, pdf: bool = True) -> List[str]:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"), dpi=300)
    files = [str(out.with_suffix(".png"))]
    if pdf:
        fig.savefig(out.with_suffix(".pdf"))
        files.append(str(out.with_suffix(".pdf")))
    plt.close(fig)
    return files


def _show(ax, a, clip, dt, title, cmap="gray"):
    T, X = a.shape
    ax.imshow(a, cmap=cmap, vmin=-clip, vmax=clip, aspect="auto", interpolation="nearest",
              extent=[0, X, T * dt, 0])
    ax.set_title(title)
    ax.set_xlabel("Trace")


def section_comparison(ref, obs, outputs: Dict[str, np.ndarray], dt: float, title: str, out: Path,
                       metrics: Optional[Dict] = None, ref_label: str = "Reference") -> List[str]:
    names = list(outputs)
    clip = float(np.percentile(np.abs(ref), 99)) or 1.0
    n = 2 + len(names)
    fig, axes = plt.subplots(2, n, figsize=(2.2 * n, 6.0), sharey=True, layout="constrained")
    _show(axes[0, 0], ref, clip, dt, ref_label)
    _show(axes[0, 1], obs, clip, dt, "Observed")
    rclip = clip * 0.5
    axes[1, 0].axis("off")
    _show(axes[1, 1], ref - obs, rclip, dt, "Ref - observed")
    for i, nm in enumerate(names):
        lab = PRETTY.get(nm, nm)
        if metrics and nm in metrics:
            m = metrics[nm]["full"]
            lab += f"\nSNR {m['snr']:.2f} dB, SSIM {m['ssim']:.3f}"
        _show(axes[0, 2 + i], outputs[nm], clip, dt, lab)
        _show(axes[1, 2 + i], ref - outputs[nm], rclip, dt, "Residual (ref - output)")
    for ax in axes[0]:
        ax.set_xlabel("")
    axes[0, 0].set_ylabel("Time (s)"); axes[1, 1].set_ylabel("Time (s)")
    fig.suptitle(title + f"   [display clip +/-{clip:.2f}; residual clip +/-{rclip:.2f}]")
    return save(fig, out)


def zoom_comparison(ref, outputs: Dict[str, np.ndarray], dt: float, title: str, out: Path, box=None) -> List[str]:
    T, X = ref.shape
    box = box or (T // 4, T // 4 + max(16, T // 3), X // 4, X // 4 + max(16, X // 3))
    t0, t1, x0, x1 = box
    clip = float(np.percentile(np.abs(ref), 99)) or 1.0
    names = ["reference"] + list(outputs)
    fig, axes = plt.subplots(1, len(names), figsize=(1.9 * len(names), 2.6), sharey=True)
    for ax, nm in zip(axes, names):
        a = ref if nm == "reference" else outputs[nm]
        ax.imshow(a[t0:t1, x0:x1], cmap="gray", vmin=-clip, vmax=clip, aspect="auto",
                  extent=[x0, x1, t1 * dt, t0 * dt])
        ax.set_title(PRETTY.get(nm, nm.capitalize()))
    fig.suptitle(title + f" (zoom: samples {t0}-{t1}, traces {x0}-{x1})")
    return save(fig, out)


def trace_comparison(ref, obs, outputs: Dict[str, np.ndarray], dt: float, col: int, title: str, out: Path) -> List[str]:
    t = np.arange(ref.shape[0]) * dt
    fig, ax = plt.subplots(figsize=(7, 2.6))
    ax.plot(t, ref[:, col], "k", lw=1.2, label="Reference")
    ax.plot(t, obs[:, col], color="0.6", lw=0.7, label="Observed")
    for nm, a in outputs.items():
        ax.plot(t, a[:, col], lw=0.8, label=PRETTY.get(nm, nm))
    ax.set_xlabel("Time (s)"); ax.set_ylabel("Normalised amplitude")
    ax.set_title(f"{title} - trace {col}"); ax.legend(ncol=3, fontsize=6)
    return save(fig, out)


def spectrum_comparison(ref, obs, outputs: Dict[str, np.ndarray], dt: float, title: str, out: Path) -> List[str]:
    f = np.fft.rfftfreq(ref.shape[0], dt)
    def spec(a):
        s = np.abs(np.fft.rfft(a, axis=0)).mean(axis=1)
        return 20 * np.log10(s / (s.max() + 1e-12) + 1e-12)
    fig, ax = plt.subplots(figsize=(5, 3))
    if ref is not None:
        ax.plot(f, spec(ref), "k", lw=1.2, label="Reference")
    ax.plot(f, spec(obs), color="0.6", lw=0.8, label="Observed")
    for nm, a in outputs.items():
        ax.plot(f, spec(a), lw=0.8, label=PRETTY.get(nm, nm))
    ax.set_xlabel("Frequency (Hz)"); ax.set_ylabel("Mean amplitude spectrum (dB)")
    ax.set_ylim(-60, 3); ax.set_title(title); ax.legend(fontsize=6)
    return save(fig, out)


def field_figure(obs, outputs: Dict[str, np.ndarray], dt: float, title: str, out: Path) -> List[str]:
    clip = float(np.percentile(np.abs(obs), 99)) or 1.0
    n = 1 + 2 * len(outputs)
    fig, axes = plt.subplots(1, n, figsize=(2.2 * n, 3.4), sharey=True, layout="constrained")
    _show(axes[0], obs, clip, dt, "Raw field data")
    for i, (nm, a) in enumerate(outputs.items()):
        _show(axes[1 + 2 * i], a, clip, dt, PRETTY.get(nm, nm))
        _show(axes[2 + 2 * i], obs - a, clip, dt, "Removed (raw - output)")
    axes[0].set_ylabel("Time (s)")
    fig.suptitle(title + " - genuine field data, no ground truth")
    return save(fig, out)


def read_csv(p: Path):
    with open(p) as fh:
        rows = list(csv.DictReader(fh))
    return {k: np.array([float(r[k]) if r[k].strip() else np.nan for r in rows]) for k in rows[0]} if rows else {}


def training_curves(train_csv: Path, val_csv: Path, out: Path, title: str) -> List[str]:
    tr = read_csv(train_csv) if train_csv.exists() else {}
    va = read_csv(val_csv) if val_csv.exists() else {}
    if not tr:
        raise FileNotFoundError(f"No training log rows in {train_csv}")
    fig, ax = plt.subplots(1, 2, figsize=(8, 3))
    ax[0].plot(tr["step"], tr["loss"], lw=0.8, label="train (running mean)")
    if va:
        ax[0].plot(va["step"], va["val_loss"], "o-", ms=3, label="validation (EMA, fixed noise)")
        ax[1].plot(va["step"], va["val_x0_psnr_t100_400"], "o-", ms=3)
    ax[0].set_yscale("log"); ax[0].set_xlabel("Step"); ax[0].set_ylabel("MSE(eps)"); ax[0].legend(fontsize=6)
    ax[1].set_xlabel("Step"); ax[1].set_ylabel("Val x0 PSNR (dB), t in (100,400)")
    fig.suptitle(title)
    return save(fig, out)


def metric_bars(table: Dict[str, Dict[str, float]], metric: str, out: Path, title: str) -> List[str]:
    """table[dataset][method] = value."""
    ds = list(table)
    methods = sorted({m for d in ds for m in table[d]})
    w = 0.8 / max(1, len(methods))
    fig, ax = plt.subplots(figsize=(max(5, 1.3 * len(ds)), 3))
    for i, m in enumerate(methods):
        vals = [table[d].get(m, np.nan) for d in ds]
        ax.bar(np.arange(len(ds)) + i * w, vals, w, label=PRETTY.get(m, m))
    ax.set_xticks(np.arange(len(ds)) + w * (len(methods) - 1) / 2)
    ax.set_xticklabels(ds, rotation=20)
    ax.set_ylabel(metric); ax.set_title(title); ax.legend(fontsize=6, ncol=2)
    return save(fig, out)


def dataset_overview(items: List[Dict], out: Path) -> List[str]:
    """items: [{name, section (T,X), dt, note}]"""
    n = len(items)
    fig, axes = plt.subplots(1, n, figsize=(2.6 * n, 3.2))
    axes = np.atleast_1d(axes)
    for ax, it in zip(axes, items):
        a = it["section"]
        clip = float(np.percentile(np.abs(a), 99)) or 1.0
        _show(ax, a, clip, it["dt"], f"{it['name']}\n{it['note']}")
    axes[0].set_ylabel("Time (s)")
    return save(fig, out)


def image_grid(rows: List[List[np.ndarray]], row_labels: List[str], col_labels: List[str], out: Path, title: str) -> List[str]:
    fig, axes = plt.subplots(len(rows), len(col_labels), figsize=(1.8 * len(col_labels), 1.9 * len(rows)))
    axes = np.atleast_2d(axes)
    for i, r in enumerate(rows):
        for j, img in enumerate(r):
            axes[i, j].imshow(img); axes[i, j].set_xticks([]); axes[i, j].set_yticks([])
            if i == 0:
                axes[i, j].set_title(col_labels[j])
        axes[i, 0].set_ylabel(row_labels[i])
    fig.suptitle(title)
    return save(fig, out)
