"""Train the single-channel seismic diffusion prior (DDPM, epsilon-prediction, L_simple).

Objective (Ho et al. 2020, eq. 14; guided-diffusion LossType.MSE without learned sigma):
    t ~ U{0..T-1},  eps ~ N(0, I),  x_t = sqrt(ab_t) x_0 + sqrt(1-ab_t) eps
    L = || eps - eps_theta(x_t, t) ||^2

Robustness for a 24 h Slurm limit:
  * training_state/latest.pt holds model + EMA + optimiser + scaler + RNG + step -> exact resume
  * clean stop when the time budget is reached or Slurm sends SIGUSR1/SIGTERM; exit code 3
    tells the Slurm script to resubmit itself (slurm_jobs/08_seismic_training.sh)
  * NaN/Inf losses are skipped; too many in a row aborts with a clear message
"""
from __future__ import annotations

import copy
import csv
import math
import os
import signal
import time
from typing import Dict

import numpy as np
import torch
from torch.utils.data import DataLoader

from ..datasets.seismic_dataset import SeismicPatchDataset, resolve_datasets
from ..diffusion.schedule import Schedule
from ..models.unet_factory import build_seismic_unet, count_params
from ..utils.config import path, profile_dir
from ..utils.misc import environment_info, get_logger, save_json, seed_everything

EXIT_NEEDS_RESUME = 3
_STOP = {"flag": False, "why": ""}


def _handler(signum, _frame):
    _STOP["flag"] = True
    _STOP["why"] = f"signal {signum}"


class EMA:
    def __init__(self, model, decay):
        self.decay = decay
        self.shadow = copy.deepcopy(model).eval().requires_grad_(False)

    @torch.no_grad()
    def update(self, model, step):
        d = min(self.decay, (1 + step) / (10 + step))     # warm-up of the EMA decay
        for e, p in zip(self.shadow.parameters(), model.parameters()):
            e.mul_(d).add_(p.detach(), alpha=1 - d)
        for e, b in zip(self.shadow.buffers(), model.buffers()):
            e.copy_(b)


def _worker_init(_worker_id):
    """DataLoader workers must not inherit the trainer's stop handlers (they would ignore the
    SIGTERM used to shut them down). Only the main process reacts to USR1/TERM."""
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGUSR1, signal.SIG_IGN)


def _lr(step, base, warmup):
    return base * min(1.0, (step + 1) / max(1, warmup))


def _rng_state():
    st = {"torch": torch.get_rng_state(), "numpy": np.random.get_state()}
    if torch.cuda.is_available():
        st["cuda"] = torch.cuda.get_rng_state_all()
    return st


def _set_rng(st):
    torch.set_rng_state(st["torch"])
    np.random.set_state(st["numpy"])
    if torch.cuda.is_available() and "cuda" in st:
        torch.cuda.set_rng_state_all(st["cuda"])


@torch.no_grad()
def validate(model, sched, loader, device, n_batches, amp_dtype) -> Dict[str, float]:
    """Deterministic validation: fixed noise and a fixed grid of timesteps."""
    model.eval()
    g = torch.Generator(device="cpu").manual_seed(1234)
    losses, psnrs = [], []
    for b, x0 in enumerate(loader):
        if b >= n_batches:
            break
        x0 = x0.to(device)
        n = x0.shape[0]
        t = torch.linspace(0, sched.T - 1, n).long().to(device)
        noise = torch.randn(x0.shape, generator=g).to(device)
        xt = sched.q_sample(x0, t, noise)
        with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=amp_dtype is not None):
            eps = model(xt, t)
        eps = eps.float()[:, : x0.shape[1]]
        losses.append(torch.mean((eps - noise) ** 2).item())
        # x0 prediction quality at the mid-noise timesteps (diagnostic only)
        ab = sched.alphas_cumprod[t].view(-1, 1, 1, 1)
        x0p = ((xt - (1 - ab).sqrt() * eps) / ab.sqrt()).clamp(-1, 1)
        sel = (t > 100) & (t < 400)
        if sel.any():
            m = torch.mean((x0p[sel] - x0[sel]) ** 2).item()
            psnrs.append(10 * math.log10(4.0 / max(m, 1e-12)))
    model.train()
    return {"val_loss": float(np.mean(losses)) if losses else float("nan"),
            "val_x0_psnr_t100_400": float(np.mean(psnrs)) if psnrs else float("nan")}


