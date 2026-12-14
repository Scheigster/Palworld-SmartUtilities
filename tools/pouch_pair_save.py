"""Reconstruct the sphere pouch A/B experiment from a decoded world save."""

import struct

from pouch_chest_save import _bytes, chests
from pouch_probe import ZERO, guid
from pouch_save import _field, _guid, _records, _string, container_records, dynamic_items, saved_item


POUCH = "SmartUtility_SpherePouch"
SPHERES = (
    "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Tera", "PalSphere_Master",
    "PalSphere_Legend", "PalSphere_Ultimate", "PalSphere_Exotic", "PalSphere_Ancient_1", "PalSphere_Ancient_2",
)
TERA_SLOT = 3
MARKER_PREFIX = struct.pack("<iii", 0, 0, len(SPHERES))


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
        return _pair(level, guid(world), {guid(value) for value in inventory_ids})
    except struct.error as exc:
        raise ValueError("Truncated pouch save data") from exc


def _pair(level, world, inventory_ids):
    data, _ = _field(level, "worldSaveData", "Struct", "PalWorldSaveData")
    containers = container_records(data)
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
        if _marked(raw):
            children[parent] = _child(capacity, rows)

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

    if len(pouches) != 2 or set(pouches) != pouch_instances:
        raise ValueError("Expected two pouches with matching dynamic records")
    if children.keys() != {item["child"] for item in pouches.values()}:
        raise ValueError("Missing or orphaned marked pouch child")
    if children.keys() & ({item["parent"] for item in pouches.values()} | inventory_ids
                         | {chest["child"] for chest in chests(level).values()}):
        raise ValueError("Pouch child collides with another container owner")
    return {"world": world, "pouches": list(pouches.values()), "children": children}


def _child(capacity, rows):
    items = list(map(saved_item, rows))
    if capacity != len(SPHERES) or len(items) > 1:
        raise ValueError("Invalid pouch child capacity or content")
    for item in items:
        if (item["slot"] != TERA_SLOT or item["static"] != SPHERES[TERA_SLOT]
                or item["created"] != ZERO or item["local"] != ZERO):
            raise ValueError("Invalid pouch child Tera slot")
    return [(item["static"], item["count"]) for item in items]
