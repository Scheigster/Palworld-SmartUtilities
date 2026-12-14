"""Observe vanilla item identities and check the sphere pouch ownership experiment."""

import json
from pathlib import Path
import re
import struct
import time

import live_autosave as live
import pouch_save

ZERO = "0" * 32


def guid(value, *, allow_zero=False):
    if not isinstance(value, str) or not re.fullmatch("[0-9A-F]{32}", value) or (value == ZERO and not allow_zero):
        raise ValueError("Missing or invalid GUID")
    return value


def ownership(state, sphere):
    """Only accept independently resolved children, including any orphans in the experiment."""
    links, locations = {}, {}
    children = state["children"]
    for pouch in state["pouches"]:
        identity = guid(pouch.get("created"), allow_zero=True), guid(pouch.get("local"))
        child, parent = guid(pouch.get("child")), guid(pouch.get("parent"))
        slot = pouch.get("slot")
        if (pouch.get("static") != "SmartUtility_SpherePouch"
                or type(pouch.get("count")) is not int or pouch["count"] != 1
                or type(slot) is not int or slot < 0 or parent in children or identity in locations):
            raise ValueError("Invalid or duplicate pouch")
        locations[identity] = parent, slot
        piles = children.get(child)
        if not piles or len(piles) != 1:
            raise ValueError("Expected one stack per resolved child container")
        name, count = piles[0]
        if name != sphere or type(count) is not int:
            raise ValueError("Unexpected sphere type or quantity")
        links[identity] = child, count
    if (len(locations) != 2 or len(set(locations.values())) != 2 or len(children) != 2
            or {child for child, _ in links.values()} != set(children)):
        raise ValueError("Expected two distinct locations, identities and exclusive children")
    if {count for _, count in links.values()} != {3, 7}:
        raise ValueError("Expected stacks of 3 and 7 identical spheres")
    return (guid(state.get("world")), links), locations


def verify_ownership(before, transferred, reloaded, sphere="PalSphere_Tera"):
    reference, start = ownership(before, sphere)
    moved, end = ownership(transferred, sphere)
    restored, current = ownership(reloaded, sphere)
    if moved != reference or restored != reference:
        raise ValueError("Dynamic item / container / stack association changed")
    if start == end or end != current:
        raise ValueError("Transfer missing or lost on reload")


def verify_move(before, after):
    """Compare two decoded saves for one vanilla move to an empty Common slot."""
    old, new = before["Common"]["items"], after["Common"]["items"]
    removed = [item for item in old if item not in new]
    added = [item for item in new if item not in old]
    if len(removed) != 1 or len(added) != 1:
        raise ValueError("Expected one moved item")
    source, target = removed[0], added[0]
    guid(source["created"], allow_zero=True)
    guid(source["local"])
    if (source["count"] != 1 or target != {**source, "slot": target["slot"]}
            or after != {**before, "Common": {**before["Common"], "items": new}}):
        raise ValueError("Inventory or identity changed during the move")
    return source["slot"], target["slot"]


def verify_saved_items(saved, instances):
    seen, containers = set(), set()
    for name, container in saved.items():
        key = guid(container["id"])
        if key in containers:
            raise ValueError("Shared inventory container")
        containers.add(key)
        for item in container["items"]:
            identity = item["created"], item["local"]
            if identity == (ZERO, ZERO):
                continue
            if item["count"] != 1 or identity in seen or instances.get(identity) != item["static"]:
                raise ValueError(f"Unresolved or duplicate dynamic item in {name}")
            seen.add(identity)


def verify_inventory(observed, saved, instances):
    if observed["inventory"] != saved:
        raise ValueError("Inventory differs between memory and save")
    verify_saved_items(saved, instances)
    eggs = {(row["created"], row["local"]): row["static"] for row in observed["eggs"]}
    if len(eggs) != len(observed["eggs"]) or eggs != {
            key: value for key, value in instances.items() if value.startswith("PalEgg_")}:
        raise ValueError("Dynamic egg instances differ between memory and save")


def verify_chest(observed, saved, inventory):
    if not saved or observed.get("owner") != guid(saved["concrete"]):
        raise ValueError("Missing chest or unexpected container owner")
    if saved["child"] in {c["id"] for c in inventory.values()}:
        raise ValueError("Shared chest and player container")
    for key in ("model", "concrete", "child", "static", "builder", "capacity", "items"):
        if observed.get(key) != saved[key]:
            raise ValueError(f"Chest {key} differs between memory and save")


def observe(call, world, player, chest=None, pair=False):
    script = Path(__file__).with_suffix(".lua").resolve().as_posix()
    scripts = (live.ROOT / "Scripts").as_posix()
    return call(f"""
        assert(not next(UEB.streams()), "Active UEBridge streams")
        assert(not UEB.smart_utility_test or UEB.smart_utility_test().finished, "Active party test")
        local previous = package.path
        package.path = {live.lua_text(scripts + "/?.lua;")} .. previous
        local ok, adapter = pcall(require, "SmartUtility.ue4ss_adapter")
        package.path = previous
        assert(ok, adapter)
        local driver = assert(loadfile({live.lua_text(script)}))()
        return driver.observe({{world={live.lua_text(world)}, player={live.lua_text(player)},
            chest={live.lua_text(guid(chest)) if chest else "nil"}, pair={str(pair).lower()}}}, adapter.get_context())
    """)


