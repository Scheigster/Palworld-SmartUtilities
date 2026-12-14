from copy import deepcopy
from pathlib import Path
import struct

import pytest


TOOLS = Path(__file__).resolve().parents[1] / "tools"
ZERO = "0" * 32


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.syspath_prepend(str(TOOLS))
    import pouch_probe
    return pouch_probe


def pair():
    return {
        "world": "F" * 32,
        "pouches": [
            {"static": "SmartUtility_SpherePouch", "count": 1, "created": ZERO, "local": "1" * 32,
             "parent": "A" * 32, "slot": 0, "child": "3" * 32},
            {"static": "SmartUtility_SpherePouch", "count": 1, "created": ZERO, "local": "2" * 32,
             "parent": "A" * 32, "slot": 1, "child": "7" * 32},
        ],
        "children": {"3" * 32: [("PalSphere_Tera", 3)], "7" * 32: [("PalSphere_Tera", 7)]},
    }


def test_ownership_follows_both_ids_across_transfer_and_restart(probe):
    before = pair()
    moved = deepcopy(before)
    moved["pouches"][0]["parent"] = "B" * 32
    moved["pouches"].reverse()
    probe.verify_ownership(before, moved, deepcopy(moved))
    moved["children"] = {"3" * 32: [("PalSphere_Tera", 7)], "7" * 32: [("PalSphere_Tera", 3)]}
    with pytest.raises(ValueError, match="association"):
        probe.verify_ownership(before, moved, deepcopy(moved))


@pytest.mark.parametrize("field,value", [
    ("created", None), ("local", ZERO), ("local", "2" * 32), ("child", ZERO),
    ("child", "7" * 32), ("parent", "3" * 32), ("slot", 1), ("count", 2),
    ("static", "AutoMealPouch_Tier1"),
])
def test_ambiguous_baseline_cannot_be_its_own_proof(probe, field, value):
    before = pair()
    before["pouches"][0][field] = value
    moved = deepcopy(before)
    moved["pouches"][0]["parent"] = "D" * 32
    with pytest.raises(ValueError):
        probe.verify_ownership(before, moved, deepcopy(moved))


def test_an_unchanged_inventory_or_unrelated_items_cannot_prove_ownership(probe):
    with pytest.raises(ValueError, match="Transfer"):
        probe.verify_ownership(pair(), pair(), pair())
    before = pair()
    before["children"] = {"3" * 32: [("PalSphereCase", 3)], "7" * 32: [("PalSphereCase", 7)]}
    moved = deepcopy(before)
    moved["pouches"][0]["slot"] = 2
    with pytest.raises(ValueError, match="sphere"):
        probe.verify_ownership(before, moved, moved)


@pytest.mark.parametrize("failure", ["missing", "inverted", "merged", "foreign", "world", "origin", "orphan"])
def test_reloading_must_recover_the_original_child_and_stack(probe, failure):
    before, moved = pair(), pair()
    moved["pouches"][0]["parent"] = "D" * 32
    after = deepcopy(moved)
    a, b = after["pouches"]
    if failure == "missing":
        del a["child"]
    elif failure == "inverted":
        a["child"], b["child"] = b["child"], a["child"]
    elif failure == "merged":
        after["children"] = {a["child"]: [("PalSphere_Tera", 10)], b["child"]: []}
    elif failure == "foreign":
        after["children"][b["child"]] = [("PalSphere", 7)]
    elif failure == "world":
        after["world"] = "E" * 32
    elif failure == "origin":
        a["created"] = "E" * 32
    elif failure == "orphan":
        after["children"]["E" * 32] = []
    with pytest.raises(ValueError):
        probe.verify_ownership(before, moved, after)


def test_saved_item_reads_both_little_endian_guids_and_rejects_truncation(probe):
    from pouch_save import saved_item
    raw = (struct.pack("<iii", 103, 1, 4) + b"Egg\0"
           + bytes.fromhex("0102030405060708090A0B0C0D0E0F10") + bytes(range(16)) + bytes(20))
    assert saved_item(raw) == {
        "slot": 103, "static": "Egg", "count": 1,
        "created": "04030201080706050C0B0A09100F0E0D", "local": "03020100070605040B0A09080F0E0D0C",
    }
    with pytest.raises(ValueError):
        saved_item(raw[:38])


def test_standalone_container_requires_an_existing_key_and_valid_capacity(probe):
    from pouch_save import container

    def name(text):
        return struct.pack("<i", len(text) + 1) + text.encode() + b"\0"

    def field(key, kind, subtype, payload):
        return name(key) + name(kind) + struct.pack("<Q", len(payload)) + subtype + b"\0" + payload

    key = bytes(range(16))
    records = field("Slots", "StructProperty", name("PalItemSlotSaveData") + bytes(16), b"")
    slots = field("Slots", "ArrayProperty", name("StructProperty"), bytes(4) + records)
    capacity = field("SlotNum", "IntProperty", b"", struct.pack("<i", 10))
    assert container({key: slots + capacity}, key) == {
        "id": "03020100070605040B0A09080F0E0D0C", "capacity": 10, "items": [],
    }
    with pytest.raises(ValueError):
        container({}, key)
    with pytest.raises(ValueError):
        container({key: slots + capacity[:-4] + bytes(4)}, key)
    assert container({key: slots + capacity[:-4] + bytes(4)}, key, allow_zero=True)["items"] == []


