"""Read native chest links in the Palworld 1.0.5 GVAS world."""

from collections import Counter
import struct

from pouch_save import _field, _guid, _name, _string, container, container_records


CHEST_TYPES = {"ItemChest", "ItemChest_02", "ItemChest_03", "Box02_Iron"}
ITEM_MODULE = "EPalMapObjectConcreteModelModuleType::ItemContainer"
END = _name("None")


def _bytes(data, name, offset):
    value, end = _field(data, name, "Array", "ByteProperty", offset)
    if len(value) < 4 or struct.unpack_from("<I", value)[0] != len(value) - 4:
        raise ValueError(f"Invalid {name} byte array")
    return value[4:], end


def _memory(data, offset):
    raw, pos = _bytes(data, "RawData", offset)
    _, pos = _bytes(data, "CustomVersionData", pos)
    if not data.startswith(END, pos):
        raise ValueError("Invalid binary memory terminator")
    return raw, pos + len(END)


def _model(data):
    _, pos = _field(data, "BuildProcess", "Struct", "PalMapObjectBuildProcessSaveData", 0)
    _, pos = _field(data, "Connector", "Struct", "PalMapObjectConnectorSaveData", pos)
    _, pos = _field(data, "EffectMap", "Map", "EnumProperty", pos)
    _, pos = _field(data, "Paint", "Struct", "PalMapObjectPaintSaveData", pos)
    raw, end = _memory(data, pos)
    if len(raw) < 216 or end != len(data):
        raise ValueError("Invalid map object model data")
    return raw


def _concrete(data):
    modules, pos = _field(data, "ModuleMap", "Map", "EnumProperty", 0)
    raw, end = _memory(data, pos)
    if end != len(data):
        raise ValueError("Unexpected concrete model data")
    removed, count = struct.unpack_from("<II", modules)
    if removed:
        raise ValueError("Unexpected removed modules")
    pos, links = 8, []
    for _ in range(count):
        name, size = _string(modules[pos:])
        value, pos = _memory(modules, pos + size)
        if name == ITEM_MODULE:
            if len(value) < 16:
                raise ValueError("Missing module container ID")
            links.append(value)
    if pos != len(modules):
        raise ValueError("Unexpected module map data")
    return raw, links


def _chest_module(data):
    if len(data) < 33:
        raise ValueError("Invalid chest item container module")
    attribute_count, = struct.unpack_from("<I", data, 16)
    pos = 20
    for _ in range(attribute_count):
        if pos + 5 > len(data):
            raise ValueError("Truncated chest item container module attributes")
        index_count, = struct.unpack_from("<I", data, pos + 1)
        pos += 5 + 4 * index_count
    if pos + 13 > len(data):
        raise ValueError("Truncated chest item container module configuration")
    all_attribute_count, = struct.unpack_from("<I", data, pos)
    pos += 4 + all_attribute_count
    if pos + 9 != len(data):
        raise ValueError("Invalid chest item container module configuration")
    drop, usage = struct.unpack_from("<IB", data, pos)
    if drop not in (0, 1):
        raise ValueError("Invalid chest item container module disposal flag")
    return bool(drop), usage


def _belong(data):
    info, _ = _field(data, "BelongInfo", "Struct", "PalItemContainerBelongInfo", 0)
    group, pos = _field(info, "GroupId", "Struct", "Guid", 0)
    flag = _name("bControllableOthers") + _name("BoolProperty") + bytes(8)
    value = pos + len(flag)
    if not info.startswith(flag, pos) or info[value:] not in (b"\0\0" + END, b"\1\0" + END):
        raise ValueError("Invalid chest container ownership data")
    return _guid(group), bool(info[value])


def chests(level: bytes) -> dict[str, dict]:
    """Resolve each standard built chest and its saved item container."""
    try:
        return _chests(level)
    except struct.error as exc:
        raise ValueError("Truncated chest save data") from exc


def _chests(level):
    world, _ = _field(level, "worldSaveData", "Struct", "PalWorldSaveData")
    _, pos = _field(world, "CharacterSaveParameterMap", "Map", "StructProperty", 0)
    array, _ = _field(world, "MapObjectSaveData", "Array", "StructProperty", pos)
    count, = struct.unpack_from("<I", array)
    rows, boundary = _field(array, "MapObjectSaveData", "Struct", "PalMapObjectSaveData", 4)
    containers = container_records(world)
    models, concrete_models, targets = Counter(), Counter(), Counter()
    result, pos = {}, 0
    for _ in range(count):
        value, pos = _field(rows, "MapObjectId", "Name", offset=pos)
        static, size = _string(value)
        model, pos = _field(rows, "Model", "Struct", "PalMapObjectModelSaveData", pos)
        concrete, pos = _field(rows, "ConcreteModel", "Struct", "PalMapObjectConcreteModelSaveData", pos)
        if size != len(value) or not rows.startswith(END, pos):
            raise ValueError("Invalid map object record")
        pos += len(END)
        model = _model(model)
        concrete, links = _concrete(concrete)
        model_id, concrete_id = model[:16], model[16:32]
        models[_guid(model_id)] += 1
        concrete_models[_guid(concrete_id)] += 1
        targets.update(_guid(link[:16]) for link in links)
        if static not in CHEST_TYPES:
            continue
        if not any(model_id) or not any(concrete_id) or concrete[:32] != concrete_id + model_id:
            raise ValueError("Invalid or inconsistent chest model identity")
        if _guid(model_id) in result:
            raise ValueError("Duplicate chest model identity")
        if len(links) != 1 or links[0][:16] not in containers:
            raise ValueError("Chest must link to one saved container")
        child = links[0][:16]
        drop_on_dispose, usage = _chest_module(links[0])
        group, controllable = _belong(containers[child])
        content = container(containers, child)
        result[_guid(model_id)] = {
            "model": _guid(model_id),
            "concrete": _guid(concrete_id),
            "static": static,
            "child": content["id"],
            "capacity": content["capacity"],
            "items": content["items"],
            "base": _guid(model[32:48]),
            "group": _guid(model[48:64]),
            "builder": _guid(model[200:216]),
            "container_group": group,
            "controllable_others": controllable,
            "drop_on_dispose": drop_on_dispose,
            "usage": usage,
        }
    if pos != len(rows) or boundary != len(array):
        raise ValueError("Unexpected map object array data")
    for saved in result.values():
        if models[saved["model"]] != 1 or concrete_models[saved["concrete"]] != 1 or targets[saved["child"]] != 1:
            raise ValueError("Ambiguous chest model identity or container ownership")
    return result
