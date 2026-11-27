"""Restore a full seismic section by tiling it into overlapping patches.

Each tile is restored independently by DiffPIR and the tiles are blended with
Hann-tapered weights (src/preprocessing/patches.py). For pointwise operators
(denoising, trace masks) the data step is exact per tile. The circular vertical
blur operator is applied per tile, which is an approximation near tile edges.
"""
from __future__ import annotations

from typing import Callable, Dict

import numpy as np
import torch

from ..degradation.operators import Denoise, TraceMask, VerticalBlur
from ..diffusion.schedule import Schedule
from ..preprocessing.patches import extract_tiles, merge_tiles
from .diffpir import diffpir_restore


def restore_section_diffpir(D: Callable, observed: np.ndarray, mask: np.ndarray, task: Dict, sigma: float,
                            rcfg: Dict, sched: Schedule, device, seed: int = 0, tile: int = None) -> Dict:
    tile = tile or rcfg["tile_size"]
    ov = min(rcfg["tile_overlap"], tile // 2)
    ty, pos, pshape, orig = extract_tiles(observed, tile, ov)
    tm, _, _, _ = extract_tiles(mask, tile, ov)
    g = torch.Generator(device=device).manual_seed(int(seed))
    outs, nfe, secs = [], 0, 0.0
    bs = int(rcfg.get("tile_batch", 16))
    for a in range(0, len(ty), bs):
        yb = torch.from_numpy(ty[a:a + bs]).float()[:, None].to(device)
        if task["type"] == "denoise":
            op = Denoise()
        elif task["type"] == "missing_traces":
            op = TraceMask(torch.from_numpy(tm[a:a + bs]).float()[:, None].to(device))
        elif task["type"] == "vertical_blur":
            op = VerticalBlur(np.asarray(task["kernel"]), (tile, tile), device)
        else:
            raise ValueError(task["type"])
        r = diffpir_restore(D, yb, op, sigma, sched, iter_num=int(rcfg["iter_num"]), skip_type=rcfg["skip_type"],
                            lambda_=float(task.get("lambda_", rcfg["lambda_"])), zeta=float(task.get("zeta", rcfg["zeta"])),
                            eta=float(rcfg.get("eta", 0.0)), guidance_scale=float(rcfg.get("guidance_scale", 1.0)),
                            final_output=rcfg.get("final_output", "official"), generator=g)
        outs.append(r["x"][:, 0].float().cpu().numpy())
        nfe = r["nfe"]
        secs += r["seconds"]
    tiles = np.concatenate(outs)
    restored = merge_tiles(tiles, pos, pshape, orig, ov)
    return {"restored": restored, "nfe_per_tile": nfe, "n_tiles": len(ty), "seconds": secs}
