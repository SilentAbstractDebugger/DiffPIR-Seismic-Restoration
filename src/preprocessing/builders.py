"""Turn raw downloaded files into normalised 2D sections, one dataset at a time.

Output per dataset (datasets/processed/<key>/):
    sections.npy    float32 (S, T, X)  normalised to [-1, 1]  (memory-mapped later)
    scales.npy      float32 (S,)       per-section scale for the inverse transform
    meta.json       provenance, geometry, gain, selection ranges, clipping statistics

Section types
    synthetic  : 1 convolutional section (T x traces)
    prestack_2d: common-offset sections; section s = channel c_s, columns = shot index
    3D volumes : inline slices (T x crosslines). This is SLICE-WISE 2D processing
                 of a 3D volume, not volumetric 3D processing.
"""
from __future__ import annotations

import glob
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from ..datasets import segy_io
from . import forward_model
from .normalization import normalize_section, time_gain


def _find(raw_dir: Path, patterns: List[str]) -> List[Path]:
    hits: List[Path] = []
    for pat in patterns:
        hits += [Path(p) for p in glob.glob(str(raw_dir / "**" / pat), recursive=True)]
    return sorted(set(h for h in hits if h.is_file() and not h.name.endswith((".part", ".gz", ".corrupt"))))


def _files_by_role(dcfg: Dict, raw_dir: Path, role: str) -> List[Path]:
    out = []
    for f in dcfg.get("files", []):
        if f.get("role") != role:
            continue
        name = f["name"][:-3] if f.get("gunzip") else f["name"]
        p = raw_dir / name
        if p.exists():
            out.append(p)
    return out


def _normalise_stack(secs: np.ndarray, pct: float, gain=None) -> Tuple[np.ndarray, np.ndarray, List[float]]:
    out = np.empty_like(secs, dtype=np.float32)
    scales, clipped = [], []
    for i, s in enumerate(secs):
        r = normalize_section(s, pct, gain)
        out[i] = r["data"]; scales.append(r["scale"]); clipped.append(r["clipped_fraction"])
    return out, np.asarray(scales, np.float32), clipped


def build_synthetic(key: str, dcfg: Dict, raw_dir: Path, pct: float) -> Tuple[np.ndarray, np.ndarray, Dict]:
    pp = dcfg["preprocessing"]
    vp_files = _files_by_role(dcfg, raw_dir, "vp") or _find(raw_dir, ["*vp*.segy", "*P-WAVE*VEL*.segy", "*vel*exact*.segy", "*VELOCITY*.segy"])
    rho_files = _files_by_role(dcfg, raw_dir, "density") or _find(raw_dir, ["*density*.segy", "*DENSITY*.segy"])
    if not vp_files:
        raise FileNotFoundError(f"{key}: no velocity SEG-Y found under {raw_dir}. Run scripts/download_datasets.py first.")
    vp = segy_io.read_model_2d(vp_files[0])
    rho = segy_io.read_model_2d(rho_files[0]) if rho_files else None
    if rho is not None and rho.shape != vp.shape:
        raise ValueError(f"{key}: density {rho.shape} and velocity {vp.shape} grids differ")
    out = forward_model.synthesize(vp, rho, dz=pp["model_spacing_m"], dt=pp["dt_s"], nt=pp["n_time_samples"],
                                   f_peak=pp["ricker_peak_hz"], lateral_decimation=pp.get("lateral_decimation", 1))
    sec = out["section"][None]
    norm, scales, clipped = _normalise_stack(sec, pct)
    meta = {"section_type": "convolutional_synthetic", "source_files": [p.name for p in vp_files[:1] + rho_files[:1]],
            "model_shape_nz_nx": list(vp.shape), "forward_model": out["info"], "dt_s": pp["dt_s"],
            "clean_reference": True, "gain_power": 0, "clipped_fraction": clipped,
            "lateral_unit": "decimated model column", "section_ids": ["full_line"]}
    return norm, scales, meta


def build_prestack_2d(key: str, dcfg: Dict, raw_dir: Path, pct: float) -> Tuple[np.ndarray, np.ndarray, Dict]:
    pp = dcfg["preprocessing"]
    files = _files_by_role(dcfg, raw_dir, "shots") or _find(raw_dir, ["*.sgy", "*.SGY", "*.segy"])
    if not files:
        raise FileNotFoundError(f"{key}: no SEG-Y shot files found in {raw_dir}")
    cube, info = segy_io.read_prestack_2d(files, pp.get("channels_per_shot"), pp.get("max_time_samples"))
    n_shots, n_ch, nt = cube.shape
    dt_s = (info["dt_ms"] or 4.0) / 1000.0
    n_off = min(pp.get("n_offset_sections", 24), n_ch)
    chans = np.unique(np.linspace(0, n_ch - 1, n_off).round().astype(int))
    secs = np.stack([cube[:, c, :].T for c in chans])          # (S, T, n_shots)
    gain_power = pp.get("gain_power", 2.0)
    gain = time_gain(nt, dt_s, gain_power)
    norm, scales, clipped = _normalise_stack(secs, pct, gain)
    dead = int((np.abs(secs).max(axis=1) == 0).sum())
    meta = {"section_type": "common_offset", "source_files": [p.name for p in files], "read_info": info,
            "channels_used": chans.tolist(), "dt_s": dt_s, "clean_reference": False,
            "gain_power": gain_power, "gain_note": "t^p gain applied before scaling (reversible)",
            "clipped_fraction": clipped, "dead_traces_in_sections": dead,
            "lateral_unit": "shot index", "section_ids": [f"channel_{c}" for c in chans]}
    return norm, scales, meta


