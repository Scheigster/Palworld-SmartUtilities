from conftest import SCRIPTS_DIR, require_mod


def test_all_lua_scripts_parse_cleanly(lua):
    lua_files = sorted(SCRIPTS_DIR.rglob("*.lua"))
    assert len(lua_files) >= 5

    loader = lua.eval("function(p) local fn, err = loadfile(p); return fn ~= nil, err end")
    for f in lua_files:
        ok, err = loader(f.as_posix())
        assert ok, f"Syntax error in {f}: {err}"


def test_default_controls_and_role_offsets(lua):
    cfg = require_mod(lua, "config")
    assert tuple(cfg.hotkeys.menu.values()) == ("NUM_ZERO",)
    assert tuple(cfg.hotkeys.smart.values()) == ("LEFT_ALT",)
    assert tuple(cfg.hotkeys.shrink.values()) == ("NUM_ZERO", "CONTROL", "ALT")
    roles = require_mod(lua, "SmartUtility.slot_definitions")
    assert [roles.index(k, 7) for k in ("ground_mount", "water_mount", "flying_mount", "glider")] == [7, 8, 9, 10]
    assert [cfg.hotkeys[r.key][1] for r in roles.list.values() if r.mount] == ["NUM_ONE", "NUM_TWO", "NUM_THREE"]
