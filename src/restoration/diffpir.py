"""DiffPIR sampler (Zhu et al., CVPRW 2023, Algorithm 1) for arbitrary operators.

This is a line-by-line port of the `generate_mode == 'DiffPIR'`,
`model_output_type == 'pred_xstart'`, `sub_1_analytic == True` branch of the
official `original_diffpir/main_ddpir.py` (commit 2a98981), with the image-
specific data step replaced by `op.data_step` so that seismic operators can be
plugged in. Variable names follow the official code.

  for i, t_i in enumerate(seq):                                   (t_i from T-1 down to 1)
      x0      = D_theta(x_t, t_i)          prior step: diffusion model used as a Gaussian denoiser
      x0_hat  = argmin ||y-Hx||^2 + rho_t ||x-x0||^2               data (proximal) step
      x0      = x0 + guidance_scale (x0_hat - x0)
      eps_hat = (x_t - sqrt(ab_t) x0) / sqrt(1-ab_t)                effective noise
      x_{t-1} = sqrt(ab_{t-1}) x0 + sqrt(1-zeta) * (sqrt(1-ab_{t-1}-eta_sigma^2) eps_hat + eta_sigma z)
                + sqrt(zeta) sqrt(1-ab_{t-1}) z'      (eta = 0 -> exactly Algorithm 1 of the paper)
  with rho_t = lambda * sigma_n^2 / sigma_bar_t^2,  sigma_bar_t = sqrt(1-ab_t)/sqrt(ab_t).

sigma_n convention: the official code expresses the observation noise level on
the [0, 1] image scale while sampling on [-1, 1]. Our seismic data already live
on [-1, 1], so sigma_n(official) = sigma_seismic / 2 (see documentation/mathematics_guide.md).
"""
from __future__ import annotations

import time
from typing import Callable, Dict, Optional

import numpy as np
import torch

from ..degradation.operators import Operator
from ..diffusion.schedule import Schedule


def make_denoiser(model: torch.nn.Module, sched: Schedule, learn_sigma: bool, in_channels: int,
                  data_channels: int = 1) -> Callable[[torch.Tensor, int], torch.Tensor]:
    """Returns D(x_t, t) -> x0 estimate clipped to [-1, 1] (= guided_diffusion p_sample 'pred_xstart'
    with clip_denoised=True). Grayscale seismic is replicated to 3 channels for natural-image models
    and the 3 output channels are averaged back (zero-shot transfer)."""
    @torch.no_grad()
    def D(x: torch.Tensor, t: int) -> torch.Tensor:
        xin = x.repeat(1, in_channels, 1, 1) if (in_channels != data_channels) else x
        tt = torch.full((x.shape[0],), int(t), device=x.device, dtype=torch.long)
        out = model(xin, tt)
        eps = out[:, :in_channels] if learn_sigma else out
        x0 = sched.predict_x0(xin, t, eps).clamp(-1, 1)
        if in_channels != data_channels:
            x0 = x0.mean(dim=1, keepdim=True)
        return x0
    return D


@torch.no_grad()
def diffpir_restore(D: Callable, y: torch.Tensor, op: Operator, sigma_seismic: float, sched: Schedule,
                    iter_num: int = 100, skip_type: str = "quad", lambda_: float = 1.0, zeta: float = 0.3,
                    eta: float = 0.0, guidance_scale: float = 1.0, init: Optional[torch.Tensor] = None,
                    final_output: str = "official", generator: Optional[torch.Generator] = None,
                    record_every: int = 0) -> Dict:
    """y: observation (B,1,T,X) in [-1,1]. Returns dict(x=restored, nfe, seconds, trajectory)."""
    T = sched.T
    sigma = max(0.001, sigma_seismic / 2.0)               # official: sigma = max(0.001, noise_level_img)
    sigma_ks = sched.sqrt_1mab / sched.sqrt_ab              # model_out_type == 'pred_xstart'
    rhos = lambda_ * sigma ** 2 / sigma_ks ** 2
    sigmas = torch.flip(sched.sigma_bar, dims=[0])          # sigmas[i] = reduced_alpha_cumprod[T-1-i]

    def randn_like(a):
        return torch.randn(a.shape, generator=generator, device=a.device, dtype=a.dtype)

    t_start = T - 1                                         # noise_init_img: max
    x = init if init is not None else y
    x = sched.sqrt_ab[t_start] * x + sched.sqrt_1mab[t_start] * randn_like(x)
    seq = sched.sampling_sequence(iter_num, skip_type)
    traj, nfe, t0 = [], 0, time.time()
    x0 = x
    for i in range(len(seq)):
        curr_sigma = float(sigmas[seq[i]])
        t_i = sched.nearest_t(curr_sigma)
        if t_i > t_start:
            continue
        x0 = D(x, t_i)                                       # step 1: prior (reverse diffusion) step
        nfe += 1
        if seq[i] != seq[-1]:
            x0_p = op.data_step(x0, y, float(rhos[t_i]))     # step 2: closed-form data step
            x0 = x0 + guidance_scale * (x0_p - x0)
            t_im1 = sched.nearest_t(float(sigmas[seq[i + 1]]))
            eps = (x - sched.sqrt_ab[t_i] * x0) / sched.sqrt_1mab[t_i]
            eta_sigma = eta * sched.sqrt_1mab[t_im1] / sched.sqrt_1mab[t_i] * torch.sqrt(sched.betas[t_i])
            x = sched.sqrt_ab[t_im1] * x0 + np.sqrt(1 - zeta) * (
                torch.sqrt(sched.sqrt_1mab[t_im1] ** 2 - eta_sigma ** 2) * eps + eta_sigma * randn_like(x)
            ) + np.sqrt(zeta) * sched.sqrt_1mab[t_im1] * randn_like(x)
        if record_every and (i % record_every == 0 or i == len(seq) - 1):
            traj.append(x0[:1].detach().cpu().numpy())
        if not torch.isfinite(x).all():
            raise FloatingPointError(f"Non-finite values in DiffPIR iteration {i} (t={t_i})")
    # Official code returns x (= x_t at the last, nearly clean, timestep t=1), not x0.
    # Seismic default ("x0"): the last x0 estimate followed by one final data step at the last
    # timestep's rho, so the output stays consistent with the observation (e.g. observed traces
    # are re-imposed when the data are noise-free).
    if final_output == "official":
        out = x
    else:
        out = op.data_step(x0, y, float(rhos[sched.nearest_t(float(sigmas[seq[-1]]))]))
    return {"x": out.clamp(-1, 1), "x0_last": x0, "nfe": nfe, "seconds": time.time() - t0,
            "trajectory": traj, "rho_first": float(rhos[T - 1]), "rho_last": float(rhos[1])}
