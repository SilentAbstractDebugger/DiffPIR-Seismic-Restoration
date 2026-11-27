"""Seismic forward (degradation) operators H and their DiffPIR data sub-problem solvers.

All tensors are (B, C, T, X) in the normalised amplitude domain [-1, 1]:
rows = time samples, columns = traces.

DiffPIR data sub-problem (Algorithm 1 of the paper; "step 2" in the official code):
    x0_hat = argmin_x ||y - H(x)||^2 + rho_t ||x - x0||^2

  * Denoising (H = I, NEW for seismic):            x0_hat = (y + rho x0) / (1 + rho)
  * Missing traces (H = column mask M, = official inpainting formula applied to whole traces):
                                                    x0_hat = (M y + rho x0) / (M + rho)
  * Vertical (time) blur (H = circular convolution with a band-limiting wavelet, FFT closed form;
    = official utils_sisr.data_solution with sf = 1):
                                                    x0_hat = F^-1[(conj(K) Y + rho X0) / (|K|^2 + rho)]
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import torch
from scipy.signal import butter, sosfiltfilt


# ----------------------------------------------------------------- operators
class Operator:
    name = "identity"
    pointwise = True   # True -> exact under independent tile processing

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x

    def data_step(self, x0: torch.Tensor, y: torch.Tensor, rho: float) -> torch.Tensor:
        return (y + rho * x0) / (1.0 + rho)

    def crop(self, sl) -> "Operator":
        return self


class Denoise(Operator):
    name = "denoise"


class TraceMask(Operator):
    """Keeps observed traces (mask = 1) and zeros missing traces (mask = 0)."""
    name = "missing_traces"

    def __init__(self, mask: torch.Tensor):
        self.mask = mask  # (B or 1, 1, T, X) float {0,1}

    def forward(self, x):
        return self.mask * x

    def data_step(self, x0, y, rho):
        return (self.mask * y + rho * x0) / (self.mask + rho)


class VerticalBlur(Operator):
    """Circular convolution along time with a 1D kernel (e.g. a band-limited wavelet)."""
    name = "vertical_blur"
    pointwise = False

    def __init__(self, kernel_1d: np.ndarray, shape_tx, device="cpu"):
        k = np.asarray(kernel_1d, np.float32)
        k = k / k.sum()
        self.k = k
        T, X = shape_tx
        psf = np.zeros((T, X), np.float32)
        n = len(k)
        for i in range(n):           # centre the kernel at (0,0) for circular convolution (p2o)
            psf[(i - n // 2) % T, 0] = k[i]
        self.K = torch.fft.fft2(torch.from_numpy(psf).to(device))

    def forward(self, x):
        return torch.real(torch.fft.ifft2(torch.fft.fft2(x) * self.K))

    def data_step(self, x0, y, rho):
        num = torch.conj(self.K) * torch.fft.fft2(y) + rho * torch.fft.fft2(x0)
        return torch.real(torch.fft.ifft2(num / (torch.abs(self.K) ** 2 + rho)))


# --------------------------------------------------------------- noise models
def gaussian_noise(shape, sigma: float, rng: np.random.Generator) -> np.ndarray:
    return (rng.standard_normal(shape) * sigma).astype(np.float32)


def bandlimited_noise(shape, sigma: float, dt_s: float, band_hz, rng: np.random.Generator) -> np.ndarray:
    """Coloured (band-limited along time) Gaussian noise - violates DiffPIR's white-noise assumption."""
    n = rng.standard_normal(shape)
    nyq = 0.5 / dt_s
    lo, hi = band_hz[0] / nyq, min(band_hz[1] / nyq, 0.99)
    sos = butter(4, [lo, hi], btype="band", output="sos")
    n = sosfiltfilt(sos, n, axis=0)
    n = n / (n.std() + 1e-12) * sigma
    return n.astype(np.float32)


def erratic_noise(shape, sigma: float, rng: np.random.Generator, trace_fraction: float = 0.03,
                  amplitude: float = 5.0) -> np.ndarray:
    """Non-Gaussian, trace-wise erratic bursts on top of weak Gaussian noise."""
    n = rng.standard_normal(shape) * sigma
    T, X = shape
    hit = rng.random(X) < trace_fraction
    n[:, hit] += rng.standard_normal((T, int(hit.sum()))) * sigma * amplitude
    return n.astype(np.float32)


def trace_mask(shape, mode: str, ratio: float, rng: np.random.Generator) -> np.ndarray:
    T, X = shape
    keep = np.ones(X, np.float32)
    if mode == "random":
        drop = rng.choice(X, int(round(ratio * X)), replace=False)
        keep[drop] = 0
    elif mode == "gap":
        w = int(round(ratio * X))
        a = (X - w) // 2
        keep[a:a + w] = 0
    else:
        raise ValueError(mode)
    return np.repeat(keep[None, :], T, axis=0)


def degrade(clean: np.ndarray, task: Dict, dt_s: float, seed: int) -> Dict:
    """Apply a configured task to a clean/reference section (T, X). Deterministic given `seed`."""
    rng = np.random.default_rng(seed)
    T, X = clean.shape
    sigma = float(task.get("sigma", 0.0))
    mask = np.ones_like(clean)
    if task["type"] == "denoise":
        kind = task.get("noise", "gaussian")
        if kind == "gaussian":
            noise = gaussian_noise(clean.shape, sigma, rng)
        elif kind == "bandlimited":
            noise = bandlimited_noise(clean.shape, sigma, dt_s, task.get("band_hz", [5, 60]), rng)
        elif kind == "erratic":
            noise = erratic_noise(clean.shape, sigma, rng)
        else:
            raise ValueError(kind)
        y = clean + noise
    elif task["type"] == "missing_traces":
        mask = trace_mask(clean.shape, task.get("mode", "random"), float(task["ratio"]), rng)
        noise = gaussian_noise(clean.shape, sigma, rng) if sigma > 0 else np.zeros_like(clean)
        y = (clean + noise) * mask
    elif task["type"] == "vertical_blur":
        from .operators import VerticalBlur  # noqa: F401 (same module, explicit for readers)
        k = np.asarray(task["kernel"], np.float32)
        op = VerticalBlur(k, clean.shape)
        y = op.forward(torch.from_numpy(clean)[None, None]).numpy()[0, 0]
        y = y + gaussian_noise(clean.shape, sigma, rng)
    else:
        raise ValueError(task["type"])
    return {"observed": y.astype(np.float32), "mask": mask.astype(np.float32), "sigma": sigma}


def build_operator(task: Dict, mask: Optional[np.ndarray], shape_tx, device) -> Operator:
    if task["type"] == "denoise":
        return Denoise()
    if task["type"] == "missing_traces":
        return TraceMask(torch.from_numpy(mask)[None, None].to(device))
    if task["type"] == "vertical_blur":
        return VerticalBlur(np.asarray(task["kernel"]), shape_tx, device)
    raise ValueError(task["type"])
