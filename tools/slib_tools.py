"""Locate the SLib checkout for offline tools, never the deployed mod."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SLIB = Path(os.environ.get("SLIB_ROOT", ROOT.parent / "PalworldSLib")).resolve()
sys.path.insert(0, str(SLIB / "tools"))
