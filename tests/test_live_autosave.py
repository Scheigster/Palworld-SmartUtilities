import importlib.util
from pathlib import Path

import pytest


TOOLS = Path(__file__).resolve().parents[1] / "tools"


@pytest.fixture
def scenario(lua):
    loader = lua.eval("function(path) return assert(loadfile(path))() end")
    return loader((TOOLS / "party_autosave.lua").as_posix())


def test_autosave_rejects_reordered_or_missing_members():
    spec = importlib.util.spec_from_file_location("live_autosave", TOOLS / "live_autosave.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    before = [f"pal-{i}" for i in range(9)]
    cli.verify_party(before, before, before)
    with pytest.raises(ValueError, match="different party"):
        cli.verify_party(before, before, [*before[:7], before[8], before[7]])
    with pytest.raises(ValueError, match="different party"):
        cli.verify_party(before, before, before[:5])


def test_autosave_driver_requires_the_same_open_party_menu(lua, scenario):
    exercise = lua.eval("""function(scenario)
        local context = { world = 'copy', player = 'player', token = 1, pawn_id = 2,
            controller_id = 3, holder_id = 4, box_id = 5 }
        local request = { world = 'copy', player = 'player', expires = 200 }
        local events, selected, closed = {}, false, false
        local observed = { menu = 4 }
        local run = scenario.new(request, {
            report = function(status) events[#events + 1] = status end,
            context = function() return context end,
            party = function() return { 'one', 'two', 'three', 'four', 'five',
                'six', 'seven', 'eight', 'nine' } end,
            menu = function() return observed end,
            open = function() return true end,
            select_party = function() selected = true; return true end,
            close = function() closed = true; return true end,
        })
        observed = nil
        run(100, false)
        observed = { menu = 7 }
        run(101, false)
        assert(selected)
        observed.party = 8
        run(102, false)
        run(103, true)
        assert(closed)
        observed = nil
        assert(run(104, false))
        return table.concat(events, ',')
    end""")
    assert exercise(scenario) == "opening,open,complete"


def test_autosave_driver_rejects_another_world_without_opening_a_menu(lua, scenario):
    exercise = lua.eval("""function(scenario)
        local status, issue
        local run = scenario.new({ world = 'copy', player = 'player', expires = 200 }, {
            context = function() return {world = 'original', player = 'player'} end,
            report = function(s, detail) status, issue = s, detail end,
            open = function() error('must not open anything') end,
        })
        assert(run(100, false))
        return status, issue
    end""")
    assert exercise(scenario) == ("failed", "Unexpected world or player")


def test_acknowledgement_cannot_reuse_a_reopened_party_panel(lua, scenario):
    exercise = lua.eval("""function(scenario)
        local context = { world = 'copy', player = 'player' }
        local observation, issue
        local tick = scenario.new({ world = 'copy', player = 'player', expires = 200 }, {
            context = function() return context end,
            report = function(status, data) if status == 'failed' then issue = data end end,
            party = function() return { 'one', 'two', 'three', 'four', 'five',
                'six', 'seven', 'eight', 'nine' } end,
            menu = function() return observation end,
            open = function() return true end,
            select_party = function() return true end,
            close = function() error('must not close the reopened panel') end,
        })
        tick(100, false)
        observation = { menu = 1 }
        tick(101, false)
        observation.party = 2
        tick(102, false)
        observation.party = 3
        assert(tick(103, true))
        return issue
    end""")
    assert exercise(scenario) == "Party menu closed before the autosave was verified"
