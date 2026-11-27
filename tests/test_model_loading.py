import torch


def test_seismic_unet_forward_shapes():
    from src.models.unet_factory import build_seismic_unet, count_params
    m = build_seismic_unet(dict(image_size=64, in_channels=1, num_channels=32, num_res_blocks=1,
                                attention_resolutions="8", channel_mult="1,2,2", num_head_channels=32))
    y = m(torch.randn(2, 1, 64, 64), torch.tensor([0, 999]))
    assert y.shape == (2, 1, 64, 64) and count_params(m) > 0


def test_learn_sigma_doubles_channels():
    from src.models.unet_factory import build_seismic_unet
    m = build_seismic_unet(dict(image_size=64, in_channels=1, num_channels=32, num_res_blocks=1,
                                attention_resolutions="8", channel_mult="1,2,2", num_head_channels=32, learn_sigma=True))
    assert m(torch.randn(1, 1, 64, 64), torch.tensor([5])).shape[1] == 2


def test_default_configs_build():
    from src.models.unet_factory import build_seismic_unet, count_params
    from src.utils.config import load_config
    for p in ["quick_experiment", "full_experiment"]:
        m = build_seismic_unet(load_config(p)["model"])
        assert count_params(m) > 1e6


def test_pretrained_architecture_matches_official_constructor():
    """Our pretrained builder = official create_model with the official create_argparser defaults."""
    from src.models.unet_factory import build_pretrained_unet
    from src.utils.misc import add_original_to_path
    add_original_to_path()
    from guided_diffusion.script_util import args_to_dict, create_model_and_diffusion, model_and_diffusion_defaults
    from utils import utils_model
    args = utils_model.create_argparser(dict(model_path="", num_channels=128, num_res_blocks=1,
                                             attention_resolutions="16")).parse_args([])
    official, _ = create_model_and_diffusion(**args_to_dict(args, model_and_diffusion_defaults().keys()))
    ours = build_pretrained_unet(dict(num_channels=128, num_res_blocks=1, attention_resolutions="16",
                                      image_size=256, learn_sigma=True))
    so, su = official.state_dict(), ours.state_dict()
    assert so.keys() == su.keys() and all(so[k].shape == su[k].shape for k in so)


def test_seismic_checkpoint_roundtrip(tmp_path):
    from src.models.unet_factory import build_seismic_unet, load_seismic
    cfg = dict(image_size=64, in_channels=1, num_channels=32, num_res_blocks=1, attention_resolutions="8",
               channel_mult="1,2,2", num_head_channels=32)
    m = build_seismic_unet(cfg)
    torch.save({"ema": m.state_dict(), "model": m.state_dict(), "model_cfg": cfg, "step": 7}, tmp_path / "c.pt")
    m2, info = load_seismic(tmp_path / "c.pt", "cpu")
    x, t = torch.randn(1, 1, 64, 64), torch.tensor([3])
    m.eval()
    assert torch.allclose(m(x, t), m2(x, t)) and info["step"] == 7
