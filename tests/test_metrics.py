import numpy as np
import pytest


def test_psnr_known_value():
    from src.metrics.metrics import psnr
    ref = np.zeros((10, 10)); est = np.full((10, 10), 0.2)       # MSE 0.04, R=2 -> 10log10(4/0.04)=20 dB
    assert psnr(ref, est, 2.0) == pytest.approx(20.0)


def test_snr_known_value():
    from src.metrics.metrics import snr
    ref = np.ones((10, 10)); est = ref + 0.1                       # 10 log10(100 / 1) = 20 dB
    assert snr(ref, est) == pytest.approx(20.0)


def test_rmse_mae_relerr_and_improvement():
    from src.metrics.metrics import reference_metrics
    ref = np.ones((8, 8)); est = ref + 0.5; obs = ref + 1.0
    m = reference_metrics(ref, est, obs)
    assert m["rmse"] == pytest.approx(0.5) and m["mae"] == pytest.approx(0.5)
    assert m["rel_error"] == pytest.approx(0.5)
    assert m["snr_improvement"] == pytest.approx(20 * np.log10(2))


def test_ssim_identity_and_region():
    from src.metrics.metrics import reference_metrics, ssim
    a = np.random.default_rng(0).normal(size=(64, 64))
    assert ssim(a, a) == pytest.approx(1.0)
    region = np.zeros_like(a); region[:, :10] = 1
    m = reference_metrics(a, a + region, a, region=region)
    assert m["rmse"] == pytest.approx(1.0)


def test_field_metrics_detect_signal_leakage():
    from src.metrics.metrics import field_metrics
    rng = np.random.default_rng(0)
    sig = np.sin(np.linspace(0, 40, 256))[:, None] * np.ones((1, 64))
    obs = sig + 0.3 * rng.normal(size=sig.shape)
    good = field_metrics(obs, sig, 0.004)["residual_signal_correlation"]
    bad = field_metrics(obs, 0.5 * sig, 0.004)["residual_signal_correlation"]
    assert good < 0.1 < bad


def test_baselines_improve_known_cases():
    from src.baselines.classical import fx_decon, linear_interp, pocs
    from src.metrics.metrics import snr
    from src.preprocessing.builders import build_fixture
    clean = build_fixture(0)[0][0][:, :256]
    rng = np.random.default_rng(0)
    noisy = clean + 0.1 * rng.normal(size=clean.shape).astype(np.float32)
    assert snr(clean, fx_decon(noisy, 0.002)) > snr(clean, noisy) + 3
    keep = rng.random(clean.shape[1]) > 0.4              # random (not regular) decimation: POCS needs it
    mask = np.repeat(keep[None].astype(np.float32), clean.shape[0], 0)
    obs = clean * mask
    assert snr(clean, linear_interp(obs, mask)) > snr(clean, obs) + 10
    assert snr(clean, pocs(obs, mask, 50)) > snr(clean, obs) + 5
