"""Patch extraction and overlap-add reconstruction (Hann-weighted blending)."""
from __future__ import annotations

from typing import List, Tuple

import numpy as np


def starts(length: int, size: int, stride: int) -> List[int]:
    if length <= size:
        return [0]
    s = list(range(0, length - size + 1, stride))
    if s[-1] != length - size:
        s.append(length - size)
    return s


def pad_to(x: np.ndarray, size: int) -> Tuple[np.ndarray, Tuple[int, int]]:
    """Reflect-pad a 2D array so both dimensions are >= size. Returns (padded, original_shape)."""
    h, w = x.shape[-2:]
    ph, pw = max(0, size - h), max(0, size - w)
    if ph == 0 and pw == 0:
        return x, (h, w)
    pad = [(0, 0)] * (x.ndim - 2) + [(0, ph), (0, pw)]
    mode = "reflect" if (h > ph and w > pw) else "edge"
    return np.pad(x, pad, mode=mode), (h, w)


def window2d(size: int, overlap: int) -> np.ndarray:
    """Weights that are 1 in the centre and taper (Hann) over `overlap` samples at the edges."""
    w1 = np.ones(size, np.float32)
    if overlap > 0:
        ramp = 0.5 - 0.5 * np.cos(np.pi * (np.arange(overlap) + 0.5) / overlap)
        w1[:overlap] = ramp
        w1[-overlap:] = ramp[::-1]
    return np.outer(w1, w1) + 1e-6


def extract_tiles(x: np.ndarray, size: int, overlap: int):
    """x: (H, W) -> tiles (N, size, size), positions list, padded shape."""
    xp, orig = pad_to(x, size)
    H, W = xp.shape
    stride = max(1, size - overlap)
    pos = [(i, j) for i in starts(H, size, stride) for j in starts(W, size, stride)]
    tiles = np.stack([xp[i:i + size, j:j + size] for i, j in pos])
    return tiles, pos, (H, W), orig


def merge_tiles(tiles: np.ndarray, pos, padded_shape, orig_shape, overlap: int) -> np.ndarray:
    size = tiles.shape[-1]
    acc = np.zeros(padded_shape, np.float64)
    wsum = np.zeros(padded_shape, np.float64)
    w = window2d(size, overlap)
    for t, (i, j) in zip(tiles, pos):
        acc[i:i + size, j:j + size] += t * w
        wsum[i:i + size, j:j + size] += w
    out = acc / np.maximum(wsum, 1e-12)
    return out[: orig_shape[0], : orig_shape[1]].astype(np.float32)
