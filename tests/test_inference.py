import numpy as np
import torch


def _oracle(clean):
    c = torch.from_numpy(clean)[None, None]
    return lambda x, t: c.expand_as(x)


def test_diffpir_with_oracle_prior_recovers_signal(fixture_section):
    """With a perfect prior the sampler must return (almost) the clean section -> the update rules are right."""
    from src.degradation.operators import Denoise, TraceMask, degrade
    from src.diffusion.schedule import Schedule
    from src.metrics.metrics import snr
    from src.restoration.diffpir import diffpir_restore
    clean = fixture_section[0][100:164, :64].copy()
    s = Schedule()
    for task in [{"type": "denoise", "sigma": 0.1}, {"type": "missing_traces", "mode": "random", "ratio": 0.5, "sigma": 0.0}]:
        d = degrade(clean, task, 0.002, 0)
        y = torch.from_numpy(d["observed"])[None, None]
        op = Denoise() if task["type"] == "denoise" else TraceMask(torch.from_numpy(d["mask"])[None, None])
        r = diffpir_restore(_oracle(clean), y, op, d["sigma"], s, iter_num=20, final_output="x0",
                            generator=torch.Generator().manual_seed(0))
        out0 = r["x"][0, 0].numpy()
        assert snr(clean, out0) > snr(clean, d["observed"]) + 10
        if task["type"] == "missing_traces":
            keep = d["mask"] > 0.5
            assert np.abs(out0[keep] - d["observed"][keep]).max() < 1e-3   # observed traces honoured
        assert r["nfe"] == 20
        r2 = diffpir_restore(_oracle(clean), y, op, d["sigma"], s, iter_num=20, final_output="official",
                             generator=torch.Generator().manual_seed(0))
        out = r2["x"][0, 0].numpy()
        assert snr(clean, out) > snr(clean, d["observed"])            # better than the observation
        if task["type"] == "missing_traces":                          # noise-free: data consistency on observed traces
            keep = d["mask"] > 0.5
            assert np.abs(out[keep] - d["observed"][keep]).mean() < 0.03


def test_tiled_restoration_shapes(fixture_section):
    from src.diffusion.schedule import Schedule
    from src.restoration.tiling import restore_section_diffpir
    clean = fixture_section[0][:100, :150].copy()
    rcfg = {"tile_size": 64, "tile_overlap": 16, "tile_batch": 8, "iter_num": 5, "skip_type": "quad",
            "lambda_": 1.0, "zeta": 0.3, "final_output": "x0"}
    D = lambda x, t: x.clamp(-1, 1) * 0                      # trivial prior; only checks plumbing
    r = restore_section_diffpir(D, clean, np.ones_like(clean), {"type": "denoise"}, 0.1, rcfg, Schedule(), "cpu")
    assert r["restored"].shape == clean.shape and np.isfinite(r["restored"]).all()


def test_zero_shot_channel_handling():
    from src.diffusion.schedule import Schedule
    from src.restoration.diffpir import make_denoiser

    class Fake(torch.nn.Module):
        def forward(self, x, t):
            assert x.shape[1] == 3
            return torch.zeros(x.shape[0], 6, *x.shape[2:])
    D = make_denoiser(Fake(), Schedule(), learn_sigma=True, in_channels=3, data_channels=1)
    out = D(torch.zeros(2, 1, 16, 16), 10)
    assert out.shape == (2, 1, 16, 16)


def test_select_test_windows_inside_test_split():
    from src.inference.runner import select_test_windows
    secs = np.random.default_rng(0).normal(size=(2, 300, 1000)).astype(np.float32)
    split = {"test": [[0, 800, 1000], [1, 800, 1000]]}
    w = select_test_windows(secs, split, 2, 128, 128)
    assert all(800 <= x["x0"] and x["x1"] <= 1000 and x["t1"] - x["t0"] == 128 for x in w)
