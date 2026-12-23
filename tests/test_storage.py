import json

import pytest

from conftest import require_mod
from test_pickaxe import inventory, start
from test_session import setup_host


OTHER_WORLD = {"b" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "18-1-2-3"}}}}


def load_party(lua, scripts, setup=""):
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        logs={}
        print=function(s) if utf8.len(s) then logs[#logs+1]=s end end
        require("SLib.hud_toast").show=function(s) toast=s end
    """)
    lua.execute(setup)
    lua.execute("dofile(...) timers[900]()", (scripts / "main.lua").as_posix())
    return lua.eval("table.concat(logs)")


def test_missing_pal_journal_recognizes_unlocked_party_in_place(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    logs = load_party(
        lua,
        scripts,
        """
        require("config").require_saddle=true
        party:Get(7).pal=pal(12,"JetDragon")
    """,
    )
    assert "Unrecognized slots" not in logs and "JSON mirror unavailable" not in logs
    assert "Rebuilt missing Pal journal" in logs
    lua.execute("assert(not toast and party:Get(5).pal==wolf and box:Get(0):IsEmpty())")
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    assert json.loads(path.read_text()) == {
        "a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3", "flying_mount": "12-1-2-3"}}}
    }
    assert [p.name for p in scripts.parent.iterdir()] == ["Scripts"]


def test_missing_pal_journal_rebuilds_each_world_once(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    backup = path.with_suffix(".json.bak")
    assert "Rebuilt missing Pal journal" in load_party(lua, scripts)
    first = path.read_bytes()

    def switch(world, occupant):
        return lua.execute(
            """
            local world, occupant = ...
            FindFirstOf("PalGameInstance").GetSelectedWorldSaveDirectoryName=function() return world end
            party:Get(5).pal=occupant
            logs={}
            timers[900]()
            assert(party:Get(5).pal==occupant and box:Get(0):IsEmpty())
            return table.concat(logs)
        """,
            world,
            occupant,
        )

    second = lua.eval('pal(18,"Garm")')
    logs = switch("b" * 32, second)
    assert "Rebuilt missing Pal journal" in logs and "Unrecognized slots" not in logs
    expected = json.loads(first) | OTHER_WORLD
    assert json.loads(path.read_bytes()) == expected
    assert backup.read_bytes() == first

    for world, occupant in [("a" * 32, lua.globals().wolf), ("b" * 32, second)]:
        logs = switch(world, occupant)
        assert "Rebuilt missing" not in logs and "Unrecognized slots" not in logs
    assert json.loads(path.read_bytes()) == expected
    assert backup.read_bytes() == first


@pytest.mark.parametrize("backup_only", [True, False])
def test_pal_rebuild_keeps_other_players_in_the_same_world(lua, tmp_path, backup_only):
    scripts = setup_host(lua, tmp_path)
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    backup = path.with_suffix(".json.bak")
    previous = {"a" * 32: {"0-0-0-2": {"base": 5, "slots": {"glider": "25-1-2-3"}}}}
    if backup_only:
        backup.write_text(json.dumps(previous))
    else:
        path.write_text(json.dumps(previous))
        backup.write_text(json.dumps({"a" * 32: {"0-0-0-2": {"base": 5, "slots": {}}}}))

    assert "Rebuilt missing Pal journal" in load_party(lua, scripts)
    assert json.loads(backup.read_bytes()) == previous
    expected = previous["a" * 32] | {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3"}}}
    assert json.loads(path.read_bytes()) == {"a" * 32: expected}


@pytest.mark.parametrize(
    "primary,contents",
    [
        ("{", json.dumps(OTHER_WORLD)),
        (json.dumps(OTHER_WORLD), "{"),
        (json.dumps(OTHER_WORLD), '{"world":{"player":{}}}'),
        (json.dumps(OTHER_WORLD), json.dumps({"a" * 32: {"0-0-0-1": {"base": 5, "slots": {}}}})),
        (json.dumps(OTHER_WORLD), json.dumps({"c" * 32: {"0-0-0-1": {"base": 5, "slots": {"glider": "31-1-2-3"}}}})),
    ],
)
def test_pal_rebuild_preserves_damaged_or_conflicting_journals(lua, tmp_path, primary, contents):
    scripts = setup_host(lua, tmp_path)
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    backup = path.with_suffix(".json.bak")
    path.write_text(primary)
    backup.write_text(contents)
    logs = load_party(lua, scripts)
    assert "Unrecognized slots" in logs and "Rebuilt missing" not in logs
    assert path.read_text() == primary and backup.read_text() == contents
    lua.execute("assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty())")


@pytest.fixture(params=[False, True], ids=["no-journal", "other-world"])
def pal_journal(tmp_path, request):
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    path.parent.mkdir(exist_ok=True)
    if request.param:
        path.write_text(json.dumps(OTHER_WORLD))
    yield path
    if request.param:
        assert path.read_text() == json.dumps(OTHER_WORLD)
    else:
        assert not path.exists()
    assert not path.with_suffix(".json.bak").exists()


@pytest.mark.parametrize(
    "setup,warning",
    [
        ('require("config").debug_unlock_all=false', "Unrecognized slots"),
        ('party:Get(5).pal=pal(9,"PinkCat")', "Unrecognized slots"),
        ("party:Get(1).pal=wolf", "Unrecognized slots"),
        ("box:Get(1).pal=wolf", "Unrecognized slots"),
        (
            """box:Get(1).pal=wolf
        box:Get(1).GetHandle=function() error("unreadable Pal") end""",
            "Unrecognized slots",
        ),
        (
            """local extra=party:Get(8)
        party.SlotArray[9]=nil
        function extra:Setup() end
        function StaticConstructObject() return extra end""",
            "Unrecognized slots",
        ),
        ('require("config").base_party_size=6', "Party size conflict"),
    ],
)
def test_missing_pal_journal_refuses_unverified_party(lua, tmp_path, pal_journal, setup, warning):
    scripts = setup_host(lua, tmp_path)
    logs = load_party(lua, scripts, setup)
    assert warning in logs
    lua.execute("assert(party:Get(5).pal and box:Get(0):IsEmpty())")


@pytest.mark.parametrize(
    "suffix,contents",
    [
        ("", "{"),
        ("", '{"world":{"player":{}}}'),
        ("", "{}"),
        ("", '{"world":{}}'),
        ("", json.dumps(OTHER_WORLD | {"a" * 32: {"0-0-0-1": {"base": 5, "slots": {}}}})),
        ("", json.dumps(OTHER_WORLD | {"a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "99-1-2-3"}}}})),
        (".bak", "{"),
        (".bak", '{"world":{"player":{}}}'),
    ],
)
def test_invalid_or_explicit_pal_journal_never_adopts_unknown_assignments(lua, tmp_path, suffix, contents):
    scripts = setup_host(lua, tmp_path)
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    evidence = path.with_name(path.name + suffix)
    evidence.write_text(contents)
    logs = load_party(lua, scripts)
    assert "Unrecognized slots" in logs
    assert evidence.read_text() == contents
    if suffix:
        assert not path.exists()


def test_pal_rebuild_requires_successful_save(lua, tmp_path, pal_journal):
    scripts = setup_host(lua, tmp_path)
    pal_journal.with_suffix(".json.tmp").mkdir()
    logs = load_party(lua, scripts)
    assert "JSON mirror unavailable" in logs and "Rebuilt missing" not in logs
    lua.execute("assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty())")


def test_restoring_party_reuses_migrated_journal_path(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    legacy = scripts.parent / "state_store.json"
    legacy.write_text(json.dumps({"a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3"}}}}))
    lua.execute(
        """
        local storage = require("SmartUtilities.storage")
        local migrate = storage.migrate
        migrations = 0
        storage.migrate = function(root, name)
            if name == "state_store.json" then migrations = migrations + 1 end
            return migrate(root, name)
        end
        dofile(...)
        timers[900]()
        assert(party:Get(5).pal == wolf)
    """,
        (scripts / "main.lua").as_posix(),
    )
    assert lua.globals().migrations == 1
    assert (tmp_path / "shared/SmartUtilities_state_store.json.bak").is_file()


def test_failed_migration_never_adopts_party(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    legacy = scripts.parent / "state_store.json"
    legacy.write_text("{}")
    logs = load_party(lua, scripts, 'os.rename=function() return nil,"access denied" end')
    assert "State journal unavailable" in logs and "Unrecognized slots" in logs
    assert legacy.read_text() == "{}"
    assert not (tmp_path / "shared/SmartUtilities_state_store.json").exists()


def test_empty_utility_slots_need_no_pal_journal(lua, tmp_path, pal_journal):
    scripts = setup_host(lua, tmp_path)
    logs = load_party(lua, scripts, "party:Get(5).pal=nil")
    assert "Unrecognized slots" not in logs and "JSON mirror unavailable" not in logs
    assert "Rebuilt missing" not in logs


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
    assert sorted(p.relative_to(mod_dir).as_posix() for p in mod_dir.rglob("*") if p.is_file()) == ["Scripts/main.lua"]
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


def test_missing_shared_directory_never_launches_processes_or_changes_slots(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    shared = tmp_path / "shared"
    shared.rmdir()
    backup = scripts.parent / "state_store.json.bak"
    backup.write_text("{}")
    lua.execute(
        """
        launches, warnings = 0, 0
        os.execute = function() launches = launches + 1 return nil, "exit", 1 end
        print = function(line)
            if line:find("journal unavailable", 1, true) then warnings = warnings + 1 end
        end
        party:Get(5).pal, box:Get(0).pal = wolf, nil
        dofile(...)
        timers[900]()
        pc.bShowMouseCursor = true
        for i = 1, 12 do timers[900]() end
    """,
        (scripts / "main.lua").as_posix(),
    )
    assert lua.globals().launches == 0
    assert lua.globals().warnings == 1
    assert not shared.exists() and backup.read_text() == "{}"
    lua.execute("assert(party:Get(5).pal == wolf and box:Get(0):IsEmpty() and loadout:Num() == 6)")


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
    state_legacy = mod_dir / "state_store.json"
    state_legacy.write_text(json.dumps({"a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3"}}}}))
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
