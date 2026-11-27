"""DDPM noise schedule and the quantities DiffPIR uses (same definitions as main_ddpir.py).

beta_t linear in [beta_start, beta_end] over T=1000 steps
alpha_bar_t = prod_{s<=t} (1 - beta_s)
x_t = sqrt(alpha_bar_t) x_0 + sqrt(1 - alpha_bar_t) eps                   (forward diffusion, DDPM eq. 4)
sigma_bar_t = sqrt(1 - alpha_bar_t) / sqrt(alpha_bar_t)                   ("reduced_alpha_cumprod": the
              noise level of x_t / sqrt(alpha_bar_t) seen as a noisy image of x_0)
"""
from __future__ import annotations

import numpy as np
import torch


class Schedule:
    def __init__(self, num_steps: int = 1000, beta_start: float = 1e-4, beta_end: float = 0.02, device="cpu"):
        self.T = num_steps
        # Same arithmetic as main_ddpir.py: float32 linspace, float32 cumulative product.
        betas = np.linspace(beta_start, beta_end, num_steps, dtype=np.float32)
        ab = np.cumprod(1.0 - betas, axis=0).astype(np.float32)
        self.betas = torch.tensor(betas, dtype=torch.float32, device=device)
        self.alphas = 1.0 - self.betas
        self.alphas_cumprod = torch.tensor(ab, dtype=torch.float32, device=device)
        self.sqrt_ab = self.alphas_cumprod.sqrt()
        self.sqrt_1mab = (1.0 - self.alphas_cumprod).sqrt()
        self.sigma_bar = self.sqrt_1mab / self.sqrt_ab

    def to(self, device):
        for k in ["betas", "alphas", "alphas_cumprod", "sqrt_ab", "sqrt_1mab", "sigma_bar"]:
            setattr(self, k, getattr(self, k).to(device))
        return self

    def q_sample(self, x0: torch.Tensor, t: torch.Tensor, noise: torch.Tensor) -> torch.Tensor:
        return self.sqrt_ab[t].view(-1, 1, 1, 1) * x0 + self.sqrt_1mab[t].view(-1, 1, 1, 1) * noise

    def predict_x0(self, xt: torch.Tensor, t: int, eps: torch.Tensor) -> torch.Tensor:
        return (xt - self.sqrt_1mab[t] * eps) / self.sqrt_ab[t]

    def nearest_t(self, sigma: float) -> int:
        """utils_model.find_nearest(reduced_alpha_cumprod, sigma) of the official code."""
        return int(torch.argmin(torch.abs(self.sigma_bar.cpu() - float(sigma))).item())

    def sampling_sequence(self, iter_num: int, skip_type: str = "quad"):
        """Identical to the official `seq` construction (main_ddpir.py)."""
        T = self.T
        if skip_type == "uniform":
            skip = T // iter_num
            seq = [i * skip for i in range(iter_num)]
            if skip > 1:
                seq.append(T - 1)
        elif skip_type == "quad":
            seq = np.sqrt(np.linspace(0, T ** 2, iter_num))
            seq = [int(s) for s in list(seq)]
            seq[-1] = seq[-1] - 1
        else:
            raise ValueError(skip_type)
        return seq
