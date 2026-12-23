import pytest
from prerelease import plan


def test_resume_in_protocol_order_and_reject_bad_selections():
    assert plan.select("L11,L10") == ["L10", "L11"]
    assert plan.select("restarts") == ["L12", "C2", "L13a", "L13b", "L14"]
    for bad in ("L13", "populated,L10", "L11,", "offline,L2"):
        with pytest.raises(ValueError):
            plan.select(bad)


def test_report_preserves_first_failure_and_previous_notes(tmp_path):
    import json

    from prerelease.evidence import Report

    path = tmp_path / "report.md"
    path.write_text("existing L9 evidence")
    first = Report(tmp_path)
    assert first.check("L10", lambda _: 1 / 0, live=True) == "FAIL"
    second = Report(tmp_path)
    assert second.check("L10", lambda _: None, live=True) == "REVIEW"
    assert json.loads((first.attempt / "L10.json").read_text())["status"] == "FAIL"
    assert path.read_text().startswith("existing L9 evidence")
    assert path.read_text().count("| L10 |") == 2


def test_resume_migrated_run_in_private_storage(tmp_path):
    import subprocess

    from prerelease.evidence import Report, private

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".tmp/\ndocs-local/\n")
    old = tmp_path / "docs-local/pre-release/rc"
    Report(old).record("L1", "PASS", 1, {})
    new = tmp_path / ".tmp/pre-release/rc"
    new.parent.mkdir(parents=True)
    old.rename(new)
    resumed = Report(private(tmp_path, "rc"))
    resumed.record("L2", "REVIEW", 1, {})
    assert resumed.path == new
    assert "| L1 | PASS" in resumed.report.read_text(encoding="utf-8")
    assert len(list(new.glob("attempt-*"))) == 2


def test_private_evidence_rejects_escape_and_savegames(tmp_path):
    from prerelease.evidence import private

    for name in ("../outside", "SaveGames", "sub/file", "."):
        with pytest.raises(ValueError):
            private(tmp_path, name)


def test_l1_hashes_match_before_and_after_and_detect_unexpected_files(tmp_path):
    from types import SimpleNamespace

    from prerelease import backup

    guid = "A" * 32
    save = tmp_path / guid
    (save / "Players").mkdir(parents=True)
    for path in ["Level.sav", "LevelMeta.sav", "Players/" + "0" * 31 + "1.sav"]:
        (save / path).write_bytes(b"fixture")
    mods = tmp_path / "Mods"
    (mods / "SmartUtilities").mkdir(parents=True)
    (mods / "SmartUtilities/enabled.txt").touch()
    (mods / "mods.txt").write_bytes(b"enabled")
    config = SimpleNamespace(ue4ss=tmp_path, files=lambda _: [save / "Level.sav"])
    folder = tmp_path / "private"
    backup.snapshot(config, folder)
    (save / "extra").touch()
    with pytest.raises(ValueError, match="World differs"):
        backup.verify(folder, guid, config)
    with pytest.raises(ValueError, match="Wrong backup"):
        backup.verify(folder, "B" * 32)
    (folder / "world/Level.sav").write_bytes(b"damaged")
    with pytest.raises(ValueError, match="Damaged"):
        backup.verify(folder, guid)


def test_only_configured_testings_may_reach_copy_check():
    from types import SimpleNamespace

    from prerelease.live import target

    calls = []
    config = SimpleNamespace(worlds={"testings": {"name": "Testings", "guid": "A" * 32}}, check_copy=calls.append)
    target(config, "A" * 32)
    with pytest.raises(ValueError):
        target(config, "B" * 32)
    config.worlds["second"] = {"name": "Other", "guid": "C" * 32}
    with pytest.raises(ValueError):
        target(config, "A" * 32)
    assert calls == ["testings"]


