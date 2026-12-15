"""Reconstruct the sphere pouch A/B experiment from a decoded world save."""

import struct

from pouch_chest_save import _bytes, chests
from pouch_probe import ZERO, guid, ownership
from pouch_save import _field, _guid, _name, _records, _string, container_records, dynamic_items, inventory, saved_item


POUCH = "SmartUtility_SpherePouch"
SPHERES = (
    "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Tera", "PalSphere_Master",
    "PalSphere_Legend", "PalSphere_Ultimate", "PalSphere_Exotic", "PalSphere_Ancient_1", "PalSphere_Ancient_2",
)
TERA_SLOT = 3
MARKER_PREFIX = struct.pack("<iii", 0, 0, len(SPHERES))
SOLO_EQUIPMENT = struct.pack("<4I", 0x5355504F, 0x55434845, 0x51554950, 1)
EQUIPMENT_PERMISSION = struct.pack("<iii", 0, 0, 1) + _name(POUCH) + bytes(8)


def _marked(raw):
    if not raw.startswith(MARKER_PREFIX):
        return False
    pos = len(MARKER_PREFIX)
    for expected in SPHERES:
        try:
            found, size = _string(raw[pos:])
        except (ValueError, struct.error):
            return False
        if found != expected:
            return False
        pos += size
    return raw[pos:] == bytes(8)


def pair(level: bytes, world: str, *, inventory_ids=()) -> dict:
    """Resolve the experimental pair, including empty children in intermediate saves."""
    try:
        pouches, children = _scan(level)
    except struct.error as exc:
        raise ValueError("Truncated pouch save data") from exc
    if len(pouches) != 2:
        raise ValueError("Expected two pouches with matching dynamic records")
    if children.keys() & ({item["parent"] for item in pouches.values()} | {guid(value) for value in inventory_ids}
                         | {chest["child"] for chest in chests(level).values()}):
        raise ValueError("Pouch child collides with another container owner")
    return {"world": guid(world), "pouches": list(pouches.values()), "children": children}


def solo_equipment(level, inventory_ids):
    """Return the full equipped identity, or None for a verified empty equipment slot."""
    return solo_stock(level, inventory_ids)[0]


def solo_stock(level, inventory_ids):
    """Validate all saved children, including unequipped ones, in fixed catalog order."""
    key = _guid(SOLO_EQUIPMENT)
    inventory_ids = [guid(value) for value in inventory_ids]
    if len(inventory_ids) != 6 or len(set(inventory_ids)) != 6:
        raise ValueError("Expected six distinct player inventories")
    owners = set(inventory_ids) | {c["child"] for c in chests(level).values()}
    if key in owners:
        raise ValueError("Shared equipment key")
    pouches, children = _scan(level, require_equipment=True)
    if children.keys() & (owners | {p["parent"] for p in pouches.values()}):
        raise ValueError("Shared pouch child")
    equipped = next((identity for identity, item in pouches.items() if item["parent"] == key), None)
    return equipped, children


def verify_removed(level: bytes):
    """Only covers the experimental slot and dynamic record formats on this build."""
    try:
        pouches, children = _scan(level)
    except struct.error as exc:
        raise ValueError("Truncated pouch save data") from exc
    if pouches or children or POUCH.encode() in level or POUCH.encode("utf-16-le") in level:
        raise ValueError("Pouch records still present")


def _holders(sender, recipient, model, snapshot):
    world, level, players = snapshot
    records = container_records(level)
    if sender not in players or recipient not in players:
        raise ValueError("Missing player record")
    bags = [inventory(records, players[uid], uid) for uid in (sender, recipient)]
    ids = [entry["id"] for bag in bags for entry in bag.values()]
    storage = chests(level)
    if (model not in storage or len(set(ids)) != len(ids)
            or set(ids) & {chest["child"] for chest in storage.values()}):
        raise ValueError("Missing chest or overlapping inventories")
    targets = (bags[0]["Common"]["id"], storage[model]["child"], bags[1]["Common"]["id"])
    state = pair(level, world, inventory_ids=ids)
    links, locations = ownership(state, SPHERES[TERA_SLOT])
    by_count = {quantity: locations[identity] for identity, (_, quantity) in links[1].items()}
    return (targets, links), by_count


