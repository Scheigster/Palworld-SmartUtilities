# Smart Utilities translations

Each [catalog](../Scripts/SmartUtilities/locales) uses the Palworld culture code as its filename. English is the fallback. The title-screen warning reads the same catalog without loading SLib.

## Source of each label

- Pal names, nicknames, passive skill widgets and native item details come from the game at runtime. A language override only changes Smart Utilities text.
- The [glossary check](../tools/check_game_terms.py) maps the ten spheres, grappling gun, plasma multicutter, wood, equipment categories, picker labels and shared settings to Palworld rows. The `actions` table uses `SETTING_KEY_<action>` for shortcut conflicts. The original English and French catalogs retain their short HUD and menu labels.
- Translate whole prompts, warnings, diagnostic messages, slot roles and DarnMenu descriptions in context. Use the game's names for the Palbox, inventory, saddles, party, capture rate and tools. Keep `%s`, `%d`, `%%`, line breaks and `{tool_report}` in order. A dash in a game text row for a riding skill needs a descriptive local label.

## Check a game update

The catalogs ship with the mod so they work before a world loads and with a manual language override. The initial comparison used Steam build 27405241. Run the following from the repository root with Lupa and a local copy of repak.

```powershell
python -X utf8 tools/check_game_terms.py "D:\SteamLibrary\steamapps\common\Palworld\Pal\Content\Paks\Pal-Windows.pak" --repak "$env:PALWORLD_MODS_ROOT\.tools\repak\repak.exe"
python -m pytest -q tests/test_i18n.py tests/test_darn.py tests/test_dependency.py tests/test_pack.py
```

The check compares available locales and exact labels without modifying the game or catalogs. Japanese uses the base text tables. The other locales use the matching `L10N` directory. Review each reported difference in context before updating a catalog. Keep extracted game files out of the repository.

When adding a language, update [locale.lua](../Scripts/SmartUtilities/locale.lua), the [deployment allowlist](../Deploy-Mod.ps1), the coverage list in [test_i18n.py](../tests/test_i18n.py) and the [configuration guide](../README.md#progression-and-configuration).