def test_wait_stops_on_bad_read_and_never_retries_an_action():
    from prerelease.session import wait_until

    values = iter([None, 42])
    assert wait_until(lambda: next(values)) == 42
    with pytest.raises(TimeoutError):
        wait_until(lambda: False, timeout=0)
    with pytest.raises(ZeroDivisionError):
        wait_until(lambda: 1 / 0)


def test_perf_baseline_is_specific_to_build_revision_route_and_collectors():
    from prerelease.perf import cache_key

    args = ["build", "ref", "route", 30, "collector"]
    assert len({cache_key(*args), *(cache_key(*args[:i], "different", *args[i + 1 :]) for i in range(5))}) == 6


def test_duplicate_occupants_are_rejected_even_across_containers():
    from prerelease.checks import occupants

    party = {"capacity": 1, "slots": {"0": "one"}}
    empty = {"capacity": 1, "slots": []}
    with pytest.raises(ValueError, match="duplicate"):
        occupants({"party": party, "box": empty, "workers": [party]})


def test_lua_probes_compile_and_delayed_input_rechecks_pawn(lua):
    from conftest import REPO_ROOT
    from prerelease.session import lua as encode

    path = REPO_ROOT / "tools/prerelease"
    for script in path.glob("*.lua"):
        lua.execute(f"assert(loadfile({encode(script.as_posix())}))")
    lua.globals().script = (path / "probe.lua").as_posix()
    lua.execute("""
        local c = {world="world", player="0-0-0-1", token=3, box_id=4, pawn_id=1, controller_id=2,
                   pc={HasAuthority=function() return true end}}
        package.loaded["SLib.context"] = {get_context=function() return c end}
        package.loaded["SmartUtilities.ue4ss_adapter"] = {
            menu_open=function() return false end,
            tool_snapshot=function() return {id="tools",bag_id="bag",address=10,bag_address=11} end}
        package.loaded["SmartUtilities.sphere_prompt"] = {}
        local events = {}
        package.loadlib = function(_, k)
            return function() if k ~= "ready" then events[#events+1]=k end return true end
        end
        UEB = {streams=function() return {} end}
        local callback
        function ExecuteInGameThreadWithDelay(_, fn) callback=fn end
        assert(loadfile(script))(".", ".", "world", "", "", "world:0-0-0-1:1:2:3:4", "gesture",
            {id="trace",events={{1,"a_down"}},expires=os.time()+5})
        c.pawn_id=9
        callback()
        assert(UEB.su_trace.error and #events == 0)
    """)


def test_package_rejects_even_checksummed_runner_leak(tmp_path):
    import zipfile

    from prerelease.evidence import digest
    from prerelease.offline import verify_packages

    path = tmp_path / "SmartUtilities-v1.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("Mods/SmartUtilities/tools/prerelease/runner.py", "")
    (tmp_path / "SHA256SUMS.txt").write_text(f"{digest(path)}  {path.name}")
    with pytest.raises(ValueError, match="Unexpected runtime"):
        verify_packages(tmp_path, tmp_path / "staging", {"SmartUtilities": tmp_path})


def test_reset_swaps_only_reserved_world_and_rolls_back_if_markers_differ(tmp_path):
    from types import SimpleNamespace

    from prerelease import backup

    guid = "A" * 32
    save = tmp_path / "SaveGames" / "account" / guid
    (save / "Players").mkdir(parents=True)
    for name in ("Level.sav", "LevelMeta.sav", "Players/" + "0" * 31 + "1.sav"):
        (save / name).write_bytes(b"old")
    mods = tmp_path / "UE4SS/Mods"
    (mods / "SmartUtilities").mkdir(parents=True)
    journal = mods / "SmartUtilities/state_store.json"
    journal.write_bytes(b"old")
    config = SimpleNamespace(ue4ss=mods.parent, files=lambda _: [save / "Level.sav"])
    folder = tmp_path / "private"
    backup.snapshot(config, folder)
    (save / "Level.sav").write_bytes(b"new")
    journal.write_bytes(b"new")
    (mods / "other").mkdir()
    with pytest.raises(ValueError, match="markers"):
        backup.restore(config, folder, guid, "one", checkpoint=True)
    assert (save / "Level.sav").read_bytes() == journal.read_bytes() == b"new"
    (mods / "other").rmdir()
    retained = backup.restore(config, folder, guid, "two", checkpoint=True)
    assert len(retained) == 2
    assert (save / "Level.sav").read_bytes() == journal.read_bytes() == b"old"
    assert (tmp_path / "SU-two" / (guid + ".old") / "Level.sav").read_bytes() == b"new"


