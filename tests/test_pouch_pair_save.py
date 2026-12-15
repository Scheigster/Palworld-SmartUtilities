from pathlib import Path
import struct

import pytest

from test_pouch_chest_save import END, array, chest, mapping, memory, name, record, tag


WORLD = "A" * 32
ZERO = "0" * 32
POUCH = "SmartUtility_SpherePouch"
SPHERE = "PalSphere_Tera"
PARENT = b"\x44" * 16
FIRST = b"\x11" * 16
SECOND = b"\x22" * 16
MARKER = (
    struct.pack("<iii", 0, 0, 10)
    + name("PalSphere")
    + b"".join(name(f"PalSphere_{kind}") for kind in
               "Mega Giga Tera Master Legend Ultimate Exotic Ancient_1 Ancient_2".split())
    + bytes(8)
)


def slot(index, count, static, identity=bytes(16), created=bytes(16), tail=bytes(20)):
    return struct.pack("<ii", index, count) + name(static) + created + identity + tail


def container(child, capacity, rows, marker=bytes(20)):
    belong = record("GroupId", "Guid", bytes(16)) + name("bControllableOthers") + name("BoolProperty") + bytes(10) + END
    return (record("ID", "Guid", child) + END
            + record("BelongInfo", "PalItemContainerBelongInfo", belong)
            + array("Slots", "PalItemSlotSaveData", [memory(row) for row in rows])
            + tag("SlotNum", "IntProperty", struct.pack("<i", capacity)) + memory(marker))


def dynamic(identity, static=POUCH, created=bytes(16)):
    return created + identity + name(static)


def world(placements, children, dynamic_items, map_objects=()):
    data = mapping("CharacterSaveParameterMap", "StructProperty", [])
    data += array("MapObjectSaveData", "PalMapObjectSaveData", map_objects)
    data += mapping("ItemContainerSaveData", "StructProperty", [*placements, *children])
    data += array("DynamicItemSaveData", "PalDynamicItemSaveData", [memory(item) for item in dynamic_items])
    return record("worldSaveData", "PalWorldSaveData", data + END)


def experiment(swapped=False):
    a, b = (SECOND, FIRST) if swapped else (FIRST, SECOND)
    parents = [container(PARENT, 10, [slot(0, 1, POUCH, a), slot(1, 1, POUCH, b),
                                     slot(2, 1, "Salad", tail=bytes(30))])]
    children = [container(FIRST, 10, [slot(3, 3, SPHERE)], MARKER),
                container(SECOND, 10, [slot(3, 7, SPHERE)], MARKER)]
    return parents, children, [dynamic(FIRST), dynamic(SECOND)]


@pytest.fixture
def pair_api(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "tools"))
    from pouch_pair_save import pair
    return pair


def test_saved_pair_supplies_the_ownership_proof_after_swapping(pair_api):
    from pouch_probe import verify_ownership

    before = pair_api(world(*experiment()), WORLD)
    transferred = pair_api(world(*experiment(swapped=True)), WORLD)
    restored = pair_api(world(*experiment(swapped=True)), WORLD)
    assert before == {
        "world": WORLD,
        "pouches": [
            {"static": POUCH, "count": 1, "created": ZERO, "local": "1" * 32,
             "parent": "4" * 32, "slot": 0, "child": "1" * 32},
            {"static": POUCH, "count": 1, "created": ZERO, "local": "2" * 32,
             "parent": "4" * 32, "slot": 1, "child": "2" * 32},
        ],
        "children": {"1" * 32: [(SPHERE, 3)], "2" * 32: [(SPHERE, 7)]},
    }
    verify_ownership(before, transferred, restored)


