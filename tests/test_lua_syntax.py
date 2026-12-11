from conftest import SCRIPTS_DIR, require_mod


def test_all_lua_scripts_parse_cleanly(lua):
    lua_files = sorted(SCRIPTS_DIR.rglob("*.lua"))
    assert len(lua_files) >= 5

    loader = lua.eval("function(p) local fn, err = loadfile(p); return fn ~= nil, err end")
    for f in lua_files:
        ok, err = loader(f.as_posix())
        assert ok, f"Syntax error in {f}: {err}"


def test_config_defaults_match_poc_spec(lua):
    cfg = require_mod(lua, "config")
    assert cfg.probe_hotkey == "NUM_ONE"
    assert cfg.expand_hotkey == "NUM_TWO"
    assert cfg.summon_mount_hotkey == "NUM_THREE"
    assert cfg.summon_passive_hotkey == "NUM_FOUR"
    assert cfg.shrink_hotkey == "NUM_ZERO"
    assert cfg.base_party_size == 5
    assert cfg.poc_extra_slots == 2
    assert cfg.restore_combat_slot is True
    assert cfg.poc_try_auto_mount is True
    assert cfg.lock_combat_cycle is True
    assert cfg.report_filename == "poc_report.log"
