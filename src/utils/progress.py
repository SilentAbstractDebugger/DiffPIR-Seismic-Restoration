"""Persistent stage-progress manifest (logs/progress_manifest.json).

Every pipeline stage calls `stage_started`, then `stage_completed` or `stage_failed`.
`check_progress.sh` and `scripts/validate_outputs.py` read this file. A stage is
only marked completed by the code that actually produced its outputs.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import socket
import traceback
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import fcntl  # POSIX file locking (Linux server)
except ImportError:  # Windows: no locking needed for local inspection
    fcntl = None


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


class Progress:
    def __init__(self, manifest_path: Path):
        self.path = Path(manifest_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text())
            except json.JSONDecodeError:
                bad = self.path.with_suffix(".corrupt.json")
                self.path.replace(bad)
        return {"created": _now(), "stages": {}}

    def _update(self, fn) -> Dict[str, Any]:
        lock = open(str(self.path) + ".lock", "w")
        try:
            if fcntl:
                fcntl.flock(lock, fcntl.LOCK_EX)
            data = self._load()
            fn(data)
            data["updated"] = _now()
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, default=str))
            os.replace(tmp, self.path)
            return data
        finally:
            if fcntl:
                fcntl.flock(lock, fcntl.LOCK_UN)
            lock.close()

    def key(self, stage: str, profile: str) -> str:
        return f"{profile}/{stage}"

    def started(self, stage: str, profile: str, info: Optional[Dict[str, Any]] = None) -> None:
        def fn(d):
            d["stages"][self.key(stage, profile)] = {
                "status": "running", "started": _now(), "host": socket.gethostname(),
                "slurm_job_id": os.environ.get("SLURM_JOB_ID"), "info": info or {}}
        self._update(fn)

    def completed(self, stage: str, profile: str, outputs: Optional[List[str]] = None,
                  info: Optional[Dict[str, Any]] = None) -> None:
        def fn(d):
            e = d["stages"].setdefault(self.key(stage, profile), {})
            e.update({"status": "completed", "finished": _now(), "outputs": outputs or []})
            if info:
                e.setdefault("info", {}).update(info)
        self._update(fn)

    def failed(self, stage: str, profile: str, error: str) -> None:
        def fn(d):
            e = d["stages"].setdefault(self.key(stage, profile), {})
            e.update({"status": "failed", "finished": _now(), "error": error[-4000:]})
        self._update(fn)

    def partial(self, stage: str, profile: str, info: Dict[str, Any]) -> None:
        def fn(d):
            e = d["stages"].setdefault(self.key(stage, profile), {})
            e.update({"status": "partial", "finished": _now()})
            e.setdefault("info", {}).update(info)
        self._update(fn)

    def status(self, stage: str, profile: str) -> Optional[str]:
        return self._load()["stages"].get(self.key(stage, profile), {}).get("status")

    def all(self) -> Dict[str, Any]:
        return self._load()


@contextmanager
def tracked_stage(progress: Progress, stage: str, profile: str, info=None):
    """with tracked_stage(p, 'preprocess', profile) as rec: rec['outputs'].append(...)"""
    rec: Dict[str, Any] = {"outputs": [], "info": {}, "partial": False}
    progress.started(stage, profile, info)
    try:
        yield rec
    except BaseException as exc:  # includes KeyboardInterrupt / SystemExit(!=0)
        if isinstance(exc, SystemExit) and exc.code in (0, None):
            progress.completed(stage, profile, rec["outputs"], rec["info"])
            raise
        progress.failed(stage, profile, "".join(traceback.format_exception(exc)))
        raise
    else:
        if rec.get("partial"):
            progress.partial(stage, profile, rec["info"])
        else:
            progress.completed(stage, profile, rec["outputs"], rec["info"])