@pytest.mark.parametrize("kind", ["duplicate", "missing-dynamic", "orphan-dynamic", "foreign-world", "static-mismatch"])
def test_ambiguous_pouch_identity_fails(pair_api, kind):
    parents, children, dynamic_items = experiment()
    if kind == "duplicate":
        parents.append(container(b"\x55" * 16, 10, [slot(0, 1, POUCH, FIRST)]))
    elif kind == "missing-dynamic":
        dynamic_items.pop()
    elif kind == "orphan-dynamic":
        dynamic_items.append(dynamic(b"\x66" * 16))
    elif kind == "foreign-world":
        created = b"\x66" * 16
        parents[0] = container(PARENT, 10, [slot(0, 1, POUCH, FIRST, created), slot(1, 1, POUCH, SECOND)])
        dynamic_items[0] = dynamic(FIRST, created=created)
    elif kind == "static-mismatch":
        dynamic_items[0] = dynamic(FIRST, static="PalEgg_Leaf_02")
    with pytest.raises(ValueError, match="pouch"):
        pair_api(world(parents, children, dynamic_items), WORLD)


def test_another_static_id_cannot_use_an_existing_pouch_identity(pair_api):
    parents, children, dynamic_items = experiment()
    parents.append(container(b"\x55" * 16, 10, [slot(0, 1, "Salad", FIRST, tail=bytes(30))]))
    with pytest.raises(ValueError, match="pouch identity"):
        pair_api(world(parents, children, dynamic_items), WORLD)


def test_an_incomplete_slot_prefix_invalidates_the_global_scan(pair_api):
    parents, children, dynamic_items = experiment()
    parents.append(container(b"\x55" * 16, 10, [slot(0, 1, "PalEgg_Leaf_02", FIRST)[:-21]]))
    with pytest.raises(ValueError, match="parent container slot"):
        pair_api(world(parents, children, dynamic_items), WORLD)


@pytest.mark.parametrize("kind", ["missing-marker", "orphan-child", "capacity", "slot", "dynamic-sphere"])
def test_a_child_requires_the_marker_capacity_and_tera_slot(pair_api, kind):
    parents, children, dynamic_items = experiment()
    if kind == "missing-marker":
        children[0] = container(FIRST, 10, [slot(3, 3, SPHERE)], MARKER[:-1] + b"\1")
    elif kind == "orphan-child":
        children.append(container(b"\x66" * 16, 10, [], MARKER))
    else:
        capacity = 11 if kind == "capacity" else 10
        index = 2 if kind == "slot" else 3
        identity = b"\x77" * 16 if kind == "dynamic-sphere" else bytes(16)
        children[0] = container(FIRST, capacity, [slot(index, 3, SPHERE, identity)], MARKER)
    with pytest.raises(ValueError, match="pouch child"):
        pair_api(world(parents, children, dynamic_items), WORLD)


def test_a_marked_child_cannot_also_belong_to_a_chest_or_inventory(pair_api):
    parents, children, dynamic_items = experiment()
    with pytest.raises(ValueError, match="collides"):
        pair_api(world(parents, children, dynamic_items, [chest(child=FIRST)]), WORLD)
    with pytest.raises(ValueError, match="collides"):
        pair_api(world(parents, children, dynamic_items), WORLD, inventory_ids={"1" * 32})


def test_empty_children_keep_their_ids_across_independent_parents(pair_api):
    _, _, dynamic_items = experiment()
    another_parent = b"\x55" * 16
    parents = [container(PARENT, 10, [slot(0, 1, POUCH, FIRST)]),
               container(another_parent, 1, [slot(0, 1, POUCH, SECOND)])]
    children = [container(FIRST, 10, [], MARKER), container(SECOND, 10, [], MARKER)]
    saved = pair_api(world(parents, children, dynamic_items), WORLD, inventory_ids={"4" * 32, "5" * 32})
    assert saved["children"] == {"1" * 32: [], "2" * 32: []}
    assert {item["local"]: (item["parent"], item["slot"]) for item in saved["pouches"]} == {
        "1" * 32: ("4" * 32, 0), "2" * 32: ("5" * 32, 0),
    }


def test_cleanup_refuses_any_instance_slot_or_marked_child(pair_api):
    from pouch_pair_save import verify_removed
    parents, children, items = experiment()
    empty = [container(PARENT, 10, [])]
    verify_removed(world(empty, [], []))
    for data in [(parents, [], []), (empty, children, []), (empty, [], items)]:
        with pytest.raises(ValueError):
            verify_removed(world(*data))


