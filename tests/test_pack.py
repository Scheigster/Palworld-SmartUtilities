import json
import os
import subprocess
from pathlib import Path

import pytest

from conftest import REPO_ROOT, require_mod

PACK = REPO_ROOT / "PalSchema" / "UtilitySlots"


def read(relative):
    return json.loads((PACK / relative).read_text(encoding="utf-8"))


def test_medal_shop_appends_four_localized_key_items(lua):
    items = read("items/gear.json")
    offers = read("raw/DT_ItemShop.json")["DT_ItemShopCreateData"]["Medal_Shop_1"]["productDataArray"]["Items"]
    assert {row["StaticItemId"]: row["OverridePrice"] for row in offers} == {
        "UtilitySlots_Ground": 50, "UtilitySlots_Glider": 75,
        "UtilitySlots_Water": 100, "UtilitySlots_Air": 150,
    }
    assert len(items) == len(offers) == 4
    for role in require_mod(lua, "UtilitySlots.slot_definitions").list.values():
        item = items[role.item]
        assert item["TypeA"] == "Essential" and item["MaxStackCount"] == 1
        assert item["IconTexture"].startswith("$resource/UtilitySlots/")
        icon = PACK / "resources/images" / (Path(item["IconTexture"]).name + ".png")
        assert icon.read_bytes().startswith(b"\x89PNG")
        for lang in ("fr", "en"):
            texts = read(f"translations/{lang}/gear.json")
            assert texts["DT_ItemNameText"]["ITEM_NAME_" + role.item]
            assert texts["DT_ItemDescriptionText"]["ITEM_DESC_" + role.item]


@pytest.mark.skipif(os.name != "nt", reason="The deploy script creates NTFS junctions")
def test_deploy_copy_preserve_and_link(tmp_path):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    (mods / "PalSchema/mods").mkdir(parents=True)
    target = mods / "UtilitySlots/Scripts"
    companion = mods / "PalSchema/mods/UtilitySlots"
    deploy = REPO_ROOT.parent / "scripts/Deploy-Mods.ps1"

    def run(*options):
        subprocess.run(["pwsh", "-NoProfile", "-File", str(deploy), "-Mod", REPO_ROOT.name,
                        "-PalworldDir", str(tmp_path), *options], check=True)

    run()
    assert (target / "main.lua").exists() and not companion.exists()
    (target / "config.lua").write_text("return { language='en' }")
    run("-PreserveConfig", "-PalSchema")
    assert "language='en'" in (target / "config.lua").read_text()
    assert (companion / "items/gear.json").exists()
    run("-Link", "-PalSchema")
    assert target.samefile(REPO_ROOT / "Scripts") and companion.samefile(PACK)
    run("-PalSchema")
    assert not target.samefile(REPO_ROOT / "Scripts") and not companion.samefile(PACK)
