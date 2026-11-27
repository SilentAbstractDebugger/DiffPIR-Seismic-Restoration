import json

import numpy as np
import torch


def _prepare(cfg):
    from src.preprocessing.builders import build_fixture
    from src.preprocessing.splits import make_split
    from src.utils.config import path
    secs, scales, meta = build_fixture(0)
    d = path(cfg, "processed") / "test_fixture"; d.mkdir(parents=True, exist_ok=True)
    np.save(d / "sections.npy", secs); (d / "meta.json").write_text(json.dumps(meta))
    path(cfg, "splits").mkdir(parents=True, exist_ok=True)
    (path(cfg, "splits") / "test_fixture.json").write_text(json.dumps(make_split(meta, secs.shape[0], secs.shape[2], cfg["data"])))
    cfg["data"]["datasets"] = ["test_fixture"]
    cfg["training"].update(max_steps=6, log_every=2, val_every=3, ckpt_every=3, batch_size=4, val_batches=1, warmup_steps=1)


def test_train_stop_resume_continues_exactly(tmp_cfg):
    from src.training.trainer import train
    from src.utils.config import path
    _prepare(tmp_cfg)
    assert train(tmp_cfg) == 0
    latest = path(tmp_cfg, "checkpoints") / "training_state" / "smoke_test" / "latest.pt"
    ck = torch.load(latest, weights_only=False)
    assert ck["step"] == 6 and "opt" in ck and "rng" in ck
    tmp_cfg["training"]["max_steps"] = 9
    assert train(tmp_cfg) == 0
    ck2 = torch.load(latest, weights_only=False)
    assert ck2["step"] == 9                                   # continued from 6, not restarted
    rows = (path(tmp_cfg, "logs") / "smoke_test" / "train_log.csv").read_text().strip().splitlines()
    steps = [int(r.split(",")[0]) for r in rows[1:]]
    assert steps == sorted(steps) and steps[-1] == 8
    assert (path(tmp_cfg, "checkpoints") / "seismic" / "smoke_test" / "ema_best.pt").exists()


def test_time_budget_stop_returns_resume_code(tmp_cfg):
    from src.training.trainer import EXIT_NEEDS_RESUME, train
    _prepare(tmp_cfg)
    tmp_cfg["training"]["time_budget_hours"] = 0.0          # stop immediately after the first step
    tmp_cfg["training"]["max_steps"] = 1000
    assert train(tmp_cfg) == EXIT_NEEDS_RESUME


def test_model_config_mismatch_is_refused(tmp_cfg):
    import pytest
    from src.training.trainer import train
    _prepare(tmp_cfg)
    train(tmp_cfg)
    tmp_cfg["model"]["num_channels"] = 64
    with pytest.raises(RuntimeError, match="different model config"):
        train(tmp_cfg)