def test_title_matrix_scales_with_dialog_diff(monkeypatch):
    from prerelease import startup

    assert len(startup.cases(None)) == 6
    for name, count in (("Deploy-Mod.ps1", 2), ("dependency_dialog.lua", 6), ("native_dialog.lua", 6)):
        monkeypatch.setattr(startup.subprocess, "check_output", lambda *a, change=name, **kw: change)
        assert len(startup.cases("published")) == count


def test_sphere_cycle_stops_at_target_change():
    from prerelease.checks import sphere

    class Session:
        sent = 0

        def call(self, action):
            assert action == "sphere"
            return {
                "target": str(self.sent),
                "current": "a",
                "counts": {},
                "loadout": "id",
                "pick": {"id": "b", "owned": ["a", "b", "c"], "already_selected": False},
                "binding": {"keys": ["Two"]},
            }

        def gesture(self, events, target):
            self.sent += 1

    session = Session()
    with pytest.raises(ValueError, match="target"):
        sphere(session, {}, "cycle")
    assert session.sent == 1


def test_resume_reserves_one_mailbox_and_stops_before_reload(monkeypatch, tmp_path):
    from contextlib import contextmanager
    from types import SimpleNamespace

    from prerelease import live
    from prerelease.evidence import Report

    guid = "A" * 32
    calls = []
    config = SimpleNamespace(
        ue4ss=tmp_path,
        steam=tmp_path / "steam",
        worlds={"testings": {"name": "Testings", "guid": guid}},
        check_copy=lambda alias: calls.append(alias),
    )
    config.steam.touch()
    for mod in ("UEBridge", "SLib", "SmartUtilities"):
        root = tmp_path / "Mods" / mod
        root.mkdir(parents=True)
        (root / "enabled.txt").touch()

    @contextmanager
    def lock(_):
        calls.append("reserve")
        try:
            yield
        finally:
            calls.append("release")

    class Fixture:
        def __init__(self, config, report):
            self.driver = SimpleNamespace()
            self.mods = config.ue4ss / "Mods"

        def attach(self):
            return {"alias": "testings"}

        def call(self, operation):
            calls.append(operation)
            if operation == "sphere":
                raise TimeoutError("unknown target")
            return {}

    monkeypatch.setattr(live.driver, "Config", lambda _: config)
    monkeypatch.setattr(live.bridge, "reserve", lock)
    monkeypatch.setattr(live.backup, "verify", lambda *_: tmp_path)
    monkeypatch.setattr(live, "version", lambda _: "1.2.0")
    monkeypatch.setattr(live, "Session", Fixture)
    args = SimpleNamespace(project=tmp_path, guid=guid, action="inspect", ready=True)
    assert live.run(Report(tmp_path), ["L10", "L11"], args) == ["BLOCKED"]
    assert calls == ["reserve", "testings", "status", "sphere", "release"]