def test_workbench_output_requires_the_exact_product_permission(pair_api):
    from pouch_pair_save import EQUIPMENT_PERMISSION, SOLO_EQUIPMENT, solo_stock

    equipped = container(SOLO_EQUIPMENT, 1, [slot(0, 1, POUCH, FIRST)], EQUIPMENT_PERMISSION)
    children = [container(FIRST, 10, [slot(0, 1, "PalSphere")], MARKER),
                container(SECOND, 10, [], MARKER)]
    inventories = [str(i) * 32 for i in range(4, 10)]

    def read(index=5, size=6, permission=EQUIPMENT_PERMISSION):
        bench = container(b"\x33" * 16, size, [slot(index, 1, POUCH, SECOND, tail=permission)])
        return solo_stock(world([equipped, bench], children, [dynamic(FIRST), dynamic(SECOND)]), inventories)

    assert read() == ((ZERO, "1" * 32), {"1" * 32: [("PalSphere", 1)], "2" * 32: []})
    for bad in (dict(index=4), dict(size=7), dict(permission=EQUIPMENT_PERMISSION[:-1]),
                dict(permission=EQUIPMENT_PERMISSION.replace(b"Pouch", b"Other"))):
        with pytest.raises(ValueError):
            read(**bad)


def test_workbench_charge_and_new_empty_pouch_must_match(pair_api):
    from pouch_pair_save import verify_workbench

    def bag(amounts, *products):
        types = ("Leather", "Cloth", "Pal_crystal_S", "PalCrystal_Ex")
        rows = [slot(i, n, key) for i, (n, key) in enumerate(zip(amounts, types)) if n]
        return container(PARENT, 10, [*rows, *products])

    before = world([bag([6, 2, 10, 4])], [], [])
    output = slot(4, 1, POUCH, FIRST)
    child = container(FIRST, 10, [], MARKER)
    charged = bag([1, 0, 5, 3], output)
    after = world([charged], [child], [dynamic(FIRST)])
    assert verify_workbench(before, after, "4" * 32) == (ZERO, "1" * 32)
    for bad in [
        world([bag([1, 0, 5, 4], output)], [child], [dynamic(FIRST)]),
        world([charged], [container(FIRST, 10, [slot(3, 1, SPHERE)], MARKER)], [dynamic(FIRST)]),
        world([charged, container(SECOND, 1, [output])], [child], [dynamic(FIRST)]),
        world([charged], [], [dynamic(FIRST)]),
    ]:
        with pytest.raises(ValueError):
            verify_workbench(before, bad, "4" * 32)
    with pytest.raises(ValueError):
        verify_workbench(after, after, "4" * 32)


def test_solo_research_spends_one_ancient_point_and_blocks_removal(pair_api):
    from pouch_pair_save import verify_removed, verify_research

    def player(names, ancient, normal=13):
        recipes = struct.pack("<I", len(names)) + b"".join(name(n) for n in names)
        return (tag("TechnologyPoint", "IntProperty", struct.pack("<i", normal))
                + tag("bossTechnologyPoint", "IntProperty", struct.pack("<i", ancient))
                + tag("UnlockedRecipeTechnologyNames", "ArrayProperty", recipes, name("NameProperty")))

    clean = world([container(PARENT, 10, [])], [], [])
    locked = player(["Cloth"], 8)
    unlocked = player(["Cloth", POUCH], 7)
    verify_research(locked, unlocked)
    verify_removed(clean, locked)
    for data in (unlocked, locked + POUCH.encode("utf-16-le")):
        with pytest.raises(ValueError, match="player"):
            verify_removed(clean, data)
    for bad in (player([POUCH], 7), player(["Cloth", POUCH], 8), player(["Cloth", POUCH], 7, 12),
                player(["Cloth", POUCH, POUCH], 7), unlocked[:-1]):
        with pytest.raises(ValueError):
            verify_research(locked, bad)


