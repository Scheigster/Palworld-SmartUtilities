import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from slib_live import driver as live


def test_standalone_bridge_rejects_unknown_build_before_contact(tmp_path):
    exe = tmp_path / "Pal/Binaries/Win64/Palworld-Win64-Shipping.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"unknown")
    args = SimpleNamespace(game_dir=tmp_path, game_pid=123, ue4ss=tmp_path)
    with pytest.raises(ValueError, match="Unsupported Palworld build.*b23a6a84"):
        live.bridge.connect(args)


def test_restart_refuses_steam_update_after_exit(tmp_path, monkeypatch):
    exe = tmp_path / "Palworld-Win64-Shipping.exe"
    exe.write_bytes(b"updated")
    config = SimpleNamespace(exe=exe, steam=tmp_path / "Steam.exe")
    driver = live.Driver(config, [])
    driver.game = SimpleNamespace(wait=lambda timeout: None)
    monkeypatch.setitem(sys.modules, "psutil", SimpleNamespace(process_iter=lambda attrs: []))
    monkeypatch.setattr(live.subprocess, "Popen", lambda *a, **k: pytest.fail("launched Steam"))
    with pytest.raises(ValueError, match="Unsupported Palworld build"):
        driver.restart()


@pytest.mark.parametrize("pids", [[], [321], [123, 321]])
def test_bridge_requires_a_single_matching_process(tmp_path, monkeypatch, pids):
    exe = tmp_path / live.bridge.GAME_EXE
    games = [SimpleNamespace(info={"name": exe.name}, pid=pid, exe=lambda: str(exe)) for pid in pids]
    monkeypatch.setitem(sys.modules, "psutil", SimpleNamespace(process_iter=lambda attrs: games))
    monkeypatch.setattr(live.bridge, "check_build", lambda path: None)
    with pytest.raises(ValueError, match="Unexpected Palworld process"):
        live.bridge.connect(SimpleNamespace(game_dir=tmp_path, game_pid=123))


def test_reject_duplicate_copy(tmp_path):
    config = tmp_path / "live.toml"
    config.write_text((TOOLS / "live.example.toml").read_text().replace("B" * 32, "A" * 32))
    with pytest.raises(ValueError, match="Duplicate"):
        live.Config(config)


@pytest.mark.parametrize("guid,mode", [("B"*32, "OFF"), ("A"*32, "ON")])
def test_load_refuses_wrong_row_or_multiplayer(lua, guid, mode):
    lua.execute("""
        UEB = {streams=function() return {} end}
        local function label(s) return {GetText=function() return {ToString=function() return s end} end} end
        row = {IsVisible=function() return true end, Text_WorldName=label("SU Palbox Pleine"),
               Text_MultiPlay_LocalWorld=label(...),
               BindedSaveDirectoryName={ToString=function() return ROW_ID end}}
        menu = {IsVisible=row.IsVisible, OnClickedWorldButton_Internal=function() clicked=true end}
        function FindAllOf(n)
            if n=="WBP_Title_WorldSelect_C" then return {menu} end
            if n=="WBP_Title_WorldSelect_ListContent_C" then return {row} end
        end
    """, mode)
    lua.globals().ROW_ID = guid
    execute = lua.eval("function(file) return pcall(assert(loadfile(file)), 'select', 'SU Palbox Pleine', string.rep('A',32)) end")
    ok, error = execute((Path(live.__file__).with_suffix(".lua")).as_posix())
    assert not ok and "Unexpected world row" in error
    assert not lua.globals().clicked


def test_changed_pawn_blocks_return_to_title(lua):
    lua.execute("""
        UEB = {streams=function() return {} end}
        function FindAllOf() return {} end
        local ctx = {world="full", player="0-0-0-1", pawn_id=2, controller_id=3, token=4, box_id=5,
            pc={HasAuthority=function() return true end}, inv_data={IsValid=function() return true end}}
        package.loaded["SLib.context"] = {
            get_context=function() return ctx end, menu_open=function() return false end}
        function change() ctx.pawn_id=9 end
    """)
    run = lua.eval("function(file, op, id) return pcall(assert(loadfile(file)), op, 'Full', 'full', id, '') end")
    path = (Path(live.__file__).with_suffix(".lua")).as_posix()
    ok, state = run(path, "status", "")
    assert ok and state.world == "full"
    lua.globals().change()
    ok, error = run(path, "return", state.session)
    assert not ok and "Session changed" in error


def test_roundtrip_reacquires_each_world_and_never_replays_start():
    config = live.Config(TOOLS / "live.example.toml")
    states = iter([{"world": "A"*32, "session": "old"}, {"title": True},
                   {"waiting": True}, {"world": "B"*32, "session": "other"},
                   {"title": True}, {"world": "A"*32, "session": "new"}])
    actions = []

    def step(action, alias, session):
        if action == "status":
            return next(states)
        actions.append((action, alias, session))
        return {"done": True}

    state = live.navigate(config, step, "switch", ["secondary", "full"])
    assert state["session"] == "new"
    assert [item for item in actions if item[0] == "return"] == [
        ("return", "full", "old"), ("return", "secondary", "other")]
    assert [item[1] for item in actions if item[0] == "start"] == ["secondary", "full"]


def test_save_requires_three_fresh_stable_files(tmp_path):
    files = [tmp_path / str(i) for i in range(3)]
    for file in files:
        file.write_bytes(b"old")
    baseline = live.bridge.signature(files)
    for file in files:
        file.write_bytes(b"new")
        os.utime(file, ns=(baseline[0][0], baseline[-1][0] + 1000000000))
    assert not live.saved(files, baseline, baseline)
    assert live.saved(files, baseline, live.bridge.signature(files))
    files[-1].write_bytes(b"")
    assert not live.saved(files, baseline, live.bridge.signature(files))


