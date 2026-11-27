"""Run restoration experiments on held-out TEST sections of every processed dataset.

For each dataset x task x test section:
    reference  = clean synthetic section (synthetic datasets), or the observed field
                 section itself (real datasets -> CONTROLLED corruption experiment; the
                 field data's own noise is part of the "reference")
    observed   = degrade(reference) with a deterministic seed
    methods    = degraded input | classical baselines | DiffPIR + seismic prior |
                 DiffPIR + original pretrained natural-image prior (zero-shot)
Field restoration (real datasets only): DiffPIR denoising of the RAW observed section,
evaluated only with no-reference diagnostics (no fabricated ground truth).

Outputs: results/<category>/<profile>/<dataset>/<task>/sec<k>/{arrays.npz, metrics.json}
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import torch

from ..baselines.classical import fx_decon, run_baseline
from ..datasets.seismic_dataset import load_sections, resolve_datasets
from ..degradation.operators import degrade
from ..diffusion.schedule import Schedule
from ..metrics.metrics import field_metrics, reference_metrics
from ..models.unet_factory import load_pretrained, load_seismic
from ..restoration.diffpir import make_denoiser
from ..restoration.tiling import restore_section_diffpir
from ..utils.config import ROOT, path
import os
from ..utils.misc import get_logger, save_json


def stable_seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def select_test_windows(secs: np.ndarray, split: Dict, n: int, width: int, samples: int) -> List[Dict]:
    """Deterministic test windows inside the TEST split. The time window with the highest
    RMS energy is chosen (avoids empty water columns); recorded for reproducibility."""
    blocks = split["test"]
    pick = [blocks[i] for i in np.unique(np.linspace(0, len(blocks) - 1, n).round().astype(int))][:n]
    out = []
    T = secs.shape[1]
    for s, c0, c1 in pick:
        w = min(width, c1 - c0)
        x0 = c0 + (c1 - c0 - w) // 2
        h = min(samples, T)
        cand = list(range(0, T - h + 1, max(1, h // 4))) or [0]
        energy = [float(np.sqrt(np.mean(np.asarray(secs[s, t:t + h, x0:x0 + w]) ** 2))) for t in cand]
        t0 = cand[int(np.argmax(energy))]
        out.append({"section": int(s), "t0": int(t0), "t1": int(t0 + h), "x0": int(x0), "x1": int(x0 + w)})
    return out


class Priors:
    """Lazily loads the seismic prior and the zero-shot natural-image prior."""
    def __init__(self, cfg: Dict, device, logger):
        self.cfg, self.device, self.log = cfg, device, logger
        self.sched = Schedule(cfg["diffusion"]["num_train_timesteps"], cfg["diffusion"]["beta_start"],
                              cfg["diffusion"]["beta_end"], device)
        self._seis = self._zs = None
        self.info: Dict = {}

    def seismic_ckpt(self) -> Optional[Path]:
        icfg = self.cfg.get("inference", {})
        prof = self.cfg["profile"]
        base = path(self.cfg, "checkpoints")
        cands = []
        if icfg.get("checkpoint"):
            c = Path(icfg["checkpoint"])
            c = c if c.is_absolute() else ROOT / c
            cands += [c.parent / prof / c.name, c]
        cands += [base / "seismic" / prof / "ema_best.pt", base / "seismic" / prof / "ema_last.pt"]
        return next((c for c in cands if c.exists()), None)

    def seismic(self):
        if self._seis is None:
            ck = self.seismic_ckpt()
            if ck is None:
                raise FileNotFoundError("No trained seismic checkpoint for profile "
                                        f"'{self.cfg['profile']}'. Run training first (slurm_jobs/08).")
            model, info = load_seismic(ck, self.device, use_ema=self.cfg.get("inference", {}).get("use_ema", True))
            self.info["seismic"] = info
            self._seis = (make_denoiser(model, self.sched, info["learn_sigma"], info["in_channels"]),
                          info["model_cfg"]["image_size"])
            self.log.info(f"seismic prior: {ck} (step {info['step']}, weights {info['weights']})")
        return self._seis

    def zeroshot(self):
        if self._zs is None:
            name = self.cfg["experiments"]["zeroshot_model"]
            model, info = load_pretrained(self.cfg, name, self.device)
            self.info["zeroshot"] = {"name": name, **info}
            self._zs = (make_denoiser(model, self.sched, info["learn_sigma"], 3), info["architecture"]["image_size"])
            self.log.info(f"zero-shot prior: {name}")
        return self._zs


def run_experiments(cfg: Dict, methods: Optional[List[str]] = None, only_baselines: bool = False) -> Dict:
    prof = cfg["profile"]
    logger = get_logger("inference", path(cfg, "logs") / prof / "inference.log")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    exp = cfg["experiments"]
    methods = methods or exp["methods"]
    if only_baselines:
        methods = [m for m in methods if m in ("degraded", "baseline")]
    priors = Priors(cfg, device, logger)
    keys = resolve_datasets(cfg, logger.info)
    rcfg = cfg["restoration"]
    summary = {"profile": prof, "methods": methods, "datasets": keys, "runs": [], "skipped": []}
    res_root = path(cfg, "results")
    for key in keys:
        secs, meta, split = load_sections(cfg, key)
        dcfg = cfg["datasets"].get(key, {"category": "synthetic"})
        cat = dcfg.get("category", "synthetic")
        dt = float(meta.get("dt_s", 0.004))
        wins = select_test_windows(secs, split, exp["test_sections_per_dataset"], exp["max_section_width"],
                                   exp.get("max_section_samples", 512))
        for task_name in exp["task_list"]:
            task = dict(exp["tasks"][task_name])
            for k, w in enumerate(wins):
                out_dir = res_root / cat / prof / key / task_name / f"sec{k}"
                out_dir.mkdir(parents=True, exist_ok=True)
                ref = np.asarray(secs[w["section"], w["t0"]:w["t1"], w["x0"]:w["x1"]], np.float32)
                seed = stable_seed(cfg["project"]["seed"], key, task_name, k)
                deg = degrade(ref, task, dt, seed)
                obs, mask, sigma = deg["observed"], deg["mask"], deg["sigma"]
                outputs: Dict[str, np.ndarray] = {}
                timing: Dict[str, float] = {}
                nfe: Dict[str, int] = {}
                if "degraded" in methods:
                    outputs["degraded"] = obs
                if "baseline" in methods:
                    t0 = time.time()
                    for bname, bout in run_baseline(task, obs, mask, dt).items():
                        outputs[bname] = bout
                    timing["baselines_total"] = time.time() - t0
                for m, getter in (("diffpir_seismic", priors.seismic), ("diffpir_zeroshot", priors.zeroshot)):
                    if m not in methods:
                        continue
                    try:
                        D, tile = getter()
                    except FileNotFoundError as exc:
                        logger.warning(f"{m} skipped: {exc}")
                        summary["skipped"].append({"method": m, "reason": str(exc)})
                        continue
                    r = restore_section_diffpir(D, obs, mask, task, sigma, rcfg, priors.sched, device, seed, tile=tile)
                    outputs[m], timing[m], nfe[m] = r["restored"], r["seconds"], r["nfe_per_tile"]
                    for nfe_ab in (exp.get("ablation_nfe") or []) if (m == "diffpir_seismic" and k == 0) else []:
                        rc = dict(rcfg, iter_num=nfe_ab)
                        rr = restore_section_diffpir(D, obs, mask, task, sigma, rc, priors.sched, device, seed, tile=tile)
                        outputs[f"{m}_nfe{nfe_ab}"], timing[f"{m}_nfe{nfe_ab}"], nfe[f"{m}_nfe{nfe_ab}"] = rr["restored"], rr["seconds"], rr["nfe_per_tile"]
                    if exp.get("ablation_final_output") and m == "diffpir_seismic" and k == 0:
                        rc = dict(rcfg, final_output="official")
                        rr = restore_section_diffpir(D, obs, mask, task, sigma, rc, priors.sched, device, seed, tile=tile)
                        outputs[f"{m}_officialfinal"], timing[f"{m}_officialfinal"] = rr["restored"], rr["seconds"]
                    for lam in (exp.get("ablation_lambda") or []) if (m == "diffpir_seismic" and k == 0) else []:
                        tk = dict(task, lambda_=lam)
                        rr = restore_section_diffpir(D, obs, mask, tk, sigma, rcfg, priors.sched, device, seed, tile=tile)
                        outputs[f"{m}_lambda{lam}"], timing[f"{m}_lambda{lam}"] = rr["restored"], rr["seconds"]
                metrics = {}
                region = (1 - mask) if task["type"] == "missing_traces" else None
                for name, est in outputs.items():
                    metrics[name] = {"full": reference_metrics(ref, est, obs)}
                    if region is not None and region.sum() > 0:
                        metrics[name]["missing_traces_only"] = reference_metrics(ref, est, obs, region=region)
                np.savez_compressed(out_dir / "arrays.npz", reference=ref, observed=obs, mask=mask,
                                    **{f"out_{k_}": v for k_, v in outputs.items()})
                rec = {"dataset": key, "category": cat, "task": task_name, "task_cfg": task, "section_index": k,
                       "window": w, "seed": seed, "sigma": sigma, "dt_s": dt,
                       "reference_kind": "clean_synthetic" if meta.get("clean_reference") else "observed_field_data_controlled_test",
                       "metrics": metrics, "seconds": timing, "nfe_per_tile": nfe,
                       "restoration_cfg": rcfg, "priors": priors.info}
                save_json(rec, out_dir / "metrics.json")
                summary["runs"].append(os.path.relpath(out_dir, ROOT))
                logger.info(f"{key}/{task_name}/sec{k}: " + ", ".join(
                    f"{n}={v['full']['snr']:.2f}dB" for n, v in metrics.items()))
        if exp.get("run_field_denoise") and not meta.get("clean_reference") and not only_baselines:
            _field_denoise(cfg, key, cat, secs, wins, dt, priors, rcfg, device, logger, summary)
    save_json(summary, path(cfg, "results") / "metrics" / prof / "inference_summary.json")
    return summary


def _field_denoise(cfg, key, cat, secs, wins, dt, priors, rcfg, device, logger, summary):
    sigma = float(cfg["experiments"].get("field_denoise_sigma", 0.05))
    try:
        D, tile = priors.seismic()
    except FileNotFoundError as exc:
        summary["skipped"].append({"method": "field_denoise", "reason": str(exc)})
        return
    for k, w in enumerate(wins):
        obs = np.asarray(secs[w["section"], w["t0"]:w["t1"], w["x0"]:w["x1"]], np.float32)
        out_dir = path(cfg, "results") / cat / cfg["profile"] / key / "field_denoise" / f"sec{k}"
        out_dir.mkdir(parents=True, exist_ok=True)
        seed = stable_seed(cfg["project"]["seed"], key, "field", k)
        r = restore_section_diffpir(D, obs, np.ones_like(obs), {"type": "denoise"}, sigma, rcfg, priors.sched,
                                    device, seed, tile=tile)
        fx = fx_decon(obs, dt)
        m = {"diffpir_seismic": field_metrics(obs, r["restored"], dt), "fx_decon": field_metrics(obs, fx, dt)}
        np.savez_compressed(out_dir / "arrays.npz", observed=obs, out_diffpir_seismic=r["restored"], out_fx_decon=fx)
        save_json({"dataset": key, "category": cat, "task": "field_denoise", "window": w, "sigma_assumed": sigma,
                   "reference_kind": "none (genuine field data; no-reference diagnostics only)",
                   "metrics_no_reference": m, "seconds": r["seconds"], "nfe_per_tile": r["nfe_per_tile"], "dt_s": dt},
                  out_dir / "metrics.json")
        summary["runs"].append(os.path.relpath(out_dir, ROOT))