def train(cfg: Dict) -> int:
    tcfg, mcfg = cfg["training"], cfg["model"]
    prof = cfg["profile"]
    _STOP["flag"], _STOP["why"] = False, ""
    seed_everything(cfg["project"]["seed"])
    log_dir = profile_dir(cfg, "logs")
    logger = get_logger("train", log_dir / "train.log")
    state_dir = path(cfg, "checkpoints") / "training_state" / prof
    out_dir = path(cfg, "checkpoints") / "seismic" / prof
    state_dir.mkdir(parents=True, exist_ok=True); out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cpu":
        logger.warning("CUDA not available - training on CPU (fine for the smoke test only).")
    amp = tcfg.get("amp", "none")
    amp_dtype = None if (device.type == "cpu" or amp == "none") else (torch.bfloat16 if amp == "bf16" else torch.float16)

    keys = resolve_datasets(cfg, logger.info)
    if mcfg["image_size"] != cfg["data"]["patch_size"]:
        raise ValueError("model.image_size must equal data.patch_size")
    ds_tr = SeismicPatchDataset(cfg, keys, "train", augment=True, seed=cfg["project"]["seed"])
    ds_va = SeismicPatchDataset(cfg, keys, "val", augment=False, seed=cfg["project"]["seed"] + 1)
    if len(ds_tr) == 0 or len(ds_va) == 0:
        raise RuntimeError(f"Empty split: train={ds_tr.counts} val={ds_va.counts}. Reduce data.patch_size?")
    logger.info(f"datasets={keys} train patches={ds_tr.counts} val patches={ds_va.counts}")
    nw = int(tcfg.get("num_workers", 4))
    if os.environ.get("SLURM_CPUS_PER_TASK"):
        nw = min(nw, max(0, int(os.environ["SLURM_CPUS_PER_TASK"]) - 1))
    dl_tr = DataLoader(ds_tr, batch_size=tcfg["batch_size"], shuffle=True, drop_last=True, num_workers=nw,
                       pin_memory=device.type == "cuda", persistent_workers=nw > 0,
                       worker_init_fn=_worker_init)
    dl_va = DataLoader(ds_va, batch_size=tcfg["batch_size"], shuffle=False, num_workers=0)
    if len(dl_tr) == 0:
        raise RuntimeError("Fewer training patches than one batch; lower training.batch_size")

    model = build_seismic_unet(mcfg).to(device)
    ema = EMA(model, tcfg["ema_decay"])
    opt = torch.optim.AdamW(model.parameters(), lr=tcfg["lr"], weight_decay=tcfg.get("weight_decay", 0.0))
    try:
        scaler = torch.amp.GradScaler("cuda", enabled=(amp_dtype == torch.float16))
    except (AttributeError, TypeError):  # older torch
        scaler = torch.cuda.amp.GradScaler(enabled=(amp_dtype == torch.float16))
    sched = Schedule(cfg["diffusion"]["num_train_timesteps"], cfg["diffusion"]["beta_start"],
                     cfg["diffusion"]["beta_end"], device)
    step, best_val, nan_streak = 0, float("inf"), 0
    latest = state_dir / "latest.pt"
    if tcfg.get("resume", "auto") in ("auto", True) and latest.exists():
        ck = torch.load(latest, map_location="cpu", weights_only=False)
        if ck["model_cfg"] != mcfg:
            raise RuntimeError(f"Checkpoint {latest} was trained with a different model config.\n"
                               f"saved={ck['model_cfg']}\nnow  ={mcfg}\nUse the original profile, or move the "
                               f"folder {state_dir} away to start fresh.")
        model.load_state_dict(ck["model"]); ema.shadow.load_state_dict(ck["ema"])
        opt.load_state_dict(ck["opt"]); scaler.load_state_dict(ck["scaler"])
        step, best_val = ck["step"], ck.get("best_val", float("inf"))
        _set_rng(ck["rng"])
        logger.info(f"RESUMED from {latest} at step {step} (best val {best_val:.5f})")
    else:
        logger.info("Starting fresh training run")
    logger.info(f"model params: {count_params(model) / 1e6:.2f} M | device {device} | amp {amp_dtype}")
    save_json({"env": environment_info(), "model_cfg": mcfg, "training_cfg": tcfg, "datasets": keys,
               "patch_counts": {"train": ds_tr.counts, "val": ds_va.counts}}, log_dir / "train_run_info.json")

    def save(kind="latest"):
        ck = {"model": model.state_dict(), "ema": ema.shadow.state_dict(), "opt": opt.state_dict(),
              "scaler": scaler.state_dict(), "step": step, "best_val": best_val, "rng": _rng_state(),
              "model_cfg": mcfg, "diffusion_cfg": cfg["diffusion"], "datasets": keys, "profile": prof}
        tmp = state_dir / "latest.tmp"
        torch.save(ck, tmp); os.replace(tmp, latest)
        light = {"ema": ck["ema"], "model": ck["model"], "model_cfg": mcfg, "diffusion_cfg": cfg["diffusion"],
                 "step": step, "datasets": keys, "best_val": best_val}
        torch.save(light, out_dir / "ema_last.pt")
        if kind == "rolling":
            torch.save(light, state_dir / f"step_{step:07d}.pt")
            olds = sorted(state_dir.glob("step_*.pt"))
            for o in olds[: -int(cfg["storage"]["keep_last_checkpoints"])]:
                o.unlink()
        return light

    signal.signal(signal.SIGUSR1, _handler)
    signal.signal(signal.SIGTERM, _handler)
    t_start, budget = time.time(), float(tcfg["time_budget_hours"]) * 3600
    tl_path, vl_path = log_dir / "train_log.csv", log_dir / "val_log.csv"
    new_tl, new_vl = not tl_path.exists(), not vl_path.exists()
    tl, vl = open(tl_path, "a", newline=""), open(vl_path, "a", newline="")
    tw, vw = csv.writer(tl), csv.writer(vl)
    if new_tl:
        tw.writerow(["step", "loss", "lr", "seconds", "gpu_mem_gb", "samples_per_s"])
    if new_vl:
        vw.writerow(["step", "val_loss", "val_x0_psnr_t100_400"])
    model.train()
    accum = int(tcfg.get("grad_accum", 1))
    run_loss, t_log, exit_code = [], time.time(), 0
    while step < tcfg["max_steps"]:
        for x0 in dl_tr:
            x0 = x0.to(device, non_blocking=True)
            t = torch.randint(0, sched.T, (x0.shape[0],), device=device)
            noise = torch.randn_like(x0)
            xt = sched.q_sample(x0, t, noise)
            with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=amp_dtype is not None):
                pred = model(xt, t)
            loss = torch.mean((pred.float()[:, : x0.shape[1]] - noise) ** 2) / accum
            if not torch.isfinite(loss):
                nan_streak += 1
                opt.zero_grad(set_to_none=True)
                logger.warning(f"non-finite loss at step {step} (streak {nan_streak}); batch skipped")
                if nan_streak > 20:
                    raise FloatingPointError("Loss was NaN/Inf for >20 consecutive batches. Lower training.lr, "
                                             "set training.amp=none, and resume (TROUBLESHOOTING.md: 'NaN training loss').")
                continue
            nan_streak = 0
            scaler.scale(loss).backward()
            if (step + 1) % accum == 0:
                for g_ in opt.param_groups:
                    g_["lr"] = _lr(step, tcfg["lr"], tcfg["warmup_steps"])
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), tcfg["grad_clip"])
                scaler.step(opt); scaler.update(); opt.zero_grad(set_to_none=True)
                ema.update(model, step)
            step += 1
            run_loss.append(loss.item() * accum)
            if step % tcfg["log_every"] == 0:
                dt_ = time.time() - t_log
                mem = torch.cuda.max_memory_allocated() / 1024 ** 3 if device.type == "cuda" else 0.0
                sps = tcfg["log_every"] * tcfg["batch_size"] / max(dt_, 1e-9)
                tw.writerow([step, np.mean(run_loss), opt.param_groups[0]["lr"], round(time.time() - t_start, 1),
                             round(mem, 2), round(sps, 1)]); tl.flush()
                logger.info(f"step {step:7d} | loss {np.mean(run_loss):.5f} | lr {opt.param_groups[0]['lr']:.2e} | "
                            f"{sps:.0f} samples/s | gpu {mem:.1f} GB")
                run_loss, t_log = [], time.time()
            if step % tcfg["val_every"] == 0 or step == tcfg["max_steps"]:
                v = validate(ema.shadow, sched, dl_va, device, tcfg["val_batches"], amp_dtype)
                vw.writerow([step, v["val_loss"], v["val_x0_psnr_t100_400"]]); vl.flush()
                logger.info(f"VALIDATION step {step}: {v}")
                if v["val_loss"] < best_val:
                    best_val = v["val_loss"]
                    light = save("latest")
                    torch.save(light, out_dir / "ema_best.pt")
                    logger.info(f"new best EMA checkpoint -> {out_dir / 'ema_best.pt'}")
            if step % tcfg["ckpt_every"] == 0:
                save("rolling")
            if time.time() - t_start > budget:
                _STOP["flag"], _STOP["why"] = True, "time budget reached"
            if _STOP["flag"] or step >= tcfg["max_steps"]:
                break
        if _STOP["flag"]:
            save("latest")
            logger.info(f"Stopping early ({_STOP['why']}) at step {step}; state saved. Exit code {EXIT_NEEDS_RESUME} "
                        f"= resume needed.")
            exit_code = EXIT_NEEDS_RESUME
            break
    if exit_code == 0:
        save("latest")
        if not (out_dir / "ema_best.pt").exists():
            torch.save(torch.load(out_dir / "ema_last.pt", weights_only=False), out_dir / "ema_best.pt")
        logger.info(f"Training finished at step {step}. Best val loss {best_val:.5f}")
    tl.close(); vl.close()
    save_json({"step": step, "max_steps": tcfg["max_steps"], "best_val_loss": best_val,
               "finished": exit_code == 0, "elapsed_this_job_s": round(time.time() - t_start, 1)},
              log_dir / "train_status.json")
    return exit_code
