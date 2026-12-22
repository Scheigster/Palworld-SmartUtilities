# Smart Utilities

Keep your five combat Pals and take three mounts and a glider with you. Store a grapple, pickaxe, axe and fishing rod without giving up a weapon slot. When you aim at a wild Pal, Smart Spheres suggests which sphere to throw.

Utility Pals, Utility Tools and Smart Spheres are on by default. You can [turn each one off independently](#in-game-settings).

> [!WARNING]
> Back up your saves before installing. Palworld saves the extra slots even when they're empty. [Remove the slots from every affected world](#saves-and-uninstallation) before you uninstall the mod.

[Install](#installation) · [Controls](#shortcuts-outside-the-palbox) · [Utility Pals](#in-the-palbox) · [Utility Tools](#tools-in-the-inventory) · [Smart Spheres](#smart-spheres) · [Settings](#in-game-settings) · [Update](#updating) · [Changelog](CHANGELOG.md)

## Installation

Smart Utilities 1.0 supports **single-player** on Palworld 1.1 for Windows (Steam build 27199634) with UE4SS v4.0.0. Co-op hosts, clients and dedicated servers are unsupported.

1. Close Palworld. Copy `%LOCALAPPDATA%\Pal\Saved\SaveGames` somewhere safe.
2. This checkout requires **SLib 1.12 or later in the 1.x series**. Use [From source](#from-source) until matching packages are available. For packaged builds, download compatible runtime ZIPs from [SLib releases](https://github.com/Scheigster/Palworld-SLib/releases) and [Smart Utilities releases](https://github.com/Scheigster/Palworld-SmartUtilities/releases). GitHub's automatic source archives have a different layout.
3. Extract the `Mods` folder from each ZIP into `<Palworld>\Mods\NativeMods\UE4SS`, starting with SLib. The two mods should sit side by side.
4. Launch Palworld. Before opening a world, check `UE4SS.log` for `Utility Pals=true Utility Tools=true Smart Spheres=true` with default settings. With Utility Pals enabled, also look for `Native combat filters ready`.
5. Resolve any dependency, configuration or party size errors before loading a save. Try a copy of your world first.

If Smart Utilities cannot load SLib, it stays disabled. A title screen warning offers the [Nexus Mods files](https://www.nexusmods.com/palworld/mods/6281?tab=files) or the [Steam Workshop item](https://steamcommunity.com/sharedfiles/filedetails/?id=3859254147). If both appear, choose the source you use for SLib or use Back to dismiss the warning. Close Palworld, install or repair SLib, then restart **before loading a world**. Dismissing the warning leaves Smart Utilities disabled. Check `UE4SS.log` if the dialog cannot appear.

<details>
<summary>Check the installed files and native filters</summary>

Look for these files under `<Palworld>\Mods\NativeMods\UE4SS`.

```text
Mods\SLib\enabled.txt
Mods\SmartUtilities\enabled.txt
Mods\SmartUtilities\Scripts\main.lua
Mods\SmartUtilities\Scripts\SmartUtilities\Combat.dll
```

The DLL checks each native filter at startup. A missing or ambiguous target disables the filters that depend on it. Check `UE4SS.log` for `Native combat filters unavailable` and the affected groups. The peaceful command wheel order remains available through Lua. Controller page switching requires both Pal cycling hooks and can work even if all combat filters fail.

The [offline native audit](native/README.md) resolves all five groups on Steam build 27405241 (1.1.1). In-game validation of this build is pending.

</details>

## Shortcuts outside the Palbox

| Default control | Action |
| --- | --- |
| Tap Left Alt | Equip the suggested tool. Otherwise, recall your mount. If none is out, call Water while swimming or Ground anywhere else. |
| Double-tap Left Alt | Call Air if no mount is out. Start the second press within 300 ms of releasing the first. |
| Hold Left Alt | Show the tool palette after 350 ms. If you have a grapple equipped, aim it. Left-click to fire or release to cancel. |
| Left Alt + mouse wheel | Equip the previous or next tool immediately. Scrolling cancels quick grapple aim. |
| Left Alt + 1 | Call or recall Ground. |
| Left Alt + 2 | Call or recall Water. |
| Left Alt + 3 | Call or recall Air. |
| Jump while airborne | Use your glider. |
| Sphere-switch key | Select the suggested sphere. Press again to cycle manually. |

A tap takes effect when you release Left Alt. To call a mount while a tool prompt is visible, turn away or use the mount's number shortcut. The number shortcuts also switch directly between mounts. If Ground or Water is empty, double-tap for Air.

AltGr stays available. Shortcuts pause in menus, chat and the Palbox. By default, entering the Arena recalls utility Pals and blocks shortcuts.

The lower-right palette briefly highlights the tool you equip. With a weapon in hand, scrolling starts from the grapple and skips empty slots. Release Left Alt to switch back to weapons with the wheel.

Direct tool shortcuts start **Off**. In Darn Mod Options, choose **Master + key** or **Custom** for any tool you want to bind. You can scroll as soon as you press the master key.

On upgrade, the old default tool shortcuts are disabled and the three mounts move from 5–7 to 1–3. Your custom shortcuts stay in place. If one already uses a new mount shortcut, that mount keeps its previous key. The separate Alt + V picker has been removed.

### Controller

Use the default controller layout. Prompts follow Palworld when you switch between keyboard and controller.

| Control | Action |
| --- | --- |
| L3 with toggle sprint | Hold for 350 ms to call Ground or Water, or recall your mount. |
| L3 with hold-to-sprint | Tap for up to 180 ms for the same action. Allow 300 ms for a possible second click. |
| Double L3 | Call Air or recall your mount. Each click and the gap between clicks can last up to 300 ms. |
| Tap Y / Triangle | Equip the suggested tool, return from a tool to a weapon, or cycle weapons normally. |
| Hold Y / Triangle outside aim | Start on the page for the held item. Right opens tools, left returns to weapons, up and down navigate. Release to equip. |
| Aim with LT / L2 and tap Y / Triangle | Switch weapons normally. During quick grapple aim, return to the previous item. |
| Aim with LT / L2 and hold Y / Triangle | Aim the grapple after the configured hold time (350 ms by default). RT / R2 fires. Release LT / L2 to cancel. |
| Y / Triangle in Inventory | Move a tool between the bag and its utility slot. Stow an active tool first. |
| Down past the presets in the Palbox | Select a utility slot. Move left or right to switch roles. X / Square opens details and Y / Triangle returns the Pal to storage. |
| A / Cross on a utility slot | In the Palbox, choose a compatible Pal. In Party, open the Pal's details. |
| B / Circle in the picker | Close the list and return to the same utility slot. |

In the picker, use up and down to browse. Move left or right to a page arrow and confirm to change pages. Move up from the first Pal to sort the list or switch between Stats and Passives.

Casting and fighting a fish block tool changes. Opening the bait picker alone leaves fishing available. If the native Pal cycling filter cannot load, controller page switching is disabled to avoid changing Pals during navigation.

## In the Palbox

Open the Palbox and look under **Party Preset**. Each distinct tower boss unlocks one slot, regardless of which tower you tackle first. The first unlocks **Ground**, the second **Glider**, the third **Water** and the fourth **Air**.

Choose **Free** in [settings](#in-game-settings) to unlock all four slots immediately. Mounts still need the saddle for their exact variant by default. Gliders need no gloves.

- **Left-click** an unlocked slot to browse compatible Pals across all boxes. Click a row to assign that Pal. Click the slot again or the red cross to close the list.
- **Drag** between a utility slot and storage, your party or Base Pals. Green corners indicate a valid drop. Red means the Pal can't go there. Drop onto another Pal to swap, even with a full Palbox.
- **Right-click** (the default Move control) to return a Pal to storage, even if the slot has locked again. If storage is full, the Pal stays put.

If a recovery warning appears, check the occupants and return the affected Pals before assigning others. Closing the Palbox cancels a swap waiting for recall. If sorting moves the destination during a drag, start the drag again.

<details>
<summary>Find the fastest mount or compare passives</summary>

The list opens on **Stats**. Search by name, species or internal ID. Click **Name** or a stat to sort all results and return to page one. Click again to reverse the order.

Switch to **Passives** to see up to four skills in the same order and colors as the Pal's details. Switching views keeps your search, page and sort order.

Ground and Air sort by sprint speed, Water by fast swim speed. Stamina breaks ties. Estimates include movement and stamina passives, plus swimming passives for Water. For example, King of the Waves alone raises a fast swim speed of 900 to 1,350. Temporary effects and partner skills don't count. Gliders sort by glide speed at the current rank, then by skill rank out of five.

Bars use the same scale in every Palbox. The maximum combines the [best base stat for the role](https://paldb.cc/en/Mounts) with up to four of the strongest relevant passives. A dash means the value is unavailable.

Hover over a row to inspect the Pal. An orange cave on a crossed-out portrait marks an expedition. You can inspect that Pal but can't select it.

</details>

<details>
<summary>Read the portraits and check a summoned mount</summary>

Press **P** to open **Pals in Party**. Under **Release Pal**, hover over a utility portrait to see the model and partner skill, or click for read-only details. Change assignments in the Palbox.

A diagonal line marks a locked slot. The lock at the top right marks a favorite. A red saddle means you're missing that variant's saddle. Green shows HP and orange shows fullness. The feed bag feeds all four Pals, even while stowed. A red portrait with no HP means the Pal is knocked out and can't be summoned.

Beside the combat selector, one key marks Ground or Water and two mark Air. Empty slots stay hidden. The cyan ring and recall key remain visible after you dismount. Tap Left Alt away from fishing targets to dismount and recall in one step. If auto-mount fails, press **F** near the Pal.

</details>

## Tools in the inventory

All four tool slots are available immediately. Right-click a tool in your bag to store it. If the slot is full, the old tool takes its place in the bag. Right-click a stored tool to put it back. Stow an equipped tool before moving it.

You can start with empty hands. Equipping a tool leaves it in its own slot on the separate tools page. Release Left Alt and scroll to switch back to a weapon. If you enabled a direct tool shortcut, press it again to return to your original weapon or empty hands.

| Target | How to use Left Alt |
| --- | --- |
| Tree, stump or ore | On foot, face the resource within 5 m. Tap when the tool prompt appears. You can move the camera off the trunk. |
| Fish shadow or salvage barrel | Aim at the water near the shadow or at the barrel within 25 m. Tap to equip the rod, even while mounted. Casting, salvage and the minigame stay manual. The game's casting range still applies. |
| Grapple point | On foot or falling, hold until the crosshair appears. Left-click and release. Your previous item returns after the pull. Select the grapple with the wheel to keep it equipped. |

Once you have the right tool in hand, the prompt clears and a tap controls your mount again. Turn off **Context tools** to keep only manual tool selection. **Hold to aim grapple** and **Hold time (ms)** control the grapple separately.

<details>
<summary>Move tools, choose a Multicutter slot or resolve a key conflict</summary>

The four slots follow the six native positions without moving weapons or unlocking weapon slots. The grapple lines up with Head, the pickaxe with Body, the axe with Shield and the rod with Glider. If another mod uses a row, the tool moves between the bag and weapons and the row keeps QuickEquip. Pressing **R** for Convenient Bulk Storage hides equipment and tools together.

Drag a tool from the bag or an inactive weapon slot. Left-click a stored tool to pick it up and click again to cancel. Drop it in an empty bag slot or an empty, unlocked, inactive weapon slot. Right-click prefers the bag.

The Plasma Multicutter fits either the Pickaxe or Axe slot. Right-clicking one in the bag replaces an existing Multicutter first. Otherwise, it fills the first empty slot, Pickaxe before Axe. If both are full, it replaces the pickaxe. Drag to choose a slot or store two.

Near trees and ore, the Multicutter takes priority even at zero durability. If you have two, the Pickaxe slot wins. The wheel lets you select either slot directly.

If the grapple is already in hand, releasing Left Alt stops aiming and leaves it equipped. When **Move closer** appears, get within 5 m and face the resource you want.

</details>

## Smart Spheres

Aim at a wild Pal with at least one sphere in stock. Look below its HP bar, or on the boss bar for an Alpha. Smart Spheres shows the recommendation for the eligible Pal nearest the crosshair. A green check replaces the shortcut when you have the suggested sphere equipped. Press again to cycle freely. The sphere and percentage stay visible while you cycle.

The mod suggests the cheapest sphere that reaches your **Target capture rate** (65% by default). If none does, it shows your strongest available sphere in amber, even below 1%. Older profiles can keep their previous minimum rate setting. It has no effect.

The percentage comes from the game's aiming reticle. An **≈** marks an estimate when the reticle rate is unavailable. **< 1%** means a positive chance below one percent.

To keep your usual key for manual cycling, set **Select suggested sphere** to **Custom**, pick a **Custom sphere key** and select **Apply**. An unset key or one already used for cycling keeps the default behavior.

## In-game settings

For an in-game settings page, install [DarnMenu](https://www.nexusmods.com/palworld/mods/4245) 1.8.11 alongside Smart Utilities. You can also [edit the configuration file](#progression-and-configuration).

Open **Esc → Darn Mod Options → Smart Utilities**, choose your modules under **Essentials** and select **Apply**. Settings affect every world.

**Language** defaults to **Auto** and follows Palworld. To override it, select a language by its native name and apply. Reopen Darn Mod Options to see the updated page. Pal names and native game controls still use Palworld's language.

| Change | When it takes effect |
| --- | --- |
| Language, Smart Spheres, its key and target rate, tool prompts or grapple timing | On Apply |
| Utility Pals, Utility Tools, progression, master key, direct shortcuts or bonus exclusion | After restarting Palworld |

Before turning off a slot module, [empty its slots in every world](#saves-and-uninstallation). Turning it back on and restarting gives you empty slots with your settings intact.

<details>
<summary>Change shortcuts and check conflicts</summary>

Choose Left Alt, Left Ctrl, Left Shift or **Other** for a letter, digit or function key. In **Master + key** mode, changing Alt to Ctrl changes Alt + 1 to Ctrl + 1. **Custom** keeps the full shortcut you enter, such as Shift + R or R alone. **Off** disables that shortcut.

Apply, then reopen Darn Mod Options to see **Conflict** notes. You can keep a binding shared with Palworld. If two Smart Utilities actions share a key, change one and apply again. The last valid settings stay active in the meantime.

</details>

<details>
<summary>Keep utility Pals out of combat and work</summary>

All four options start enabled, including on existing profiles.

- **Block mounted attacks** disables the three attacks and hides their shortcuts. Flight and dismount controls stay visible.
- **Force peaceful orders** blocks direct attack orders. Recalling the Pal restores the party's last wheel order.
- **Block utility Pal work** stops jobs at bases and in the field, including direct assignments. Applying it mid-job brings the Pal back to you. Other Pals and work suitabilities are unaffected.
- **Exclude utility bonuses** prevents utility Pals, including the glider, from buffing you or other Pals. They keep effects that apply to themselves.

</details>

## Progression and configuration

Without a DarnMenu profile, edit [`Scripts/config.lua`](Scripts/config.lua) while Palworld is closed. Uncomment the settings you want to change. To skip the towers, set `config.progression = "free"`. The default `"milestones"` uses tower victories.

DarnMenu imports gameplay settings once into `Mods/shared/SmartUtilities_user.lua`. **That file takes precedence even after you uninstall DarnMenu.** Party size, species profiles, debug logging and toast duration always come from `config.lua`.

<details>
<summary>Configure modules, language, keys and mount profiles by hand</summary>

- Set `config.utility_pals`, `config.utility_tools` or `config.smart_spheres` to `false` to disable a module.
- Set `config.language` to `"auto"` or one of the [supported locales](Scripts/SmartUtilities/locales). Use `"zh-Hans"` for Simplified Chinese, `"zh-Hant"` for Traditional Chinese, `"es"` for Spanish (Spain) or `"es-MX"` for Latin American Spanish. The other codes are `de`, `en`, `fr`, `id`, `it`, `ja`, `ko`, `pl`, `pt-BR`, `ru`, `th`, `tr` and `vi`. Unsupported game languages fall back to English.
- Use UE4SS key names. Set a shortcut to `false` to disable it. For a separate sphere key, set `config.mode_sphere = "custom"` and `config.key_sphere = "R"` if R is free.
- With `allow_hybrid_mounts` enabled, a flying mount that can walk may also use Ground. Set it to `false` to restrict Pals to their primary role.
- Extend the [mount profiles](https://paldb.cc/en/Mounts) with the internal CharacterID, for example `config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }`. Profiles can't create saddles or abilities.
- Keep `base_party_size = 5`. The accepted range is 1 to 251 so the total fits within 255 slots. Invalid values disable the mod at startup. Other sizes are unverified.

</details>

## Saves and uninstallation

**Keep Smart Utilities installed until the extra slots are gone from every affected world and character.** If you only want to turn off one module, follow steps 1 to 4 for that module.

1. Back up your saves and the matching `SmartUtilities_*.json*` files in `Mods/shared`. Make room in your Palbox and bag.
2. In each world, right-click each utility Pal in the Palbox and each stored tool in the inventory. Check where they went, close both menus, save and exit the world.
3. Disable **Utility Pals** and **Utility Tools** in Essentials, select **Apply** and restart Palworld. Without a profile, use the [configuration file](#progression-and-configuration). Reload each world. You can still withdraw anything you missed. Close the menus so the mod can remove the empty slots.
4. Reopen the Palbox and inventory. Check that the slots are gone, the Pals are in storage and the tools are in the bag or native weapon slots. **Stop if anything is missing or extra slots remain.** Otherwise, save and exit each world.
5. Close Palworld and remove Smart Utilities from the active mod list. If you use junctions, detach the links without deleting their targets.

<details>
<summary>Recover assignments or investigate a failed transfer</summary>

Palworld saves the Pals. `Mods/shared/SmartUtilities_state_store.json` records their IDs by world and player. Utility Pals can restore assignments to empty, unlocked slots after loading. Disabling the module and emptying its slots clears the assignments.

The party menu keeps all nine slots if any utility slot is occupied or unreadable. It checks the local party before displaying the two groups separately. Make changes in the Palbox.

If a JSON journal is unreadable or larger than 1 MiB, stop transfers. Keep the file, its `.bak` copy if present and `UE4SS.log`. If inventory restoration is incomplete, quit without saving if possible and return to an intact backup.

For an older save with a borrowed tool, finish stowing it before moving tools. Bind **Diagnostic** in DarnMenu to log your loadout, nearby resource count, target, distance and tracking time. Without a profile, use `config.hotkeys.tool_report`. In an existing profile, you can set `mode_tool_report = "custom"` and `key_tool_report = { key = "D", modifiers = { "CONTROL", "SHIFT" } }` with the game closed.

Set `config.debug = true` and restart for detailed logs and on-screen reports, including tool equip and stow messages. Normally SLib shows only slot removal and inventory lock notices. The `[SmartUtilities]` messages last `config.toast_duration_frames` frames (300 by default).

</details>

<details>
<summary>Check compatibility with other mods</summary>

BaseMonitor and PalDumper keep their shortcuts. PalWheel, InstantPalboxSearch and custom party sizes are unverified. Before changing `base_party_size` or adding a mod such as More Pal Slots, complete steps 1 to 4 for Utility Pals. A party size mismatch suspends actions. Restore the previous configuration before emptying the slots.

Smart Spheres can read an equipped Sphere Pouch, but this combination is outside 1.0 support. Keep the original dependencies installed when loading a world with custom storage.

</details>

## Updating

1. Close Palworld completely. Back up `%LOCALAPPDATA%\Pal\Saved\SaveGames`, `Mods\shared\SmartUtilities_*` and `Mods\SmartUtilities` (for any legacy files or `config.lua`). If you use a junction, copy the configuration from its target too.
2. Update the scripts and DLL together. Runtime journals now live in `Mods\shared` as `SmartUtilities_state_store.json*` and `SmartUtilities_tools-*.json*` (kept across mod-folder replacements). Existing `state_store.json*` and `tools-*.json*` files beside `Scripts` are migrated automatically when `Mods\shared` has no matching file yet. Keep legacy `pickaxe-*.json*` beside `Scripts` until retired. Compare your `config.lua` with the new defaults.
3. Restart Palworld. Avoid UE4SS hot-reload. Repeat the [startup checks](#installation), then load a copy of the world and verify the slot occupants after reloading.

If you deleted the mod folder before upgrading from 2.1.0 or earlier, Smart Utilities can rebuild missing journals from your save. It checks the ten-slot loadout for compatible tools and the expanded party for compatible Pals in unlocked slots. Recovery runs silently and appears in `UE4SS.log`. Unreadable journals and backups still require [manual checks](#saves-and-uninstallation).

<details>
<summary>Migrate from Smart Utility (singular) or PalSchema</summary>

After backing up, move `Mods/SmartUtility` outside `Mods` before installing Smart Utilities. With the game still closed, migrate your files.

- Copy the JSON files and backups listed above into `Mods/SmartUtilities`. Transfer technical overrides to the new `Scripts/config.lua`.
- In `Mods/shared`, rename `SmartUtility_user.lua*` and `SmartUtility_last.lua*` with the `SmartUtilities` prefix, including backups. If both versions exist, keep the active settings.
- Archive `DarnMenu_schema_SmartUtility.lua*` outside `shared`. Delete only the `SmartUtility` entry from `DarnMenu_schema_index.lua` if present. To retain collapsed sections, change `Smart Utility|` to `Smart Utilities|` in `DarnMenu_folds.lua`. DarnMenu recreates the schema on world load.
- Replace `SmartUtility` with `SmartUtilities` in `mods.txt` or `mods.json` if you use either. Migration updates the old numpad defaults and drops Alt + F. Other custom and disabled bindings carry over.

The old `auto` and `palschema` modes now use Towers. Purchases no longer unlock slots. Choose Free to keep all roles open or right-click a Pal to withdraw it from a relocked slot.

**If you bought PalSchema items, keep PalSchema and their definitions and assets installed.** The save may fail to load without them. To hide the offers, remove only `raw/DT_ItemShop.json` from `Mods/PalSchema/mods/SmartUtilities` (formerly `SmartUtility`). If you never purchased items, you can remove the companion folder while the game is closed.

</details>

## From source

<details>
<summary>Deploy locally, build release archives and run targeted tests</summary>

Use PowerShell 7 from the repository root with a sibling `Palworld-SLib` checkout. Set `SLIB_ROOT` for a different source location. Back up your saves and close Palworld. Deploy SLib first, then choose one Smart Utilities command.

```pwsh
# Deploy the library from the sibling checkout before the mod
pwsh -NoProfile -File ..\Palworld-SLib\Deploy-Mod.ps1

# Mod with native filters and tower progression
pwsh -NoProfile -File .\Deploy-Mod.ps1 -PreserveConfig

# Development with an NTFS junction to the repository scripts
pwsh -NoProfile -File .\Deploy-Mod.ps1 -Link
```

Pass `-PalworldDir` to both scripts for a custom game path. The mod installs under `Mods\NativeMods\UE4SS\Mods\SmartUtilities`. Copy mode with `-PreserveConfig` keeps the installed configuration. Missing settings use defaults and obsolete proof-of-concept options are ignored. `-Link` uses the repository configuration and moves a previous Scripts copy to `SmartUtilities-backup-*` in the game root.

### Building the release archives

This writes separate runtime ZIPs and `SHA256SUMS.txt` to `dist`. Omit `-IncludeSLib` to package only Smart Utilities.

```pwsh
pwsh -NoProfile -File ./tools/Build-Release.ps1 -Version 1.0.0 -IncludeSLib
```

### Pre-commit checks

After installing the development tools below, enable the repository hooks once per clone.
The same hooks directory contains the commit message validator.

```pwsh
git config --local core.hooksPath .githooks
git hook run pre-commit
```

Git runs this check on each commit. To run it directly, use `python tools/check_commit.py`.
The checker copies the index into a temporary directory, including partially staged files.
It runs strict formatting, Ruff and PowerShell checks followed by LuaLS. It never formats or stages files.
CI runs the same command on the checked-out revision and also runs the test suite.

[The LuaLS baseline](tools/luals-baseline.txt) records warnings reviewed at commit `0f0bca2`.
Each line allows one warning with the same path, rule, position within the trimmed line and source text.
Moving a line within a file is fine. Editing it can trigger a fresh review. Errors always block.
Remove obsolete entries when fixing warnings. Unused entries are reported without failing the check.
Keep new exceptions subject to review. Run `python tools/check_lua.py --warnings` to see the full inventory.

### Lua diagnostics

Run `python tools/check_lua.py` from this checkout with Python 3.12+ on Windows or Linux x64.
The first run downloads LuaLS 3.19.4 and the [UE4SS declarations](https://github.com/UE4SS-RE/RE-UE4SS/blob/b35c8f212044dd8159ccc5c6e43f878280230a69/assets/Mods/shared/Types.lua)
into `.tmp` and verifies both SHA-256 hashes. No game installation is required.
Open this repository as a workspace folder in a LuaLS editor after setup. The editor uses
the sibling `../Palworld-SLib/Scripts` library. The command also honors `SLIB_ROOT` for alternate checkouts.

CI blocks LuaLS errors, including undefined globals, lowercase global declarations and missing required arguments.
Run `python tools/check_lua.py --warnings` to inspect additional diagnostics. This stricter command exits
with a nonzero status on warnings. Reflected Palworld members and runtime validity checks are only partially
visible to LuaLS. The declarations in `types/` supplement UE4SS for development only.

### Formatting and script checks

Use Python 3.12+, PowerShell 7.4.6+ and Git on Windows or Linux x64.

```pwsh
python -m venv .venv-dev
.\.venv-dev\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
pwsh -NoProfile -File tools/Test-Quality.ps1
pwsh -NoProfile -File tools/Test-Quality.ps1 -Strict
```

Activate the environment in each new shell before running Python commands. On Linux with PowerShell use `./.venv-dev/bin/Activate.ps1`. The quality script automatically prefers this local environment. CI installs the same requirements into its Python runner.

The first run verifies and caches StyLua 2.7.0 and PSScriptAnalyzer 1.25.0 under `.tmp/quality`.
Both modes inspect tracked and non-ignored new source files without rewriting them.
Standard mode fails on Lua parse failures, Ruff E9/F diagnostics, PowerShell errors and tool failures.
The hook and CI use strict mode, which also fails on formatting differences, other Ruff findings and PowerShell warnings.
To format individual files, run `.tmp/quality/stylua-2.7.0-windows/stylua.exe path/to/file.lua`
(on Linux use `.tmp/quality/stylua-2.7.0-linux/stylua`) or `python -m ruff format path/to/file.py`.
Review the diff and run the affected tests before committing.

### Transfer properties

Install the test dependencies listed below. Run the offline checks from this checkout.

```pwsh
python -m pytest -q tests/test_transfer_properties.py --hypothesis-show-statistics
python -m pytest -q tests/test_transfer_properties.py --hypothesis-seed=42 --hypothesis-show-statistics
```

The first command explores new cases. The second uses a fixed seed for comparisons with the same
dependency versions. Each example starts a fresh Lua 5.4 runtime. Tool tests use temporary journals
and the simulated Smart Utilities inventory to check edits, swaps, reloads and uncertain requests.
The stack test exercises SLib directly because the tool controller only moves single items.
On failure, keep the minimized inputs as an explicit Hypothesis example. Use the printed
reproduction decorator with the same Hypothesis version to investigate a failure locally.

### Targeted tests

For a release candidate, follow the [pre-release test plan](docs/PRE_RELEASE.md) to check the packaged mod offline and in game and write a private verdict.

Check Windows deployment, Lua syntax and default controls with the SLib checkout available. For [live tests](docs/LIVE_TESTS.md), use a reserved save copy and the shared tools in the workspace root (`../..` under `MyMods`, or `../Palworld-Mods` for sibling clones) or `PALWORLD_MODS_ROOT`.

```pwsh
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_pack.py tests/test_lua_syntax.py
```

</details>

## License

Smart Utilities uses the [Palworld Mod License 1.0](LICENSE). SLib includes [json.lua v0.1.2](https://github.com/rxi/json.lua/tree/v0.1.2) under its own MIT notice. The native filters use [MinHook](Scripts/SmartUtilities/MinHook-LICENSE.txt).
