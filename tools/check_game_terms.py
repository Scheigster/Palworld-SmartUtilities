"""Compare the shipped glossary with the player's installed Palworld text tables."""
import argparse
import re
import struct
import subprocess
from pathlib import Path

from lupa.lua54 import LuaRuntime

CATALOGS = Path(__file__).resolve().parents[1] / "Scripts/SmartUtilities/locales"
TERMS = {
    "grapple": "ITEM_NAME_GrapplingGun_1",
    "palette_tools": "COMMON_WORKSPACE_RecipeCategory_4",
    "palette_weapons": "ITEM_FILTER_WEAPON",
    "change_weapon": "SETTING_KEY_ChangeWeaponNext",
    "multicutter": "ITEM_NAME_LaserMiningTool",
    "aim_axe": "ITEM_NAME_Wood",
    "glider": "COMMON_EQUIPMENT_CATEGORY_GLIDER",
    "close": "INPUT_ACTION_Close",
    "search": "COMMON_SEARCH",
    "box_stats": "COMMON_STATUS",
    "box_passives": "COMMON_CHARACTERISTIC",
    "box_sort": "COMMON_SORT",
    "box_speed": "COMMON_GLIDER_SPEED",
    "box_stamina": "COMMON_STATUS_SP",
    "menu_language": "OPTION_LANGUAGE",
    "menu_attack_order": "SETTING_KEY_DirectAttackOrder",
    "menu_commands": "SETTING_KEY_PartnerPalInstructions",
    "menu_on": "SETTING_GRA_NVIDIA_REFLEX_ON",
    "menu_off": "SETTING_GRA_NVIDIA_REFLEX_OFF",
    "sphere_pal": "ITEM_NAME_PalSphere",
    "sphere_mega": "ITEM_NAME_PalSphere_Mega",
    "sphere_giga": "ITEM_NAME_PalSphere_Giga",
    "sphere_tera": "ITEM_NAME_PalSphere_Tera",
    "sphere_master": "ITEM_NAME_PalSphere_Master",
    "sphere_legend": "ITEM_NAME_PalSphere_Legend",
    "sphere_ultimate": "ITEM_NAME_PalSphere_Ultimate",
    "sphere_exotic": "ITEM_NAME_PalSphere_Exotic",
    "sphere_ancient_1": "ITEM_NAME_PalSphere_Ancient_1",
    "sphere_ancient_2": "ITEM_NAME_PalSphere_Ancient_2",
}


def read_text(table, row):
    # Cooked FText stores the source FString after its null-terminated key.
    key = (row + "_TextData\0").encode("ascii")
    offset = table.index(struct.pack("<i", len(key)) + key) + 4 + len(key)
    size, = struct.unpack_from("<i", table, offset)
    start = offset + 4
    length = size if size > 0 else -2 * size
    if not length or start + length > len(table):
        raise ValueError(f"Invalid source string for {row}")
    return table[start:start + length].decode("utf-8" if size > 0 else "utf-16le").removesuffix("\0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pak", type=Path)
    parser.add_argument("--repak", default="repak")
    args = parser.parse_args()
    lua = LuaRuntime()
    files = subprocess.check_output([args.repak, "list", args.pak])
    game = {m.decode() for m in re.findall(rb"Pal/Content/Localization/Game/([^/]+)/Game\.locres", files)}
    shipped = {path.stem for path in CATALOGS.glob("*.lua")}
    if game != shipped:
        raise SystemExit(f"Locale mismatch, missing {game - shipped}, extra {shipped - game}")
    checked = placeholders = 0
    errors = 0
    for path in sorted(CATALOGS.glob("*.lua")):
        lang = path.stem
        catalog = lua.execute(path.read_text(encoding="utf-8"))
        root = "Pal/Content" if lang == "ja" else f"Pal/Content/L10N/{lang}"
        tables = {}
        # English and French retain their compact labels from the original HUD.
        terms = {} if lang in ("fr", "en") else TERMS.copy()
        terms.update({f"actions.{key}": f"SETTING_KEY_{key}" for key in catalog.actions})
        for key, row in terms.items():
            name = "DT_ItemNameText_Common" if row.startswith("ITEM_NAME_") else "DT_UI_Common_Text_Common"
            if name not in tables:
                asset = f"{root}/Pal/DataTable/Text/{name}.uexp"
                tables[name] = subprocess.check_output([args.repak, "get", args.pak, asset])
            expected = read_text(tables[name], row)
            actual = catalog.actions[key.removeprefix("actions.")] if key.startswith("actions.") else catalog[key]
            if expected == "-" and row.startswith("SETTING_KEY_RidingSkill"):
                placeholders += 1
                if actual and actual.strip() not in ("", "-"):
                    continue
                print(f"{lang} {key} needs a custom label")
                errors += 1
                continue
            if actual != expected:
                print(f"{lang} {key} ({row}) expected {expected!r}, found {actual!r}")
                errors += 1
            checked += 1
    print(f"{len(game)} locales, {checked} official labels, {placeholders} placeholders, {errors} differences.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