@pytest.mark.parametrize("initial", [{"world": "C"*32}, {"world": "A"*32, "menu": True}])
def test_foreign_world_or_open_menu_rejects_all_actions(initial):
    def observe_only(action, alias, session):
        assert action == "status"
        return initial

    with pytest.raises(ValueError):
        live.navigate(live.Config(TOOLS / "live.example.toml"), observe_only, "switch", ["secondary"])


def test_missing_acknowledgement_stops_before_next_action():
    actions = []

    def step(action, alias, session):
        actions.append(action)
        return {"title": True} if action == "status" else {}

    with pytest.raises(ValueError, match="acknowledgement"):
        live.navigate(live.Config(TOOLS / "live.example.toml"), step, "load", ["full"])
    assert actions == ["status", "open"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows mailbox")
def test_exclusive_bridge_lease_released_on_error(tmp_path):
    (tmp_path / "bridge").mkdir()
    with pytest.raises(ValueError, match="reserved"):
        with live.bridge.reserve(tmp_path), live.bridge.reserve(tmp_path):
            pytest.fail("A second client acquired the bridge")
    with live.bridge.reserve(tmp_path):
        pass


def test_timeout_after_mutation_does_not_retry():
    actions = []

    def step(action, alias, session):
        actions.append(action)
        if action == "start":
            raise TimeoutError("lost reply")
        return {"title": True, "done": True}

    with pytest.raises(TimeoutError, match="lost reply"):
        live.navigate(live.Config(TOOLS / "live.example.toml"), step, "load", ["full"])
    assert actions == ["status", "open", "select", "start"]


@pytest.mark.parametrize("command,targets,expected", [
    ("title", [], ["escape", "return"]),
    ("reload", [], ["escape", "return", "open", "select", "start"]),
    ("restart", ["full"], ["escape", "return", "quit", "restart", "open", "select", "start"]),
])
def test_native_transitions(command, targets, expected):
    actions = []
    state = {"world": "A"*32, "session": "old"}

    def step(action, alias, session):
        nonlocal state
        if action == "status":
            return state
        actions.append(action)
        if action == "return":
            state = {"title": True}
        if action == "start":
            assert alias == "full"
            state = {"world": "A"*32, "session": "fresh"}
        return {"done": True}

    result = live.navigate(live.Config(TOOLS / "live.example.toml"), step, command, targets,
                           lambda: actions.append("restart"))
    assert actions == expected
    assert result.get("title") or result["session"] == "fresh"


def test_title_selection_rechecks_the_active_button_before_start(lua):
    lua.execute("""
        UEB = {streams=function() return {} end}
        local function yes() return true end
        local function label(s) return {GetText=function() return {ToString=function() return s end} end} end
        local row = {IsVisible=yes, GetAddress=function() return 7 end,
            Text_WorldName=label("Full"), Text_MultiPlay_LocalWorld=label("OFF"),
            BindedSaveDirectoryName={ToString=function() return "ABCD" end}}
        local menu = {IsVisible=yes, WBP_Title_SettingsButton_Start={IsVisible=yes, GetIsEnabled=yes}}
        function menu:OnClickedWorldButton_Internal(button)
            self.IsOpenedLocalWorldMenu=true
            self.CachedLastClickedWorldButton=button
        end
        function menu:BndEvt__WBP_Title_WorldSelect_WBP_Title_SettingsButton_Start_K2Node_ComponentBoundEvent_2_OnClicked__DelegateSignature()
            launches=launches+1
        end
        launches=0
        function FindAllOf(n)
            if n=="WBP_Title_WorldSelect_C" then return {menu} end
            if n=="WBP_Title_WorldSelect_ListContent_C" then return {row} end
        end
        function FindFirstOf()
            return {GetSelectedWorldSaveDirectoryName=function() return row.BindedSaveDirectoryName end}
        end
        function change() menu.CachedLastClickedWorldButton={GetAddress=function() return 8 end} end
    """)
    run = lua.eval("function(file, op) return pcall(assert(loadfile(file)), op, 'Full', 'ABCD') end")
    path = (Path(live.__file__).with_suffix(".lua")).as_posix()
    assert run(path, "select")[0]
    assert run(path, "start")[0]
    lua.globals().change()
    ok, error = run(path, "start")
    assert not ok and "Selection changed" in error
    assert lua.globals().launches == 1


@pytest.mark.parametrize("op", ["status", "open"])
def test_visible_title_behind_loading_screen_is_not_ready(lua, op):
    lua.execute("""
        UEB = {streams=function() return {} end}
        local function yes() return true end
        local menu = {IsVisible=yes, WBP_Title_MenuButton_StartLocalGame={IsVisible=yes, GetIsEnabled=yes}}
        function menu:BndEvt__WBP_TitleMenu_WBP_Title_MenuButton_StartLocalGame_K2Node_ComponentBoundEvent_0_OnClicked__DelegateSignature()
            clicked=true
        end
        function FindAllOf(n)
            if n=="WBP_TitleMenu_C" then return {menu} end
            if n=="WBP_LoadingScreen_C" and loading then return {{IsVisible=yes}} end
        end
        loading=true
    """)
    run = lua.eval("function(file, op) return assert(loadfile(file))(op) end")
    path = (Path(live.__file__).with_suffix(".lua")).as_posix()
    assert run(path, op).waiting and not lua.globals().clicked
    lua.globals().loading = False
    assert run(path, op).title
    assert bool(lua.globals().clicked) == (op == "open")
