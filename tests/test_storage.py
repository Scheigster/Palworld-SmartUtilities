import json

from conftest import require_mod
from test_pickaxe import inventory, start


def test_new_journals_live_in_shared_and_leave_mod_dir_clean(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("timers[900]()")
    lua.execute("""
        party:Get(5).pal=wolf
        box:Get(0).pal=nil
    """)
    mod_dir = tmp_path / "SmartUtilities"
    shared = tmp_path / "shared"
    assert sorted(p.relative_to(mod_dir).as_posix() for p in mod_dir.rglob("*") if p.is_file()) == [
        "Scripts/main.lua"
    ]
    assert (shared / f"SmartUtilities_tools-{'a' * 32}-0-0-0-1.json").is_file()


def test_storage_migrates_primary_and_backup_without_overwriting(lua, tmp_path):
    mod_dir = tmp_path / "SmartUtilities"
    shared = tmp_path / "shared"
    mod_dir.mkdir()
    shared.mkdir()
    storage = require_mod(lua, "SmartUtilities.storage")

    old = mod_dir / "state_store.json"
    old_bak = mod_dir / "state_store.json.bak"
    old.write_text('{"old":true}')
    old_bak.write_text('{"old_bak":true}')

    new_path = storage.migrate(mod_dir.as_posix(), "state_store.json")
    new = shared / "SmartUtilities_state_store.json"
    new_bak = shared / "SmartUtilities_state_store.json.bak"
    assert new_path.endswith("/shared/SmartUtilities_state_store.json")
    assert not old.exists() and not old_bak.exists()
    assert new.read_text() == '{"old":true}'
    assert new_bak.read_text() == '{"old_bak":true}'

    # A stale legacy file never overwrites an existing shared journal.
    old.write_text('{"stale":true}')
    storage.migrate(mod_dir.as_posix(), "state_store.json")
    assert new.read_text() == '{"old":true}'
    assert old.read_text() == '{"stale":true}'


def test_storage_migrates_backup_only_and_preserves_corrupt_legacy(lua, tmp_path):
    mod_dir = tmp_path / "SmartUtilities"
    shared = tmp_path / "shared"
    mod_dir.mkdir()
    shared.mkdir()
    storage = require_mod(lua, "SmartUtilities.storage")

    old_bak = mod_dir / "state_store.json.bak"
    old_bak.write_text('{"bak":true}')
    new_path = storage.migrate(mod_dir.as_posix(), "state_store.json")
    assert new_path.endswith("/shared/SmartUtilities_state_store.json")
    assert not old_bak.exists()
    assert (shared / "SmartUtilities_state_store.json.bak").read_text() == '{"bak":true}'

    corrupt = mod_dir / "tools-abc.json"
    corrupt.write_text("{corrupt")
    new_path = storage.migrate(mod_dir.as_posix(), "tools-abc.json")
    assert new_path.endswith("/shared/SmartUtilities_tools-abc.json")
    assert not corrupt.exists()
    assert (shared / "SmartUtilities_tools-abc.json").read_text() == "{corrupt"


def test_storage_preserves_legacy_file_when_shared_dir_is_blocked(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    mod_dir = tmp_path / "SmartUtilities"
    (tmp_path / "shared").rmdir()
    (tmp_path / "shared").write_text("occupied")
    old = mod_dir / "state_store.json"
    old.write_text("{}")

    lua.execute("""
        local print_line = print
        local reported, crashed = false, false
        function print(line, ...)
            reported = reported or line:find("State journal unavailable", 1, true)
            crashed = crashed or line:find("Action failed", 1, true)
            print_line(line, ...)
        end
        reload()
        print = print_line
        assert(reported and not crashed)
    """)
    assert old.read_text() == "{}"
    assert (tmp_path / "shared").read_text() == "occupied"


def test_end_to_end_migration_for_state_and_tool_journals(lua, tmp_path):
    tmp_path = tmp_path / "Mods % &"
    start(lua, tmp_path)
    inventory(lua)
    mod_dir = tmp_path / "SmartUtilities"
    shared = tmp_path / "shared"
    shared.rmdir()
    state_legacy = mod_dir / "state_store.json"
    state_legacy.write_text(json.dumps({
        "a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3"}}}
    }))
    tool_name = f"tools-{'a' * 32}-0-0-0-1.json"
    tool_legacy = mod_dir / tool_name
    tool_legacy.write_text(json.dumps({"version": 1, "container": "40-1-2-3", "slots": {}}))
    lua.execute("""
        party=container(9)
        party:Get(0).pal=combat
        box:Get(0).pal=wolf
        reload()
        assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty())
        assert(loadout:Num()==10)
    """)
    assert not state_legacy.exists() and not tool_legacy.exists()
    assert (shared / "SmartUtilities_state_store.json").is_file()
    assert (shared / f"SmartUtilities_{tool_name}").is_file()
