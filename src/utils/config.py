"""Central configuration loading.

Merge order (later wins):
    configs/project.yaml  ->  configs/datasets.yaml (under key `datasets`)
    ->  stage overlay (e.g. configs/seismic_training.yaml)
    ->  profile overlay (configs/smoke_test.yaml | quick_experiment.yaml | full_experiment.yaml)
    ->  command-line overrides  --set training.lr=2e-4 --set data.patch_size=64
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

import yaml

PROFILES = ("smoke_test", "quick_experiment", "full_experiment")


def project_root() -> Path:
    """Project root = folder containing configs/project.yaml (works from any cwd)."""
    env = os.environ.get("DIFFPIR_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve()
    for parent in [here, *here.parents]:
        if (parent / "configs" / "project.yaml").exists():
            return parent
    raise FileNotFoundError("Could not locate configs/project.yaml above " + str(here))


ROOT = project_root()


def deep_merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _parse_value(text: str) -> Any:
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError:
        return text


def apply_overrides(cfg: Dict[str, Any], overrides: Iterable[str]) -> Dict[str, Any]:
    for item in overrides or []:
        if "=" not in item:
            raise ValueError(f"--set expects key=value, got '{item}'")
        key, val = item.split("=", 1)
        node = cfg
        parts = key.strip().split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = _parse_value(val)
    return cfg


def read_yaml(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_config(profile: Optional[str] = None, stage: Optional[str] = None,
                overrides: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    cfg = read_yaml(ROOT / "configs" / "project.yaml")
    cfg = deep_merge(cfg, read_yaml(ROOT / "configs" / "datasets.yaml"))
    if stage:
        p = ROOT / "configs" / f"{stage}.yaml"
        if not p.exists():
            raise FileNotFoundError(f"Stage config not found: {p}")
        cfg = deep_merge(cfg, read_yaml(p))
    profile = profile or os.environ.get("DIFFPIR_PROFILE") or "quick_experiment"
    if profile not in PROFILES:
        raise ValueError(f"Unknown profile '{profile}'. Choose one of {PROFILES}")
    cfg = deep_merge(cfg, read_yaml(ROOT / "configs" / f"{profile}.yaml"))
    cfg["profile"] = profile
    cfg = apply_overrides(cfg, overrides)
    cfg["_root"] = str(ROOT)
    return cfg


def path(cfg: Dict[str, Any], key: str) -> Path:
    """Resolve a configured path (relative paths are relative to the project root).
    DIFFPIR_DATA_DIR overrides the datasets folder (useful when data lives elsewhere)."""
    if key == "datasets" and os.environ.get("DIFFPIR_DATA_DIR"):
        return Path(os.environ["DIFFPIR_DATA_DIR"]).resolve()
    rel = cfg["project"]["paths"][key]
    p = Path(rel)
    if key == "processed" and os.environ.get("DIFFPIR_DATA_DIR"):
        return Path(os.environ["DIFFPIR_DATA_DIR"]).resolve() / "processed"
    return p if p.is_absolute() else ROOT / p


def profile_dir(cfg: Dict[str, Any], key: str) -> Path:
    """Per-profile sub-folder so smoke/quick/full outputs never overwrite each other."""
    d = path(cfg, key) / cfg["profile"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def common_argparser(description: str, stage: Optional[str] = None) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--profile", default=None, choices=PROFILES,
                    help="Execution profile (default: $DIFFPIR_PROFILE or quick_experiment)")
    ap.add_argument("--set", dest="overrides", action="append", default=[],
                    help="Override any config key, e.g. --set training.lr=2e-4")
    ap.add_argument("--datasets", nargs="*", default=None,
                    help="Restrict to these dataset keys (default: data.datasets in config)")
    ap.set_defaults(_stage=stage)
    return ap


def config_from_args(args: argparse.Namespace) -> Dict[str, Any]:
    cfg = load_config(args.profile, args._stage, args.overrides)
    if getattr(args, "datasets", None):
        unknown = [d for d in args.datasets if d not in cfg["datasets"]]
        if unknown:
            raise SystemExit(f"Unknown dataset(s): {unknown}. Known: {list(cfg['datasets'])}")
        cfg["data"]["datasets"] = list(args.datasets)
    return cfg


def dump_config(cfg: Dict[str, Any], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        yaml.safe_dump(json.loads(json.dumps(cfg, default=str)), fh, sort_keys=False)
