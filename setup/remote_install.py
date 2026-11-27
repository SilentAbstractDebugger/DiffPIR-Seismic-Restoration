#!/usr/bin/env python3
"""Run ON THE SERVER by setup/transfer_project.ps1 (standard library only; login-node safe).

  python3 remote_install.py <uploaded.zip> <expected_sha256> <target_dir>

1. verifies the uploaded ZIP's SHA256 against the value computed on Windows
2. extracts it into a staging folder (path-traversal safe)
3. first install  -> moves the project into <target_dir>
   update install -> copies code/docs/configs over the existing project but NEVER touches
                     datasets/, checkpoints/, results/, logs/, .venv/, report/manuscript/
4. converts CRLF -> LF in text files and marks shell scripts executable
"""
import hashlib
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

KEEP = {"datasets", "checkpoints", "results", "logs", ".venv", ".cache"}
KEEP_SUB = {("report", "manuscript")}
TEXT = {".sh", ".py", ".yaml", ".yml", ".md", ".txt", ".json", ".tex", ".bib", ".ipynb"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main():
    zpath, expected, target = Path(sys.argv[1]), sys.argv[2].lower(), Path(sys.argv[3]).expanduser()
    got = sha256(zpath)
    print(f"[remote] SHA256 uploaded : {got}")
    print(f"[remote] SHA256 expected : {expected}")
    if got != expected:
        print("[remote] MISMATCH - the upload is corrupted or incomplete. Run transfer_project.ps1 again.")
        return 2
    stage = target.parent / f".diffpir_staging_{int(time.time())}"
    stage.mkdir(parents=True)
    with zipfile.ZipFile(zpath) as zf:
        for info in zf.infolist():
            # Windows PowerShell 5.1 Compress-Archive stores "dir\\file": normalise to "/"
            name = info.filename.replace("\\", "/")
            dest = (stage / name).resolve()
            if not str(dest).startswith(str(stage.resolve())):
                raise SystemExit(f"unsafe path in zip: {info.filename}")
            if name.endswith("/"):
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src_f, open(dest, "wb") as out_f:
                shutil.copyfileobj(src_f, out_f)
    tops = [p for p in stage.iterdir() if p.is_dir()]
    src = next((p for p in tops if (p / "configs" / "project.yaml").exists()), None)
    if src is None:
        raise SystemExit("ZIP does not contain the project folder (configs/project.yaml not found)")
    if not target.exists():
        shutil.move(str(src), str(target))
        print(f"[remote] installed new project at {target}")
    else:
        n = 0
        for root, dirs, files in os.walk(src):
            rel = Path(root).relative_to(src)
            if rel.parts and (rel.parts[0] in KEEP or tuple(rel.parts[:2]) in KEEP_SUB):
                dirs[:] = []
                continue
            (target / rel).mkdir(parents=True, exist_ok=True)
            for f in files:
                shutil.copy2(Path(root) / f, target / rel / f)
                n += 1
        print(f"[remote] updated {n} code/doc files in existing {target} (data, checkpoints, results, logs kept)")
    shutil.rmtree(stage, ignore_errors=True)
    fixed = 0
    for p in target.rglob("*"):
        if p.is_file() and p.suffix in TEXT and ".venv" not in p.parts and "datasets" not in p.parts:
            b = p.read_bytes()
            if b"\r\n" in b:
                p.write_bytes(b.replace(b"\r\n", b"\n")); fixed += 1
    for p in list(target.glob("*.sh")) + list((target / "setup").glob("*.sh")) + list((target / "slurm_jobs").glob("*.sh")):
        p.chmod(p.stat().st_mode | 0o111)
    print(f"[remote] line endings fixed in {fixed} file(s); shell scripts executable")
    print(f"[remote] SUCCESS. Next: ssh in, then  cd {target}  and  bash setup/check_environment.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
