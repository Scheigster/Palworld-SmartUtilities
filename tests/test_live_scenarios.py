import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import live_scenarios as scenarios


def test_diff_reports_only_changed_slots_and_rejects_another_world():
    old = {"world": "one", "inventory": {"Common": {"id": "bag", "capacity": 4,
           "items": [{"slot": 2, "count": 7}, {"slot": 3, "count": 1}]}}}
    new = {"world": "one", "inventory": {"Common": {"id": "bag", "capacity": 4,
           "items": [{"slot": 2, "count": 6}, {"slot": 3, "count": 1}]}}}
    assert scenarios.changes(old, new) == {
        "Common[2]": [{"slot": 2, "count": 7}, {"slot": 2, "count": 6}]}
    with pytest.raises(ValueError, match="world"):
        scenarios.changes(old, dict(new, world="other"))


@pytest.mark.parametrize("name", ["../x", "..", "C:/world", "a/b", "con", ""])
def test_unsafe_capture_label_rejected(tmp_path, name):
    with pytest.raises(ValueError):
        scenarios.location(tmp_path, name)


def test_archive_rejects_modified_save_and_never_replaces_existing_capture(tmp_path):
    folder = scenarios.location(tmp_path, "baseline")
    folder.mkdir()
    level = folder / "Level.sav"
    level.write_bytes(b"old")
    scenarios.seal(folder, "snapshot", {"source": {"name": "Full", "guid": "A"*32}})
    assert scenarios.open_archive(folder)["scenario"] == "snapshot"
    level.write_bytes(b"new")
    with pytest.raises(ValueError, match="changed"):
        scenarios.open_archive(folder)
    with pytest.raises(FileExistsError):
        scenarios.seal(folder, "snapshot", {})


def test_missing_party_event_or_reordered_party_cannot_pass_replay():
    party = list("abcdefghi")
    events = [{"state": "opening"}, {"state": "open", "data": party},
              {"state": "complete", "data": party}]
    scenarios.check_party(events, party, party)
    with pytest.raises(ValueError):
        scenarios.check_party(events[:-1], party, party)
    with pytest.raises(ValueError):
        scenarios.check_party(events, party, party[::-1])


def test_session_and_world_must_match_each_observation():
    first = {"session": {"world": "full", "player": "0-0-0-1", "pawn": "1"}}
    scenarios.check_session("full", first, first)
    with pytest.raises(ValueError):
        scenarios.check_session("secondary", first, first)
    with pytest.raises(ValueError):
        scenarios.check_session("full", first, {"session": dict(first["session"], pawn="2")})


def test_isolation_needs_distinct_world_and_inventory_witness():
    first = {"world": "full", "inventory": {"Common": {"id": "shared", "items": []}}}
    second = {"world": "other", "inventory": {"Common": {"id": "shared", "items": [1]}}}
    scenarios.check_isolation(first, second)
    with pytest.raises(ValueError):
        scenarios.check_isolation(first, dict(first, world="other"))
    with pytest.raises(ValueError):
        scenarios.check_isolation(first, dict(second, world="full"))


def test_pouch_isolation_requires_both_negative_lookups():
    first = {"world": "full", "inventory": {}, "pair": {"children": {"A": [], "B": []}}}
    second = {"world": "other", "inventory": {"Common": {}}}
    scenarios.check_isolation(first, second, ["B", "A"])
    for absent in ([], ["A"], ["A", "A"]):
        with pytest.raises(ValueError):
            scenarios.check_isolation(first, second, absent)


def test_observations_use_exit_file_when_load_regenerates_world_eggs():
    live_egg = {"created": "0"*32, "local": "A"*32, "static": "PalEgg_Leaf_01"}
    observation = {"inventory": {}, "eggs": [live_egg]}
    fresh = {("0"*32, "A"*32): "PalEgg_Leaf_01"}
    stale = {("0"*32, "B"*32): "PalEgg_Leaf_01"}
    scenarios.verify_observation(observation, {}, stale, pending_exit=True)
    scenarios.verify_observation(observation, {}, fresh)
    with pytest.raises(ValueError, match="egg"):
        scenarios.verify_observation(observation, {}, stale)
    with pytest.raises(ValueError, match="Inventory"):
        scenarios.verify_observation(dict(observation, inventory={"wrong": {}}), {}, stale, pending_exit=True)


def test_pouch_lookup_requires_both_manager_reads_to_confirm_absence(lua):
    probe = lua.eval("function(path) return assert(loadfile(path))() end")(
        (Path(scenarios.probe.__file__).with_suffix(".lua")).as_posix())
    run = lua.eval("""function(probe, found)
        local manager = {
            IsValid=function() return true end,
            GetContainer=function() return {IsValid=function() return false end} end,
            TryGetContainer=function() return found end,
        }
        function StaticFindObject() return {GetItemContainerManager=function() return manager end} end
        local ctx = {world="full", player="host", pc={HasAuthority=function() return true end}}
        return pcall(probe.absent, ctx, "full", "host", {string.rep("A",32),string.rep("B",32)})
    end""")
    assert run(probe, False)[0]
    assert not run(probe, True)[0]
    assert not run(probe, None)[0]


def test_exit_capture_refuses_another_save_cycle(tmp_path):
    from types import SimpleNamespace
    files = [tmp_path / name for name in ("level", "player", "meta")]
    for file in files:
        file.write_bytes(b"old")
    stamp = scenarios.bridge.signature(files)
    files[0].write_bytes(b"rewritten")
    with pytest.raises(ValueError, match="Exit save changed"):
        scenarios.capture(SimpleNamespace(files=lambda alias: files), "full", tmp_path / "exit", expected=stamp)
    assert not (tmp_path / "exit").exists()


def test_pawn_change_between_capture_and_navigation_stops_before_escape():
    import live
    config = live.Config(Path(live.__file__).with_name("live.example.toml"))

    def step(action, alias, session):
        assert action == "status"
        return {"world": "A"*32, "session": "replacement"}

    with pytest.raises(ValueError, match="Session changed"):
        live.navigate(config, step, "title", [], expected_session="origin")


def test_isolation_refuses_same_copy_before_recording(tmp_path):
    from types import SimpleNamespace
    state = {"alias": "full", "session": "one"}
    config = SimpleNamespace(worlds={"full": {}}, check_copy=lambda alias: None)

    def travel(action, targets):
        assert action == "status"
        return state

    runner = scenarios.Scenario(SimpleNamespace(config=config), travel, tmp_path / "run", "world-isolation")
    with pytest.raises(ValueError, match="different configured copy"):
        runner.run("full")
    assert not runner.folder.exists()
