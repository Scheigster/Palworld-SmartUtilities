# Patch notes

## 2.2.0

### Added

- Translations for all 17 Palworld languages.

### Fixed

- Mod data is now stored in `Mods/shared` and migrated automatically from `Mods/SmartUtilities` (or rebuilt from your save if missing), so replacing or deleting the mod folder during an update no longer wipes it.

## 2.1.0

### Fixed

- Tap [**Y / Triangle**](https://github.com/Scheigster/Palworld-SmartUtilities#controller) to equip the suggested tool even when holding another tool.
- With the ammo selector open, follow the up/down arrows to switch between weapons and tools.
- Game updates that affect only Pal combat no longer disable the controller tool palette.

## 2.0.0

**Requires [SLib](https://github.com/Scheigster/Palworld-SLib/releases) 1.12+** (1.x).

**Shortcut update:** Default mount shortcuts moved from **Alt + 5–7** to **Alt + 1–3**, and direct tool shortcuts are removed in favor of **Hold Alt + Mouse Wheel**.

### Added

- Full controller support with dynamic HUD prompts.
- Title-screen warning if SLib is missing or outdated.

### Changed

- Tools now use a dedicated palette in the HUD: hold **Left Alt + Mouse Wheel** or **Y / Triangle** on controller.
- Smart Spheres now always recommends your strongest sphere when none meets your target rate.

### Fixed

- Smart Spheres now stays visible when equipped or cycling.
- Moving tools from your bag no longer equips them into weapon slots.
- Utility tools now work while grenades or throwables are equipped.
- Utility Pal details in the Party screen no longer stack a second 3D model.
- Holding the grapple shortcut while already aiming now works reliably.
