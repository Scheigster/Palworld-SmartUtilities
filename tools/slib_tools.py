"""Locate the SLib and PalworldMods checkouts for offline tools, never deployed mods."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SLIB = Path(os.environ.get("SLIB_ROOT", ROOT.parent / "PalworldSLib")).resolve()
PALWORLD_MODS = Path(os.environ.get("PALWORLD_MODS_ROOT", ROOT.parent / "PalworldMods")).resolve()
LIVE_TOOLS = PALWORLD_MODS / "tools" / "live_test"
if str(LIVE_TOOLS) not in sys.path:
    sys.path.insert(0, str(LIVE_TOOLS))
