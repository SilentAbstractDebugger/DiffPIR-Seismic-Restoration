"""Storage accounting so the workflow stays inside the 220 GB quota."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Optional

GB = 1024 ** 3


def dir_size_bytes(path: Path) -> int:
    total = 0
    path = Path(path)
    if not path.exists():
        return 0
    for root, _dirs, files in os.walk(path, followlinks=False):
        for f in files:
            fp = os.path.join(root, f)
            try:
                if not os.path.islink(fp):
                    total += os.path.getsize(fp)
            except OSError:
                pass
    return total


def quota_usage_bytes() -> Optional[int]:
    """Parse the output of the `quota` command if available (block counts in KiB)."""
    if not shutil.which("quota"):
        return None
    try:
        out = subprocess.run(["quota", "-w"], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("/"):
            num = re.sub(r"[^0-9]", "", parts[1])
            if num:
                return int(num) * 1024
    return None


def home_usage_bytes() -> int:
    home = Path(os.path.expanduser("~"))
    q = quota_usage_bytes()
    return q if q is not None else dir_size_bytes(home)


def storage_report(cfg: Dict, root: Path) -> Dict:
    quota = cfg["storage"]["quota_gb"] * GB
    margin = cfg["storage"]["safety_margin_gb"] * GB
    q = quota_usage_bytes()
    used = q if q is not None else dir_size_bytes(Path(os.path.expanduser("~")))
    parts = {name: dir_size_bytes(root / name) for name in
             ["datasets", "checkpoints", "results", "logs", "original_diffpir", ".venv"]}
    free_disk = shutil.disk_usage(str(root)).free
    return {
        "quota_bytes": quota, "used_bytes": used, "used_source": "quota" if q is not None else "du(home)",
        "remaining_bytes": quota - used, "usable_bytes": max(0, quota - margin - used),
        "filesystem_free_bytes": free_disk, "project_parts_bytes": parts,
    }


def ensure_space(cfg: Dict, root: Path, needed_bytes: int, what: str) -> None:
    rep = storage_report(cfg, root)
    usable = min(rep["usable_bytes"], rep["filesystem_free_bytes"])
    if needed_bytes > usable:
        raise RuntimeError(
            f"Not enough storage for {what}: need {needed_bytes / GB:.2f} GB, usable "
            f"{usable / GB:.2f} GB (quota {cfg['storage']['quota_gb']} GB, used {rep['used_bytes'] / GB:.2f} GB, "
            f"safety margin {cfg['storage']['safety_margin_gb']} GB). Free space (see TROUBLESHOOTING.md "
            f"'Disk quota exceeded') and rerun.")


def human(n: float) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"
