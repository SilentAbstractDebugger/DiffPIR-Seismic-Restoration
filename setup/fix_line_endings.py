"""Convert CRLF -> LF in all text files of the project (needed only if a Windows editor changed them).
   python3 setup/fix_line_endings.py"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = {".sh", ".py", ".yaml", ".yml", ".md", ".txt", ".json", ".tex", ".bib", ".ipynb", ".ps1"}
n = 0
for p in ROOT.rglob("*"):
    if p.is_file() and p.suffix in EXT and ".venv" not in p.parts and p.suffix != ".ps1":
        b = p.read_bytes()
        if b"\r\n" in b:
            p.write_bytes(b.replace(b"\r\n", b"\n")); n += 1
for p in list(ROOT.glob("*.sh")) + list((ROOT / "setup").glob("*.sh")) + list((ROOT / "slurm_jobs").glob("*.sh")):
    p.chmod(p.stat().st_mode | 0o111)
print(f"fixed {n} file(s); shell scripts marked executable")
