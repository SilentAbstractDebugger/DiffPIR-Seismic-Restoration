"""Reversible amplitude normalisation that PRESERVES POLARITY.

forward : x_n = clip( gain(t) * x / s , -1, 1 )   with s = percentile(|gain*x|, p)
inverse : x   = x_n * s / gain(t)
Only the symmetric scale s is used (no mean removal), so positive/negative
reflection polarity is unchanged. Clipping only affects the top (100-p)% of
absolute amplitudes; the number of clipped samples is recorded.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np


def time_gain(n_samples: int, dt_s: float, power: float) -> np.ndarray:
    if not power:
        return np.ones(n_samples, np.float32)
    t = (np.arange(n_samples) + 1) * dt_s
    return (t ** power).astype(np.float32)


def robust_scale(x: np.ndarray, percentile: float = 99.5) -> float:
    a = np.abs(x[np.isfinite(x)])
    s = float(np.percentile(a, percentile)) if a.size else 1.0
    return s if s > 0 else 1.0


def normalize_section(x: np.ndarray, percentile: float = 99.5, gain: Optional[np.ndarray] = None) -> Dict:
    """x: (n_samples, n_traces). Returns dict(data, scale, clipped_fraction)."""
    x = np.nan_to_num(x.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    if gain is not None:
        x = x * gain[:, None]
    s = robust_scale(x, percentile)
    y = x / s
    clipped = float((np.abs(y) > 1).mean())
    return {"data": np.clip(y, -1, 1).astype(np.float32), "scale": s, "clipped_fraction": clipped}


def denormalize_section(y: np.ndarray, scale: float, gain: Optional[np.ndarray] = None) -> np.ndarray:
    x = y.astype(np.float32) * scale
    if gain is not None:
        x = x / gain[:, None]
    return x
