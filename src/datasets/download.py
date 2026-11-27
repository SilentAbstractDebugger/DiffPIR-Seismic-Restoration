"""Resumable, verified downloads and safe archive extraction.

* HTTP(S) downloads resume from `<file>.part` using Range requests.
* Completed files are verified against a published MD5/SHA256 when one exists,
  otherwise against the expected byte size when known, and their SHA256 is
  recorded in the dataset manifest (we never invent checksums).
* Archives are extracted with path-traversal protection.
"""
from __future__ import annotations

import gzip
import hashlib
import shutil
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Callable, Optional

import requests

CHUNK = 4 * 1024 * 1024
UA = {"User-Agent": "DiffPIR-Seismic-Project/1.0 (academic research)"}


def file_hash(path: Path, algo: str = "sha256") -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def remote_size(url: str, timeout: int = 30) -> Optional[int]:
    try:
        r = requests.head(url, allow_redirects=True, timeout=timeout, headers=UA)
        if r.status_code < 400 and r.headers.get("Content-Length"):
            return int(r.headers["Content-Length"])
        r = requests.get(url, stream=True, timeout=timeout, headers={**UA, "Range": "bytes=0-0"})
        cr = r.headers.get("Content-Range", "")
        r.close()
        if "/" in cr:
            return int(cr.split("/")[-1])
    except (requests.RequestException, ValueError):
        return None
    return None


def check_url(url: str, timeout: int = 30) -> dict:
    """Lightweight reachability test (HEAD, falling back to a 1-byte GET)."""
    out = {"url": url, "ok": False, "status": None, "bytes": None, "error": None}
    try:
        r = requests.head(url, allow_redirects=True, timeout=timeout, headers=UA)
        out["status"] = r.status_code
        if r.status_code >= 400 or r.status_code == 405:
            r = requests.get(url, stream=True, timeout=timeout, headers={**UA, "Range": "bytes=0-0"})
            out["status"] = r.status_code
            r.close()
        out["ok"] = out["status"] is not None and out["status"] < 400
        out["bytes"] = remote_size(url, timeout)
    except requests.RequestException as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def download(url: str, dest: Path, expected_bytes: Optional[int] = None, md5: Optional[str] = None,
             sha256: Optional[str] = None, retries: int = 8, log: Callable[[str], None] = print) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and verify_file(dest, expected_bytes, md5, sha256, log=lambda *_: None):
        log(f"  already present and verified: {dest.name}")
        return dest
    part = dest.with_name(dest.name + ".part")
    total = expected_bytes or remote_size(url)
    for attempt in range(1, retries + 1):
        have = part.stat().st_size if part.exists() else 0
        if total and have == total:
            break
        headers = dict(UA)
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            with requests.get(url, stream=True, timeout=60, headers=headers, allow_redirects=True) as r:
                if r.status_code == 416:  # range not satisfiable -> already complete
                    break
                if 400 <= r.status_code < 500 and r.status_code not in (408, 429):
                    raise PermissionError(f"HTTP {r.status_code} for {url} (permanent error; not retrying). "
                                          f"Check the URL in configs/datasets.yaml and the network/proxy.")
                r.raise_for_status()
                mode = "ab" if (have and r.status_code == 206) else "wb"
                if mode == "wb":
                    have = 0
                t0, last = time.time(), time.time()
                with open(part, mode) as fh:
                    for chunk in r.iter_content(CHUNK):
                        fh.write(chunk)
                        have += len(chunk)
                        if time.time() - last > 15:
                            rate = have / max(1e-6, time.time() - t0) / 1e6
                            pct = f"{100 * have / total:5.1f}%" if total else "?"
                            log(f"  {dest.name}: {have / 1e6:9.1f} MB {pct} ({rate:.1f} MB/s)")
                            last = time.time()
            if not total or have >= total:
                break
        except requests.RequestException as exc:
            wait = min(60, 2 ** attempt)
            log(f"  attempt {attempt}/{retries} failed ({exc}); resuming in {wait}s")
            time.sleep(wait)
    else:
        raise RuntimeError(f"Download failed after {retries} attempts: {url}")
    if not part.exists():
        raise RuntimeError(f"No data received from {url}")
    part.replace(dest)
    if not verify_file(dest, expected_bytes, md5, sha256, log=log):
        bad = dest.with_name(dest.name + ".corrupt")
        dest.replace(bad)
        raise RuntimeError(f"Integrity check failed for {dest.name}; moved to {bad.name}. Rerun to retry.")
    return dest


def verify_file(path: Path, expected_bytes=None, md5=None, sha256=None, log=print) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    if expected_bytes and path.stat().st_size != int(expected_bytes):
        log(f"  size mismatch for {path.name}: {path.stat().st_size} != {expected_bytes}")
        return False
    if md5 and file_hash(path, "md5") != md5.lower():
        log(f"  MD5 mismatch for {path.name}")
        return False
    if sha256 and file_hash(path, "sha256") != sha256.lower():
        log(f"  SHA256 mismatch for {path.name}")
        return False
    return True


def gdrive_download(file_id: str, dest: Path, log=print) -> Path:
    """Google Drive download through gdown (handles the large-file confirmation page)."""
    import gdown  # installed by setup_environment.sh
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        log(f"  already present: {dest.name}")
        return dest
    out = gdown.download(id=file_id, output=str(dest), quiet=False, resume=True)
    if not out or not dest.exists():
        raise RuntimeError(f"gdown could not fetch Google Drive id {file_id}. See TROUBLESHOOTING.md "
                           f"('Missing pretrained checkpoints') for the manual download steps.")
    return dest


def _safe_member(target: Path, name: str) -> Path:
    p = (target / name).resolve()
    if not str(p).startswith(str(target.resolve())):
        raise RuntimeError(f"Unsafe path in archive: {name}")
    return p


def extract(archive: Path, target: Path, log=print) -> Path:
    archive, target = Path(archive), Path(target)
    target.mkdir(parents=True, exist_ok=True)
    marker = target / f".extracted_{archive.name}"
    if marker.exists():
        log(f"  already extracted: {archive.name}")
        return target
    name = archive.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as zf:
            bad = zf.testzip()
            if bad:
                raise RuntimeError(f"Corrupted member in {archive.name}: {bad}")
            for m in zf.infolist():
                _safe_member(target, m.filename)
            zf.extractall(target)
    elif name.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(archive) as tf:
            members = tf.getmembers()
            for m in members:
                _safe_member(target, m.name)
                if m.issym() or m.islnk():
                    raise RuntimeError(f"Refusing link member {m.name} in {archive.name}")
            tf.extractall(target, members=members)
    else:
        raise ValueError(f"Unsupported archive type: {archive}")
    marker.write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
    return target


def gunzip(src: Path, dest: Path, log=print) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    tmp = dest.with_name(dest.name + ".tmp")
    with gzip.open(src, "rb") as fi, open(tmp, "wb") as fo:
        shutil.copyfileobj(fi, fo, CHUNK)
    tmp.replace(dest)
    log(f"  decompressed {src.name} -> {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest
