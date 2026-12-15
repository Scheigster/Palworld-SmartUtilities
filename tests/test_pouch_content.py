import json
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "tools/pouch_lab"
ITEM = "SmartUtility_SpherePouch"


def read(name):
    return json.loads((PACK / name).read_text(encoding="utf-8"))


def test_solo_recipe_and_research_use_the_same_unstackable_item():
    item = read("items/pouch.json")[ITEM]
    assert item["Type"] == "Generic" and item["Rank"] == 2 and item["MaxStackCount"] == 1
    assert (item["TypeA"], item["TypeB"]) == ("Material", "MaterialProccessing")
    recipe = item["Recipe"]
    assert recipe["Product_Count"] == 1
    assert [(recipe[f"Material{i}_Id"], recipe[f"Material{i}_Count"]) for i in range(1, 5)] == [
        ("Leather", 5), ("Cloth", 2), ("Pal_crystal_S", 5), ("PalCrystal_Ex", 1)]
    tech = read("raw/technology.json")["DT_TechnologyRecipeUnlock"][ITEM]
    assert tech["IsBossTechnology"] and tech["LevelCap"] == 13 and tech["Cost"] == 1
    assert tech["UnlockItemRecipes"] == {"Items": [ITEM]}
    assert tech["IconName"] == ITEM
    for locale, name in (("fr", "Sacoche à sphères"), ("en", "Sphere Pouch")):
        texts = read(f"translations/{locale}/pouch.json")
        assert texts["DT_ItemNameText"]["ITEM_NAME_" + ITEM] == texts["DT_TechnologyNameText"][tech["Name"]] == name
        assert texts["DT_ItemDescriptionText"]["ITEM_DESC_" + ITEM]
        assert texts["DT_TechnologyDescText"][tech["Description"]]
    assert item["IconTexture"] == "$resource/SUSoloPouchLab/SpherePouch"
    png = (PACK / "resources/images/SpherePouch.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[25] == 6
    width, height = struct.unpack_from(">II", png, 16)
    assert width == height and width >= 256
    assert not any(ITEM in p.read_text(encoding="utf-8") for p in (ROOT / "PalSchema").rglob("*.json"))
