import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import live_scenarios as scenarios
from palworld_live import driver as live
from slib_tools import LIVE_TOOLS, PALWORLD_MODS


def test_missing_party_event_or_reordered_party_cannot_pass_replay():
    party = list("abcdefghi")
    events = [{"state": "opening"}, {"state": "open", "data": party},
              {"state": "complete", "data": party}]
    scenarios.check_party(events, party, party)
    with pytest.raises(ValueError):
        scenarios.check_party(events[:-1], party, party)
    with pytest.raises(ValueError):
        scenarios.check_party(events, party, party[::-1])


def test_isolation_refuses_same_copy_before_recording(tmp_path):
    state = {"alias": "full", "session": "one"}
    config = SimpleNamespace(worlds={"full": {}}, check_copy=lambda alias: None)

    def travel(action, targets):
        assert action == "status"
        return state

    runner = scenarios.Scenario(SimpleNamespace(config=config), travel, tmp_path / "run", "world-isolation")
    with pytest.raises(ValueError, match="different configured copy"):
        runner.run("full")
    assert not runner.folder.exists()


def test_shared_driver_and_example_config_resolve_from_palworld_mods():
    config = live.Config(LIVE_TOOLS / "live.example.toml")
    assert "full" in config.worlds
    assert live.default_config(Path(__file__).resolve().parents[1]) == PALWORLD_MODS / "live.local.toml" or (
        Path(__file__).resolve().parents[1] / "live.local.toml"
    ).is_file()
