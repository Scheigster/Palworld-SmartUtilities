import sys
from pathlib import Path

import pytest
from lupa.lua54 import LuaRuntime

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "Scripts"
sys.path.insert(0, str(REPO_ROOT / "tools"))
from slib_tools import LIVE_TOOLS, SLIB


def new_runtime():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    scripts_posix = SCRIPTS_DIR.as_posix()
    runtime.execute(f'package.path = "{SLIB.as_posix()}/Scripts/?.lua;{LIVE_TOOLS.as_posix()}/?.lua;" .. package.path')
    runtime.execute(
        f'package.path = "{scripts_posix}/?.lua;{scripts_posix}/?/init.lua;" .. package.path'
    )
    return runtime


@pytest.fixture
def lua():
    return new_runtime()


def require_mod(lua_runtime, name: str):
    loader = lua_runtime.eval("function(n) local m = require(n); return m end")
    return loader(name)
