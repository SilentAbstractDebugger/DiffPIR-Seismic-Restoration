import numpy as np
import torch


def test_schedule_matches_official_definitions():
    from src.diffusion.schedule import Schedule
    s = Schedule()
    betas = np.linspace(1e-4, 0.02, 1000, dtype=np.float32)
    ab = np.cumprod(1 - betas, axis=0)                     # float32, exactly as main_ddpir.py
    assert np.array_equal(s.alphas_cumprod.numpy(), ab)
    assert np.allclose(s.sigma_bar.numpy(), np.sqrt(1 - ab) / np.sqrt(ab), rtol=1e-5)


def test_quad_sequence_matches_official():
    from src.diffusion.schedule import Schedule
    seq = Schedule().sampling_sequence(100, "quad")
    ref = [int(v) for v in np.sqrt(np.linspace(0, 1000 ** 2, 100))]; ref[-1] -= 1
    assert seq == ref and len(seq) == 100


def test_q_sample_statistics():
    from src.diffusion.schedule import Schedule
    s = Schedule()
    x0 = torch.zeros(4000, 1, 1, 1)
    xt = s.q_sample(x0, torch.full((4000,), 999), torch.randn_like(x0))
    assert abs(float(xt.std()) - float(s.sqrt_1mab[999])) < 0.05


def test_denoiser_equals_official_p_sample_pred_xstart():
    """Our D(x,t) == guided_diffusion p_sample(...)['pred_xstart'] used by the official model_fn."""
    from src.diffusion.schedule import Schedule
    from src.models.unet_factory import build_seismic_unet
    from src.restoration.diffpir import make_denoiser
    from src.utils.misc import add_original_to_path
    add_original_to_path()
    from guided_diffusion.script_util import create_gaussian_diffusion
    from utils import utils_model
    torch.manual_seed(0)
    m = build_seismic_unet(dict(image_size=64, in_channels=1, num_channels=32, num_res_blocks=1,
                                attention_resolutions="8", channel_mult="1,2,2", num_head_channels=32,
                                learn_sigma=True)).eval()
    diff = create_gaussian_diffusion(steps=1000, learn_sigma=True, noise_schedule="linear", use_kl=False,
                                     predict_xstart=False, rescale_timesteps=False,
                                     rescale_learned_sigmas=False, timestep_respacing="")
    s = Schedule()
    ab = torch.from_numpy(np.cumprod(1 - np.linspace(1e-4, 0.02, 1000, dtype=np.float32)))
    D = make_denoiser(m, s, True, 1)
    x = torch.randn(2, 1, 64, 64)
    for t in (999, 400, 20):
        off = utils_model.model_fn(x, noise_level=float(s.sigma_bar[t]) * 255, model_diffusion=m, diffusion=diff,
                                   model_out_type="pred_xstart", alphas_cumprod=ab)
        assert torch.allclose(D(x, t), off, atol=1e-5)


def test_training_loss_backward():
    from src.diffusion.schedule import Schedule
    from src.models.unet_factory import build_seismic_unet
    m = build_seismic_unet(dict(image_size=64, in_channels=1, num_channels=32, num_res_blocks=1,
                                attention_resolutions="8", channel_mult="1,2,2", num_head_channels=32))
    s = Schedule()
    x0 = torch.rand(2, 1, 64, 64) * 2 - 1
    t = torch.randint(0, 1000, (2,)); n = torch.randn_like(x0)
    loss = torch.mean((m(s.q_sample(x0, t, n), t) - n) ** 2)
    loss.backward()
    assert torch.isfinite(loss) and any(p.grad is not None and p.grad.abs().sum() > 0 for p in m.parameters())
