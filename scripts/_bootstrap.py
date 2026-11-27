"""Imported first by every script: makes `src` importable from any working directory."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("TORCH_HOME", str(ROOT / "checkpoints" / "torch_cache"))
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "logs" / ".mplconfig"))
