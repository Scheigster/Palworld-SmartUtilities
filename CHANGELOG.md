# Changelog

## 2.1.0

### ✨ Features

- feat(gamepad): show compact palette hints during ammo selection by [@Scheigster](https://github.com/Scheigster) in [68bbcb0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/68bbcb0f343039ffbf2ac1e5ddefcc5f14bc3702)

### 🐛 Bug fixes

- fix(native): keep compatible filters working across game patches by [@Scheigster](https://github.com/Scheigster) in [#13](https://github.com/Scheigster/Palworld-SmartUtilities/pull/13)
- fix(gamepad): cycle vertically through tools during ammo selection by [@Scheigster](https://github.com/Scheigster) in [e8bd247](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e8bd247329811037414a669ac9983bc0b9926b55)
- fix(gamepad): match palette hints to native weapon rows by [@Scheigster](https://github.com/Scheigster) in [fcf82c8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/fcf82c8e4383ab922579628278633d21720dc7e9)
- fix(gamepad): equip the suggested tool on the first Y tap by [@Scheigster](https://github.com/Scheigster) in [6c56f6c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6c56f6cf9878d0a1c5eee083d533c631c2ca29c6)

### 🧪 Tests

- test(live): enable Slate input on Steam build 27405241 by [@Scheigster](https://github.com/Scheigster) in [e40f3b3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e40f3b3e52c1fc4575fa2101c47bd9edcb5a0617)

**Full Changelog** [v2.0.0...v2.1.0](https://github.com/Scheigster/Palworld-SmartUtilities/compare/v2.0.0...v2.1.0)

## 2.0.0

### Breaking changes

- **SLib 1.12 required**: bump minimum dependency from SLib 1.11 to 1.12 (1.x series) for controller input, device-aware prompts and shared shortcut resolution. ([PR #3](https://github.com/Scheigster/Palworld-SmartUtilities/pull/3), [67578f6](https://github.com/Scheigster/Palworld-SmartUtilities/commit/67578f638b150c2fee08aeeada12b320dac744c3))
- **Keyboard shortcut layout v2**: move default mount bindings from `Alt+5–7` to `Alt+1–3`, disable default direct tool bindings in favor of `Alt+wheel`, and remove the separate `Alt+V` picker (`config.palette_key`). Saved profiles migrate once on load while preserving custom bindings and avoiding collisions. ([PR #11](https://github.com/Scheigster/Palworld-SmartUtilities/pull/11))

### Features

- **Controller support**: handle L3 mount gestures using controller frame time and the player's sprint setting, add Y / Triangle tool browsing and aimed grapple hold, and update HUD prompts when the input device changes. ([PR #3](https://github.com/Scheigster/Palworld-SmartUtilities/pull/3), [e4a98b1](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e4a98b1914fd8f82457d6382e03b1e0d3b366eec), [bd95130](https://github.com/Scheigster/Palworld-SmartUtilities/commit/bd95130e04d243d517e3635411cf5b883182a66d), [PR #9](https://github.com/Scheigster/Palworld-SmartUtilities/pull/9))
- **Shared tool palette**: keep equipped tools on a dedicated page shared across keyboard (`Hold Alt + wheel`) and controller (`Hold Y / Triangle`), reusing the native tool list and dismissal timer. Filter native Pal cycling in `Combat.dll` while holding Y. ([8eb27a0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8eb27a0b159c74cf69c4ab5d3acffa9b3fc8eaa8), [7cf2704](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7cf2704329beb157c05b0cae9ca5c5fce441ad56), [PR #9](https://github.com/Scheigster/Palworld-SmartUtilities/pull/9))
- **Title-screen SLib warning**: check SLib at startup and display a native Palworld dialog offering Nexus Mods and/or Steam Workshop download links when SLib is missing, outdated, incompatible or incomplete, keeping gameplay hooks disabled. ([PR #4](https://github.com/Scheigster/Palworld-SmartUtilities/pull/4))
- **Aimed fishing rod to grapple**: allow switching from an aimed fishing rod to the grapple and back while guarding active casts and fish catches. ([PR #3](https://github.com/Scheigster/Palworld-SmartUtilities/pull/3), [860a801](https://github.com/Scheigster/Palworld-SmartUtilities/commit/860a80119e3a67ad275c9bc1787dd79e2aca7acc))

### Fixes

- **Smart Spheres**: read the local aiming reticle rate per loaded sphere, align HP units for fallback estimates, keep the prompt visible when equipped or cycling (including single stacks), and ignore the obsolete minimum rate setting in legacy profiles. ([PR #7](https://github.com/Scheigster/Palworld-SmartUtilities/pull/7))
- **Inventory & tool transfers**: resolve live bag items so QuickEquip (`Y` / right-click) moves or swaps tools into compatible utility slots instead of weapon slots, reconcile exact journaled tool returns on native removal, and keep utility tools available when throwable stacks (grenades) are equipped. ([328389f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/328389f2069a6c04d9ef2e50ecbafe20d1985d57), [ed62dc7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ed62dc7f1a948fb6c65f0807dd3488ced7fc9999), [21f2fc5](https://github.com/Scheigster/Palworld-SmartUtilities/commit/21f2fc56c37c67b7bf5a794980043a0e5d8b7a94))
- **Palbox & Party menus**: add controller navigation and wraparound between party slots, presets and utility slots; reuse the existing Party widget for read-only utility Pal details without stacking a second model; restore controller focus on close. ([PR #5](https://github.com/Scheigster/Palworld-SmartUtilities/pull/5), [PR #6](https://github.com/Scheigster/Palworld-SmartUtilities/pull/6), [PR #8](https://github.com/Scheigster/Palworld-SmartUtilities/pull/8), [PR #10](https://github.com/Scheigster/Palworld-SmartUtilities/pull/10))
- **Grapple hold during aim**: reuse active aim for verified grapples and preserve the normal return path for borrowed tools. ([1026b26](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1026b260405e1361280ce4c00214b770991d0aa1))

### Performance & internals

- Reuse same-frame equipment and input snapshots, avoid unnecessary palette polling, stop sphere rate evaluation once a sphere qualifies, and share wheel listeners and shortcut defaults across modules. ([29a1d6f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/29a1d6fae01f99e03cd825303513ee5328701da4), [95cab66](https://github.com/Scheigster/Palworld-SmartUtilities/commit/95cab6691242677829a0f49041dc406e46182992), [6e2cef0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6e2cef03bbcaf740904ae51095f158d8a8392aac))

## 1.0.0 (2026-12-19)

For Palworld 1.1 on Windows (Steam build 27199634), single-player, UE4SS v4.0.0 and SLib 1.11 or later in the 1.x series.

- Assign ground, water and flying mounts and a glider in the Palbox. Compare compatible Pals by travel stats or passive skills. Unlock slots through tower victories or choose Free mode.
- Tap Left Alt to call or recall a mount, double-tap to call the flying mount and use the normal jump input to glide. Utility mounts stay out of combat rotation.
- Store a grapple, pickaxe, axe and fishing rod in dedicated inventory slots. Use Left Alt near a resource to equip the suggested tool or hold it to aim the grapple.
- Aim at a wild Pal to see a sphere recommendation and estimated capture chance. Use the regular sphere-switch key or choose a separate key to keep manual cycling available.
- Turn each module on or off independently under Essentials. Disabled modules let you withdraw Pals and tools until their slots are empty.
- Configure shortcuts, progression and gameplay in English or French through the optional DarnMenu integration or the configuration file.

**Before removing Smart Utilities**, [empty the slots in every affected world and disable both slot modules](README.md#saves-and-uninstallation). Restart the game and check that the extra slots are gone. Keep a separate backup of your saves and mod journals.
