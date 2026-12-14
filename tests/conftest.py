from pathlib import Path

import pytest
from lupa.lua54 import LuaRuntime

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "Scripts"


@pytest.fixture
def lua():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    scripts_posix = SCRIPTS_DIR.as_posix()
    runtime.execute(
        f'package.path = "{scripts_posix}/?.lua;{scripts_posix}/?/init.lua;" .. package.path'
    )
    return runtime


def require_mod(lua_runtime, name: str):
    loader = lua_runtime.eval("function(n) local m = require(n); return m end")
    return loader(name)