def test_parallel_offline_jobs_finish_after_pytest_failure(tmp_path, monkeypatch):
    from threading import Barrier
    from types import SimpleNamespace

    from prerelease import offline
    from prerelease.evidence import Report

    barrier = Barrier(3)
    commands = []

    def execute(command, **_):
        commands.append(list(map(str, command)))
        barrier.wait(timeout=4)
        return offline.subprocess.CompletedProcess(command, int("pytest" in command))

    monkeypatch.setattr(offline.subprocess, "run", execute)
    monkeypatch.setattr(offline, "minhook", lambda: tmp_path)
    monkeypatch.setattr(offline, "digest", lambda _: "same")
    monkeypatch.setattr(offline, "verify_packages", lambda *_: {"SmartUtilities-v2.zip": "ok"})
    monkeypatch.setattr(offline.importlib.util, "find_spec", lambda _: None)
    args = SimpleNamespace(exe="fixture", packages=None, version="2")
    report = Report(tmp_path)
    assert offline.run(report, plan.select("offline"), args) == ["FAIL", "PASS", "PASS"]
    assert "-n" not in next(c for c in commands if "pytest" in c)
    assert len(list(report.attempt.glob("O*.json"))) == 3


@pytest.mark.parametrize("selected", [True, False])
def test_sphere_cycle_checks_two_manual_steps_and_wraps(selected):
    from prerelease.checks import sphere

    class Session:
        index = 0

        def call(self, action):
            assert action == "sphere"
            return {
                "target": "one",
                "current": sequence[self.index],
                "counts": {},
                "loadout": "id",
                "pick": {"id": "c", "owned": ["a", "b", "c"], "already_selected": selected},
                "binding": {"keys": ["Two"]},
            }

        def gesture(self, events, target):
            self.index += 1

    sequence = ["c", "a", "b"] if selected else ["a", "c", "a", "b"]
    data = {}
    sphere(Session(), data, "cycle")
    assert [row["current"] for row in data["steps"]] == sequence[1:]


@pytest.mark.parametrize("failure", ["menu", "pawn", "desktop", "sample"])
def test_failed_gesture_releases_only_held_buttons_in_same_session(lua, failure):
    from conftest import REPO_ROOT

    lua.globals().script = (REPO_ROOT / "tools/prerelease/probe.lua").as_posix()
    lua.globals().failure = failure
    emitted = lua.execute("""
        local c = {world="world", player="0-0-0-1", token=3, box_id=4, pawn_id=1, controller_id=2,
                   pawn={}, pc={HasAuthority=function() return true end},
                   holder={GetSpawnedOtomoID=function() return -1 end, GetSelectedOtomoID=function() return 0 end}}
        local menu, ready, bad_read = false, true, false
        package.loaded["SLib.context"] = {get_context=function() return c end}
        package.loaded["SLib.input"] = {dash_hold=function() return false end, frame_ms=function() return 1 end}
        package.loaded["SmartUtilities.ue4ss_adapter"] = {
            menu_open=function() return menu end, on_utility_mount=function() return false end,
            selected_weapon_index=function() assert(not bad_read, "bad read") return 0 end,
            tool_snapshot=function() return {id="tools",bag_id="bag",address=10,bag_address=11} end}
        package.loaded["SmartUtilities.sphere_prompt"] = {}
        local events, callbacks = {}, {}
        package.loadlib = function(_, k)
            return function()
                if k == "ready" then return ready end
                events[#events+1] = k
                return true
            end
        end
        UEB = {streams=function() return {} end}
        function ExecuteInGameThreadWithDelay(_, fn) callbacks[#callbacks+1] = fn end
        assert(loadfile(script))(".", ".", "world", "", "", "world:0-0-0-1:1:2:3:4", "gesture",
            {id="trace",events={{1,"alt_down"},{2,"scroll_down"},{3,"a_down"},{4,"sample"},
                                {5,"scroll_up"},{6,"a_up"},{7,"alt_up"}},expires=os.time()+5})
        callbacks[1]()
        callbacks[2]()
        bad_read = failure == "sample"
        callbacks[3]()
        menu = failure == "menu"
        if failure == "pawn" then c.pawn_id = 9 end
        ready = failure ~= "desktop"
        for i=4,#callbacks do callbacks[i]() end
        assert(UEB.su_trace.error)
        return table.concat(events, ",")
    """)
    expected = "alt_down,scroll_down,a_down"
    if failure in ("menu", "sample"):
        expected += ",a_up,alt_up"
    assert emitted == expected
