# Smart Utilities

Keep your five combat Pals and bring a ground mount, a water mount, a flying mount and a glider. Four extra inventory slots hold your tools. Smart Spheres recommends a capture sphere when you aim at a wild Pal.

**Supported setup for 1.0** — Single-player on Palworld 1.1 for Windows (Steam build 27199634), UE4SS v4.0.0 and [SLib](https://github.com/Scheigster/PalworldSLib/releases) 1.11 or later in the 1.x series. Co-op hosts, remote clients and dedicated servers are outside the supported setup.

**Back up your saves before installation.** The extra slots are part of your save. [Empty the slots in every affected world and disable both slot modules](#saves-and-uninstallation) before removing the mod.

[Installation](#installation) · [Settings](#in-game-settings) · [Tools](#tools-in-the-inventory) · [Palbox](#in-the-palbox) · [Shortcuts](#shortcuts-outside-the-palbox) · [Progression](#progression-and-configuration) · [Changelog](CHANGELOG.md)

## Smart Spheres

Carry at least two types of sphere. Press your normal sphere-switch key while the suggestion is visible to select the recommended sphere. Press again to cycle manually. By default, the mod recommends the cheapest sphere with an estimated chance of at least 65%. If none qualifies, it suggests the strongest available sphere only if it reaches 15%. Both thresholds are configurable.

To cycle manually at all times, set **Select suggested sphere** to **Custom**, choose one **Custom sphere key**, and select **Apply**. The regular key keeps cycling even when a suggestion is visible. The custom key selects the suggestion. An unset key or a key already used to cycle spheres keeps the default behavior. With no DarnMenu profile, set `config.mode_sphere = "custom"` and `config.key_sphere = "R"` in [config.lua](Scripts/config.lua), choosing a key that is free on your keyboard.

Smart Spheres shows the effective selection key, the recommended sphere icon, and the estimated capture rate under a wild Pal's HP bar. For an Alpha Pal, the prompt appears on the boss bar at the top of the screen. If several bars are visible, the eligible Pal closest to the crosshair takes priority. The prompt disappears when you equip the recommended sphere.

Smart Spheres works on its own. It can read stock from an equipped Sphere Pouch, but the combination is outside the supported setup for 1.0. Keep the original dependencies installed when loading a world that uses custom storage.

## In-game settings

To configure the mod in game, install [DarnMenu](https://www.nexusmods.com/palworld/mods/4245) alongside Smart Utilities in your UE4SS mods folder. The settings page uses DarnMenu 1.8.11 controls. Open **Esc → Darn Mod Options → Smart Utilities**. Under **Essentials**, choose your modules and select **Apply**. All three are on by default and the settings apply to all worlds. Expand the sections below for details.

- **Utility Pals** adds three mounts and a glider. **Utility Tools** adds four tool slots. Empty the module’s slots before switching it off, apply the change and restart Palworld. If you missed a Pal or tool, you can still remove it after restarting. Turning the module back on and restarting creates empty slots and keeps your settings.
- **Smart Spheres** works independently. Its switch, selection key and thresholds take effect in game. Changes to other shortcuts, progression and bonus exclusion require a restart.
- Without a DarnMenu profile, use `config.utility_pals`, `config.utility_tools` and `config.smart_spheres` in [config.lua](Scripts/config.lua) and restart.

**Diagnostic** is optional. Expand **Diagnostic** under the tool and mount shortcuts and choose a shortcut to log the loadout, targeted resource, and its distance in `UE4SS.log`. To see this report and tool equip and stow toasts in game, set `config.debug = true` in [config.lua](Scripts/config.lua) before starting.

- Without DarnMenu, set the diagnostic shortcut with `config.hotkeys.tool_report` in [config.lua](Scripts/config.lua).
- On the first startup with DarnMenu, gameplay settings are imported once into `Mods/shared/SmartUtilities_user.lua`. This file still takes precedence if you remove DarnMenu. With the game closed, you can set `mode_tool_report = "custom"` and `key_tool_report = { key = "D", modifiers = { "CONTROL", "SHIFT" } }`, for example. Technical settings, including party size and species profiles, stay in `config.lua`.
- The SLib HUD explains how to empty disabled slots and reports problems removing them. In debug mode, it also shows the other messages written to `UE4SS.log`. Each toast starts with `[SmartUtilities]` and stays visible for `config.toast_duration_frames` frames (300 by default). Context prompts stay near the resource.

### Utility Pals outside combat

Under **Utility Pals**, four options are enabled by default, including on existing profiles.

- **Block mounted attacks** disables all three utility mount attacks and hides their HUD shortcuts. Flight and dismount controls remain visible.
- **Force peaceful orders** keeps the summoned Pal peaceful and blocks direct attack orders. Recalling the Pal restores the last order selected in the wheel for the party.
- **Block utility Pal work** prevents Pals in the four utility slots from taking jobs at bases or while exploring, even when ordered directly. Enable this option and select **Apply** to interrupt a job in progress. The Pal resumes following you. It keeps its work suitabilities, and other Pals can still work.
- **Exclude utility bonuses** filters passive effects granted to the player and other Pals, including those from the glider. The Pal retains effects that apply to itself. Restart the game after changing this option.

Deployment includes `Scripts/SmartUtilities/Combat.dll` for the tested Steam Windows 1.1 release (build 27199634). Look for `Native combat filters ready` in `UE4SS.log` before loading a world. If the DLL is missing, the executable differs or the hooks fail, only the wheel's peaceful order is supported.

## Tools in the inventory

The mod adds four empty slots after the six native slots as soon as the inventory is available. Weapons and locked slots stay in place. You can put tools in the new slots immediately.

In the bag, **right-click** a tool to put it in its dedicated slot. If the slot is occupied, the old tool takes the new tool's place in the bag. You can also drag a tool from the bag or an inactive weapon slot into the matching slot. **Left-click** a stored tool to pick it up with the cursor. Click its slot again to cancel.

The **Plasma Multicutter** fits in either the **Pickaxe** or **Axe** slot. Right-clicking it in the bag replaces an already stored Multicutter first. Otherwise, it chooses the first empty slot, Pickaxe before Axe. If both are occupied, it replaces the pickaxe. Drag and drop to choose a slot or store two Multicutters.

To remove it, drag it to an empty bag slot or an empty, unlocked, inactive weapon slot. Right-clicking the dedicated slot automatically chooses a destination, preferring the bag.

| Left Alt + number | Tool | Row |
| --- | --- | --- |
| 1 | Grapple | Head |
| 2 | Pickaxe | Body |
| 3 | Axe | Shield |
| 4 | Fishing rod | Glider |

**Left Alt + 2** always selects the Pickaxe slot, and **Left Alt + 3** selects the Axe slot. If the selected slot is empty, the shortcut equips no tool even if the other slot holds a Multicutter.

If **4** opens **Pal commands**, hold **Left Alt** before pressing **4** to equip or stow the rod. The mod suspends the command wheel while Left Alt is held. In the inventory, **R** hides the slots along with the equipment while the **Convenient Bulk Storage** panel is open.

You can equip a tool **with empty hands**, even if all your weapon slots are empty. Shortcuts and contextual actions select the tool in its dedicated slot. Each item stays in its inventory slot. When the HUD list appears, an extra row shows the active tool.

Repeat the shortcut for the active tool to return to the original item or to empty hands, even after switching tools. You can also change weapons with the scroll wheel. Stow the tool before moving it in the inventory.

If an older save still has a tool borrowed from its slot, finish stowing it before reorganizing the slots. Use **Diagnostic** to check where the tool is.

If another mod occupies a tool's usual position, the tool moves to a compact slot between the bag and weapons. The game keeps QuickEquip for that row until the tool returns to its usual position.

### Aim the grapple with Alt

Place the grapple in its dedicated slot. On foot or while falling, hold **Left Alt** for **350 ms** to equip it. Wait for the crosshair, then **left-click** to fire. You can release Alt as soon as you fire. The mod restores the previous item after the pull.

Release Alt without clicking to cancel and stow the grapple. Use **Left Alt + 1** to keep it equipped. If you already have it in hand, holding Alt controls aiming only.

Adjust **Hold time (ms)** or disable **Hold to aim grapple** in DarnMenu.

### Equip a tool while aiming

On foot, move within 5 m of a tree or an ore deposit. If the tool is in its dedicated slot, **[Alt] Equip axe** or **[Alt] Equip pickaxe** appears near the resource. You can move the camera freely without keeping the crosshair on the trunk. Release **Left Alt** to equip the tool. Once you have the right tool in hand, the prompt disappears and you can use **Left Alt** for Smart Mount without moving away.

At a tree, stump, or ore deposit, **[Alt] Equip multicutter** takes priority over the axe and pickaxe, even at zero durability. If you have two stored, the mod chooses the one in the Pickaxe slot. If you already have one in hand, the prompt disappears and **Left Alt** is available for Smart Mount.

To switch targets, move closer to the other resource and turn your character toward it. **Move closer** indicates that you have just crossed the 5 m limit. While a tool action is visible, move away from the resource or turn your back on it to summon your mount. **Diagnostic** shows the distance, the number of nearby resources, and how long the target has been tracked.

On foot or mounted, aim at a salvage barrel or the water near a fish shadow. The mod detects these targets up to 25 m away. When **[Alt] Equip fishing rod** appears, tap **Left Alt** to equip the rod without dismounting. Casting, magnetic salvage, and the minigame are still manual. The game's casting range still applies.

Disable **Context tools** in DarnMenu to turn off both detection and prompts. Manual shortcuts remain available.

## Installation

1. Close Palworld and copy `%LOCALAPPDATA%\Pal\Saved\SaveGames` to a safe location. Start with a copy of your world.
2. With UE4SS v4.0.0 installed, extract the `Mods` folder from the **SLib** runtime ZIP into `<Palworld>\Mods\NativeMods\UE4SS`. Do the same for the **Smart Utilities** runtime ZIP. GitHub's automatic source archives have a different layout.
3. Under that UE4SS directory, check for `Mods\SLib\enabled.txt`, `Mods\SmartUtilities\enabled.txt`, `Mods\SmartUtilities\Scripts\main.lua` and `Mods\SmartUtilities\Scripts\SmartUtilities\Combat.dll`.
4. Start Palworld. Before opening your save, check `UE4SS.log` for `Utility Pals=true Utility Tools=true Smart Spheres=true` with the default settings. When Utility Pals is enabled, also check for `Native combat filters ready`. Resolve dependency, configuration or party size errors first.

### From source

1. Close Palworld and copy the `%LOCALAPPDATA%\Pal\Saved\SaveGames` folder.
2. From the repository root in PowerShell 7, deploy SLib and then choose one of the two Smart Utilities commands.

```pwsh
# Deploy the library from the sibling checkout before the mod
pwsh -NoProfile -File ..\PalworldSLib\Deploy-Mod.ps1

# Mod with native filters and tower progression
pwsh -NoProfile -File .\Deploy-Mod.ps1 -PreserveConfig

# Development with an NTFS junction to the repository scripts
pwsh -NoProfile -File .\Deploy-Mod.ps1 -Link
```

Deployment, native builds, and tests use the sibling `PalworldSLib` checkout or the `SLIB_ROOT` path. The script accepts `-PalworldDir` for a custom installation. The target directory is `Mods\NativeMods\UE4SS\Mods\SmartUtilities`.

When deploying by copy, `-PreserveConfig` keeps the local file. Old proof-of-concept options are ignored, and missing settings use the defaults. In `-Link` mode, the repository configuration is active. The script backs up previous copies to a `SmartUtilities-backup-*` folder in the game root.

### Updating

The old `auto` and `palschema` modes migrate to **Towers**. Past purchases no longer unlock slots. To keep all slots open, choose **Free**. If a Pal occupies a relocked slot, you can return it with a right-click in the Palbox.

If you installed the PalSchema companion, remove its `raw/DT_ItemShop.json` file in `Mods/PalSchema/mods/SmartUtilities` (formerly `SmartUtility`) to remove the offers. **If a save contains purchased items, keep their definitions and assets installed with PalSchema.** Removing them can prevent the save from loading. If you made no purchases, you can remove the companion folder with the game closed.

To migrate from Smart Utility to Smart Utilities, close Palworld and back up your files as described below. Move the old `Mods/SmartUtility` folder out of `Mods`. Install the new version, then migrate the following files before restarting.

- In `Mods/SmartUtilities`, copy any `state_store.json*`, `tools-*.json*`, and `pickaxe-*.json*` files from the old folder. Transfer your technical settings to the new `Scripts/config.lua`.
- In `Mods/shared`, rename `SmartUtility_user.lua*` and `SmartUtility_last.lua*` with the `SmartUtilities` prefix, including backups. If both versions of a file exist, keep the one with your active settings.
- With DarnMenu, archive the old `DarnMenu_schema_SmartUtility.lua*` files outside `shared`. Remove only the `SmartUtility` entry from `DarnMenu_schema_index.lua` if it exists. To keep sections collapsed, replace the `Smart Utility|` prefix with `Smart Utilities|` in `DarnMenu_folds.lua`. The new schema is created when the world loads.
- If you use `mods.txt` or `mods.json` to enable the mod, replace the `SmartUtility` entry with `SmartUtilities`.

1. Close Palworld completely. Back up `%LOCALAPPDATA%\Pal\Saved\SaveGames`, the `Mods\SmartUtilities` folder, and the `Mods\shared\SmartUtilities_*.lua*` files under UE4SS. If you use a junction, also copy the configuration from its target.
2. Update the scripts and DLL together. Keep `state_store.json*`, `tools-*.json*`, and any `pickaxe-*.json*` files next to `Scripts`. Compare your old `config.lua` with the defaults. Avoid UE4SS hot-reload.
3. Before loading an existing world, check `UE4SS.log` for the expected module states (`Utility Pals=true Utility Tools=true Smart Spheres=true` by default) and verify that there are no configuration or party size errors. When Utility Pals is enabled, check for `Native combat filters ready` to confirm that the native protections are active. If the mod is disabled or party size is unavailable, fix the installation before loading. Test a copy of the world first and check who occupies the slots after reloading.

## Usage

### In the party menu

Open **Pals in Party** with **P** by default. Under **Release Pal**, hover over a portrait in **Utility Pals** to see its 3D model and partner skill. Click to open its details in read-only mode. Open the Palbox to change assignments.

In both menus, the favorite lock appears at the top right of the portrait. A red saddle at the bottom left means the saddle for that variant is missing. Hover over the saddle to see **Missing saddle**.

The green bar shows HP and the orange line shows fullness. A red-tinted portrait with an empty HP bar indicates a knocked-out Pal. The cyan ring marks the summoned mount. The feed bag also feeds all four utility Pals, even when they are stowed.

### In the Palbox

Under **Party Preset**, hover over a utility Pal to see its details on the right. As with other party Pals, the Palbox shows shortcuts in the bottom right for viewing active skills, moving the Pal, inspecting details, and toggling favorite status.

The **Ground**, **Water**, **Air**, and **Glider** slots support the following actions.

- **Drag and drop** between **Utility Pals** and **Base Pals**, the party or a storage box, in either direction. The corners of the utility slot turn green for a valid drop and red for a rejected drop. Drop a Pal in an empty slot to move it or on another Pal to swap them, even with a full Palbox. Each Pal entering a utility slot must be compatible with its role.
- **Left-click** an unlocked slot, empty or occupied, to view compatible Pals from all pages. Hover over a row to see the Pal's details on the right, then click to select it. If a recovery warning appears below the portraits, check the occupants and return the affected Pals before reassigning them. The red cross or a second click on the same slot closes the picker and leaves the Palbox open.
- **Move** (right-click by default) returns the utility Pal to the Palbox. You can still return it if the role was relocked. If the Palbox is full, the Pal stays in place.

A crossed-out portrait with an orange cave at the bottom right indicates a Pal on an expedition. You can inspect its details. Clicking its row leaves the picker open and preserves the search and page.

The picker opens on **Stats**. Switch to **Passives** to compare up to four passive skills per Pal, using the order and colors from its details. Switching views preserves the sort, page, and search. Search matches only the Pal's name, species, and internal ID.

In either view, click **Name** or a stat heading to sort all results. Click again to reverse the arrow. Sorting keeps the search and returns to the first page.

By default, the picker sorts mounts by sprint speed, or fast swim speed for **Water**, then by stamina. It adds the percentages from the Pal's movement and stamina passives. For **Water**, swimming passives also contribute. For example, the **King of the Waves** passive alone increases fast swim speed from 900 to 1,350. The estimates exclude temporary effects and partner skills. For **Glider**, sorting uses glide speed at the current rank, then the skill rank out of five.

Each bar uses a fixed scale shared by all Palboxes. Its theoretical maximum combines the [best base stat for the role in Palworld 1.1](https://paldb.cc/en/Mounts) with up to four of the best passives that affect that stat. A dash indicates an unavailable value.

If sorting changes the target slot during a drag, start the drag again. Closing the Palbox cancels a swap still waiting for the mount to be recalled.

### Shortcuts outside the Palbox

| Default key | Action |
| --- | --- |
| Tap Left Alt | A visible tool action takes priority. Otherwise, recall the summoned mount, even after dismounting. If no mount is summoned, call Water while swimming or Ground on land or in the air. |
| Hold Left Alt | Aim with the assigned or currently equipped grapple. Left-click to fire, or release without clicking to cancel. |
| Double-tap Left Alt | If no mount is summoned, call Air on land, in the air, or while swimming. Start the second press within 300 ms of releasing the first. |
| Left Alt + 5, 6, 7 | Ground, Water, Air. Repeat to recall the mount or choose another mount to switch. |

Mount portraits appear in a column to the right of the combat selector. A single key marks Ground, or Water while you are swimming. Two identical keys mark Air. Each portrait shows HP and uses a red background when the Pal is knocked out. Badges stay in the Palbox and party menu. Empty slots are hidden. If Ground or Water is empty, only a double tap calls Air.

Once a mount is summoned, its cyan-ringed portrait and recall key stay visible while mounted and after dismounting. While mounted, a tap away from fishing targets dismounts you and recalls the mount. To switch mounts directly, use **Alt + 5**, **Alt + 6**, or **Alt + 7**.

**Smart Mount** triggers when you release **Left Alt**. Holding the key does not repeat the action. AltGr remains available. In DarnMenu, choose Left Alt, Left Ctrl, Left Shift, or **Other** to capture a letter, number, or function key. In **Master + key** mode, shortcuts follow that choice. For example, if you switch from Alt to Ctrl, **Alt + 4** becomes **Ctrl + 4**. In **Custom** mode, choose the full shortcut, such as **Shift + R** or **R** alone. It stays the same if you change the master key. **Off** disables the direct shortcut.

After applying your settings, close and reopen **Darn Mod Options**. A **Conflict** note appears only in the menu, once per affected shortcut. If Palworld uses the key, the menu shows the matching action and lets you decide. If two Smart Utilities actions share a shortcut, change one and apply the settings again. The last valid settings stay active until the conflict is resolved.

Migration replaces the old default numpad shortcuts and removes Alt + F. Other custom and disabled shortcuts are preserved. Assign Pals only in the Palbox.

Mounts require the saddle for their exact variant by default. The glider requires no gloves. Knocked-out Pals cannot be summoned. If auto-mount fails, use F near the Pal. Shortcuts are blocked in menus, chat, and the Palbox. In the Arena, utility Pals are recalled and shortcuts are blocked by default.

## Progression and configuration

By default, **Towers** mode unlocks one slot per distinct tower boss defeated, in any tower order. A diagonal line crosses locked portraits in the Palbox and the Party tab.

| Tower bosses defeated | Slot unlocked |
| ---: | --- |
| 1 | Ground |
| 2 | Glider |
| 3 | Water |
| 4 | Air |

**Free** mode opens all four slots without tower requirements. The saddle setting is independent. All four tool slots are free in either mode.

Without a DarnMenu user file, edit [config.lua](Scripts/config.lua) and restart the game. `progression` accepts `milestones` (Towers) and `free` (Free). `language` accepts `auto`, `fr`, or `en`. Key names follow UE4SS. Set a shortcut to `false` to disable it.

`allow_hybrid_mounts` allows secondary roles. For example, a flying mount that can walk can also use the Ground slot. With `false`, only the primary role is allowed. Extend the [mount profiles](https://paldb.cc/en/Mounts) with `config.species`. Use the Pal's internal CharacterID, for example `config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }`. The mod does not create saddles or native abilities.

Keep `base_party_size = 5` for the standard setup. The technical range of 1 to 251 prevents the expanded party from exceeding 255 slots. Compatibility with other sizes is unverified. An invalid value disables the mod at startup. Detailed logs are disabled by default. To reproduce a problem, temporarily set `config.debug = true` and restart the game.

## Saves and uninstallation

Palworld saves the extra slots even when they are empty. **Keep the mod installed until the slots have been removed from every affected world and character.**

1. Back up your saves and the matching JSON files in `Mods/SmartUtilities`. Free enough space in the Palbox and bag for all the Pals and tools you want to return.
2. In every affected world, right-click each utility Pal in the Palbox and each stored tool in the inventory. Close both menus, check that the Pals and tools have returned, then save and exit the world.
3. Turn off **Utility Pals** and **Utility Tools**, select **Apply**, then restart Palworld. Load each affected world again. If you already disabled the modules with occupied slots, you can still empty them now. Close the menus to let the mod remove the empty slots.
4. Reopen the Palbox and inventory. Verify that the extra slots are gone, the Pals are in storage and the tools are in the bag or native weapon slots. If anything is missing or the slots remain, keep the mod installed and resolve the problem before continuing. Save and exit each world.
5. Close Palworld and remove Smart Utilities from the active mod list. If you use junctions, detach the links without deleting their targets.

Pals stay in the native save. `SmartUtilities/state_store.json` records Pal IDs per world and player. With Utility Pals enabled, the mod can restore assignments to empty, unlocked slots after a load. Disabling the module and emptying its slots clears those assignments. An unreadable mirror stays intact.

Each JSON journal is limited to 1 MiB. If a file is unreadable or oversized, keep it with its `.bak` copy and `UE4SS.log`, then stop transfers. If inventory restoration is incomplete, quit without saving if possible and start again from an intact copy.

The party menu retains all nine slots whenever a utility slot is occupied or unreadable. The mod checks that the list matches the local party before displaying combat and utility Pals separately. Saved slots remain intact. Manage utility Pals in the Palbox.

**Compatibility** — BaseMonitor and PalDumper keep their shortcuts. Compatibility with PalWheel, InstantPalboxSearch and custom party sizes is unverified. Before changing `base_party_size` or adding a party size mod such as More Pal Slots, disable Utility Pals and empty its slots in every world. If the detected combat party size differs from the configuration, actions are suspended. Restore the previous configuration and follow the removal steps before changing the size.

## Building the release archives

Use PowerShell 7 with the matching SLib checkout. To create two separate runtime ZIPs and a shared `SHA256SUMS.txt` in `dist`, run the following command. Omit `-IncludeSLib` to build only Smart Utilities.

```pwsh
pwsh -NoProfile -File ./tools/Build-Release.ps1 -Version 1.0.0 -IncludeSLib
```

## Targeted tests

Install the dependencies and check the Windows distribution and Lua defaults. See [live tests](docs/LIVE_TESTS.md) for in-game checks on reserved save copies.

```pwsh
python -m pip install pytest lupa
python -m pytest -q tests/test_pack.py tests/test_lua_syntax.py
```

## License

Smart Utilities and SLib are available under the [MIT License](LICENSE). SLib includes [json.lua v0.1.2](https://github.com/rxi/json.lua/tree/v0.1.2) under its own MIT notice. The native filters use [MinHook](Scripts/SmartUtilities/MinHook-LICENSE.txt).
