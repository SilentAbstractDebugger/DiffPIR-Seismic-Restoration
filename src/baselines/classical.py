"""Conventional seismic baselines (fixed, documented parameters; never tuned on test data).

Denoising
  * bandpass      : zero-phase Butterworth band-pass along time; corners 3 Hz and
                    2.5 x the dominant frequency of the OBSERVED data.
  * fx_decon      : f-x deconvolution / prediction filtering (Canales 1984): per frequency,
                    a complex AR filter predicts each trace from its neighbours; forward and
                    backward predictions are averaged. Sliding windows of traces.
Missing-trace reconstruction
  * linear_interp : linear interpolation across traces at every time sample.
  * pocs          : projection onto convex sets with 2D-FFT hard thresholding and an
                    exponentially decreasing threshold (Abma & Kabir 2006).
Vertical blur
  * wiener        : Wiener deconvolution with the known kernel.
"""
from __future__ import annotations

from typing import Dict

import numpy as np
from scipy.signal import butter, sosfiltfilt


def dominant_frequency(x: np.ndarray, dt_s: float) -> float:
    """Peak of the trace-averaged amplitude spectrum of the OBSERVED data (no reference used)."""
    f = np.fft.rfftfreq(x.shape[0], dt_s)
    a = np.abs(np.fft.rfft(x, axis=0)).mean(axis=1)
    a[0] = 0
    from scipy.ndimage import uniform_filter1d
    a = uniform_filter1d(a, max(3, len(a) // 50))
    return float(f[int(np.argmax(a))])


def bandpass(x: np.ndarray, dt_s: float, low_hz: float = 3.0, high_factor: float = 2.5) -> np.ndarray:
    """Zero-phase Butterworth band-pass: [low_hz, high_factor x dominant frequency]."""
    nyq = 0.5 / dt_s
    fdom = max(dominant_frequency(x, dt_s), 2 * low_hz)
    lo = max(low_hz / nyq, 1e-3)
    hi = min(high_factor * fdom / nyq, 0.99)
    if hi <= lo:
        return x.astype(np.float32)
    sos = butter(4, [lo, hi], btype="band", output="sos")
    return sosfiltfilt(sos, x, axis=0).astype(np.float32)


def _ar_predict(d: np.ndarray, L: int, mu: float) -> np.ndarray:
    """Least-squares complex prediction along traces for one frequency slice d (n_tr,)."""
    n = len(d)
    if n <= 2 * L:
        return d
    A = np.stack([d[i:n - L + i] for i in range(L)], axis=1)       # forward
    b = d[L:]
    R = A.conj().T @ A
    f = np.linalg.solve(R + mu * np.trace(R).real / L * np.eye(L) + 1e-12 * np.eye(L), A.conj().T @ b)
    fwd = d.copy(); fwd[L:] = A @ f
    db = d[::-1]
    Ab = np.stack([db[i:n - L + i] for i in range(L)], axis=1)
    fb = np.linalg.solve(Ab.conj().T @ Ab + mu * np.trace(R).real / L * np.eye(L) + 1e-12 * np.eye(L), Ab.conj().T @ db[L:])
    bwd = db.copy(); bwd[L:] = Ab @ fb
    bwd = bwd[::-1]
    out = 0.5 * (fwd + bwd)
    out[:L] = bwd[:L]; out[-L:] = fwd[-L:]
    return out


def fx_decon(x: np.ndarray, dt_s: float, L: int = 4, mu: float = 0.01, win: int = 40,
             fmax_frac: float = 0.9) -> np.ndarray:
    T, X = x.shape
    out = np.zeros_like(x, np.float64)
    wsum = np.zeros(X)
    step = win // 2
    starts = list(range(0, max(1, X - win + 1), step))
    if starts[-1] + win < X:
        starts.append(X - win)
    taper = np.hanning(min(win, X) + 2)[1:-1]
    for s in starts:
        seg = x[:, s:s + win]
        Fs = np.fft.rfft(seg, axis=0)
        kmax = int(fmax_frac * Fs.shape[0])
        for k in range(1, kmax):
            Fs[k] = _ar_predict(Fs[k], L, mu)
        Fs[kmax:] = 0
        rec = np.fft.irfft(Fs, n=T, axis=0)
        w = taper[: seg.shape[1]]
        out[:, s:s + seg.shape[1]] += rec * w
        wsum[s:s + seg.shape[1]] += w
    return (out / np.maximum(wsum, 1e-12)).astype(np.float32)


def linear_interp(y: np.ndarray, mask: np.ndarray) -> np.ndarray:
    keep = mask[0] > 0.5
    xs = np.arange(y.shape[1])
    if keep.sum() < 2:
        return y.copy()
    out = np.empty_like(y)
    for t in range(y.shape[0]):
        out[t] = np.interp(xs, xs[keep], y[t, keep])
    return out


def pocs(y: np.ndarray, mask: np.ndarray, n_iter: int = 100, p_max: float = 0.99, p_min: float = 0.01) -> np.ndarray:
    x = y.copy()
    F0 = np.abs(np.fft.fft2(y))
    tmax, tmin = np.quantile(F0, p_max), np.quantile(F0, p_min)
    for k in range(n_iter):
        thr = tmax * (tmin / tmax) ** (k / max(1, n_iter - 1))
        F = np.fft.fft2(x)
        F[np.abs(F) < thr] = 0
        xr = np.real(np.fft.ifft2(F))
        x = mask * y + (1 - mask) * xr
    return x.astype(np.float32)


def wiener(y: np.ndarray, kernel_1d: np.ndarray, nsr: float = 0.01) -> np.ndarray:
    T, X = y.shape
    k = np.asarray(kernel_1d, np.float64); k = k / k.sum()
    psf = np.zeros(T)
    for i in range(len(k)):
        psf[(i - len(k) // 2) % T] = k[i]
    K = np.fft.fft(psf)[:, None]
    Y = np.fft.fft(y, axis=0)
    return np.real(np.fft.ifft(np.conj(K) * Y / (np.abs(K) ** 2 + nsr), axis=0)).astype(np.float32)


def run_baseline(task: Dict, observed: np.ndarray, mask: np.ndarray, dt_s: float) -> Dict[str, np.ndarray]:
    """Return {method_name: output} for the baselines relevant to the task."""
    if task["type"] == "denoise":
        return {"bandpass": bandpass(observed, dt_s), "fx_decon": fx_decon(observed, dt_s)}
    if task["type"] == "missing_traces":
        return {"linear_interp": linear_interp(observed, mask), "pocs": pocs(observed, mask)}
    if task["type"] == "vertical_blur":
        return {"wiener": wiener(observed, np.asarray(task["kernel"]))}
    raise ValueError(task["type"])