@pytest.fixture
def driver(lua):
    return lua.eval("function(p) return assert(loadfile(p))() end")((TOOLS / "pouch_probe.lua").as_posix())


def test_observation_stops_before_reading_another_inventory(lua, driver):
    check = lua.eval("""function(driver)
        local context = {world = "original", player = "player"}
        return pcall(driver.observe, {world = "copy", player = "player"}, context)
    end""")
    ok, error = check(driver)
    assert not ok and "Unexpected world or player" in error


def test_a_failed_slot_read_is_never_an_empty_slot(lua, driver):
    check = lua.eval("""function(driver)
        local s = {
            IsValid = function() return true end,
            GetSlotId = function() return {SlotIndex = 0, ContainerId = {ID = {A=1,B=2,C=3,D=4}}} end,
            IsEmpty = function() return nil end,
            GetStackCount = function() return 0 end,
        }
        return pcall(driver.read_slot, s, 0, "00000001000000020000000300000004")
    end""")
    ok, error = check(driver)
    assert not ok and "Unreadable slot" in error


@pytest.mark.parametrize("change", ["slot", "created", "local", "count", "id", "missing", "instance"])
def test_saved_and_live_inventories_must_agree_per_slot_and_object(probe, change):
    egg = {"static": "PalEgg_Dark_01", "created": ZERO, "local": "F" * 32}
    item = {**egg, "slot": 1, "count": 1}
    inventory = {"Common": {"id": "1" * 32, "capacity": 3, "items": [item]}}
    live = {"inventory": deepcopy(inventory), "eggs": [egg]}
    instances = {(ZERO, "F" * 32): "PalEgg_Dark_01"}
    probe.verify_inventory(live, inventory, instances)
    if change == "missing":
        instances.clear()
    elif change == "instance":
        egg["created"] = "D" * 32
    elif change == "id":
        inventory["Common"]["id"] = "E" * 32
    else:
        item[change] = 2 if change in ("count", "slot") else "E" * 32
    with pytest.raises(ValueError):
        probe.verify_inventory(live, inventory, instances)


def test_bridge_refuses_another_clients_pending_response(probe, tmp_path):
    import live_autosave
    pending = tmp_path / "response.json"
    pending.write_text("pending")
    with pytest.raises(ValueError, match="busy"):
        live_autosave.check_mailbox(tmp_path)
    assert pending.read_text() == "pending"


@pytest.mark.parametrize("field", ["model", "concrete", "child", "capacity", "static", "items", "owner"])
def test_chest_requires_both_model_ids_and_the_same_resolved_inventory(probe, field):
    row = {"model": "1" * 32, "concrete": "2" * 32, "child": "3" * 32, "static": "ItemChest",
           "capacity": 80, "items": [], "builder": "4" * 32}
    memory = {**row, "owner": row["concrete"]}
    probe.verify_chest(memory, row, {})
    with pytest.raises(ValueError, match="Shared"):
        probe.verify_chest(memory, row, {"Common": {"id": row["child"]}})
    memory[field] = None
    with pytest.raises(ValueError):
        probe.verify_chest(memory, row, {})


def test_native_control_requires_one_dynamic_move_and_no_other_change(probe):
    egg = {"static": "PalEgg_Leaf_02", "created": ZERO, "local": "F" * 32, "slot": 103, "count": 1}
    stack = {"static": "PalSphere", "created": ZERO, "local": ZERO, "slot": 0, "count": 2}
    before = {"Common": {"id": "1" * 32, "capacity": 138, "items": [stack, egg]}}
    moved = deepcopy(before)
    target = moved["Common"]["items"][1]
    target["slot"] = 134
    assert probe.verify_move(before, moved) == (103, 134)
    with pytest.raises(ValueError):
        probe.verify_move(before, before)
    for field, value in (("local", "A" * 32), ("created", "B" * 32), ("count", 2)):
        changed = deepcopy(moved)
        changed["Common"]["items"][1][field] = value
        with pytest.raises(ValueError):
            probe.verify_move(before, changed)
    stack["count"] = 1
    with pytest.raises(ValueError):
        probe.verify_move(before, moved)


def test_saved_dynamic_records_detect_literal_container_keys_without_inferring_ownership(probe):
    from pouch_save import dynamic_items

    def name(text):
        return struct.pack("<i", len(text) + 1) + text.encode() + b"\0"

    def field(key, kind, subtype, payload):
        return name(key) + name(kind) + struct.pack("<Q", len(payload)) + subtype + b"\0" + payload

    child = bytes(range(16))
    data = bytes(16) + b"\x11" * 16 + name("PalEgg_Dark_01") + child
    raw = struct.pack("<I", len(data)) + data
    row = (field("RawData", "ArrayProperty", name("ByteProperty"), raw)
           + field("CustomVersionData", "ArrayProperty", name("ByteProperty"), bytes(4)) + name("None"))
    record = field("DynamicItemSaveData", "StructProperty", name("PalDynamicItemSaveData") + bytes(16), row)
    level = field("DynamicItemSaveData", "ArrayProperty", name("StructProperty"), struct.pack("<I", 1) + record)
    items, hits = dynamic_items(level, [child, b"\x22" * 16])
    assert items == {(ZERO, "1" * 32): "PalEgg_Dark_01"}
    assert hits == 1
    with pytest.raises(ValueError):
        dynamic_items(level[:-1], [child])
