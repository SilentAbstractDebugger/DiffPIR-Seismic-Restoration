"""SEG-Y reading helpers built on `segyio` (Equinor, LGPL).

Readers return float32 NumPy arrays with TIME/DEPTH AS THE FIRST AXIS of every
2D section (rows = samples, columns = traces), which is the seismic display
convention used everywhere in this project.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import segyio

TF = segyio.TraceField


def _open(path: Path, **kw):
    return segyio.open(str(path), "r", ignore_geometry=True, **kw)


def _looks_sane(a: np.ndarray) -> bool:
    finite = np.isfinite(a)
    if finite.mean() < 0.99:
        return False
    m = np.nanmax(np.abs(a[finite])) if finite.any() else 0
    return 0 < m < 1e12


def _endian_for(path: Path) -> str:
    """SEG-Y standard is big-endian; a few files are little-endian. Probe both."""
    for endian in ("big", "little"):
        try:
            with _open(path, endian=endian) as f:
                n = min(f.tracecount, 50)
                if n == 0:
                    continue
                probe = np.stack([f.trace[i] for i in range(0, f.tracecount, max(1, f.tracecount // n))][:n])
                if _looks_sane(probe) and 0 < len(f.samples) < 100000:
                    return endian
        except Exception:
            continue
    raise RuntimeError(f"Could not read {path} as big- or little-endian SEG-Y (corrupted or not SEG-Y?)")


def inspect_segy(path: Path) -> Dict:
    path = Path(path)
    endian = _endian_for(path)
    with _open(path, endian=endian) as f:
        ntr, ns = f.tracecount, len(f.samples)
        try:
            dt_ms = segyio.tools.dt(f) / 1000.0
        except Exception:
            dt_ms = None
        text = segyio.tools.wrap(f.text[0]) if f.text else ""
        idx = np.linspace(0, ntr - 1, num=min(ntr, 2000)).astype(int)
        hdr = {}
        for name, field in [("field_record", TF.FieldRecord), ("trace_number", TF.TraceNumber),
                            ("cdp", TF.CDP), ("inline_189", TF.INLINE_3D), ("crossline_193", TF.CROSSLINE_3D),
                            ("offset", TF.offset), ("trace_id_code", TF.TraceIdentificationCode)]:
            vals = np.array([f.header[i][field] for i in idx])
            hdr[name] = {"min": int(vals.min()), "max": int(vals.max()), "n_unique_sampled": int(len(np.unique(vals)))}
        sample = np.stack([f.trace[i] for i in idx[:: max(1, len(idx) // 200)]])
        fmt = int(f.bin[segyio.BinField.Format])
    return {"file": path.name, "bytes": path.stat().st_size, "endian": endian, "n_traces": int(ntr),
            "n_samples": int(ns), "dt_ms": dt_ms, "sample_format_code": fmt, "headers": hdr,
            "amplitude_stats_sampled": {"min": float(sample.min()), "max": float(sample.max()),
                                        "std": float(sample.std()), "n_zero_traces": int((np.abs(sample).max(1) == 0).sum())},
            "textual_header_first_lines": text.splitlines()[:8]}


def read_traces(path: Path, max_samples: Optional[int] = None) -> Tuple[np.ndarray, Dict]:
    """All traces as (n_traces, n_samples) float32 plus key header arrays."""
    path = Path(path)
    endian = _endian_for(path)
    with _open(path, endian=endian) as f:
        ns = len(f.samples) if max_samples is None else min(max_samples, len(f.samples))
        data = np.asarray(f.trace.raw[:], dtype=np.float32)[:, :ns]
        heads = {k: np.asarray(f.attributes(v)[:]) for k, v in
                 [("ffid", TF.FieldRecord), ("channel", TF.TraceNumber), ("cdp", TF.CDP),
                  ("il", TF.INLINE_3D), ("xl", TF.CROSSLINE_3D), ("offset", TF.offset),
                  ("trid", TF.TraceIdentificationCode)]}
        try:
            heads["dt_ms"] = segyio.tools.dt(f) / 1000.0
        except Exception:
            heads["dt_ms"] = None
    return data, heads


def read_model_2d(path: Path) -> np.ndarray:
    """Earth model stored one vertical column per trace -> array (nz, nx)."""
    data, _ = read_traces(path)
    return data.T.copy()


def read_prestack_2d(path_list, channels_per_shot: Optional[int] = None,
                     max_samples: Optional[int] = None) -> Tuple[np.ndarray, Dict]:
    """Group traces into shots -> cube (n_shots, n_channels, n_samples).

    Shots are identified by FieldRecord (bytes 9-12) and ordered by channel
    (TraceNumber, bytes 13-16). Auxiliary traces (trace id codes > 2) are dropped.
    If headers are empty, a fixed `channels_per_shot` is used.
    """
    datas, ffids, chans, trids = [], [], [], []
    dt = None
    for p in path_list:
        d, h = read_traces(p, max_samples)
        datas.append(d); ffids.append(h["ffid"]); chans.append(h["channel"]); trids.append(h["trid"])
        dt = dt or h["dt_ms"]
    data = np.concatenate(datas); ffid = np.concatenate(ffids)
    chan = np.concatenate(chans); trid = np.concatenate(trids)
    keep = (trid <= 2) | (trid > 1000)   # 0 unknown, 1 seismic, 2 dead; >1000 = vendor-specific seismic
    info = {"n_traces_read": int(len(data)), "n_aux_traces_dropped": int((~keep).sum()), "dt_ms": dt}
    data, ffid, chan = data[keep], ffid[keep], chan[keep]
    if len(np.unique(ffid)) > 1:
        shots = []
        counts = Counter(ffid.tolist())
        n_ch = channels_per_shot or Counter(counts.values()).most_common(1)[0][0]
        skipped = 0
        for s in sorted(counts):
            sel = np.where(ffid == s)[0]
            if len(sel) != n_ch:
                skipped += 1
                continue
            sel = sel[np.argsort(chan[sel], kind="stable")]
            shots.append(data[sel])
        cube = np.stack(shots)
        info.update(grouping="field_record_header", n_shots=len(shots), n_channels=int(n_ch),
                    n_shots_skipped_irregular=skipped)
    else:
        if not channels_per_shot:
            raise RuntimeError("FieldRecord headers are constant and channels_per_shot is not configured")
        n = len(data) // channels_per_shot
        cube = data[: n * channels_per_shot].reshape(n, channels_per_shot, -1)
        info.update(grouping="fixed_channels_per_shot", n_shots=int(n), n_channels=int(channels_per_shot))
    info["n_samples"] = int(cube.shape[2])
    return cube.astype(np.float32), info


def read_poststack_3d(path: Path, il_byte: int = 189, xl_byte: int = 193,
                      max_samples: Optional[int] = None) -> Tuple[np.ndarray, Dict]:
    """3D post-stack volume -> (n_inline, n_crossline, n_samples). Missing bins are zero."""
    path = Path(path)
    endian = _endian_for(path)
    try:
        with segyio.open(str(path), "r", iline=il_byte, xline=xl_byte, endian=endian) as f:
            cube = segyio.tools.cube(f).astype(np.float32)
            ils, xls = np.asarray(f.ilines), np.asarray(f.xlines)
            dt = segyio.tools.dt(f) / 1000.0
        method = "segyio_regular_geometry"
    except Exception:
        data, h = read_traces(path)
        with _open(path, endian=endian) as f:
            il = np.asarray(f.attributes(il_byte)[:]); xl = np.asarray(f.attributes(xl_byte)[:])
        ils, xls = np.unique(il), np.unique(xl)
        cube = np.zeros((len(ils), len(xls), data.shape[1]), np.float32)
        cube[np.searchsorted(ils, il), np.searchsorted(xls, xl)] = data
        dt = h["dt_ms"]
        method = "manual_header_binning"
    if max_samples:
        cube = cube[:, :, :max_samples]
    info = {"method": method, "n_inline": int(len(ils)), "n_crossline": int(len(xls)),
            "n_samples": int(cube.shape[2]), "inline_range": [int(ils.min()), int(ils.max())],
            "crossline_range": [int(xls.min()), int(xls.max())], "dt_ms": dt,
            "empty_bins": int((np.abs(cube).max(axis=2) == 0).sum())}
    return cube, info