def solo_player(data, uid=1, common=PARENT):
    from pouch_save import INVENTORIES

    ids = [common] + [bytes([digit * 17]) * 16 for digit in range(5, 10)]
    info = b"".join(record(key + "ContainerId", "PalContainerId", record("ID", "Guid", raw) + END)
                    for key, raw in zip(INVENTORIES, ids))
    owner = record("PlayerUId", "Guid", struct.pack("<4I", 0, 0, 0, uid))
    return record("SaveData", "PalWorldPlayerSaveData",
                  owner + record("InventoryInfo", "PalPlayerDataInventoryInfo", info + END) + data + END)


def test_solo_retirement_preserves_unrelated_unlocks_and_craft_counts(pair_api):
    from pouch_pair_save import verify_retired

    def player(names, points, crafts):
        recipes = struct.pack("<I", len(names)) + b"".join(map(name, names))
        counts = struct.pack("<II", 0, len(crafts)) + b"".join(
            name(key) + struct.pack("<i", n) for key, n in crafts)
        return (tag("TechnologyPoint", "IntProperty", struct.pack("<i", 13))
                + tag("bossTechnologyPoint", "IntProperty", struct.pack("<i", points))
                + tag("UnlockedRecipeTechnologyNames", "ArrayProperty", recipes, name("NameProperty"))
                + tag("CraftItemCount", "MapProperty", counts, name("NameProperty") + name("IntProperty")))

    others = [("Cloth", 4), ("Leather", 2)]
    before = player([POUCH, "Cloth"], 7, others + [(POUCH, 2)])
    after = player(["Cloth"], 8, others[::-1])
    verify_retired(solo_player(before), solo_player(after))
    verify_retired(solo_player(after), solo_player(after))
    verify_retired(solo_player(player(["Cloth", POUCH], 7, others)), solo_player(after))
    with pytest.raises(ValueError):
        verify_retired(solo_player(after), solo_player(player(["Cloth"], 9, others)))
    for wrong in (after, solo_player(after, uid=2), solo_player(after, common=FIRST)):
        with pytest.raises(ValueError):
            verify_retired(solo_player(before), wrong)
    for bad in (before, after[:-1], after + name(POUCH), player([], 8, others), player(["Cloth"], 7, others),
                player(["Cloth"], 8, others[:1]), player(["Cloth"], 8, others + others),
                player(["Cloth"], 8, [("Cloth", 3), ("Leather", 2)])):
        with pytest.raises(ValueError):
            verify_retired(solo_player(before), solo_player(bad))


def test_solo_equipment_is_a_reserved_single_slot_with_an_exclusive_parent(pair_api):
    from pouch_pair_save import solo_equipment, verify_removed
    key = struct.pack("<4I", 0x5355504F, 0x55434845, 0x51554950, 1)
    permission = struct.pack("<iii", 0, 0, 1) + name(POUCH) + bytes(8)
    _, children, instances = experiment()
    common = container(PARENT, 10, [slot(1, 1, POUCH, SECOND)])
    equipped = slot(0, 1, POUCH, FIRST)
    equipment = container(key, 1, [equipped], permission)
    level = world([common, equipment], children, instances)
    inventories = [digit * 32 for digit in "456789"]
    assert solo_equipment(level, inventories) == (ZERO, "1" * 32)
    assert solo_equipment(world([container(key, 1, [], permission)], [], []), inventories) is None
    for incomplete in ([], inventories[:5], inventories[:5] + inventories[:1]):
        with pytest.raises(ValueError):
            solo_equipment(level, incomplete)
    for bad in [container(key, 1, [equipped]), container(key, 2, [equipped], permission),
                container(key, 1, [slot(0, 1, "Salad")], permission),
                container(b"\x55" * 16, 1, [equipped], permission)]:
        with pytest.raises(ValueError):
            solo_equipment(world([common, bad], children, instances), inventories)
    with pytest.raises(ValueError):
        solo_equipment(level, inventories[:5] + ["5355504F554348455155495000000001"])
    with pytest.raises(ValueError):
        verify_removed(world([container(key, 1, [], permission)], [], []))


