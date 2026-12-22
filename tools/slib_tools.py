"""Locate the SLib and Palworld-Mods checkouts for offline tools, never deployed mods."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SLIB = Path(os.environ.get("SLIB_ROOT", ROOT.parent / "Palworld-SLib")).resolve()
workspace = ROOT.parent / "Palworld-Mods"
if ROOT.parent.name == "MyMods":
    workspace = ROOT.parents[1]
elif not workspace.is_dir() and (ROOT.parent / "PalworldMods").is_dir():
    workspace = ROOT.parent / "PalworldMods"
PALWORLD_MODS = Path(os.environ.get("PALWORLD_MODS_ROOT", workspace)).resolve()
LIVE_TOOLS = PALWORLD_MODS / "tools" / "live_test"
if str(LIVE_TOOLS) not in sys.path:
    sys.path.insert(0, str(LIVE_TOOLS))
