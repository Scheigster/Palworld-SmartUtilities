# Smart Utilities translations

Each [catalog](../Scripts/SmartUtilities/locales) uses the Palworld culture code as its filename. English is the fallback. The title-screen warning reads the same catalog without loading SLib.

## Source of each label

- Pal names, nicknames, passive skill widgets and native item details come from the game at runtime. A language override only changes Smart Utilities text.
- Keep the picker tab `box_passives` in the compact local catalogs. The native `COMMON_CHARACTERISTIC` label can exceed the tab width even in English.
- Use `grapple_heading` and `rod_heading` for the inventory column. Tooltips, shortcuts and controller hints keep the full tool names. The [compact picker entries](../Scripts/SmartUtilities/game_text.lua) also take precedence over native labels inside the picker only. Check both automatic and manual language selection.
- [Game text](../Scripts/SmartUtilities/game_text.lua) maps shared labels to rows in `DT_UI_Common_Text_Common` and `DT_ItemNameText_Common`. Shortcut conflicts use `SETTING_KEY_<action>`. When the mod and game languages match, Smart Utilities uses the current game text for those labels. The title-screen warning reads Close and Back directly, even without SLib.
- Keep the `%s` in `menu_custom_master`, `menu_peaceful`, `menu_peaceful_help` and `dependency.back`. They quote the Other option, the command wheel's Peaceful order and the Back button. The order label excludes the first line of the wheel entry, which names the category.
- The binding refresh reads the loaded DataTables on the GameThread and keeps only plain strings. The catalogs supply the fallback before refresh, when a table or row is unavailable, when the row contains a placeholder, or when the player selects another language. Keep every catalog complete.
- Choose rows by meaning. For example, the Ground mount role and the Ground damage type share a word in English but describe different things.
- Translate whole prompts, warnings, diagnostic messages, slot roles and DarnMenu descriptions in context. Use the game's names for the Palbox, inventory, saddles, party, capture rate and tools. Keep `%s`, `%d`, `%%`, line breaks and `{tool_report}` in order. A dash in a game text row for a riding skill needs a descriptive local label.

## Check a game update

The catalogs ship with the mod so they work before a world loads and with a manual language override. The initial comparison used Steam build 27405241. Run the following from the repository root with Lupa and a local copy of repak.

```powershell
python -X utf8 tools/check_game_terms.py "D:\SteamLibrary\steamapps\common\Palworld\Pal\Content\Paks\Pal-Windows.pak" --repak "$env:PALWORLD_MODS_ROOT\.tools\repak\repak.exe"
python -m pytest -q tests/test_i18n.py tests/test_darn.py tests/test_dependency.py tests/test_pack.py
```

The [glossary check](../tools/check_game_terms.py) uses the runtime mappings and placeholder rules. Pass `--show-variants` to see differences allowed for compact or inflected local fallbacks. Japanese uses the base text tables. The other locales use the matching `L10N` directory. Review each reported difference in context before updating a catalog. Keep extracted game files out of the repository.

When adding a language, update [locale.lua](../Scripts/SmartUtilities/locale.lua), the [deployment allowlist](../Deploy-Mod.ps1), the coverage list in [test_i18n.py](../tests/test_i18n.py) and the [configuration options](../Scripts/config.lua).
