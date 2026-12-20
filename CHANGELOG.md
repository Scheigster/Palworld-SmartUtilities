# Changelog

## Unreleased

### Features

- Handle controller mount gestures using frame time and the player's sprint setting. Update prompts when the device changes. Requires SLib 1.12 or later in the 1.x series. [Input timing](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e4a98b1914fd8f82457d6382e03b1e0d3b366eec) · [Integration](https://github.com/Scheigster/Palworld-SmartUtilities/pull/3)
- Share a dedicated tool palette across keyboard and controller. Filter Pal cycling during navigation. [Palette](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8eb27a0b159c74cf69c4ab5d3acffa9b3fc8eaa8) · [Native filter](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7cf2704329beb157c05b0cae9ca5c5fce441ad56)
- Allow grapple switching from an aimed fishing rod while guarding active casts and catches. [Grapple integration](https://github.com/Scheigster/Palworld-SmartUtilities/pull/3)

## 1.0.0 (2026-12-19)

For Palworld 1.1 on Windows (Steam build 27199634), single-player, UE4SS v4.0.0 and SLib 1.11 or later in the 1.x series.

- Assign ground, water and flying mounts and a glider in the Palbox. Compare compatible Pals by travel stats or passive skills. Unlock slots through tower victories or choose Free mode.
- Tap Left Alt to call or recall a mount, double-tap to call the flying mount and use the normal jump input to glide. Utility mounts stay out of combat rotation.
- Store a grapple, pickaxe, axe and fishing rod in dedicated inventory slots. Use Left Alt near a resource to equip the suggested tool or hold it to aim the grapple.
- Aim at a wild Pal to see a sphere recommendation and estimated capture chance. Use the regular sphere-switch key or choose a separate key to keep manual cycling available.
- Turn each module on or off independently under Essentials. Disabled modules let you withdraw Pals and tools until their slots are empty.
- Configure shortcuts, progression and gameplay in English or French through the optional DarnMenu integration or the configuration file.

**Before removing Smart Utilities**, [empty the slots in every affected world and disable both slot modules](README.md#saves-and-uninstallation). Restart the game and check that the extra slots are gone. Keep a separate backup of your saves and mod journals.
