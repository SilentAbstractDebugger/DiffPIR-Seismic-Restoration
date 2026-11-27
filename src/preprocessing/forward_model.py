"""Convolutional (1D normal-incidence) forward modelling of a depth earth model.

This turns a VELOCITY/DENSITY MODEL (not seismic data) into a synthetic,
noise-free post-stack seismic section, which then serves as the clean
reference for controlled restoration experiments:

    Z(x,z)  = v(x,z) * rho(x,z)                     acoustic impedance
    t(x,z)  = 2 * cumsum( dz / v )                   two-way vertical travel time
    r(x,t)  = (Z_{k+1} - Z_k) / (Z_{k+1} + Z_k)       reflectivity on a regular time grid
    d(x,t)  = (w * r)(x,t),  w = Ricker(f_peak)      band-limited synthetic section

Limitations (documented in KNOWN_LIMITATIONS.md): no multiples, no
transmission losses, no geometric spreading, no diffractions; it approximates
a perfectly migrated zero-offset section. This is a standard, widely used
synthetic-seismogram model (e.g. Yilmaz 2001, Seismic Data Analysis, ch. 2).
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
from scipy.signal import fftconvolve


def ricker(f_peak: float, dt: float, length_s: Optional[float] = None) -> np.ndarray:
    length_s = length_s or 2.4 / f_peak
    t = np.arange(-length_s / 2, length_s / 2 + dt / 2, dt)
    a = (np.pi * f_peak * t) ** 2
    return ((1 - 2 * a) * np.exp(-a)).astype(np.float32)


def to_ms(v: np.ndarray) -> tuple[np.ndarray, str]:
    med = float(np.median(v[v > 0])) if np.any(v > 0) else 0.0
    if med < 20:          # file stored in km/s
        return v * 1000.0, "km/s -> m/s"
    return v, "m/s"


def lateral_decimate(a: np.ndarray, k: int) -> np.ndarray:
    """Block-average k neighbouring columns (anti-alias) then keep one per block."""
    if k <= 1:
        return a
    nx = (a.shape[1] // k) * k
    return a[:, :nx].reshape(a.shape[0], nx // k, k).mean(axis=2)


def depth_to_time_reflectivity(vp: np.ndarray, rho: np.ndarray, dz: float, dt: float, nt: int) -> np.ndarray:
    nz, nx = vp.shape
    vp = np.maximum(vp, 1.0)
    z_imp = vp * np.maximum(rho, 1e-3)
    twt = 2.0 * np.cumsum(dz / vp, axis=0)          # (nz, nx) seconds at bottom of each cell
    t_grid = np.arange(nt) * dt
    refl = np.zeros((nt, nx), np.float32)
    for j in range(nx):
        idx = np.searchsorted(twt[:, j], t_grid, side="left")
        idx = np.clip(idx, 0, nz - 1)
        zt = z_imp[idx, j]                           # impedance sampled at each time (blocky)
        r = np.zeros(nt, np.float32)
        r[:-1] = (zt[1:] - zt[:-1]) / (zt[1:] + zt[:-1])
        beyond = t_grid > twt[-1, j]
        r[beyond] = 0.0
        refl[:, j] = r
    return refl


def synthesize(vp: np.ndarray, rho: Optional[np.ndarray], dz: float, dt: float, nt: int,
               f_peak: float, lateral_decimation: int = 1) -> Dict:
    vp, unit = to_ms(vp.astype(np.float64))
    if rho is None:
        rho = 0.31 * vp ** 0.25                       # Gardner et al. (1974) when density is missing
        rho_note = "Gardner relation"
    else:
        rho_note = "model density"
    vp = lateral_decimate(vp, lateral_decimation)
    rho = lateral_decimate(rho.astype(np.float64), lateral_decimation)
    refl = depth_to_time_reflectivity(vp, rho, dz, dt, nt)
    w = ricker(f_peak, dt)
    sec = fftconvolve(refl, w[:, None], mode="same", axes=0).astype(np.float32)
    return {"section": sec, "reflectivity": refl, "wavelet": w,
            "info": {"velocity_unit_detected": unit, "density_source": rho_note, "dz_m": dz, "dt_s": dt,
                     "nt": nt, "nx": int(sec.shape[1]), "ricker_peak_hz": f_peak,
                     "lateral_decimation": lateral_decimation,
                     "max_twt_s": float(2.0 * np.sum(dz / np.maximum(vp, 1.0), axis=0).max())}}
