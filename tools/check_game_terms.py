"""Compare the shipped glossary with the player's installed Palworld text tables."""

import argparse
import re
import struct
import subprocess
from pathlib import Path

from lupa.lua54 import LuaRuntime

CATALOGS = Path(__file__).resolve().parents[1] / "Scripts/SmartUtilities/locales"
GAME_TEXT = CATALOGS.parent / "game_text.lua"


def read_text(table, row):
    # Cooked FText stores the source FString after its null-terminated key.
    key = (row + "_TextData\0").encode("ascii")
    offset = table.index(struct.pack("<i", len(key)) + key) + 4 + len(key)
    (size,) = struct.unpack_from("<i", table, offset)
    start = offset + 4
    length = size if size > 0 else -2 * size
    if not length or start + length > len(table):
        raise ValueError(f"Invalid source string for {row}")
    return table[start : start + length].decode("utf-8" if size > 0 else "utf-16le").removesuffix("\0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pak", type=Path)
    parser.add_argument("--repak", default="repak")
    parser.add_argument("--show-variants", action="store_true", help="List local fallbacks that differ from the game")
    args = parser.parse_args()
    lua = LuaRuntime()
    native = lua.execute(GAME_TEXT.read_text(encoding="utf-8"))
    files = subprocess.check_output([args.repak, "list", args.pak])
    game = {m.decode() for m in re.findall(rb"Pal/Content/Localization/Game/([^/]+)/Game\.locres", files)}
    shipped = {path.stem for path in CATALOGS.glob("*.lua")}
    if game != shipped:
        raise SystemExit(f"Locale mismatch, missing {game - shipped}, extra {shipped - game}")
    checked = placeholders = variants = 0
    errors = 0
    for path in sorted(CATALOGS.glob("*.lua")):
        lang = path.stem
        catalog = lua.execute(path.read_text(encoding="utf-8"))
        root = "Pal/Content" if lang == "ja" else f"Pal/Content/L10N/{lang}"
        tables = {}
        terms = dict(native.terms.items())
        terms.update({f"actions.{key}": f"SETTING_KEY_{key}" for key in catalog.actions})
        for key, row in terms.items():
            name = "DT_ItemNameText_Common" if row.startswith("ITEM_NAME_") else "DT_UI_Common_Text_Common"
            if name not in tables:
                asset = f"{root}/Pal/DataTable/Text/{name}.uexp"
                tables[name] = subprocess.check_output([args.repak, "get", args.pak, asset])
            expected = native.label(row, read_text(tables[name], row))
            actual = catalog.actions[key.removeprefix("actions.")] if key.startswith("actions.") else catalog[key]
            if not expected:
                placeholders += 1
                if native.usable(actual):
                    continue
                print(f"{lang} {key} needs a custom label")
                errors += 1
                continue
            if key == "level":
                expected += " %d"
            if actual != expected:
                # Compact HUD labels, status phrases and inflected options vary by language.
                variant = (
                    lang in ("en", "fr")
                    or key in ("level", "menu_other", "box_name", "ko")
                    or (native.compact[lang] and native.compact[lang][key])
                )
                if variant and not key.startswith("actions.") and native.usable(actual):
                    variants += 1
                    if args.show_variants:
                        print(f"{lang} {key} ({row}) game {expected!r}, fallback {actual!r}")
                    continue
                print(f"{lang} {key} ({row}) expected {expected!r}, found {actual!r}")
                errors += 1
            checked += 1
    print(
        f"{len(game)} locales, {checked} labels checked, {variants} local variants, "
        f"{placeholders} placeholders, {errors} differences."
    )
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