def verify_handoff(sender, recipient, model, before, stored, taken, reloaded):
    """Verify saved custody only. Live server authorization requires a separate negative trial."""
    if guid(sender) == guid(recipient):
        raise ValueError("Expected distinct player UIDs")
    baseline, start = _holders(sender, recipient, guid(model), before)
    host_bag, chest, guest_bag = baseline[0]
    if any(parent != host_bag for parent, _ in start.values()):
        raise ValueError("Both pouches must start in the sender's bag")
    def check(snapshot, expected):
        current, positions = _holders(sender, recipient, model, snapshot)
        if current != baseline or positions[3][0] != expected or positions[7][0] != host_bag:
            raise ValueError("Unexpected holder, world or association during handoff")
        return positions

    check(stored, chest)
    if check(taken, guest_bag) != check(reloaded, guest_bag):
        raise ValueError("Saved locations changed on reload")


def verify_live(observed, saved):
    """Inventory has already been compared in full. Resolve both children independently."""
    ownership(saved, SPHERES[TERA_SLOT])
    live = observed["pair"]
    if (observed["session"]["world"] != saved["world"] or not isinstance(live, dict)
            or live.keys() != saved["children"].keys()):
        raise ValueError("Unexpected live world or child set")
    addresses = set()
    for row in saved["pouches"]:
        key = row["child"]
        child = live[key]
        name, count = saved["children"][key][0]
        expected = {"slot": TERA_SLOT, "static": name, "count": count, "created": ZERO, "local": ZERO}
        if (row["parent"] != observed["inventory"]["Common"]["id"] or row["slot"] != child["slot"]
                or child["items"] != [expected] or child["permissions"] != list(SPHERES)
                or not child["address"] or child["address"] in addresses):
            raise ValueError("Live pouch parent, child or stack differs from save")
        addresses.add(child["address"])


def _scan(level, *, require_equipment=False):
    data, _ = _field(level, "worldSaveData", "Struct", "PalWorldSaveData")
    containers = container_records(data)
    if require_equipment and SOLO_EQUIPMENT not in containers:
        raise ValueError("Missing solo equipment")
    instances, _ = dynamic_items(data, ())
    pouch_instances = {identity for identity, static in instances.items() if static == POUCH}
    pouches, children = {}, {}
    for key, entry in containers.items():
        parent = _guid(key)
        rows, pos = _records(entry, "Slots", "PalItemSlotSaveData")
        raw_size, pos = _field(entry, "SlotNum", "Int", offset=pos)
        capacity, = struct.unpack("<i", raw_size)
        if capacity < 0:
            raise ValueError("Invalid parent container capacity")
        raw, _ = _bytes(entry, "RawData", pos)
        if key == SOLO_EQUIPMENT or raw == EQUIPMENT_PERMISSION:
            if (key != SOLO_EQUIPMENT or raw != EQUIPMENT_PERMISSION or capacity != 1
                    or any(saved_item(row)["static"] != POUCH for row in rows)):
                raise ValueError("Invalid solo equipment")
        if _marked(raw):
            children[parent] = _child(capacity, rows, tera_only=not require_equipment)

        used = set()
        for row in rows:
            index, count = struct.unpack_from("<ii", row)
            static, size = _string(row[8:])
            tail = row[8 + size:]
            if not 0 <= index < capacity or index in used or count <= 0 or len(tail) < 52:
                raise ValueError("Invalid parent container slot")
            used.add(index)
            identity = _guid(tail[:16]), _guid(tail[16:32])
            if static != POUCH:
                if identity in pouch_instances:
                    raise ValueError("Saved pouch identity also belongs to another item type")
                continue
            if count != 1 or identity[0] != ZERO or identity[1] == ZERO or identity in pouches:
                raise ValueError("Invalid or duplicate saved pouch identity")
            pouches[identity] = {**saved_item(row), "parent": parent, "child": identity[1]}

    if set(pouches) != pouch_instances:
        raise ValueError("Unmatched dynamic pouch record")
    if children.keys() != {item["child"] for item in pouches.values()}:
        raise ValueError("Missing or orphaned marked pouch child")
    return pouches, children


def _child(capacity, rows, *, tera_only):
    if capacity != len(SPHERES) or len(rows) > (1 if tera_only else capacity):
        raise ValueError("Invalid pouch child capacity or content")
    items = {}
    for row in rows:
        index, count = struct.unpack_from("<ii", row)
        name, size = _string(row[8:])
        if (not 0 <= index < capacity or index in items or count <= 0 or name != SPHERES[index]
                or (tera_only and index != TERA_SLOT)):
            raise ValueError("Invalid pouch child slot")
        # A per-slot allowlist is serialized even when it contains only the matching type.
        allowed = bytes(40) + struct.pack("<i", 1) + _name(name) + bytes(8)
        if row[8 + size:] not in (bytes(52), allowed):
            raise ValueError("Invalid pouch child identity or permission")
        items[index] = (name, count)
    return [items[index] for index in sorted(items)]
