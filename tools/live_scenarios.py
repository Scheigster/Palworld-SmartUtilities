"""Record and replay Palworld checks without storing live Unreal references."""
import hashlib
import json
from pathlib import Path
import re
import time
from types import SimpleNamespace

import live_autosave as bridge
import pouch_pair_save as pairs
import pouch_probe as probe
import pouch_save as saves

UID = "0" * 31 + "1"
PLAYER = "0-0-0-1"
SCENARIOS = ("party-autosave", "party-reload", "world-isolation", "pouch-persistence",
             "pouch-world-isolation", "pouch-uninstall")
ISOLATION = ("world-isolation", "pouch-world-isolation")
PAIR = ("pouch-persistence", "pouch-world-isolation")


def changes(before, after):
    if before["world"] != after["world"]:
        raise ValueError("Cannot compare inventories from different worlds")

    def slots(state):
        result = {}
        for name, bag in state["inventory"].items():
            result[name] = [bag["id"], bag["capacity"]]
            for item in bag["items"]:
                result[f"{name}[{item['slot']}]"] = item
        return result

    left, right = slots(before), slots(after)
    return {key: [left.get(key), right.get(key)] for key in sorted(left.keys() | right.keys())
            if left.get(key) != right.get(key)}


def location(root, name):
    if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", name)
            or re.fullmatch("con|prn|aux|nul|com[0-9]|lpt[0-9]", name, re.I)):
        raise ValueError("Invalid archive label")
    folder = root / name
    if folder.resolve() != root.resolve() / name:
        raise ValueError("Archive link outside report directory")
    return folder


