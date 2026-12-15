from pathlib import Path
import struct

import pytest


MODEL = b"\x11" * 16
CONCRETE = b"\x22" * 16
CHILD = b"\x33" * 16
END = b"\x05\0\0\0None\0"
ITEM_MODULE = "EPalMapObjectConcreteModelModuleType::ItemContainer"


def name(value):
    encoded = value.encode("ascii") + b"\0"
    return struct.pack("<I", len(encoded)) + encoded


def tag(key, kind, value, metadata=b""):
    return name(key) + name(kind) + struct.pack("<Q", len(value)) + metadata + b"\0" + value


def record(key, kind, value):
    return tag(key, "StructProperty", value, name(kind) + bytes(16))


def array(key, kind, rows):
    value = struct.pack("<I", len(rows)) + record(key, kind, b"".join(rows))
    return tag(key, "ArrayProperty", value, name("StructProperty"))


def raw(key, data):
    return tag(key, "ArrayProperty", struct.pack("<I", len(data)) + data, name("ByteProperty"))


def memory(data):
    return raw("RawData", data) + raw("CustomVersionData", bytes(4)) + END


def mapping(key, key_type, entries):
    return tag(key, "MapProperty", struct.pack("<II", 0, len(entries)) + b"".join(entries),
               name(key_type) + name("StructProperty"))


def chest(model=MODEL, concrete=CONCRETE, child=CHILD, reflected_model=None, static="ItemChest",
          module_tail=struct.pack("<IIIBI", 0, 0, 1, 1, 0)):
    model_data = (
        record("BuildProcess", "PalMapObjectBuildProcessSaveData", memory(bytes(21)))
        + record("Connector", "PalMapObjectConnectorSaveData", memory(bytes(13)))
        + mapping("EffectMap", "EnumProperty", [])
        + record("Paint", "PalMapObjectPaintSaveData", memory(bytes(24)))
        + memory(model + concrete + bytes(229))
    )
    modules = [name(ITEM_MODULE) + memory(child + module_tail)]
    concrete_data = mapping("ModuleMap", "EnumProperty", modules)
    concrete_data += memory(concrete + (model if reflected_model is None else reflected_model) + bytes(24))
    return (tag("MapObjectId", "NameProperty", name(static))
            + record("Model", "PalMapObjectModelSaveData", model_data)
            + record("ConcreteModel", "PalMapObjectConcreteModelSaveData", concrete_data) + END)


def container(child=CHILD):
    belong = record("GroupId", "Guid", bytes(16)) + name("bControllableOthers") + name("BoolProperty") + bytes(10) + END
    slot = struct.pack("<ii", 2, 7) + name("PalSphere_Tera") + bytes(52)
    return (record("ID", "Guid", child) + END
            + record("BelongInfo", "PalItemContainerBelongInfo", belong)
            + array("Slots", "PalItemSlotSaveData", [memory(slot)])
            + tag("SlotNum", "IntProperty", struct.pack("<i", 10)) + memory(bytes(20)))


def level(objects, containers):
    data = mapping("CharacterSaveParameterMap", "StructProperty", [])
    data += array("MapObjectSaveData", "PalMapObjectSaveData", objects)
    data += mapping("ItemContainerSaveData", "StructProperty", containers)
    data += record("DungeonSaveData", "PalDungeonSaveData",
                   array("MapObjectSaveData", "PalMapObjectSaveData", []) + END)
    return record("worldSaveData", "PalWorldSaveData", data + END)


@pytest.fixture
def chests(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "tools"))
    from pouch_chest_save import chests
    return chests


@pytest.mark.parametrize("kind", ["ItemChest", "Box02_Iron"])
def test_solo_chest_has_the_content_of_its_native_child(chests, kind):
    decoded = chests(level([chest(static=kind)], [container()]))
    assert list(decoded) == ["1" * 32]
    saved = decoded["1" * 32]
    assert saved["model"] == "1" * 32
    assert saved["concrete"] == "2" * 32
    assert saved["static"] == kind
    assert saved["child"] == "3" * 32
    assert saved["capacity"] == 10
    assert saved["items"] == [
        {"slot": 2, "static": "PalSphere_Tera", "count": 7, "created": "0" * 32, "local": "0" * 32}
    ]


@pytest.mark.parametrize("kind", ["crossed", "duplicate-model", "duplicate-concrete", "shared-child", "shared-with-workbench"])
def test_ambiguous_chest_identity_or_ownership_fails(chests, kind):
    other_model = b"\x44" * 16
    other_concrete = b"\x55" * 16
    other_child = b"\x66" * 16
    second = {
        "crossed": chest(other_model, other_concrete, other_child, reflected_model=MODEL),
        "duplicate-model": chest(MODEL, other_concrete, other_child),
        "duplicate-concrete": chest(other_model, CONCRETE, other_child),
        "shared-child": chest(other_model, other_concrete, CHILD),
        "shared-with-workbench": chest(other_model, other_concrete, CHILD, static="Workbench"),
    }[kind]
    with pytest.raises(ValueError):
        chests(level([chest(), second], [container(), container(other_child)]))


def test_a_truncated_container_module_cannot_prove_the_link(chests):
    with pytest.raises(ValueError, match="module"):
        chests(level([chest(module_tail=b"")], [container()]))


def test_a_missing_child_is_an_error_and_a_removed_chest_has_no_record(chests):
    unrelated = container(b"\x44" * 16)
    original = level([chest()], [unrelated, container()])
    before = chests(original)
    with pytest.raises(ValueError, match="saved container"):
        chests(level([chest()], [unrelated]))
    assert chests(level([], [unrelated])) == {}
    assert chests(original) == before


def test_a_duplicate_saved_container_key_is_an_error(chests):
    with pytest.raises(ValueError, match="duplicate container key"):
        chests(level([chest()], [container(), container()]))