def test_solo_stock_preserves_positions_and_separates_equipped_from_carried(pair_api):
    from pouch_pair_save import solo_stock
    key = struct.pack("<4I", 0x5355504F, 0x55434845, 0x51554950, 1)
    permission = struct.pack("<iii", 0, 0, 1) + name(POUCH) + bytes(8)
    _, children, instances = experiment()
    common = container(PARENT, 10, [slot(1, 1, POUCH, SECOND)])
    equipment = container(key, 1, [slot(0, 1, POUCH, FIRST)], permission)
    def permission_for(item):
        return struct.pack("<iii", 0, 0, 1) + name(item) + bytes(8)

    for index, allowed in ((0, "PalSphere"), (1, "PalSphere"), (0, SPHERE)):
        base = slot(index, 1, "PalSphere", tail=permission_for(allowed))
        children[0] = container(FIRST, 10, [slot(3, 3, SPHERE), base], MARKER)
        level = world([common, equipment], children, instances)
        inventories = [digit * 32 for digit in "456789"]
        if index or allowed != "PalSphere":
            with pytest.raises(ValueError):
                solo_stock(level, inventories)
        else:
            equipped, stocks = solo_stock(level, inventories)
            assert equipped == (ZERO, "1" * 32)
            assert stocks == {"1" * 32: [("PalSphere", 1), (SPHERE, 3)], "2" * 32: [(SPHERE, 7)]}
            with pytest.raises(ValueError):
                pair_api(level, WORLD)


def test_solo_evacuation_requires_local_parents_and_proves_conservation(pair_api):
    from pouch_pair_save import EQUIPMENT_PERMISSION, SOLO_EQUIPMENT, evacuation, verify_evacuated

    _, children, instances = experiment()
    inventories = [digit * 32 for digit in "456789"]
    equipment = container(SOLO_EQUIPMENT, 1, [slot(0, 1, POUCH, FIRST)], EQUIPMENT_PERMISSION)
    common = container(PARENT, 4, [slot(1, 1, POUCH, SECOND), slot(2, 47, SPHERE)])
    level = world([common, equipment], children, instances)
    before = evacuation(level, WORLD, inventories, inventories[0])
    assert before["totals"] == {SPHERE: 57}
    assert before["equipped"] == (ZERO, "1" * 32)
    assert len(before["pouches"]) == 2
    missed = container(b"\xaa" * 16, 1, [slot(0, 1, POUCH, SECOND)])
    with pytest.raises(ValueError, match="outside"):
        evacuation(world([container(PARENT, 4, []), equipment, missed], children, instances),
                   WORLD, inventories, inventories[0])
    with pytest.raises(ValueError):
        evacuation(level + name(POUCH), WORLD, inventories, inventories[0])
    player = (tag("TechnologyPoint", "IntProperty", struct.pack("<i", 13))
              + tag("bossTechnologyPoint", "IntProperty", struct.pack("<i", 8))
              + tag("UnlockedRecipeTechnologyNames", "ArrayProperty", struct.pack("<I", 0), name("NameProperty")))
    for amount in (56, 57, 58):
        extra = [container(bytes.fromhex(key), 1, []) for key in inventories[1:]]
        cleaned = world([container(PARENT, 4, [slot(2, amount, SPHERE)]), *extra], [], [])
        if amount == 57:
            verify_evacuated(cleaned, WORLD, inventories[0], before, player=solo_player(player))
            for bad in (None, b"", player, solo_player(player, uid=2), solo_player(player, common=FIRST),
                        solo_player(player) + name(POUCH)):
                with pytest.raises(ValueError):
                    verify_evacuated(cleaned, WORLD, inventories[0], before, player=bad)
            with pytest.raises(ValueError):
                verify_evacuated(cleaned + FIRST, WORLD, inventories[0], before, player=solo_player(player))
            with pytest.raises(ValueError):
                verify_evacuated(cleaned, "B" * 32, inventories[0], before, player=solo_player(player))
        else:
            with pytest.raises(ValueError):
                verify_evacuated(cleaned, WORLD, inventories[0], before, player=solo_player(player))