def hashes(folder):
    result = {}
    for file in folder.rglob("*"):
        if file.is_file() and file != folder / "manifest.json":
            with file.open("rb") as stream:
                result[file.relative_to(folder).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def seal(folder, scenario, worlds):
    manifest = dict(scenario=scenario, worlds=worlds, files=hashes(folder))
    with (folder / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def open_archive(folder):
    manifest = read(folder / "manifest.json")
    if manifest["files"] != hashes(folder):
        raise ValueError("Archive files changed since capture")
    return manifest


def check_party(events, *parties):
    if [event["state"] for event in events] != ["opening", "open", "complete"]:
        raise ValueError("Incomplete party menu sequence")
    bridge.verify_party(events[1]["data"], events[2]["data"], *parties)


def check_session(world, before, after):
    session = before["session"]
    if (session != after["session"] or session["world"] != world or session["player"] != PLAYER):
        raise ValueError("Unexpected session across inventory capture")


def decode(folder, world, oodle):
    level, user, meta = (bridge.decompress(oodle, (folder / name).read_bytes())
                         for name in ("Level.sav", f"{UID}.sav", "LevelMeta.sav"))
    if saves.world_name(meta) != world["name"]:
        raise ValueError("Archive copy name mismatch")
    return level, user


def verify_observation(observation, bags, instances, *, pending_exit=False):
    # World eggs can respawn on load. The exit file must verify the live set.
    if pending_exit:
        if observation["inventory"] != bags:
            raise ValueError("Inventory differs between memory and save")
        probe.verify_saved_items(bags, instances)
    else:
        probe.verify_inventory(observation, bags, instances)


def inventory(folder, world, oodle, *, pair=False, removed=False, observations=(), pending_exit=False):
    level, user = decode(folder, world, oodle)
    containers = saves.container_records(level)
    bags = saves.inventory(containers, user, UID)
    instances, _ = saves.dynamic_items(level, containers)
    probe.verify_saved_items(bags, instances)
    result = dict(world=world["guid"], inventory=bags)
    if pair:
        result["pair"] = pairs.pair(level, world["guid"], inventory_ids=[b["id"] for b in bags.values()])
        probe.ownership(result["pair"], "PalSphere_Tera")
    if removed:
        pairs.verify_removed(level, user)
    if observations:
        before, after = observations
        check_session(world["guid"], before, after)
        for observation in observations:
            verify_observation(observation, bags, instances, pending_exit=pending_exit)
            if pair:
                pairs.verify_live(observation, result["pair"])
        if pair and before["pair"] != after["pair"]:
            raise ValueError("Live pouch containers changed")
    return result


def check_isolation(source, other, absent=()):
    if source["world"] == other["world"] or source["inventory"] == other["inventory"]:
        raise ValueError("Isolation needs distinct worlds and distinguishable inventories")
    if "pair" in source and sorted(absent) != sorted(source["pair"]["children"]):
        raise ValueError("Missing negative pouch lookups")


def observations(folder):
    return [read(folder / name) for name in ("before.json", "after.json")]


def same(source, current):
    delta = changes(source, current)
    if delta:
        raise ValueError(f"Inventory changed at {next(iter(delta))} ({len(delta)} changes)")
    if "pair" in source:
        if probe.ownership(source["pair"], "PalSphere_Tera") != probe.ownership(current["pair"], "PalSphere_Tera"):
            raise ValueError("Pouch ownership, position or contents changed")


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
        parties = [bridge.party_ids(*decode(folder / stage, source, oodle)) for stage in stages]
        if scenario == "party-reload":
            before, after = read(folder / "live-party.json")
            parties.extend([before, after])
        check_party(read(folder / "events.json"), *parties)
        return "9 party slots verified"

    def stage(name, world=source, pair=scenario in PAIR, removed=scenario == "pouch-uninstall"):
        path = folder / name
        origin = {"exit": "source", "other-exit": "other"}.get(name, name)
        return inventory(path, world, oodle, pair=pair, removed=removed,
                         pending_exit=scenario in SCENARIOS and name in ("source", "other"),
                         observations=observations(folder / origin) if scenario != "snapshot" else ())

    initial = stage("source")
    if scenario in SCENARIOS:
        same(initial, stage("exit"))
        if scenario in ISOLATION:
            other = stage("other", worlds["other"], pair=False, removed=scenario in PAIR)
            same(other, stage("other-exit", worlds["other"], pair=False, removed=scenario in PAIR))
            check_isolation(initial, other, read(folder / "absent.json") if scenario in PAIR else ())
        same(initial, stage("return"))
    return f"{sum(len(b['items']) for b in initial['inventory'].values())} occupied slots verified"


def save_time(folder, oodle):
    meta = bridge.decompress(oodle, (folder / "LevelMeta.sav").read_bytes())
    raw, _ = saves._field(meta, "Timestamp", "Struct", "DateTime")
    ticks = int.from_bytes(raw, "little", signed=True)
    if len(raw) != 8 or ticks <= 0:
        raise ValueError("Invalid world save timestamp")
    return ticks


def audit_pouch(baseline, comparison, oodle):
    """Reconcile a fresh pre-drain audit with the subsequent save or uninstall replay."""
    first, last = open_archive(baseline), open_archive(comparison)
    if (first["scenario"] != "wait-save" or last["scenario"] not in ("wait-save", "pouch-uninstall")
            or first["worlds"] != last["worlds"]):
        raise ValueError("Expected fresh pouch archives from the same copy")
    world = first["worlds"]["source"]
    replay(baseline, oodle)
    replay(comparison, oodle)
    level, player = decode(baseline / "source", world, oodle)
    bags = saves.inventory(saves.container_records(level), player, UID)
    common = bags["Common"]["id"]
    audit = pairs.evacuation(level, world["guid"], [bag["id"] for bag in bags.values()], common)
    stages = ("source", "exit", "return") if last["scenario"] == "pouch-uninstall" else ("source",)
    previous = save_time(baseline / "source", oodle)
    for stage in stages:
        stamp = save_time(comparison / stage, oodle)
        if stamp <= previous:
            raise ValueError("Pouch saves are not in chronological order")
        previous = stamp
        clean, current = decode(comparison / stage, world, oodle)
        pairs.verify_evacuated(clean, world["guid"], common, audit, player=current)
        pairs.verify_retired(player, current)
    return (f"pouches removed: {len(audit['children'])} | spheres conserved: {sum(audit['totals'].values())} | "
            f"saves verified: {len(stages)}")


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)


def capture(config, alias, folder, *, fresh=False, expected=None):
    files = config.files(alias)
    reference = bridge.signature(files)
    deadline = time.monotonic() + (95 if fresh else 5)
    while time.monotonic() < deadline:
        stamp = bridge.signature(files)
        if expected is not None and stamp != expected:
            raise ValueError("Exit save changed before capture")
        if not fresh or all(now[0] > old[0] for now, old in zip(stamp, reference)):
            time.sleep(0.35 if fresh else 0.05)
            if bridge.copy_snapshot(files, folder, config.oodle, stamp) is not None:
                return
        time.sleep(0.25)
    raise TimeoutError("No complete stable save")


def compare(config, labels, driver):
    states = []
    for label in labels:
        folder = location(config.artifacts, label)
        manifest = open_archive(folder)
        if manifest["scenario"] not in ("snapshot", "wait-save"):
            raise ValueError("Diff requires snapshots or wait-save captures")
        states.append(inventory(folder / "source", manifest["worlds"]["source"], config.oodle))
    delta = changes(*states)
    driver.record("diff", changes=delta)
    return f"{len(delta)} inventory changes" + (f", first {next(iter(delta))}" if delta else "")


class Scenario:
    def __init__(self, driver, navigate, folder, scenario):
        self.driver = driver
        self.config = driver.config
        self.navigate = navigate
        self.folder = folder
        self.scenario = scenario

    def current(self):
        state = self.navigate("status", [])
        if state.get("title") or state.get("menu"):
            raise ValueError("Load a reserved copy with menus closed")
        self.config.check_copy(state["alias"])
        return state

    def confirm(self, state):
        if self.current()["session"] != state["session"]:
            raise ValueError("Session changed during capture")

    def leave(self, state, stage):
        self.confirm(state)
        self.navigate("title", [], expected_session=state["session"])
        capture(self.config, state["alias"], self.folder / stage, expected=self.driver.exit_stamp)

    def bag(self, state, stage, *, fresh=False):
        folder = self.folder / stage
        pair = self.scenario in PAIR and stage != "other"
        world = self.config.worlds[state["alias"]]
        self.driver.phase = stage
        before = probe.observe(self.driver.call, state["world"], PLAYER, pair=pair)
        capture(self.config, state["alias"], folder, fresh=fresh)
        write(folder / "before.json", before)
        self.confirm(state)
        after = probe.observe(self.driver.call, state["world"], PLAYER, pair=pair)
        write(folder / "after.json", after)
        self.driver.phase = stage
        return inventory(folder, world, self.config.oodle, pair=pair, observations=(before, after),
                         pending_exit=self.scenario in SCENARIOS and stage != "return",
                         removed=self.scenario == "pouch-uninstall" or (stage == "other" and self.scenario in PAIR))

    def party(self, state):
        alias = state["alias"]
        args = SimpleNamespace(copy=self.config.files(alias)[0].parent, uid=UID, oodle=self.config.oodle,
                               artifacts=self.folder, timeout=95)
        self.driver.phase = "party-autosave"
        bridge.run(args, call=self.driver.call, include_meta=True,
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
        absent = []
        if self.scenario in PAIR:
            script = bridge.lua_text(Path(probe.__file__).with_suffix(".lua").as_posix())
            ids = ",".join(bridge.lua_text(probe.guid(key)) for key in initial["pair"]["children"])
            absent = self.driver.call(f"""
                local ctx = require("SmartUtility.ue4ss_adapter").get_context()
                return assert(loadfile({script}))().absent(ctx, {bridge.lua_text(loaded['world'])},
                    "{PLAYER}", {{{ids}}})
            """)
            write(self.folder / "absent.json", absent)
        check_isolation(initial, current, absent)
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
                    command = "restart" if self.scenario == "pouch-uninstall" else "load"
                    loaded = self.navigate(command, [alias])
                    self.bag(loaded, "return", fresh=True)
        seal(self.folder, self.scenario, worlds)
        self.driver.phase = "verify"
        return replay(self.folder, self.config.oodle)
