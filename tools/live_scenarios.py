from types import SimpleNamespace

import live_autosave as party_save
from palworld_live import archives, bridge as bridge, probe
from palworld_live.archives import (UID, capture, changes as changes, check_isolation,
                                    check_session as check_session, compare as compare, decode,
                                    inventory, location as location, observations, open_archive,
                                    read, same, seal, verify_observation as verify_observation, write)

SCENARIOS = ("party-autosave", "party-reload", "world-isolation")
ISOLATION = ("world-isolation",)


def check_party(events, *parties):
    if [event["state"] for event in events] != ["opening", "open", "complete"]:
        raise ValueError("Incomplete party menu sequence")
    party_save.verify_party(events[1]["data"], events[2]["data"], *parties)


def replay(folder, oodle):
    manifest = open_archive(folder)
    scenario, worlds = manifest["scenario"], manifest["worlds"]
    source = worlds["source"]
    if scenario not in (*SCENARIOS, "snapshot", "wait-save"):
        raise ValueError("Invalid archive scenario")
    if scenario.startswith("party-"):
        stages = ["before", "during"]
        if scenario == "party-reload":
            stages.extend(["exit", "return"])
        parties = [party_save.party_ids(*decode(folder / stage, source, oodle)) for stage in stages]
        if scenario == "party-reload":
            before, after = read(folder / "live-party.json")
            parties.extend([before, after])
        check_party(read(folder / "events.json"), *parties)
        return "9 party slots verified"

    def stage(name, world=source):
        path = folder / name
        origin = {"exit": "source", "other-exit": "other"}.get(name, name)
        return inventory(path, world, oodle,
                         pending_exit=scenario in SCENARIOS and name in ("source", "other"),
                         observations=observations(folder / origin) if scenario != "snapshot" else ())

    initial = stage("source")
    if scenario in SCENARIOS:
        same(initial, stage("exit"))
        if scenario in ISOLATION:
            other = stage("other", worlds["other"])
            same(other, stage("other-exit", worlds["other"]))
            check_isolation(initial, other)
        same(initial, stage("return"))
    return f"{sum(len(b['items']) for b in initial['inventory'].values())} occupied slots verified"


class Scenario(archives.Scenario):
    def bag(self, state, stage, *, fresh=False):
        observe = probe.observe
        folder, records = self.capture_bag(state, stage, observe, fresh)
        world = self.config.worlds[state["alias"]]
        return inventory(folder, world, self.config.oodle, observations=records,
                         pending_exit=self.scenario in SCENARIOS and stage != "return")

    def party(self, state):
        alias = state["alias"]
        args = SimpleNamespace(copy=self.config.files(alias)[0].parent, uid=UID, oodle=self.config.oodle,
                               artifacts=self.folder, timeout=95)
        self.driver.phase = "party-autosave"
        party_save.run(args, call=self.driver.call, include_meta=True,
                       emit=lambda event, **kw: self.driver.record(event))
        self.confirm(state)
        if self.scenario == "party-reload":
            self.leave(state, "exit")
            loaded = self.navigate("load", [alias])

            def observe():
                return self.driver.step("party", alias, loaded["session"])["party"]

            before = observe()
            capture(self.config, alias, self.folder / "return", fresh=True)
            write(self.folder / "live-party.json", [before, observe()])

    def isolation(self, initial, other):
        loaded = self.navigate("load", [other])
        current = self.bag(loaded, "other")
        check_isolation(initial, current)
        self.leave(loaded, "other-exit")

    def run(self, other=None):
        state = self.current()
        alias = state["alias"]
        worlds = {"source": self.config.worlds[alias]}
        if self.scenario in ISOLATION:
            if other not in self.config.worlds or other == alias:
                raise ValueError("Supply a different configured copy for isolation")
            self.config.check_copy(other)
            worlds["other"] = self.config.worlds[other]
        if self.scenario.startswith("party-"):
            self.party(state)
        else:
            self.folder.mkdir()
            if self.scenario == "snapshot":
                capture(self.config, alias, self.folder / "source")
                self.confirm(state)
            else:
                initial = self.bag(state, "source", fresh=self.scenario == "wait-save")
                if self.scenario in SCENARIOS:
                    self.leave(state, "exit")
                    if self.scenario in ISOLATION:
                        self.isolation(initial, other)
                    loaded = self.navigate("load", [alias])
                    self.bag(loaded, "return", fresh=True)
        seal(self.folder, self.scenario, worlds)
        self.driver.phase = "verify"
        return replay(self.folder, self.config.oodle)
