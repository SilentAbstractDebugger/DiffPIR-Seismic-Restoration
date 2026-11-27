import json
import subprocess
import sys

import numpy as np


def test_full_smoke_pipeline_cpu(tmp_cfg, tmp_path):
    """fixture -> train -> inference (baselines + DiffPIR) -> metrics files, all on CPU."""
    from src.inference.runner import run_experiments
    from src.preprocessing.builders import build_fixture
    from src.preprocessing.splits import make_split
    from src.training.trainer import train
    from src.utils.config import path
    secs, scales, meta = build_fixture(0)
    d = path(tmp_cfg, "processed") / "test_fixture"; d.mkdir(parents=True)
    np.save(d / "sections.npy", secs); (d / "meta.json").write_text(json.dumps(meta))
    path(tmp_cfg, "splits").mkdir(parents=True, exist_ok=True)
    (path(tmp_cfg, "splits") / "test_fixture.json").write_text(json.dumps(make_split(meta, 1, secs.shape[2], tmp_cfg["data"])))
    tmp_cfg["data"]["datasets"] = ["test_fixture"]
    tmp_cfg["training"].update(max_steps=4, val_every=2, ckpt_every=2, log_every=2, batch_size=4, val_batches=1)
    tmp_cfg["restoration"]["iter_num"] = 4
    assert train(tmp_cfg) == 0
    s = run_experiments(tmp_cfg)
    assert len(s["runs"]) == 2 and not s["skipped"]
    m = json.loads((path(tmp_cfg, "results") / "synthetic" / "smoke_test" / "test_fixture" /
                    "missing_traces_random" / "sec0" / "metrics.json").read_text())
    assert {"degraded", "linear_interp", "pocs", "diffpir_seismic"} <= set(m["metrics"])
    assert "missing_traces_only" in m["metrics"]["diffpir_seismic"]


def test_scripts_show_help():
    from src.utils.config import ROOT
    for s in ["download_datasets", "verify_datasets", "download_checkpoints", "inspect_datasets", "preprocess_datasets",
              "create_splits", "visualize_datasets", "reproduce_original", "train_seismic", "resume_training",
              "run_inference", "run_baselines", "evaluate_results", "generate_figures", "generate_tables",
              "validate_outputs", "package_submission"]:
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / f"{s}.py"), "--help"], capture_output=True, text=True)
        assert r.returncode == 0, (s, r.stderr[-500:])


def test_remote_install_fresh_and_update(tmp_path):
    """setup/remote_install.py: checksum check, fresh install, update that preserves data/results."""
    import hashlib, zipfile
    from src.utils.config import ROOT
    def make_zip(p, text):
        with zipfile.ZipFile(p, "w") as zf:
            zf.writestr("DiffPIR_Seismic_Project/configs/project.yaml", "x: 1\n")
            zf.writestr("DiffPIR_Seismic_Project/run_x.sh", "echo hi\r\n")
            zf.writestr("DiffPIR_Seismic_Project/README.md", text)
            zf.writestr("DiffPIR_Seismic_Project/results/r.txt", "NEW")
    z = tmp_path / "p.zip"; make_zip(z, "v1")
    sha = hashlib.sha256(z.read_bytes()).hexdigest()
    tgt = tmp_path / "home" / "DiffPIR_Seismic_Project"; tgt.parent.mkdir()
    inst = [sys.executable, str(ROOT / "setup" / "remote_install.py")]
    assert subprocess.run(inst + [str(z), "0" * 64, str(tgt)]).returncode == 2       # wrong checksum refused
    assert subprocess.run(inst + [str(z), sha, str(tgt)]).returncode == 0
    assert (tgt / "run_x.sh").read_bytes() == b"echo hi\n"                          # CRLF fixed
    (tgt / "results" / "r.txt").write_text("MY RESULT")
    make_zip(z, "v2"); sha = hashlib.sha256(z.read_bytes()).hexdigest()
    assert subprocess.run(inst + [str(z), sha, str(tgt)]).returncode == 0
    assert (tgt / "README.md").read_text() == "v2" and (tgt / "results" / "r.txt").read_text() == "MY RESULT"


def test_shell_scripts_syntax():
    from src.utils.config import ROOT
    files = list(ROOT.glob("*.sh")) + list((ROOT / "setup").glob("*.sh")) + list((ROOT / "slurm_jobs").glob("*.sh"))
    assert len(files) >= 25
    for f in files:
        r = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, (f.name, r.stderr)
        assert b"\r\n" not in f.read_bytes(), f.name


def test_slurm_requests_within_department_limits():
    import re
    from src.utils.config import ROOT
    for f in (ROOT / "slurm_jobs").glob("[0-9]*.sh"):
        t = f.read_text()
        cpus = int(re.search(r"--cpus-per-task=(\d+)", t).group(1))
        mem = int(re.search(r"--mem=(\d+)G", t).group(1))
        h, m, _ = map(int, re.search(r"--time=(\d+):(\d+):(\d+)", t).groups())
        gpus = re.findall(r"--gres=gpu:(\d+)", t)
        assert cpus <= 40 and mem <= 4 * cpus and (h + m / 60) < 24, f.name
        assert all(int(g) <= 1 for g in gpus), f.name