def run(args):
    world, player = live.world_and_player(args)
    output = args.artifacts.resolve()
    if output.is_relative_to(world) or "savegames" in (part.lower() for part in output.parts):
        raise ValueError("Store the report outside SaveGames")
    files = world / "Level.sav", world / "Players" / f"{args.uid}.sav", world / "LevelMeta.sav"
    if pouch_save.world_name(live.decompress(args.oodle, files[2].read_bytes())) != args.copy_name:
        raise ValueError("Unexpected test copy name")
    args.artifacts.mkdir(parents=True, exist_ok=False)

    def record(name, state):
        (args.artifacts / name).write_text(json.dumps(state, indent=2), encoding="utf-8")

    call = live.connect(args)
    before = observe(call, world.name, player, args.chest, args.pair)
    record("before.json", before)
    reference = live.signature(files)
    deadline = time.monotonic() + args.timeout
    print("Waiting for a fresh autosave", flush=True)
    while time.monotonic() < deadline:
        stamp = live.signature(files)
        if all(new[0] > old[0] for new, old in zip(stamp, reference)):
            time.sleep(0.35)
            data = live.copy_snapshot(files, args.artifacts / "save", args.oodle, stamp)
            if data is not None:
                break
        time.sleep(0.25)
    else:
        raise TimeoutError("No complete fresh autosave")
    after = observe(call, world.name, player, args.chest, args.pair)
    record("after.json", after)
    level, user, meta = data
    if before["session"] != after["session"] or pouch_save.world_name(meta) != args.copy_name:
        raise ValueError("Session or copy changed")
    containers = pouch_save.container_records(level)
    saved = pouch_save.inventory(containers, user, args.uid.upper())
    instances, hits = pouch_save.dynamic_items(level, containers)
    record("inventory.json", saved)
    for observation in (before, after):
        verify_inventory(observation, saved, instances)
    if args.pair:
        from pouch_pair_save import pair, verify_live
        state = pair(level, world.name, inventory_ids=[entry["id"] for entry in saved.values()])
        record("pair.json", state)
        for observation in (before, after):
            verify_live(observation, state)
        if before["pair"] != after["pair"]:
            raise ValueError("Pouch containers changed during observation")
        print("Matched two distinct Common pouches with 3 and 7 Tera spheres in this snapshot.")
    if args.removed:
        from pouch_pair_save import verify_removed
        verify_removed(level)
        print("No experimental pouch records or marked children in this world snapshot.")
    if args.chest:
        from pouch_chest_save import chests
        target = chests(level).get(args.chest)
        record("chest.json", target)
        for observation in (before, after):
            verify_chest(observation["chest"], target, saved)
        if before["chest"]["address"] != after["chest"]["address"]:
            raise ValueError("Chest container changed during observation")
        print(f"Matched {target['static']} with {target['capacity']} slots and {len(target['items'])} stacks.")
    if args.previous_save:
        previous = [live.decompress(args.oodle, (args.previous_save / file.name).read_bytes()) for file in files]
        if pouch_save.world_name(previous[2]) != args.copy_name:
            raise ValueError("Different reference world")
        old_containers = pouch_save.container_records(previous[0])
        baseline = pouch_save.inventory(old_containers, previous[1], args.uid.upper())
        old_instances, _ = pouch_save.dynamic_items(previous[0], old_containers)
        verify_saved_items(baseline, old_instances)
        source, target = verify_move(baseline, saved)
        print(f"One dynamic item moved from Common[{source}] to Common[{target}].")
    occupied = sum(len(c["items"]) for c in saved.values())
    print(f"Matched {occupied} occupied slots in {len(saved)} inventories and {len(after['eggs'])} dynamic eggs.")
    print(f"{hits}/{len(instances)} dynamic records contain a literal key from {len(containers)} containers.")
    if not args.pair and not args.removed:
        print("Vanilla observation only. No pouch ownership check performed.")


if __name__ == "__main__":
    parser = live.arguments(__doc__)
    parser.add_argument("--copy-name", required=True, help="Exact world name in LevelMeta.sav")
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--pair", action="store_true", help="Check both experimental pouches carried in Common")
    experiment.add_argument("--removed", action="store_true", help="Reject leftover experimental pouch records")
    parser.add_argument("--chest", type=str.upper, help="Also resolve this standard chest model GUID")
    parser.add_argument("--previous-save", type=Path, help="Earlier report's save folder for a single Common move")
    args = parser.parse_args()
    if not re.fullmatch("[a-fA-F0-9]{32}", args.uid) or args.uid == ZERO or args.game_pid <= 0:
        parser.error("Provide a valid player GUID and game PID")
    try:
        with live.reserve(args.ue4ss):
            run(args)
    except (OSError, ValueError, ImportError, struct.error) as error:
        parser.exit(1, f"Observation failed: {error}\n")
