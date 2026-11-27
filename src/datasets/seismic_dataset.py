"""PyTorch dataset of seismic patches read lazily from memory-mapped sections."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import numpy as np
import torch
from torch.utils.data import Dataset

from ..preprocessing.splits import patch_index
from ..utils.config import path

FIXTURE_KEY = "test_fixture"


def processed_dir(cfg: Dict, key: str) -> Path:
    return path(cfg, "processed") / key


def is_processed(cfg: Dict, key: str) -> bool:
    d = processed_dir(cfg, key)
    return (d / "sections.npy").exists() and (d / "meta.json").exists() and (path(cfg, "splits") / f"{key}.json").exists()


def resolve_datasets(cfg: Dict, log=print) -> List[str]:
    """Datasets that are actually processed. Falls back to the labelled TEST FIXTURE
    only when the profile allows it (smoke test) and nothing real is available."""
    wanted = cfg["data"]["datasets"]
    ready = [k for k in wanted if is_processed(cfg, k)]
    missing = [k for k in wanted if k not in ready]
    if missing:
        log(f"[datasets] not processed yet: {missing}")
    if not ready and cfg["data"].get("allow_fixture") and is_processed(cfg, FIXTURE_KEY):
        log("[datasets] WARNING: using the synthetic TEST FIXTURE (pipeline check only, not a research dataset)")
        return [FIXTURE_KEY]
    if not ready:
        raise FileNotFoundError("No processed datasets available. Run scripts/download_datasets.py and "
                                "scripts/preprocess_datasets.py (or slurm_jobs/02 + 03) first.")
    return ready


def load_sections(cfg: Dict, key: str):
    d = processed_dir(cfg, key)
    secs = np.load(d / "sections.npy", mmap_mode="r")
    meta = json.loads((d / "meta.json").read_text())
    split = json.loads((path(cfg, "splits") / f"{key}.json").read_text())
    return secs, meta, split


class SeismicPatchDataset(Dataset):
    def __init__(self, cfg: Dict, keys: List[str], split: str, augment: bool = False, seed: int = 0):
        self.p = cfg["data"]["patch_size"]
        stride = cfg["data"]["patch_stride"]
        cap = int(cfg["data"].get("max_patches_per_split") or 0)
        if split != "train" and cap:
            cap = max(1, cap // 4)
        self.augment = augment and cfg["data"].get("augment_flip_lateral", True)
        self.sections, self.index, self.counts = [], [], {}
        for di, key in enumerate(keys):
            secs, meta, sp = load_sections(cfg, key)
            idx = patch_index(sp[split], secs.shape[1], self.p, stride, cap, seed + di)
            self.sections.append(secs)
            if len(idx):
                self.index.append(np.column_stack([np.full(len(idx), di), idx]))
            self.counts[key] = int(len(idx))
        self.index = np.concatenate(self.index) if self.index else np.zeros((0, 4), np.int64)
        self.rng = np.random.default_rng(seed)

    def __len__(self) -> int:
        return len(self.index)

    def __getitem__(self, i: int) -> torch.Tensor:
        di, s, t0, x0 = self.index[i]
        a = np.asarray(self.sections[di][s, t0:t0 + self.p, x0:x0 + self.p], dtype=np.float32)
        if a.shape != (self.p, self.p):   # sections shorter than the patch (should not happen; guarded)
            pad = np.zeros((self.p, self.p), np.float32)
            pad[: a.shape[0], : a.shape[1]] = a
            a = pad
        if self.augment and np.random.rand() < 0.5:
            a = a[:, ::-1]
        return torch.from_numpy(np.ascontiguousarray(a))[None]
