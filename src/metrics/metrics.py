"""Evaluation metrics. Inputs are 2D sections (T, X) on the normalised scale [-1, 1].

Reference-based (only when a reference exists: synthetic clean data, or the
observed field section used as reference in a CONTROLLED corruption test):
    PSNR  = 10 log10( R^2 / MSE ),  R = data range (2 for [-1,1])
    SSIM  = structural similarity (Wang et al. 2004), skimage implementation, data_range = R
    RMSE  = sqrt(MSE);  MAE = mean |ref - est|
    SNR   = 10 log10( ||ref||^2 / ||ref - est||^2 )       (standard seismic definition, dB)
    SNR improvement = SNR(est) - SNR(observed)
    relative error  = ||ref - est|| / ||ref||
No-reference (genuine field restoration):
    residual-signal correlation, local correlation map mean, amplitude-spectrum ratio.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
from scipy.ndimage import uniform_filter
from skimage.metrics import structural_similarity


def mse(ref, est):
    return float(np.mean((np.asarray(ref, np.float64) - np.asarray(est, np.float64)) ** 2))


def psnr(ref, est, data_range: float = 2.0) -> float:
    m = mse(ref, est)
    return float("inf") if m == 0 else float(10 * np.log10(data_range ** 2 / m))


def ssim(ref, est, data_range: float = 2.0) -> float:
    ref = np.asarray(ref, np.float64); est = np.asarray(est, np.float64)
    win = min(7, min(ref.shape) - (1 - min(ref.shape) % 2))
    return float(structural_similarity(ref, est, data_range=data_range, win_size=max(3, win)))


def snr(ref, est) -> float:
    ref = np.asarray(ref, np.float64); err = ref - np.asarray(est, np.float64)
    den = np.sum(err ** 2)
    return float("inf") if den == 0 else float(10 * np.log10(np.sum(ref ** 2) / den))


def rel_error(ref, est) -> float:
    ref = np.asarray(ref, np.float64)
    return float(np.linalg.norm(ref - est) / max(np.linalg.norm(ref), 1e-12))


def reference_metrics(ref: np.ndarray, est: np.ndarray, observed: Optional[np.ndarray] = None,
                      data_range: float = 2.0, region: Optional[np.ndarray] = None) -> Dict[str, float]:
    if region is not None:      # e.g. only the missing traces
        sel = region.astype(bool)
        ref_r, est_r = ref[sel], est[sel]
        out = {"snr": snr(ref_r, est_r), "rmse": float(np.sqrt(mse(ref_r, est_r))),
               "mae": float(np.mean(np.abs(ref_r - est_r))), "rel_error": rel_error(ref_r, est_r),
               "psnr": psnr(ref_r, est_r, data_range)}
        if observed is not None:
            out["snr_improvement"] = out["snr"] - snr(ref_r, observed[sel])
        return out
    out = {"psnr": psnr(ref, est, data_range), "ssim": ssim(ref, est, data_range),
           "rmse": float(np.sqrt(mse(ref, est))), "mae": float(np.mean(np.abs(ref - est))),
           "snr": snr(ref, est), "rel_error": rel_error(ref, est)}
    if observed is not None:
        out["snr_improvement"] = out["snr"] - snr(ref, observed)
    return out


def amplitude_spectrum(sec: np.ndarray, dt_s: float):
    f = np.fft.rfftfreq(sec.shape[0], dt_s)
    a = np.abs(np.fft.rfft(sec, axis=0)).mean(axis=1)
    return f, a


def local_correlation(a: np.ndarray, b: np.ndarray, win=(31, 11)) -> np.ndarray:
    """Windowed normalised cross-correlation map (a simple stand-in for the local
    similarity of Chen & Fomel 2015). High values between the denoised section and
    the removed noise indicate that signal leaked into the removed part."""
    ma, mb = uniform_filter(a, win), uniform_filter(b, win)
    cov = uniform_filter(a * b, win) - ma * mb
    va = uniform_filter(a * a, win) - ma ** 2
    vb = uniform_filter(b * b, win) - mb ** 2
    return cov / np.sqrt(np.maximum(va * vb, 1e-12))


def field_metrics(observed: np.ndarray, restored: np.ndarray, dt_s: float) -> Dict[str, float]:
    removed = observed - restored
    c = np.corrcoef(restored.ravel(), removed.ravel())[0, 1] if removed.std() > 0 else 0.0
    lc = local_correlation(restored, removed)
    f, a_in = amplitude_spectrum(observed, dt_s)
    _, a_out = amplitude_spectrum(restored, dt_s)
    nyq = f[-1]
    bands = {"low": (0, 0.1 * nyq), "mid": (0.1 * nyq, 0.4 * nyq), "high": (0.4 * nyq, nyq)}
    ratios = {f"spectrum_ratio_{k}": float(a_out[(f >= lo) & (f <= hi)].sum() / max(a_in[(f >= lo) & (f <= hi)].sum(), 1e-12))
              for k, (lo, hi) in bands.items()}
    return {"residual_signal_correlation": float(abs(c)), "local_correlation_mean_abs": float(np.mean(np.abs(lc))),
            "removed_energy_fraction": float(np.sum(removed ** 2) / max(np.sum(observed ** 2), 1e-12)), **ratios}
