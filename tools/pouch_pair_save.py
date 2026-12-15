"""Reconstruct the sphere pouch A/B experiment from a decoded world save."""

from collections import Counter
import struct

from pouch_chest_save import _bytes, chests
from pouch_probe import ZERO, guid, ownership
from pouch_save import (_field, _guid, _name, _records, _string, container, container_records, dynamic_items,
                        inventory, inventory_keys, saved_item)


POUCH = "SmartUtility_SpherePouch"
SOLO_UID = "0" * 31 + "1"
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
    pouches, children = _solo_owners(level, inventory_ids)
    equipped = next((identity for identity, item in pouches.items() if item["parent"] == _guid(SOLO_EQUIPMENT)), None)
    return equipped, children


def _solo_owners(level, inventory_ids):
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
    return pouches, children


def _raw_guid(value):
    return struct.pack("<4I", *(int(value[i:i + 8], 16) for i in range(0, 32, 8)))


def _bag_totals(level, common):
    totals = Counter()
    for item in container(container_records(level), _raw_guid(common))["items"]:
        if item["static"] in SPHERES:
            if item["created"] != ZERO or item["local"] != ZERO:
                raise ValueError("Unexpected dynamic sphere")
            totals[item["static"]] += item["count"]
    return totals


def evacuation(level, world, inventory_ids, common):
    """Audit the whole registry before moving anything. Never use a saved slot as a live endpoint."""
    ids = [guid(value) for value in inventory_ids]
    common = guid(common)
    pouches, children = _solo_owners(level, ids)
    if common not in ids or not pouches:
        raise ValueError("Missing bag or pouch")
    # One equipment permission, one slot and one dynamic record per pouch.
    if (level.count(POUCH.encode()) != 1 + 2 * len(pouches) or POUCH.encode("utf-16-le") in level
            or level.count(SOLO_EQUIPMENT) != 1):
        raise ValueError("Unaccounted pouch reference")
    totals = _bag_totals(level, common)
    equipped = None
    for identity, item in pouches.items():
        if item["parent"] == _guid(SOLO_EQUIPMENT):
            equipped = identity
        elif item["parent"] != common:
            raise ValueError("Recover every pouch outside the bag and equipment first")
        for static, count in children[item["child"]]:
            totals[static] += count
    return {"world": guid(world), "common": common, "inventories": sorted(ids),
            "equipped": equipped, "pouches": list(pouches.values()),
            "children": children, "totals": dict(totals)}


def verify_evacuated(level, world, common, before, *, player):
    """Compare a new save against a successful audit of the same isolated world."""
    if guid(world) != before["world"] or guid(common) != before["common"]:
        raise ValueError("World or bag changed during evacuation")
    if not player:
        raise ValueError("Missing player data")
    saved = inventory(container_records(level), player, SOLO_UID)
    if saved["Common"]["id"] != before["common"] or sorted(b["id"] for b in saved.values()) != before["inventories"]:
        raise ValueError("Player inventories changed during evacuation")
    _research(player)
    verify_removed(level, player)
    if any(_raw_guid(child) in level for child in before["children"]):
        raise ValueError("Former child still referenced")
    if _bag_totals(level, before["common"]) != before["totals"]:
        raise ValueError("Sphere totals changed during evacuation")


def verify_workbench(before, after, common):
    """Audit the first solo craft using materials already available in Common."""
    verify_removed(before)
    common = guid(common)
    costs = {"Leather": 5, "Cloth": 2, "Pal_crystal_S": 5, "PalCrystal_Ex": 1}

    def materials(level):
        counts = Counter()
        for item in container(container_records(level), _raw_guid(common))["items"]:
            if item["static"] in costs:
                if item["local"] != ZERO or item["created"] != ZERO:
                    raise ValueError("Unexpected dynamic workbench ingredient")
                counts[item["static"]] += item["count"]
        return counts

    spent = materials(before)
    spent.subtract(materials(after))
    if spent != costs:
        raise ValueError("Unexpected workbench material debit")
    items, children = _scan(after)
    if len(items) != 1:
        raise ValueError("Expected one crafted pouch")
    identity, item = next(iter(items.items()))
    if (item["parent"] != common or children[identity[1]] or identity[1] == common
            or identity[1] in {c["child"] for c in chests(after).values()}
            or _raw_guid(identity[1]) in container_records(before)):
        raise ValueError("Expected a new empty pouch in the bag")
    return identity


def _research(player):
    def points(field):
        data, _ = _field(player, field, "Int")
        value, = struct.unpack("<i", data)
        if value < 0:
            raise ValueError("Invalid technology points")
        return value

    try:
        raw, _ = _field(player, "UnlockedRecipeTechnologyNames", "Array", "NameProperty")
        count, = struct.unpack_from("<I", raw)
        pos, learned = 4, set()
        for _ in range(count):
            name, size = _string(raw[pos:])
            learned.add(name)
            pos += size
        if pos != len(raw) or len(learned) != count:
            raise ValueError("Invalid unlocked technology list")
        return learned, points("TechnologyPoint"), points("bossTechnologyPoint")
    except struct.error as exc:
        raise ValueError("Malformed technology data") from exc


def verify_research(before, after):
    learned, points, ancient = _research(before)
    if POUCH in learned or _research(after) != (learned | {POUCH}, points, ancient - 1):
        raise ValueError("Expected only the pouch unlock and one ancient technology point spent")


def _craft_counts(player):
    try:
        raw, _ = _field(player, "CraftItemCount", "Map", "NameProperty", value_type="IntProperty")
        removed, total = struct.unpack_from("<II", raw)
        pos, counts = 8, {}
        for _ in range(total):
            name, length = _string(raw[pos:])
            pos += length
            value, = struct.unpack_from("<i", raw, pos)
            if value < 0 or name in counts:
                raise ValueError("Invalid craft count")
            counts[name] = value
            pos += 4
        if removed or pos != len(raw):
            raise ValueError("Invalid craft count map")
        return counts
    except struct.error as exc:
        raise ValueError("Malformed craft count data") from exc


def _check_player_removed(player):
    if POUCH.encode() in player or POUCH.encode("utf-16-le") in player:
        raise ValueError("Pouch reference still present in player data")


def verify_retired(before, after):
    """Only refund a known unlock. All unrelated technologies and counts must survive."""
    if inventory_keys(before, SOLO_UID) != inventory_keys(after, SOLO_UID):
        raise ValueError("Player inventories changed during retirement")
    original = _research(before)
    if POUCH in original[0]:
        verify_research(after, before)
    elif original != _research(after):
        raise ValueError("Unexpected technology change without a pouch unlock")
    counts = _craft_counts(before)
    counts.pop(POUCH, None)
    if _craft_counts(after) != counts:
        raise ValueError("Expected only the pouch craft count to disappear")
    _check_player_removed(after)


def verify_removed(level: bytes, player=None):
    """Only covers the experimental slot and dynamic record formats on this build."""
    try:
        pouches, children = _scan(level)
    except struct.error as exc:
        raise ValueError("Truncated pouch save data") from exc
    if pouches or children or SOLO_EQUIPMENT in level or POUCH.encode() in level or POUCH.encode("utf-16-le") in level:
        raise ValueError("Pouch records still present")
    if player is not None:
        _check_player_removed(player)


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
            if capacity == 6 and index == 5 and tail[32:] == EQUIPMENT_PERMISSION:
                # The convert-item model restricts its output slot to the current product.
                item = {"slot": index, "static": static, "count": count, "created": identity[0], "local": identity[1]}
            else:
                item = saved_item(row)
            pouches[identity] = {**item, "parent": parent, "child": identity[1]}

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
