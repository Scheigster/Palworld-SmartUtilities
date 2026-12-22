# Changelog

## 2.2.0

### ✨ Features

- feat(i18n): support all 17 Palworld locales by [@Scheigster](https://github.com/Scheigster) in [#14](https://github.com/Scheigster/Palworld-SmartUtilities/pull/14)
- feat(i18n): read shared labels from Palworld text tables by [@Scheigster](https://github.com/Scheigster) in [#19](https://github.com/Scheigster/Palworld-SmartUtilities/pull/19)

### 🐛 Bug fixes

- fix(storage): move runtime journals to Mods/shared with migration by [@Scheigster](https://github.com/Scheigster) in [31ea321](https://github.com/Scheigster/Palworld-SmartUtilities/commit/31ea321a4bba9e3438bdb964c9f975c991b69972)
- fix(storage): create the shared directory before journal migration by [@Scheigster](https://github.com/Scheigster) in [9afb040](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9afb0402383ef372cc7460087bb479e116391cbe)
- fix(storage): rebuild missing journals from verified save slots by [@Scheigster](https://github.com/Scheigster) in [#18](https://github.com/Scheigster/Palworld-SmartUtilities/pull/18)
- fix(i18n): align all 17 translations with Palworld labels by [@Scheigster](https://github.com/Scheigster) in [#20](https://github.com/Scheigster/Palworld-SmartUtilities/pull/20)
- fix(storage): recover missing Pal assignments in each world by [@Scheigster](https://github.com/Scheigster) in [#21](https://github.com/Scheigster/Palworld-SmartUtilities/pull/21)

### ♻️ Refactoring

- refactor(storage): reuse the Pal journal path within each session by [@Scheigster](https://github.com/Scheigster) in [8162f08](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8162f08dc6e700cacf39d8e45b42ef802738a22b)

### 📚 Documentation

- docs(changelog): rewrite 1.0.0 and 2.0.0 in the technical format by [@Scheigster](https://github.com/Scheigster) in [9e1d4f9](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9e1d4f97d537fa6517386a0ab6eb08df78e0f494)

### 🎨 Assets

- assets(workshop): add a square SmartUtilities thumbnail by [@Scheigster](https://github.com/Scheigster) in [87f154c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/87f154ca263218d42eb4c2d8b133f23ed9e3eb62)

**Full Changelog** [v2.1.0...v2.2.0](https://github.com/Scheigster/Palworld-SmartUtilities/compare/v2.1.0...v2.2.0)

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

### 🚨 Breaking changes

- feat(input)!: bind mounts to Alt+1–3 and tools to Alt+wheel by [@Scheigster](https://github.com/Scheigster) in [#11](https://github.com/Scheigster/Palworld-SmartUtilities/pull/11) — Remove the separate Alt+V picker and config.palette_key. Use the master key and mouse wheel, or enable individual tool bindings in Darn Mod Options. Migrate saved defaults once and keep customized shortcuts.

### ✨ Features

- feat(input): toggle grapple aim and browse tools on controller by [@Scheigster](https://github.com/Scheigster) in [f998aae](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f998aae5bf749fb86e117d9449860be08505d42f)
- feat(palette): share tool selection across input devices by [@Scheigster](https://github.com/Scheigster) in [8eb27a0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8eb27a0b159c74cf69c4ab5d3acffa9b3fc8eaa8)
- feat(input): enable controller play and device-aware guides by [@Scheigster](https://github.com/Scheigster) in [#3](https://github.com/Scheigster/Palworld-SmartUtilities/pull/3)
- feat: warn about missing or outdated SLib at the title screen by [@Scheigster](https://github.com/Scheigster) in [#4](https://github.com/Scheigster/Palworld-SmartUtilities/pull/4)
- feat: cycle tools with Alt and hold Y for quick grapple by [@Scheigster](https://github.com/Scheigster) in [#9](https://github.com/Scheigster/Palworld-SmartUtilities/pull/9)

### 🐛 Bug fixes

- fix(grapple): recognize quick aim in either button order by [@Scheigster](https://github.com/Scheigster) in [860a801](https://github.com/Scheigster/Palworld-SmartUtilities/commit/860a80119e3a67ad275c9bc1787dd79e2aca7acc)
- fix(input): accept uneven stick clicks and refresh party status by [@Scheigster](https://github.com/Scheigster) in [bd95130](https://github.com/Scheigster/Palworld-SmartUtilities/commit/bd95130e04d243d517e3635411cf5b883182a66d)
- fix(input): time stick clicks by frame and resync the party HUD by [@Scheigster](https://github.com/Scheigster) in [e4a98b1](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e4a98b1914fd8f82457d6382e03b1e0d3b366eec)
- fix(palette): block Pal cycling while holding Y by [@Scheigster](https://github.com/Scheigster) in [7cf2704](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7cf2704329beb157c05b0cae9ca5c5fce441ad56)
- fix: support controller navigation and actions in utility slots by [@Scheigster](https://github.com/Scheigster) in [#5](https://github.com/Scheigster/Palworld-SmartUtilities/pull/5)
- fix: keep utility tools available with equipped grenades by [@Scheigster](https://github.com/Scheigster) in [21f2fc5](https://github.com/Scheigster/Palworld-SmartUtilities/commit/21f2fc56c37c67b7bf5a794980043a0e5d8b7a94)
- fix(input): keep grapple holds usable during native aim by [@Scheigster](https://github.com/Scheigster) in [1026b26](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1026b260405e1361280ce4c00214b770991d0aa1)
- fix: include utility slots in Palbox navigation wraparound by [@Scheigster](https://github.com/Scheigster) in [#6](https://github.com/Scheigster/Palworld-SmartUtilities/pull/6)
- fix(spheres): keep capture rates visible and match the reticle by [@Scheigster](https://github.com/Scheigster) in [#7](https://github.com/Scheigster/Palworld-SmartUtilities/pull/7)
- fix(party): reuse the Party view for utility Pal details by [@Scheigster](https://github.com/Scheigster) in [#8](https://github.com/Scheigster/Palworld-SmartUtilities/pull/8)
- fix(party): return focus to the utility Pal after closing details by [@Scheigster](https://github.com/Scheigster) in [#10](https://github.com/Scheigster/Palworld-SmartUtilities/pull/10)
- fix(inventory): keep QuickEquip tools out of weapon slots by [@Scheigster](https://github.com/Scheigster) in [328389f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/328389f2069a6c04d9ef2e50ecbafe20d1985d57)

### ♻️ Refactoring

- refactor(input): share shortcut defaults and scope keyboard previews by [@Scheigster](https://github.com/Scheigster) in [6e2cef0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6e2cef03bbcaf740904ae51095f158d8a8392aac)
- refactor(inventory): share tool reads and reconcile native returns by [@Scheigster](https://github.com/Scheigster) in [ed62dc7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ed62dc7f1a948fb6c65f0807dd3488ced7fc9999)

### 🧪 Tests

- test(input): replay controller gestures and native input conflicts by [@Scheigster](https://github.com/Scheigster) in [d286514](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d286514ef59303895744f8d1e80ab47c909cf058)

### 📚 Documentation

- docs: record QuickEquip recovery and swap checks in game by [@Scheigster](https://github.com/Scheigster) in [e0ecc27](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e0ecc27e58b4c6eea7bc25917ddc0e70fb8c4cec)
- docs: add a pre-release test plan and private report template by [@Scheigster](https://github.com/Scheigster) in [a690028](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a69002819db89346dc8bf344c3814b7494323f8e)
- docs: adopt the Palworld Mod License by [@Scheigster](https://github.com/Scheigster) in [17a3a0e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/17a3a0eb21126960623261d67696687ab68b0196)

### 📦 Build

- build: resolve SLib from the Palworld-SLib checkout by [@Scheigster](https://github.com/Scheigster) in [e60dd0f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e60dd0f3fb0c9ff5689792a1cf770032dc371333)

### 🔧 CI

- ci: support both workspace checkout names by [@Scheigster](https://github.com/Scheigster) in [f68a3f8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f68a3f891448812daba50de7fc877f2af72a977c)
- ci: pin the rewritten SLib 1.12 revision by [@Scheigster](https://github.com/Scheigster) in [67578f6](https://github.com/Scheigster/Palworld-SmartUtilities/commit/67578f638b150c2fee08aeeada12b320dac744c3)

### 🎨 Assets

- assets: add editable bilingual controller guides and button sets by [@Scheigster](https://github.com/Scheigster) in [7550fde](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7550fdea5fd3056050a216ff72a176db9cb16613)
- assets: rebalance the controller layout and scale thumbnails to 4K by [@Scheigster](https://github.com/Scheigster) in [0968047](https://github.com/Scheigster/Palworld-SmartUtilities/commit/09680476b13f89d8dc0d240fc63c5cf5ddd4c3c3)

### 🧹 Maintenance

- chore: resolve shared tools and align contribution guidelines by [@Scheigster](https://github.com/Scheigster) in [a0194e9](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a0194e972f4dfa1c54334f879cea9677a0884c4f)
- chore(release): adopt commit checks and separate player notes by [@Scheigster](https://github.com/Scheigster) in [2ee9312](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2ee9312f956f8734a3e30b12d5fefb09cd9f0112)
- chore: keep controller guide authoring files local by [@Scheigster](https://github.com/Scheigster) in [34c388f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/34c388fc029b4eafe0e7f74b792701bc7480e950)
- chore: update gitignore. by [@Scheigster](https://github.com/Scheigster) in [38e7d70](https://github.com/Scheigster/Palworld-SmartUtilities/commit/38e7d701269945c52a6daa18ce2fea114c060f6c)

**Full Changelog** [v1.0.0...v2.0.0](https://github.com/Scheigster/Palworld-SmartUtilities/compare/v1.0.0...v2.0.0)

## 1.0.0

### ✨ Features

- feat(UtilitySlots): scaffold mod and feasibility PoC by [@Scheigster](https://github.com/Scheigster) in [40856c7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/40856c7769988e09ea94379bd251dc7fa5103334)
- feat(UtilitySlots): wire real Palworld 1.0.5 Otomo resize, swap RPC, glider probe, and Ride APIs by [@Scheigster](https://github.com/Scheigster) in [20e8f33](https://github.com/Scheigster/Palworld-SmartUtilities/commit/20e8f3344d1387cefb0ab7f5229defbba2c8133c)
- feat(UtilitySlots): notify OtomoHolder slots, spawn actors, and probe carry-weight/glider passives by [@Scheigster](https://github.com/Scheigster) in [152fcf4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/152fcf4dacf92663dee565bba96e8fd9ee107fad)
- feat(UtilitySlots): add party menu guard to stash/restore utility slots while Tab menu is open by [@Scheigster](https://github.com/Scheigster) in [532c9f3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/532c9f3f390ef7df4e2d7fc0a5d29bd887c349f3)
- feat(UtilitySlots): add follower test mode and fix combat cycle post-hooks by [@Scheigster](https://github.com/Scheigster) in [29a38ea](https://github.com/Scheigster/Palworld-SmartUtilities/commit/29a38eaafe698b89a3b79161db27236a684dec39)
- feat(UtilitySlots): apply OtomoSlotNum at startup for save reload test and detect follower actors by [@Scheigster](https://github.com/Scheigster) in [6841eea](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6841eea06aa175789d07c466ad6b319acd335a35)
- Build Utility Slots with native mounts, Palbox management and optional PalSchema progression by [@Scheigster](https://github.com/Scheigster) in [63a2902](https://github.com/Scheigster/Palworld-SmartUtilities/commit/63a2902ae202d488d53a6531fa10affb69c186b8)
- Enable free utility slot testing, bind the menu to Numpad 0 and assess Palbox placement by [@Scheigster](https://github.com/Scheigster) in [e1c07ab](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e1c07ab56c2b8cc5b0646d815bb607d4d3ac76d0)
- Add click-based utility slot assignment to the native Palbox by [@Scheigster](https://github.com/Scheigster) in [7992214](https://github.com/Scheigster/Palworld-SmartUtilities/commit/79922144f167467697826987889d33f319aa31fa)
- Position utility slots below team presets and match Palbox styling by [@Scheigster](https://github.com/Scheigster) in [9a3dc63](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9a3dc63c7620998aba9777c3237a947835fe2858)
- feat(utility-slots): prototype a reversible seventh loadout slot for the pickaxe by [@Scheigster](https://github.com/Scheigster) in [d7e0c1b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d7e0c1b4bea1e1296ce01511f0ccc5ec6f85be25)
- feat(utility-slots): swap the pickaxe with an inactive item when the loadout is full by [@Scheigster](https://github.com/Scheigster) in [b65910f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b65910f5dfffcf350435211c9f4331543aee1705)
- feat(utility-slots): integrate four inventory tools with journaled native transfers by [@Scheigster](https://github.com/Scheigster) in [b387612](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b3876123c77381dc7e1c2b557213810f1cf5f0b3)
- feat(utility-slots): equip axes and pickaxes on Left Alt with world-anchored prompts by [@Scheigster](https://github.com/Scheigster) in [420ebf9](https://github.com/Scheigster/Palworld-SmartUtilities/commit/420ebf982140df5f21ed8a843910615bccbda00b)
- feat(utility-slots): draw the assigned fishing rod on visible fish shadows with Left Alt by [@Scheigster](https://github.com/Scheigster) in [16f4a69](https://github.com/Scheigster/Palworld-SmartUtilities/commit/16f4a69adbde4e747cb1df66c654e1316142a7b9)
- feat(utility-slots): probe native grapple aim while holding Numpad 4 by [@Scheigster](https://github.com/Scheigster) in [9db1396](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9db1396b407c9794d33fc31c6dba2b26003df6e9)
- feat(utility-slots): hold Left Alt to aim and return the grapple after use by [@Scheigster](https://github.com/Scheigster) in [9e9754b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9e9754bfe77dde070bd5bb7a9dcca11df29b3f4b)
- PalworldSmartUtility: add meteorite, bone, crystal, and giant mushroom smart equip by [@Scheigster](https://github.com/Scheigster) in [f476611](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f4766117413d7c28731eb5135a1bda8875e02787)
- Explain aim, distance and tool availability in the localized F6 toast by [@Scheigster](https://github.com/Scheigster) in [d2f3530](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d2f3530911385461bf6a7c4719c3416de7651dab)
- Track nearby resources from the player and share selection across HUD, Alt and F6 by [@Scheigster](https://github.com/Scheigster) in [481b761](https://github.com/Scheigster/Palworld-SmartUtilities/commit/481b76134cf50d57806940b2b524ddeba62a206a)
- Replace Palbox assignment badges with native drag gestures and a ranked utility picker by [@Scheigster](https://github.com/Scheigster) in [f70cbf0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f70cbf0cce5ec43cda8b1eaf24ae67b93c3cb86c)
- Allow SmartUtility to auto-stow tools after switching weapons while mounted by [@Scheigster](https://github.com/Scheigster) in [721e702](https://github.com/Scheigster/Palworld-SmartUtilities/commit/721e7028018d0cc6a23a4d311e6ed18188b0c021)
- Show read-only utility Pals in the party menu and native previews in the Palbox by [@Scheigster](https://github.com/Scheigster) in [7b85fd1](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7b85fd19c9b3ed9e95394eef6066a99f78b0da4e)
- Align utility Pals with the native party and Palbox headers by [@Scheigster](https://github.com/Scheigster) in [7d2560c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7d2560c135f531b9875363595464de06e8805099)
- Use native party menu dashes and hover outline without duplicate overlays by [@Scheigster](https://github.com/Scheigster) in [67efa2c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/67efa2ca4df120b862757d9bf30a988e45fefbb0)
- Integrate DarnMenu and DarnToasts, move Pal search into the Palbox and confirm evacuation by [@Scheigster](https://github.com/Scheigster) in [4ddf9e4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/4ddf9e4904e52f29f37e71fdc16f393889388abe)
- Show deduplicated shortcut conflicts only in DarnMenu and explain settings by [@Scheigster](https://github.com/Scheigster) in [ede703c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ede703c82f85a490f5aca75a3866e0fdc80b5fdd)
- Clarify shortcut modes and the resource diagnostic in DarnMenu by [@Scheigster](https://github.com/Scheigster) in [890f5cf](https://github.com/Scheigster/Palworld-SmartUtilities/commit/890f5cf38adb4bfd624e23f10d5051da6478837e)
- Allow mounted rod use and show fishing prompts on salvage barrels by [@Scheigster](https://github.com/Scheigster) in [19b2b51](https://github.com/Scheigster/Palworld-SmartUtilities/commit/19b2b5160cdb94ba8368c0e7569ffd0d75bded5c)
- Use native Palbox hover actions and show favorite and missing saddle badges by [@Scheigster](https://github.com/Scheigster) in [1a1a87c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1a1a87c6fbb1bc0d758b8c72b568b837b7691d1c)
- Respect expeditions and rank Palbox mounts with passive bonuses and fixed gauges by [@Scheigster](https://github.com/Scheigster) in [832e5f7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/832e5f77cb1b3574400c5250d1de23d454f1ecb6)
- Support drag and drop between combat and utility Pals in the Palbox by [@Scheigster](https://github.com/Scheigster) in [f26bb29](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f26bb29e1fd01530cba00460dbbecb780bcf4c27)
- Keep utility Pals peaceful and filter mounted attacks and shared passives by [@Scheigster](https://github.com/Scheigster) in [3ce9fff](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3ce9fff895ea7cc7c1ac22c9921d2497147a0aa9)
- Hide attack prompts while utility mount attacks are blocked by [@Scheigster](https://github.com/Scheigster) in [f9a83aa](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f9a83aa4c975ab52aa52fd902d56fde8c4ad85fa)
- Play the native player recall action for utility mounts after dismounting or on foot by [@Scheigster](https://github.com/Scheigster) in [1c96a95](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1c96a95bf8381b59b591ecca242c3e4277d12fb3)
- Add Smart Spheres PoC with 3D prompt and direct switch jump by [@Scheigster](https://github.com/Scheigster) in [0600354](https://github.com/Scheigster/Palworld-SmartUtilities/commit/0600354708dda6a21ed1fb5d522484305a155d65)
- Detect wild Pals via reticle projection when line trace passes through by [@Scheigster](https://github.com/Scheigster) in [9f98d44](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9f98d447624aaf76c14a9e107dd4ce8abc2cbcaf)
- Compact sphere icon prompt below Pal and extend detection range to 120m by [@Scheigster](https://github.com/Scheigster) in [ad6b26c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ad6b26ce432ae056a81d6a5dc3f5402065891847)
- Create tool slots automatically and evacuate tools and Pals together by [@Scheigster](https://github.com/Scheigster) in [bd05246](https://github.com/Scheigster/Palworld-SmartUtilities/commit/bd05246aaa0eb7870262e1e44c0ee29428d25495)
- Persist the dedicated solo pouch equipment slot across world reloads by [@Scheigster](https://github.com/Scheigster) in [e50c070](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e50c070e8d776b8df2b9411e8e6dbc6d2b9a390c)
- Route isolated solo capture counts and debits through equipped sphere stacks by [@Scheigster](https://github.com/Scheigster) in [ffe42bd](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ffe42bd391cd339ec66e1122fec7eed5c95bd112)
- Cycle through equipped sphere stacks and advance once after the final debit by [@Scheigster](https://github.com/Scheigster) in [cce8624](https://github.com/Scheigster/Palworld-SmartUtilities/commit/cce86240140c6d27114461412b05c1b816b9a423)
- Bind the solo pouch grid to native inventory slots and the modifier row by [@Scheigster](https://github.com/Scheigster) in [7e137dd](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7e137dd38788ce8e35326f114233aac79c8b2cf1)
- Plan incoming spheres across the equipped pouch and bag in one native operation by [@Scheigster](https://github.com/Scheigster) in [039468b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/039468b2da28c89afa770bd9373059b2502fd0ac)
- Confirm pouch equipment changes against both identities and their contents by [@Scheigster](https://github.com/Scheigster) in [189331c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/189331ce95ba347960766004daf5f01ae34ffaa7)
- Validate mixed sphere costs as one native change list before applying them by [@Scheigster](https://github.com/Scheigster) in [ee79fd3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ee79fd37a9a26971fbef8990b55e7b734e8ac061)
- Match the workbench material filter and audit the ancient unlock in player saves by [@Scheigster](https://github.com/Scheigster) in [0bc1d26](https://github.com/Scheigster/Palworld-SmartUtilities/commit/0bc1d262dbd0c9621ca01b277b9993a5c7937368)
- Include the equipped pouch in the convert-item server material list by [@Scheigster](https://github.com/Scheigster) in [7600fbd](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7600fbd81ded9494561bd50eca589df8eb73abc5)
- Bind the solo pouch to its child at workbench completion before pickup by [@Scheigster](https://github.com/Scheigster) in [85ab625](https://github.com/Scheigster/Palworld-SmartUtilities/commit/85ab625e9948b5332c3a1851d960a11d85b1317c)
- Route verified sphere factory pickups before inventory capacity checks by [@Scheigster](https://github.com/Scheigster) in [2173c94](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2173c94a750f6d5d355273f8241431a1f7ba6c1e)
- Share inventory gestures and anchor the solo pouch to the modifier panel by [@Scheigster](https://github.com/Scheigster) in [d2a4608](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d2a4608a0b709af9358063a4e629b0b2176a750e)
- Coordinate the solo pouch inventory, settings and native lifecycle behind a verified owner by [@Scheigster](https://github.com/Scheigster) in [7bfb96a](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7bfb96a84cd4990f89b79463c52200ae52161dea)
- Port Smart Utility to Palworld 1.1 and refine inventory and Palbox layouts by [@Scheigster](https://github.com/Scheigster) in [9e26bf8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9e26bf82c217372316ca1d206f9072b4bc96befd)
- Match tool headers and slot placement to adjacent equipment sections by [@Scheigster](https://github.com/Scheigster) in [9b269a7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9b269a7ce54cb0763f360da03ee3ef3717aa82ea)
- Remove the left-click tool picker and keep inventory headers aligned in French by [@Scheigster](https://github.com/Scheigster) in [0693431](https://github.com/Scheigster/Palworld-SmartUtilities/commit/0693431885f3b03ffbaf5f93db9551348d930e44)
- Pick up stored tools with the native inventory cursor on left click by [@Scheigster](https://github.com/Scheigster) in [db7eac3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/db7eac3747ef39c0d2418abfb5f1fc2266c41238)
- Support the Plasma Multicutter in both harvesting slots and update Palworld 1.1 sphere data by [@Scheigster](https://github.com/Scheigster) in [33caddc](https://github.com/Scheigster/Palworld-SmartUtilities/commit/33caddc948f86efae0cf91debb3ef80179afa17d)
- Attach Smart Spheres to native Pal and boss gauges and sync HUD visibility by [@Scheigster](https://github.com/Scheigster) in [3611cd4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3611cd4c66c8136cc05fc800663a53c442cdd4c4)
- Integrate tool prompts, Palbox controls and fallback equipment slots with native UMG by [@Scheigster](https://github.com/Scheigster) in [3cffdb4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3cffdb4040304290309355ea9e5d245e404da747)
- Gate tool debug toasts behind config by [@Scheigster](https://github.com/Scheigster) in [9c4ed21](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9c4ed210f29c0001f8a106c5b9d791fc16d63cb8)
- Recall deployed utility mounts first and show health, hunger and deployment in the native UI by [@Scheigster](https://github.com/Scheigster) in [082c588](https://github.com/Scheigster/Palworld-SmartUtilities/commit/082c588976cd5e5c1db6f8b6b73c53d63f442fab)
- Keep mount hints visible while riding and reserve double tap for flight by [@Scheigster](https://github.com/Scheigster) in [b1c1557](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b1c15577bf1a20745b0f37f068b046adda8bc087)
- Stack mount portraits and limit non-debug toasts to evacuation confirmation by [@Scheigster](https://github.com/Scheigster) in [3576ba6](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3576ba6e376c37d0d3465d1ff8f3a968e6f02fa8)
- Block work for utility Pals by default by [@Scheigster](https://github.com/Scheigster) in [82353de](https://github.com/Scheigster/Palworld-SmartUtilities/commit/82353de7a9052df68980df0611d06c128afa8033)
- Unlock utility Pals through tower victories, mark locked portraits and use the SLib HUD by [@Scheigster](https://github.com/Scheigster) in [70d74c4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/70d74c4ee633de308b1080375c404bb90c184f15)
- Show native partner skill icons below utility Pal gauges by [@Scheigster](https://github.com/Scheigster) in [955dedc](https://github.com/Scheigster/Palworld-SmartUtilities/commit/955dedceda0aacc67de869fa9183cf826a7007b6)
- Equip tools directly from their own slots and show the active tool in the HUD by [@Scheigster](https://github.com/Scheigster) in [#1](https://github.com/Scheigster/Palworld-SmartUtilities/pull/1)
- Open the Palbox picker with Shift-click on utility slots by [@Scheigster](https://github.com/Scheigster) in [a66ba5a](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a66ba5a6ab1c76cc67ad1c2f9d8c5057003c2dfd)
- Center the Palbox picker, add sortable columns and suspend cancel actions while typing by [@Scheigster](https://github.com/Scheigster) in [62942f3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/62942f3ba714543b1b5e125b71ad9767d4e1c0ad)
- Switch between travel stats and native passive skills in the Palbox picker by [@Scheigster](https://github.com/Scheigster) in [911b69a](https://github.com/Scheigster/Palworld-SmartUtilities/commit/911b69aead7baf850d21714c5fe28260f85b0c2e)
- Support drag and drop between Base Pals and Utility Pals in the Palbox by [@Scheigster](https://github.com/Scheigster) in [fd417b5](https://github.com/Scheigster/Palworld-SmartUtilities/commit/fd417b5da13fd535392cdd41e30a26eb188f01d2)
- Simplify module settings, retire empty slots and support a dedicated sphere key by [@Scheigster](https://github.com/Scheigster) in [7142bd7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7142bd78adefe938382ab8ccd59287b7e1ed0355)
- Use the native base camp swap to spawn and retire worker Pals by [@Scheigster](https://github.com/Scheigster) in [36d9f4f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/36d9f4f28a5ab08e7203003b4dcf7d2c2a7a62b8)
- Tell players to remove utility Pals and tools before disabling each module by [@Scheigster](https://github.com/Scheigster) in [b48db06](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b48db06e7420d4d2a1e7f0ca80db6262c550c849)

### 🐛 Bug fixes

- fix(UtilitySlots): retry HUD toast hook and dump full UClass reflection by [@Scheigster](https://github.com/Scheigster) in [e7e094f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e7e094fce5fca6b80979cc046d978be245c290f6)
- fix(UtilitySlots): prioritize Galeclaw, fix safe-shrink dismount/recall, add UI diagnostics by [@Scheigster](https://github.com/Scheigster) in [a11a9c4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a11a9c4ad12bf64c82675af000fa783aff4840b5)
- fix(UtilitySlots): call OnUpdateSlot, pass out-params to BP recall, probe party list UI by [@Scheigster](https://github.com/Scheigster) in [cf8911f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/cf8911f1e4a31483a3bd300895ee69fa249e404e)
- fix(UtilitySlots): use native C++ CommonUI/NotifyOnNewObject hooks for party menu guard by [@Scheigster](https://github.com/Scheigster) in [f36438f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f36438fa581ed68683dee72829ccc95c338ded89)
- fix(UtilitySlots): do not stash utility slots on WBP_InGameMainMenu_C (breaks exit save) by [@Scheigster](https://github.com/Scheigster) in [7124070](https://github.com/Scheigster/Palworld-SmartUtilities/commit/71240703eb03b94b0f7caebe98b9c212543aed92)
- fix(UtilitySlots): align roadmap with 1.0+ glider/follower rules and show CurrentGliderPalID in toast by [@Scheigster](https://github.com/Scheigster) in [0440fd2](https://github.com/Scheigster/Palworld-SmartUtilities/commit/0440fd2331515977d68dacb637bef9c39c4382c8)
- Keep Palbox slots visible across unreliable layout reads and temporary menu hides by [@Scheigster](https://github.com/Scheigster) in [65ecc16](https://github.com/Scheigster/Palworld-SmartUtilities/commit/65ecc1600bc7e78be6dfbe2e5cdce4d2d1846de7)
- Recover Utility Slots input after interrupted menus and bind Smart Mount to left Alt by [@Scheigster](https://github.com/Scheigster) in [811c86b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/811c86bd7ba5738d42247eef9d9a15b50c403000)
- Keep Utility Slots alive while the party menu is open by [@Scheigster](https://github.com/Scheigster) in [cf87c07](https://github.com/Scheigster/Palworld-SmartUtilities/commit/cf87c07cdc1488a7ca264d6791a0954c2f6c3960)
- fix(utility-slots): support the pickaxe PoC with locked weapon slots by [@Scheigster](https://github.com/Scheigster) in [a3f02d3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a3f02d31d359d741d9733d44ed2e5e13def89896)
- fix(utility-slots): allow idle grapples and explain blocked pickaxe actions by [@Scheigster](https://github.com/Scheigster) in [65d3b08](https://github.com/Scheigster/Palworld-SmartUtilities/commit/65d3b08cba760dd983ab6c32a7bcc2a227c8563e)
- fix(utility-slots): test a native move after swap left the empty slot unchanged by [@Scheigster](https://github.com/Scheigster) in [1bd280c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1bd280c5527a4069ddb9ac1a6e1ba0e1f96d2515)
- fix(utility-slots): recover when the selected pickaxe never reaches the hand by [@Scheigster](https://github.com/Scheigster) in [fccbb88](https://github.com/Scheigster/Palworld-SmartUtilities/commit/fccbb887c7388feffbd2497001dffe75374ea8fc)
- fix(utility-slots): stop repeated global widget scans when inventory anchors are missing by [@Scheigster](https://github.com/Scheigster) in [f5c71d9](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f5c71d9eec71cc80ac745b71051dc60026da8a09)
- fix(utility-slots): accept native tool drops and capture Alt digits before Smart Mount by [@Scheigster](https://github.com/Scheigster) in [3692f31](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3692f311f2ef9fb9c242ae76e81957bf2b7a6ab3)
- fix(utility-slots): capture native drags before cursor reset and align inventory focus by [@Scheigster](https://github.com/Scheigster) in [9298837](https://github.com/Scheigster/Palworld-SmartUtilities/commit/92988373631c110bc9891a6afc5a0a6ed6248e06)
- fix(utility-slots): handle native drop cancellation and anchor tool cells to equipment by [@Scheigster](https://github.com/Scheigster) in [6c850fc](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6c850fc30c9e824b68ead9a28ef18faee4574d59)
- fix(utility-slots): avoid NaN cursor transforms on inventory drops by [@Scheigster](https://github.com/Scheigster) in [f0b1ceb](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f0b1ceb48bd1680a6b894a72b25414abf36d1561)
- fix(utility-slots): reconcile manual returns of borrowed tools by [@Scheigster](https://github.com/Scheigster) in [d8ed154](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d8ed154d171bb28c9750951845bcf4e468ec9db8)
- fix(utility-slots): prioritize Alt tools and hide cells during Quick Stack by [@Scheigster](https://github.com/Scheigster) in [dcd286c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/dcd286c353e6893140f3bec16ae49ac4712b1471)
- fix(utility-slots): recognize AZERTY Four in Pal orders bindings by [@Scheigster](https://github.com/Scheigster) in [b77d2af](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b77d2af5e4e3d56845cb67a992051347065cecbd)
- fix(utility-slots): recover completed returns after a loan slot is reused by [@Scheigster](https://github.com/Scheigster) in [60a6866](https://github.com/Scheigster/Palworld-SmartUtilities/commit/60a6866e9b833227af217192f6fc6288997bd506)
- fix(utility-slots): use native inventory cells and stow tools on weapon changes by [@Scheigster](https://github.com/Scheigster) in [8dfb7da](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8dfb7da79fd74f69312061623bb60b4f758f4174)
- fix(utility-slots): recognize base foliage components and SpeedTree trunks without a tree prefix by [@Scheigster](https://github.com/Scheigster) in [c10011a](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c10011ae80fe13585af2ea1fdc02cca68769e08e)
- fix(utility-slots): catch grazing tree aim when the center ray misses and reanchor offscreen prompts by [@Scheigster](https://github.com/Scheigster) in [1848dcf](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1848dcf84e8ee66c4390c6253fc8098c82c2413e)
- fix(utility-slots): compensate for shoulder camera offset when centered tool traces miss by [@Scheigster](https://github.com/Scheigster) in [b8ebbb5](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b8ebbb587654490f7d21d8562abbc02b7326bde0)
- fix(utility-slots): widen the narrow fishing reticle over water and trace through its surface by [@Scheigster](https://github.com/Scheigster) in [38c5333](https://github.com/Scheigster/Palworld-SmartUtilities/commit/38c533399dec39a080b7a6e00fe325bc4b0a5991)
- fix(utility-slots): protect party shrink, restore and delayed transfers by [@Scheigster](https://github.com/Scheigster) in [3cd6032](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3cd603280f5c77f4a63ddce7761bd91012068ea8)
- Recognize BrokenTree01 and recover missed shoulder-camera resource prompts by [@Scheigster](https://github.com/Scheigster) in [812890e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/812890e90b70f9f12aa1aa558e146ab34c5052bc)
- Retry missed and overlapping tree sweeps ahead of the player on both aim lines by [@Scheigster](https://github.com/Scheigster) in [e9e8b74](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e9e8b74bb2133895aa7939baa661c98e68220f68)
- Recover nearby trunks when box sweeps start inside their collision by [@Scheigster](https://github.com/Scheigster) in [1947048](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1947048368f8d1f1fd2a4aa16a78b8c2161ae5ad)
- Keep occupied utility slots in the native party during team menu autosaves by [@Scheigster](https://github.com/Scheigster) in [1aa91c1](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1aa91c1431f7ac32b55de28882464a5f8503427c)
- fix(SmartUtility): detect fish farther from shore when aiming at water (#1) by [@Scheigster](https://github.com/Scheigster) in [9510364](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9510364081456f6194f8c4bc1d991599b70a24e7)
- Fix Palbox drag feedback and show native details in the utility picker by [@Scheigster](https://github.com/Scheigster) in [b78bd24](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b78bd24e4ff54f9506edf9983843a190a1dd54b3)
- Require a confirmed ore hit before offering the contextual pickaxe by [@Scheigster](https://github.com/Scheigster) in [23c024e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/23c024e7d575f7258b4eed40167bc9a29cfd84f1)
- Track the rider's tool loan across possession and restore the combat party view by [@Scheigster](https://github.com/Scheigster) in [0628022](https://github.com/Scheigster/Palworld-SmartUtilities/commit/062802262cc8953d7421c6b20896a19b71fce4ea)
- Remove empty placeholder text from team utility slots by [@Scheigster](https://github.com/Scheigster) in [e5ba001](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e5ba0018df0157994ac7a20794a4b496fbf7e857)
- Avoid false recovery warnings for recognized mounts missing a saddle by [@Scheigster](https://github.com/Scheigster) in [dcc7e01](https://github.com/Scheigster/Palworld-SmartUtilities/commit/dcc7e01220ce70a6264a4f1c64ea42cc466e9f4e)
- Prevent utility mount recalls from summoning the selected combat Pal by [@Scheigster](https://github.com/Scheigster) in [c92398f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c92398fe242e0f97b9546c828194e6ebf8e64948)
- Guard utility recalls against stale sessions, invalid slots and failed dismounts by [@Scheigster](https://github.com/Scheigster) in [396884c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/396884c5707293c6926484dfbfb60777c069152c)
- Harden party and tool recovery, session checks and pre-release packaging by [@Scheigster](https://github.com/Scheigster) in [30f1c2b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/30f1c2bb201b90580d7f5eb28d0593c336614d65)
- Fix Smart Spheres stutter and C++ sphere-switch jump detection by [@Scheigster](https://github.com/Scheigster) in [2bc64bc](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2bc64bc8fe928f0e58b2294cd30f56b77fcb1e98)
- Pin newly created tool slots against UE GC cluster collection by [@Scheigster](https://github.com/Scheigster) in [3a56476](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3a5647665ec538652cce877cb32c2afa4b8d3c3c)
- Wait for a stable hand before returning a displaced item on evacuation by [@Scheigster](https://github.com/Scheigster) in [c33dcc6](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c33dcc6747618759666a355b10c5d507df2e1bcc)
- Wait for the held item to catch up with the confirmed evacuation selection by [@Scheigster](https://github.com/Scheigster) in [c71cb25](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c71cb2563ea8d370daf28fe385e68974138f852e)
- Reject stale child slot lookups and report only confirmed capture debits by [@Scheigster](https://github.com/Scheigster) in [421906e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/421906ebaaa01ee70dd7f0093d80f15c884606f3)
- Require matching lift identities and player data in solo removal checks by [@Scheigster](https://github.com/Scheigster) in [2c776af](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2c776af17970404be0a8d1ae4ed0d8e0816958a1)
- Stop repeated fabrication and distinguish unconfirmed native debits from rejections by [@Scheigster](https://github.com/Scheigster) in [f41eb21](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f41eb21cac71c338645d053e922b66917129ba6a)
- Bind solo removal to player inventories and fail closed on unconfirmed pouch actions by [@Scheigster](https://github.com/Scheigster) in [ae952b4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ae952b406fba31d9d39ab0ae7e7e3351f033d115)
- Keep solo pouch guards through failures and verify ordered retirement evidence by [@Scheigster](https://github.com/Scheigster) in [8e1f659](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8e1f659235badf9980caa626f9235e9cb2759d22)
- Keep utility slots below the Palbox batch action without shifting search by [@Scheigster](https://github.com/Scheigster) in [73d3603](https://github.com/Scheigster/Palworld-SmartUtilities/commit/73d3603bb5856612a3426cd49dd9f06fc8db4ce4)
- Mount tool and Palbox slots on the first game tick after menu creation by [@Scheigster](https://github.com/Scheigster) in [dad242f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/dad242f172b9a2e6aa6ea640b5c9974c26dafd30)
- Mount utility widgets after native setup before Slate's first layout by [@Scheigster](https://github.com/Scheigster) in [8b27e16](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8b27e16a2049ab09740ee7f400109d9566fd1f3e)
- Wait for delayed grapple release and defer safe returns to auto-stow by [@Scheigster](https://github.com/Scheigster) in [d7be5bf](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d7be5bfc39df75567f655ba411130c0bf7e6a637)
- Skip stale invisible mount gauges after world changes and remove knockout rings by [@Scheigster](https://github.com/Scheigster) in [7f7a22c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7f7a22c769550f915f463045847121a866c2f819)
- Recover stalled utility displays and refresh favorite badges independently of native slot bindings by [@Scheigster](https://github.com/Scheigster) in [c594856](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c594856f8f1a391e87238be62bd94458077fb065)
- Release Left Alt for Smart Mount when the matching tool is already held by [@Scheigster](https://github.com/Scheigster) in [40d5d25](https://github.com/Scheigster/Palworld-SmartUtilities/commit/40d5d257a054db75fd339c3ddab28da57d260538)
- Use the normal Palbox click and drag path regardless of Shift by [@Scheigster](https://github.com/Scheigster) in [4b554aa](https://github.com/Scheigster/Palworld-SmartUtilities/commit/4b554aa6a9c7d7b3d3e4d771304069e8f2dd9d2f)
- Pin SLib 1.8 and keep QuickEquip native for secondary tool slots by [@Scheigster](https://github.com/Scheigster) in [d9539e3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d9539e3164c9ded14bbaa37cc985c4d4ad4fe718)
- Preserve reserve actors and passive bonuses across direct party swaps by [@Scheigster](https://github.com/Scheigster) in [1a676e4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1a676e494a15336bae49a879ff230e385357e216)
- Wait for animated recall and verified deployment when switching utility mounts by [@Scheigster](https://github.com/Scheigster) in [6f5de91](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6f5de916b77f68a34b8a66c45098c46669299bb1)
- Fix one-percent Smart Spheres minimum by [@Scheigster](https://github.com/Scheigster) in [#2](https://github.com/Scheigster/Palworld-SmartUtilities/pull/2)

### ⚡ Performance

- perf(utility-slots): skip unavailable pickaxe actors and confirm toggles early by [@Scheigster](https://github.com/Scheigster) in [c3dcec0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c3dcec0020da7d933d839cdce11f8e23e750b2a3)
- Stage Palbox construction, check party identities and stagger adaptive world scans by [@Scheigster](https://github.com/Scheigster) in [04c8090](https://github.com/Scheigster/Palworld-SmartUtilities/commit/04c80903bd9e1589a7219f31d0d6ee98b67cc256)

### ♻️ Refactoring

- Retire legacy camera sweeps and unify stump detection across resource scans by [@Scheigster](https://github.com/Scheigster) in [87250b0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/87250b0ba9f1cd223bfd1b86c31bef269547fa3e)
- Consolidate utility order restoration and avoid redundant combat updates by [@Scheigster](https://github.com/Scheigster) in [27f17d8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/27f17d806acff5da59f4a590f29027eb96dd19ad)
- Separate Smart Spheres targeting and suggestions and invalidate unreadable stock by [@Scheigster](https://github.com/Scheigster) in [765937d](https://github.com/Scheigster/Palworld-SmartUtilities/commit/765937d05f8a45fe1047510396ae38b68962311c)
- Move shared runtime to SLib and decouple Smart Spheres from Sphere Pouch by [@Scheigster](https://github.com/Scheigster) in [4ae3ba4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/4ae3ba45c1bcf4b5add5a39554d2c4fa205e02fa)
- Reuse native Palworld UI through SLib and fit the picker above base Pals by [@Scheigster](https://github.com/Scheigster) in [58163ea](https://github.com/Scheigster/Palworld-SmartUtilities/commit/58163ea1d43166e45e851cc0e1a416a5444849cd)
- Use SLib 1.7 for inventory pages, input coordination and verified tool transfers by [@Scheigster](https://github.com/Scheigster) in [a344cf8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a344cf8edcef1499cf22f0ca96c1a2005b9463ae)
- Simplify inventory callbacks and cover QuickEquip on a shared row by [@Scheigster](https://github.com/Scheigster) in [750a74d](https://github.com/Scheigster/Palworld-SmartUtilities/commit/750a74ddfca4dbf92de873ac9deb20c1851fe62f)
- Bind deferred party actions and tool readbacks to SLib 1.9 by [@Scheigster](https://github.com/Scheigster) in [78d306d](https://github.com/Scheigster/Palworld-SmartUtilities/commit/78d306d08276f53ac5d7f2b08b620e6a203c9631)
- Use SLib 1.10 for Palbox controls, HUD, shortcuts and target tracking by [@Scheigster](https://github.com/Scheigster) in [9f6a4aa](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9f6a4aaed7e483a0c15dc30060aa628242cd1503)
- Use SLib 1.11 for validated tool and Pal journals and localized formatting by [@Scheigster](https://github.com/Scheigster) in [92ed065](https://github.com/Scheigster/Palworld-SmartUtilities/commit/92ed0651c19128cca47e3292b646bb515c45e477)
- Remove redundant tool checks and use SLib helpers directly by [@Scheigster](https://github.com/Scheigster) in [c033bc9](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c033bc9c4c3228ac026ba12cc0c97b1daf66918b)

### 🧪 Tests

- test(utility-slots): compare native and Numpad 4 grapple aim with HUD traces by [@Scheigster](https://github.com/Scheigster) in [1edfade](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1edfade459f924e97ace4bec6e3271158a34784e)
- test(utility-slots): probe grapple zoom and reticle with StartAim and EndAim by [@Scheigster](https://github.com/Scheigster) in [7d058ee](https://github.com/Scheigster/Palworld-SmartUtilities/commit/7d058eebb8983444e5ae9e80a20cbb720c8bb367)
- Add tool_instant_probe diagnostic for reload-free tool slots by [@Scheigster](https://github.com/Scheigster) in [cbf1c6d](https://github.com/Scheigster/Palworld-SmartUtilities/commit/cbf1c6dbe5e2137b55d64e74bc5801491a71798b)
- Automate live party autosave checks through UEBridge by [@Scheigster](https://github.com/Scheigster) in [2ca375f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2ca375f1d40336e6872d5d1780f8914940c42778)
- Probe sphere pouch ownership against native inventory saves (#2) by [@Scheigster](https://github.com/Scheigster) in [f83c872](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f83c8726301e0ddfe7b33ff4802a3655021b0f94)
- Trace native chest creation and verify its saved container against the live model by [@Scheigster](https://github.com/Scheigster) in [b18bdaf](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b18bdafa42d0f2e3b0aed48b9c83b9e0c3583f42)
- Guard chest observations and document native reload and orphan controls by [@Scheigster](https://github.com/Scheigster) in [e08b87c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e08b87c3c4ac42906f9a23fa4410154289552c95)
- Verify native pouch ownership across swaps, storage, restart and world changes by [@Scheigster](https://github.com/Scheigster) in [8a31eaf](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8a31eaf20115e29f33a8a5615d4bb13f7dbd46c0)
- Isolate and exercise native pouch registration, retention and guarded disposal on solo copies by [@Scheigster](https://github.com/Scheigster) in [00ff33d](https://github.com/Scheigster/Palworld-SmartUtilities/commit/00ff33db4b847e7bda2722ecd9d06d218b4b5d43)
- Check live pouch pairs and verify removal across a clean game restart by [@Scheigster](https://github.com/Scheigster) in [813533c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/813533cc1dc0463568e70a29673b716c994dc103)
- Distinguish a two-player chest handoff from a solo slot swap in saved observations by [@Scheigster](https://github.com/Scheigster) in [5c8d6f3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/5c8d6f361e5ecea069257957ad04528b80b3d7d3)
- Automate guarded Palworld solo copy transitions and compact live reports by [@Scheigster](https://github.com/Scheigster) in [0e341e8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/0e341e81816fa19a4ae7148d94076c7a0ffbaef1)
- Wait for Palworld loading overlays to clear before driving enabled title controls by [@Scheigster](https://github.com/Scheigster) in [6fd6dd8](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6fd6dd8cf15702ff129d2345dd7c0bb905269d59)
- Capture, compare and replay Palworld saves and automate party and world isolation checks by [@Scheigster](https://github.com/Scheigster) in [8ebc973](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8ebc9736b1cc810487fa146a34d9deda18d0c60d)
- Validate equipped pouch recovery and include both carried children in the solo weight trial by [@Scheigster](https://github.com/Scheigster) in [880935e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/880935e8be500e008f15d1da9085ab74d58a2eea)
- Validate per-slot sphere permissions and stage the isolated pouch content pack by [@Scheigster](https://github.com/Scheigster) in [3205315](https://github.com/Scheigster/Palworld-SmartUtilities/commit/32053152efdbc3e120a2c38d612df3323d170e07)
- Validate native pouch transfers and merge into partial stacks with a full bag by [@Scheigster](https://github.com/Scheigster) in [4c2753b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/4c2753bc687b99d2f7ae87797b40fc1d359820f4)
- Audit all solo pouch owners before removal and verify sphere conservation by [@Scheigster](https://github.com/Scheigster) in [adffcb3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/adffcb34b8d1d12b9605dc6a9a4cb07bcdfea488)
- Verify equipped sphere counts against native player and base workshop sources by [@Scheigster](https://github.com/Scheigster) in [b9c365a](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b9c365a622e930c64561e5e3606d76aab7fd3cbe)
- Exercise native ingredient validation and confirmed bag and pouch debits by [@Scheigster](https://github.com/Scheigster) in [2cfdeec](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2cfdeec6a43e9ffc14543750c3369fa508c04978)
- Preflight and verify solo pouch evacuation through a clean Steam restart by [@Scheigster](https://github.com/Scheigster) in [9deb6de](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9deb6de2950e8c9c92757e0ba15a7e8dd965fd55)
- Verify the four workbench charges and the new solo pouch after collection by [@Scheigster](https://github.com/Scheigster) in [4aff8bb](https://github.com/Scheigster/Palworld-SmartUtilities/commit/4aff8bb95cee464668b9bcbbf5f30bf57554372f)
- Verify solo pouch retirement after research, crafting and a clean Steam restart by [@Scheigster](https://github.com/Scheigster) in [0db5422](https://github.com/Scheigster/Palworld-SmartUtilities/commit/0db54223cc52e1e13b34dc204774a335466e16d8)
- Prepare recurring solo sphere gains and separate offline tests from build-locked probes by [@Scheigster](https://github.com/Scheigster) in [76662d0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/76662d06fcf25354066f1d6a81183250851e3e26)
- Replay complete solo pouch removal audits across sealed save archives by [@Scheigster](https://github.com/Scheigster) in [2d9df09](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2d9df09f3c92151c1c7f8bbe76f24ea3747d0f1e)
- Recheck Palworld before bridge connections and record 1.1 incompatibilities by [@Scheigster](https://github.com/Scheigster) in [d1f44ee](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d1f44ee1dd4afb42d709945c2a24596aece2cb58)
- Use shared live test engine and docs from PalworldMods by [@Scheigster](https://github.com/Scheigster) in [8620d1e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8620d1e086f41faeee5a197fd9bee0b8b7012b2f)
- Add a read-only test observer for manual inventory and sphere trials by [@Scheigster](https://github.com/Scheigster) in [08c8530](https://github.com/Scheigster/Palworld-SmartUtilities/commit/08c853010025b33ad2e789e96005e098027641ee)
- Replay isolated inventory gestures and sphere throws through Slate by [@Scheigster](https://github.com/Scheigster) in [bee6603](https://github.com/Scheigster/Palworld-SmartUtilities/commit/bee66038a2ed77095fb2ee00e1fb5fc4bd404b87)

### 📚 Documentation

- Record automatic tool slot creation and utility Pal restoration on a solo save by [@Scheigster](https://github.com/Scheigster) in [60b8686](https://github.com/Scheigster/Palworld-SmartUtilities/commit/60b8686f8322a3a6685c4907a3ebc77d5b6a79fb)
- Update README and project instructions by [@Scheigster](https://github.com/Scheigster) in [aa478d2](https://github.com/Scheigster/Palworld-SmartUtilities/commit/aa478d29b666e81d868aee57f23ebed319ee80fc)
- Reference the shared vanilla UI workflow and Smart Spheres checks by [@Scheigster](https://github.com/Scheigster) in [fa2f1c2](https://github.com/Scheigster/Palworld-SmartUtilities/commit/fa2f1c29050839a4ec876c8e3ff5da91a97e5f0f)
- Document shared settings migration and isolated live test viewing by [@Scheigster](https://github.com/Scheigster) in [ff5bab4](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ff5bab4dce92c85088a26c7f84ce6fb06c6663a0)
- Document the repository language policy by [@Scheigster](https://github.com/Scheigster) in [d9e4638](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d9e4638233b5335baa3ce0c1888c6cd28b367dc9)
- Translate Smart Utilities documentation into English by [@Scheigster](https://github.com/Scheigster) in [06da297](https://github.com/Scheigster/Palworld-SmartUtilities/commit/06da2974a04d54f78e4af60d31e36764bfe6585d)
- Document physical solo inventory and sphere validation for SLib #1 by [@Scheigster](https://github.com/Scheigster) in [631436b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/631436b48334ede9aa1fb301a7e1be5c907ffc42)
- Document the solo release candidate, installation and safe removal by [@Scheigster](https://github.com/Scheigster) in [afc93d3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/afc93d3a62ab78b6925ca7a197af6a0d6c6ab439)
- Clarify the support boundary for optional sphere storage by [@Scheigster](https://github.com/Scheigster) in [d56db10](https://github.com/Scheigster/Palworld-SmartUtilities/commit/d56db10fd4c833a4d786abf83db606a2c7a38b38)
- Document the recovery for a delayed defense bonus after a direct glider swap by [@Scheigster](https://github.com/Scheigster) in [df7a889](https://github.com/Scheigster/Palworld-SmartUtilities/commit/df7a889de2530e88cf41051f4d8085b1ec3dace7)
- Record Steam 1.1 release candidate save, input and bonus checks by [@Scheigster](https://github.com/Scheigster) in [2039268](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2039268879775b87c4727cc017d6a7635218be8e)
- Record manual validation of base worker transfers and gliding by [@Scheigster](https://github.com/Scheigster) in [8721828](https://github.com/Scheigster/Palworld-SmartUtilities/commit/872182819e89599bd88308f7778ece1ec8e61e6f)
- Record manual validation of incompatible worker drag cancellation by [@Scheigster](https://github.com/Scheigster) in [ec9ebcf](https://github.com/Scheigster/Palworld-SmartUtilities/commit/ec9ebcf9bcef2ccac0b60bd626a4c7bb4364d244)
- Document verified module removal, inventory safeguards and reinstallation by [@Scheigster](https://github.com/Scheigster) in [4ddb5a3](https://github.com/Scheigster/Palworld-SmartUtilities/commit/4ddb5a3aef176e49ab4c4bd674a46628f04f1f07)
- Record in-game validation of both module removal hints by [@Scheigster](https://github.com/Scheigster) in [f57eeb9](https://github.com/Scheigster/Palworld-SmartUtilities/commit/f57eeb9df09f70d36a4b5533271b82a829318703)
- Rewrite the player guide and document SLib integration for contributors by [@Scheigster](https://github.com/Scheigster) in [947e05f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/947e05f841d87b7d91bcdeb213834d5c67486958)

### 📦 Build

- Enforce SLib 1.6, fix recovery alert test and lint, add release packaging script by [@Scheigster](https://github.com/Scheigster) in [6bec948](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6bec948a2a8f1a0ba323e602f9639bceac5278d2)
- Ship the direct tool and HUD modules required at startup by [@Scheigster](https://github.com/Scheigster) in [6384b67](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6384b671bf7be5c21633bd17c8244ab7597d1828)
- Optionally package the staged SLib separately and test a clean extraction by [@Scheigster](https://github.com/Scheigster) in [87094de](https://github.com/Scheigster/Palworld-SmartUtilities/commit/87094def2a8e6d5203cfad30d4d034e3ff16820d)
- License Smart Utilities under MIT and include both licenses in release archives by [@Scheigster](https://github.com/Scheigster) in [a3adfa1](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a3adfa1b1592c5eb7ae2ee94a2f185693cad30d3)

### 🔧 CI

- Pin the SLib native icon loading fix and record inventory reload checks by [@Scheigster](https://github.com/Scheigster) in [787171b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/787171bd115daefa7a60645400bb80e0f9c872c9)
- Pin the compatible SLib stock reader by [@Scheigster](https://github.com/Scheigster) in [b9bc5ab](https://github.com/Scheigster/Palworld-SmartUtilities/commit/b9bc5abaa9c43057c3759acf919482bb4d091254)
- Pin CI to the shared driver with isolated desktop support by [@Scheigster](https://github.com/Scheigster) in [fa436a0](https://github.com/Scheigster/Palworld-SmartUtilities/commit/fa436a041854b6edaaee3fbfdbe5e95ec7b50ee6)

### 🎨 Assets

- Add compact Utility Pals and Tools screenshots to the Nexus description by [@Scheigster](https://github.com/Scheigster) in [00360c7](https://github.com/Scheigster/Palworld-SmartUtilities/commit/00360c7a29fa19f64d2bf5f3ac0691379a5c3773)
- Show Utility Pals in the context of the original Palbox interface by [@Scheigster](https://github.com/Scheigster) in [2c6636a](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2c6636a483cd896e1bd526e8b4c4aaf5fea77c3f)
- Show contextual axe selection and automatic grapple return in the Nexus description by [@Scheigster](https://github.com/Scheigster) in [3af4dc2](https://github.com/Scheigster/Palworld-SmartUtilities/commit/3af4dc229d042ba7f21e1bc90134e720e8186800)
- Extend the tool demo to ten seconds and caption each action by [@Scheigster](https://github.com/Scheigster) in [8905884](https://github.com/Scheigster/Palworld-SmartUtilities/commit/8905884faf221bdaae26e885037ca8e467bf079e)
- Show the mid-combat grapple and automatic return in the tool demo by [@Scheigster](https://github.com/Scheigster) in [e27e7e1](https://github.com/Scheigster/Palworld-SmartUtilities/commit/e27e7e140bc114462aaaaa5659e25eae168c498c)
- Add three Nexus graphics for contextual Left Alt tool selection by [@Scheigster](https://github.com/Scheigster) in [1c23e4e](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1c23e4ee748b015ab5708884102e2e19aa213890)
- Build an editable Photoshop triptych from original contextual tool screenshots by [@Scheigster](https://github.com/Scheigster) in [6202985](https://github.com/Scheigster/Palworld-SmartUtilities/commit/6202985becf375ad74fa7a47fe0468386547339e)
- Preserve the original game pixels and HUD in the Photoshop triptych by [@Scheigster](https://github.com/Scheigster) in [9ed35db](https://github.com/Scheigster/Palworld-SmartUtilities/commit/9ed35db8912a965e082077f5fb698da412b01ae4)
- Reframe the Nexus triptych for 1920x1080 and export a PNG alongside the PSD by [@Scheigster](https://github.com/Scheigster) in [c6c896d](https://github.com/Scheigster/Palworld-SmartUtilities/commit/c6c896dfff102c8727b8b6225fd1f745a8e20c5e)

### 🧹 Maintenance

- chore(UtilitySlots): switch PoC hotkeys to numpad 0-4 by [@Scheigster](https://github.com/Scheigster) in [781b38b](https://github.com/Scheigster/Palworld-SmartUtilities/commit/781b38b39c7244a38cc51809fb8694a172f6d8cb)
- Rename PalworldUtilitySlots to PalworldSmartUtility and add Nexus description by [@Scheigster](https://github.com/Scheigster) in [1a7e44c](https://github.com/Scheigster/Palworld-SmartUtilities/commit/1a7e44c846d2f480cf2d1ced1dffefb610a1a557)
- Prepare SmartUtility for standalone development by [@Scheigster](https://github.com/Scheigster) in [a4d8e1f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/a4d8e1fdc2eb013888f5cd23493321d97e1977a1)
- Rename the mod to Smart Utilities by [@Scheigster](https://github.com/Scheigster) in [2557b0f](https://github.com/Scheigster/Palworld-SmartUtilities/commit/2557b0f0fafe9cbae86f6735d3b0dbfa7fa1a751)