def test_live_pair_requires_both_original_parents_and_their_exact_contents(pair_api):
    from pouch_pair_save import verify_live, SPHERES
    state = pair_api(world(*experiment()), WORLD)
    observed = {"session": {"world": WORLD}, "inventory": {"Common": {"id": "4" * 32}}, "pair": {}}
    for item in state["pouches"]:
        key = item["child"]
        observed["pair"][key] = {
            "slot": item["slot"], "permissions": list(SPHERES), "address": key[0],
            "items": [{"slot": 3, "static": SPHERE, "count": state["children"][key][0][1],
                       "created": ZERO, "local": ZERO}],
        }
    verify_live(observed, state)
    with pytest.raises(ValueError):
        verify_live({**observed, "pair": []}, state)
    a, b = observed["pair"].values()
    for field in ("items", "slot", "address", "permissions"):
        previous = a[field]
        a[field] = [] if field == "permissions" else b[field]
        with pytest.raises(ValueError):
            verify_live(observed, state)
        a[field] = previous
    state["pouches"][0]["parent"] = "D" * 32
    with pytest.raises(ValueError):
        verify_live(observed, state)


HOST, GUEST, CHEST = "9" * 32, "8" * 32, "6" * 32


def two_players(destination, *, shared=False, exchanged=False):
    from pouch_save import INVENTORIES
    _, children, instances = experiment()
    parents, players = [], {}
    for uid, start in ((HOST, 64), (GUEST, 80)):
        info = b""
        for i, kind in enumerate(INVENTORIES):
            key = bytes([start + i]) * 16
            items = []
            if kind == "Common" and destination == uid:
                items.append(slot(0, 1, POUCH, SECOND if exchanged else FIRST))
            if kind == "Common" and uid == HOST:
                items.append(slot(1, 1, POUCH, FIRST if exchanged else SECOND))
            parents.append(container(key, 2, items))
            if shared and uid == GUEST and kind == "Common":
                key = bytes([64]) * 16
            info += record(kind + "ContainerId", "PalContainerId", record("ID", "Guid", key) + END)
        body = record("PlayerUId", "Guid", bytes.fromhex(uid))
        body += record("InventoryInfo", "PalPlayerDataInventoryInfo", info + END)
        players[uid] = record("SaveData", "PalWorldPlayerSaveData", body + END)
    target = b"\x77" * 16
    parents.append(container(target, 10, [slot(3, 1, POUCH, FIRST)] if destination == CHEST else []))
    obj = chest(model=bytes.fromhex(CHEST), concrete=b"\x55" * 16, child=target)
    return WORLD, world(parents, children, instances, [obj]), players


def test_handoff_requires_a_chest_and_a_different_registered_holder_after_restart(pair_api):
    from pouch_pair_save import verify_handoff
    start, stored, taken = map(two_players, (HOST, CHEST, GUEST))
    verify_handoff(HOST, GUEST, CHEST, start, stored, taken, two_players(GUEST))
    for source, target, via, end, reload in [
        (HOST, HOST, stored, taken, taken),
        (HOST, GUEST, start, taken, taken),
        (HOST, GUEST, stored, start, start),
        (HOST, GUEST, stored, taken, start),
        (HOST, GUEST, stored, taken, two_players(GUEST, shared=True)),
        (HOST, GUEST, stored, taken, ("B" * 32, *taken[1:])),
        (HOST, GUEST, stored, taken, (*taken[:2], {HOST: taken[2][HOST]})),
        (HOST, GUEST, stored, two_players(GUEST, exchanged=True), two_players(GUEST, exchanged=True)),
    ]:
        with pytest.raises(ValueError):
            verify_handoff(source, target, CHEST, start, via, end, reload)