def build_poststack_3d(key: str, dcfg: Dict, raw_dir: Path, pct: float) -> Tuple[np.ndarray, np.ndarray, Dict]:
    pp = dcfg["preprocessing"]
    if pp["kind"] == "poststack_3d_npy":
        hits = _find(raw_dir, [pp.get("volume_glob", "**/*seismic.npy").split("/")[-1]])
        if not hits:
            hits = _find(raw_dir, ["*seismic*.npy"])
        if not hits:
            raise FileNotFoundError(f"{key}: no *seismic*.npy found under {raw_dir}")
        vol = np.load(hits[0], mmap_mode="r")
        info = {"file": str(hits[0].relative_to(raw_dir)), "shape_as_stored": list(vol.shape),
                "assumed_axes": "(inline, crossline, time) as in the Alaudah et al. benchmark"}
        vol = np.asarray(vol, dtype=np.float32)
        dt_s = pp.get("dt_s", 0.004)
    else:
        files = _files_by_role(dcfg, raw_dir, "volume") or _find(raw_dir, ["*.sgy", "*.segy"])
        if not files:
            raise FileNotFoundError(f"{key}: no SEG-Y volume found in {raw_dir}")
        vol, info = segy_io.read_poststack_3d(files[0], pp.get("segy_inline_byte", 189),
                                              pp.get("segy_crossline_byte", 193), pp.get("max_time_samples"))
        dt_s = (info.get("dt_ms") or 2.0) / 1000.0
    vol = vol[:, :, : pp.get("max_time_samples", vol.shape[2])]
    if pp.get("slice_axis", "inline") == "crossline":
        vol = np.transpose(vol, (1, 0, 2))
    secs = np.ascontiguousarray(np.transpose(vol, (0, 2, 1)))   # (n_slices, T, n_traces)
    norm, scales, clipped = _normalise_stack(secs, pct)
    meta = {"section_type": f"{pp.get('slice_axis', 'inline')}_slices_of_3d_volume", "read_info": info,
            "dt_s": dt_s, "clean_reference": False, "gain_power": 0, "clipped_fraction": clipped,
            "lateral_unit": "crossline index" if pp.get("slice_axis", "inline") == "inline" else "inline index",
            "note": "Slice-wise 2D processing of a 3D volume (the network is 2D).",
            "section_ids": [f"slice_{i}" for i in range(secs.shape[0])]}
    return norm, scales, meta


def build_fixture(seed: int = 0, nt: int = 256, nx: int = 1024) -> Tuple[np.ndarray, np.ndarray, Dict]:
    """PIPELINE TEST FIXTURE (not a research dataset): a layered earth model with
    a fault and an anticline, forward-modelled with the same convolutional code.
    Used only by unit tests / the smoke test when no real data has been downloaded."""
    rng = np.random.default_rng(seed)
    nz = 600
    z = np.arange(nz)[:, None]
    x = np.arange(nx)[None, :]
    layers = np.cumsum(rng.uniform(15, 40, 30))
    surf = 30 * np.exp(-((x - nx / 2) / (nx / 5)) ** 2) + 0.02 * x
    depth = z + surf - 8 * (x > nx * 0.65)
    idx = np.searchsorted(layers, depth)
    vels = 1500 + np.cumsum(rng.uniform(20, 120, 32))
    vp = vels[np.clip(idx, 0, 31)]
    out = forward_model.synthesize(vp, None, dz=4.0, dt=0.002, nt=nt, f_peak=30.0)
    norm, scales, clipped = _normalise_stack(out["section"][None], 99.5)
    meta = {"section_type": "TEST_FIXTURE_not_a_dataset", "dt_s": 0.002, "clean_reference": True, "gain_power": 0,
            "clipped_fraction": clipped, "forward_model": out["info"], "lateral_unit": "column",
            "section_ids": ["fixture"]}
    return norm, scales, meta


BUILDERS = {"convolutional_synthetic": build_synthetic, "prestack_2d": build_prestack_2d,
            "poststack_3d": build_poststack_3d, "poststack_3d_npy": build_poststack_3d}
