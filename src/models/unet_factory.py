"""Build the denoising U-Net with the OFFICIAL code (original_diffpir/guided_diffusion).

DiffPIR does not define a new network: it plugs the pretrained OpenAI
guided-diffusion UNetModel (Dhariwal & Nichol 2021) into its sampler. We use
exactly that class for (a) the original pretrained 3-channel natural-image
models and (b) our 1-channel seismic prior trained from scratch.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import torch

from ..utils.misc import add_original_to_path

add_original_to_path()
from guided_diffusion.script_util import create_model  # noqa: E402  (official code)
from guided_diffusion.unet import UNetModel  # noqa: E402,F401


def build_seismic_unet(model_cfg: Dict) -> torch.nn.Module:
    """Single-channel UNetModel built exactly like guided_diffusion.script_util.create_model
    (same channel_mult defaults and attention down-sampling rule) except `in_channels`,
    which create_model hard-codes to 3."""
    size = int(model_cfg["image_size"])
    cm = model_cfg.get("channel_mult", "")
    if cm == "":
        cm = {512: (0.5, 1, 1, 2, 2, 4, 4), 256: (1, 1, 2, 2, 4, 4), 128: (1, 1, 2, 3, 4), 64: (1, 2, 3, 4)}[size]
    else:
        cm = tuple(int(c) for c in str(cm).split(","))
    attention_ds = tuple(size // int(r) for r in str(model_cfg["attention_resolutions"]).split(","))
    c = int(model_cfg.get("in_channels", 1))
    return UNetModel(
        image_size=size, in_channels=c, model_channels=model_cfg["num_channels"],
        out_channels=c * (2 if model_cfg.get("learn_sigma", False) else 1),
        num_res_blocks=model_cfg["num_res_blocks"], attention_resolutions=attention_ds,
        dropout=model_cfg.get("dropout", 0.0), channel_mult=cm, num_classes=None, use_checkpoint=False,
        use_fp16=model_cfg.get("use_fp16", False), num_heads=model_cfg.get("num_heads", 4),
        num_head_channels=model_cfg.get("num_head_channels", 64), num_heads_upsample=-1,
        use_scale_shift_norm=model_cfg.get("use_scale_shift_norm", True),
        resblock_updown=model_cfg.get("resblock_updown", True), use_new_attention_order=False)


def build_pretrained_unet(arch: Dict) -> torch.nn.Module:
    """3-channel natural-image model with the configuration used in the official scripts."""
    return create_model(image_size=arch["image_size"], num_channels=arch["num_channels"],
                        num_res_blocks=arch["num_res_blocks"], channel_mult="", learn_sigma=arch["learn_sigma"],
                        class_cond=False, use_checkpoint=False, attention_resolutions=arch["attention_resolutions"],
                        num_heads=4, num_head_channels=64, num_heads_upsample=-1, use_scale_shift_norm=True,
                        dropout=0.1, resblock_updown=True, use_fp16=False, use_new_attention_order=False)


def load_pretrained(cfg: Dict, name: str, device) -> Tuple[torch.nn.Module, Dict]:
    from ..utils.config import path
    spec = cfg["checkpoints"]["pretrained"][name]
    f = path(cfg, "checkpoints") / "pretrained" / spec["file"]
    if not f.exists():
        raise FileNotFoundError(f"Pretrained checkpoint missing: {f}. Run: python scripts/download_checkpoints.py")
    model = build_pretrained_unet(spec["architecture"])
    state = torch.load(f, map_location="cpu")
    model.load_state_dict(state, strict=True)  # raises on architecture mismatch
    model.eval().requires_grad_(False).to(device)
    return model, {"file": str(f), "architecture": spec["architecture"], "learn_sigma": spec["architecture"]["learn_sigma"],
                   "in_channels": 3}


def load_seismic(ckpt_path: Path, device, use_ema: bool = True) -> Tuple[torch.nn.Module, Dict]:
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    model_cfg = ck["model_cfg"]
    model = build_seismic_unet(model_cfg)
    key = "ema" if (use_ema and ck.get("ema") is not None) else "model"
    model.load_state_dict(ck[key])
    model.eval().requires_grad_(False).to(device)
    return model, {"file": str(ckpt_path), "weights": key, "step": ck.get("step"), "model_cfg": model_cfg,
                   "learn_sigma": model_cfg.get("learn_sigma", False), "in_channels": model_cfg.get("in_channels", 1)}


def count_params(model: torch.nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
