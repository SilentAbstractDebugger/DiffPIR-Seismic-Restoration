import numpy as np
import torch


def test_gaussian_noise_level_and_determinism():
    from src.degradation.operators import degrade
    clean = np.zeros((300, 300), np.float32)
    a = degrade(clean, {"type": "denoise", "noise": "gaussian", "sigma": 0.1}, 0.004, 5)
    b = degrade(clean, {"type": "denoise", "noise": "gaussian", "sigma": 0.1}, 0.004, 5)
    assert np.array_equal(a["observed"], b["observed"])
    assert abs(a["observed"].std() - 0.1) < 0.005


def test_bandlimited_noise_is_band_limited():
    from src.degradation.operators import bandlimited_noise
    n = bandlimited_noise((1024, 64), 0.1, 0.004, (10, 40), np.random.default_rng(0))
    f = np.fft.rfftfreq(1024, 0.004); a = np.abs(np.fft.rfft(n, axis=0)).mean(1)
    assert a[(f > 15) & (f < 35)].mean() > 10 * a[f > 80].mean()
    assert abs(n.std() - 0.1) < 1e-3


def test_trace_masks():
    from src.degradation.operators import trace_mask
    m = trace_mask((50, 100), "random", 0.3, np.random.default_rng(0))
    assert (m == m[0]).all() and int((m[0] == 0).sum()) == 30           # whole traces removed
    g = trace_mask((50, 100), "gap", 0.2, np.random.default_rng(0))
    z = np.where(g[0] == 0)[0]
    assert len(z) == 20 and (np.diff(z) == 1).all()


def test_missing_trace_observation_consistency():
    from src.degradation.operators import TraceMask
    rng = np.random.default_rng(0)
    y = torch.from_numpy(rng.normal(size=(1, 1, 32, 32)).astype(np.float32))
    mask = torch.from_numpy((rng.random((1, 1, 1, 32)) > 0.5).astype(np.float32)).expand(1, 1, 32, 32)
    y = y * mask
    x0 = torch.randn(1, 1, 32, 32)
    op = TraceMask(mask)
    out = op.data_step(x0, y, rho=1e-6)              # tiny rho: hard data consistency on observed traces
    assert torch.allclose(out * mask, y, atol=1e-4)
    assert torch.allclose(out * (1 - mask), x0 * (1 - mask), atol=1e-6)


def test_denoise_data_step_closed_form():
    from src.degradation.operators import Denoise
    y, x0 = torch.full((1, 1, 4, 4), 1.0), torch.full((1, 1, 4, 4), 0.0)
    assert torch.allclose(Denoise().data_step(x0, y, rho=1.0), torch.full_like(y, 0.5))


def test_vertical_blur_data_step_matches_official_fft_solver():
    """Our FFT data step == official utils_sisr.data_solution (sf=1) for the same kernel."""
    from src.degradation.operators import VerticalBlur
    from src.utils.misc import add_original_to_path
    add_original_to_path()
    from utils import utils_sisr as sr
    rng = np.random.default_rng(0)
    k = np.array([1, 4, 6, 4, 1], np.float32); k /= k.sum()
    T = X = 32
    op = VerticalBlur(k, (T, X))
    x = torch.from_numpy(rng.normal(size=(1, 1, T, X)).astype(np.float32))
    y = op.forward(x)
    x0 = torch.randn(1, 1, T, X)
    ours = op.data_step(x0, y, rho=0.3)
    k2 = torch.from_numpy(k[:, None])[None, None]          # (1,1,5,1) vertical kernel
    FB, FBC, F2B, FBFy = sr.pre_calculate(y, k2, 1)
    off = sr.data_solution(x0, FB, FBC, F2B, FBFy, torch.tensor(0.3), 1)
    assert torch.allclose(ours, off, atol=1e-4)
