"""Leakage-free spatial train/validation/test splits.

Overlapping patches from the same spatial region must never end up in different
splits. We therefore split CONTIGUOUS spatial blocks and leave an unused guard
band (>= one patch width) between blocks:

  lateral split (one long 2D line, or common-offset sections sharing shot positions):
      |---- train (70%) ----|gap|-- val (15%) --|gap|-- test (15%) --|
      the same column ranges are used for every section of the dataset, so one
      shot position never appears in two splits.

  slice split (inline slices of a 3D volume): contiguous inline ranges with
      `guard_slices` unused inlines between train/val/test (neighbouring inlines
      are nearly identical, so a guard band is required here too).
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np


def lateral_split(n_sections: int, width: int, fracs: Dict[str, float], guard: int) -> Dict:
    usable = width - 2 * guard
    if usable <= 0:
        raise ValueError(f"Section width {width} too small for guard band {guard}")
    n_tr = int(round(usable * fracs["train"]))
    n_va = int(round(usable * fracs["val"]))
    tr = (0, n_tr)
    va = (n_tr + guard, n_tr + guard + n_va)
    te = (va[1] + guard, width)
    out = {"method": "lateral_blocks", "guard_traces": guard, "width": width,
           "ranges": {"train": tr, "val": va, "test": te}}
    for name, (a, b) in out["ranges"].items():
        out[name] = [[s, int(a), int(b)] for s in range(n_sections)]
    return out


def slice_split(n_sections: int, width: int, fracs: Dict[str, float], guard_slices: int) -> Dict:
    usable = n_sections - 2 * guard_slices
    if usable < 3:
        raise ValueError(f"Only {n_sections} slices; cannot split with guard {guard_slices}")
    n_tr = int(round(usable * fracs["train"]))
    n_va = max(1, int(round(usable * fracs["val"])))
    tr = range(0, n_tr)
    va = range(n_tr + guard_slices, n_tr + guard_slices + n_va)
    te = range(va.stop + guard_slices, n_sections)
    return {"method": "slice_blocks", "guard_slices": guard_slices, "width": width,
            "ranges": {"train": [tr.start, tr.stop], "val": [va.start, va.stop], "test": [te.start, te.stop]},
            "train": [[s, 0, width] for s in tr], "val": [[s, 0, width] for s in va],
            "test": [[s, 0, width] for s in te]}


def make_split(meta: Dict, n_sections: int, width: int, data_cfg: Dict) -> Dict:
    fr = data_cfg["split_fractions"]
    if "slices_of_3d" in meta["section_type"]:
        return slice_split(n_sections, width, fr, data_cfg.get("guard_band_slices", 8))
    return lateral_split(n_sections, width, fr, data_cfg["guard_band_traces"])


def patch_index(split_blocks: List[List[int]], n_time: int, patch: int, stride: int,
                max_patches: int = 0, seed: int = 0) -> np.ndarray:
    """All (section, t0, x0) patch origins lying ENTIRELY inside the split's blocks."""
    from .patches import starts
    rows = []
    for s, c0, c1 in split_blocks:
        if c1 - c0 < patch or n_time < patch:
            continue
        for t0 in starts(n_time, patch, stride):
            for x0 in starts(c1 - c0, patch, stride):
                rows.append((s, t0, c0 + x0))
    idx = np.asarray(rows, dtype=np.int64).reshape(-1, 3)
    if max_patches and len(idx) > max_patches:
        rng = np.random.default_rng(seed)
        idx = idx[np.sort(rng.choice(len(idx), max_patches, replace=False))]
    return idx


def check_no_leakage(split: Dict, patch: int) -> Dict:
    """Assert that no two splits share any (section, column) position."""
    occ = {}
    for name in ("train", "val", "test"):
        for s, a, b in split[name]:
            occ.setdefault(s, []).append((a, b, name))
    for s, iv in occ.items():
        iv.sort()
        for (a1, b1, n1), (a2, b2, n2) in zip(iv, iv[1:]):
            if n1 != n2 and a2 < b1:
                raise AssertionError(f"Leakage: section {s} {n1}[{a1},{b1}) overlaps {n2}[{a2},{b2})")
    return {"leakage_free": True}
