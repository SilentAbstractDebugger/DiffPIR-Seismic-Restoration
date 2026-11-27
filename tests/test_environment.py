import importlib

import pytest


@pytest.mark.parametrize("mod", ["torch", "numpy", "scipy", "yaml", "segyio", "skimage", "matplotlib", "requests"])
def test_import(mod):
    importlib.import_module(mod)


def test_configs_parse_all_profiles():
    from src.utils.config import PROFILES, load_config
    for p in PROFILES:
        cfg = load_config(p)
        assert cfg["model"]["image_size"] == cfg["data"]["patch_size"], p
        assert set(cfg["data"]["datasets"]) <= set(cfg["datasets"]) | {"test_fixture"}
        for t in cfg["experiments"]["task_list"]:
            assert t in cfg["experiments"]["tasks"]
        s = cfg["slurm"]
        for job in ("gpu_job", "cpu_job", "light_job"):
            assert s[job]["cpus"] <= s["max_cpus"] and s[job]["mem_gb"] <= s[job]["cpus"] * s["max_mem_per_cpu_gb"]
            assert s[job]["hours"] <= s["max_hours"]


def test_override_and_stage_merge():
    from src.utils.config import load_config
    cfg = load_config("smoke_test", "seismic_training", ["training.lr=0.5", "data.patch_size=64"])
    assert cfg["training"]["lr"] == 0.5 and cfg["training"]["resume"] == "auto"


def test_six_datasets_cover_required_categories():
    from src.utils.config import load_config
    cats = [d["category"] for d in load_config("full_experiment")["datasets"].values()]
    assert cats.count("synthetic") == 2
    for c in ["real_2d_land", "real_2d_marine", "real_3d_land", "real_3d_marine"]:
        assert cats.count(c) == 1


def test_original_code_is_unmodified():
    import hashlib
    from src.utils.config import ROOT
    orig = ROOT / "original_diffpir"
    for line in (orig / "ORIGINAL_SHA256SUMS.txt").read_text().splitlines():
        h, f = line.split(maxsplit=1)
        assert hashlib.sha256((orig / f).read_bytes()).hexdigest() == h, f
