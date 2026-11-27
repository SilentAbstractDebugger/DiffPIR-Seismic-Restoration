import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "logs" / ".mplconfig"))


@pytest.fixture(scope="session")
def fixture_section():
    from src.preprocessing.builders import build_fixture
    secs, scales, meta = build_fixture(0)
    return secs[0], meta


@pytest.fixture
def tmp_cfg(tmp_path, monkeypatch):
    """Smoke config whose data/checkpoint/result folders live in a temporary directory."""
    from src.utils.config import load_config
    monkeypatch.setenv("DIFFPIR_DATA_DIR", str(tmp_path / "data"))
    cfg = load_config("smoke_test")
    for k in ["splits", "checkpoints", "results", "logs"]:
        cfg["project"]["paths"][k] = str(tmp_path / k)
    cfg["project"]["paths"]["progress_manifest"] = str(tmp_path / "logs" / "progress.json")
    cfg["training"]["num_workers"] = 0
    return cfg
