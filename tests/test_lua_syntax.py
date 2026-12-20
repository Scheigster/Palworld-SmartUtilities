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
    assert not cfg.debug_unlock_all
    settings = require_mod(lua, "SmartUtilities.settings")
    cfg = settings.resolve(getattr(settings, "import")(cfg))
    assert cfg.hotkeys.menu is None and cfg.master == "LeftAlt"
    assert cfg.hotkeys.shrink is None
    roles = require_mod(lua, "SmartUtilities.slot_definitions")
    assert [roles.index(k, 7) for k in ("ground_mount", "water_mount", "flying_mount", "glider")] == [7, 8, 9, 10]
    assert [cfg.linked[r.key] for r in roles.list.values() if r.mount] == ["One", "Two", "Three"]
    assert all(cfg.linked[key] is None for key in ("grapple", "pickaxe", "axe", "rod", "palette"))
