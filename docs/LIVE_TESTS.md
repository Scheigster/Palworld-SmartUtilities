# Smart Utilities in-game checks

Smart Utilities uses the existing UE4SS `Mods/shared` directory. If the state journal path is unavailable, close the game, check the directory and its permissions, and restore access before reloading. Preserve all journals and backups. Never remove the directory to simulate a failure in a live installation.

Follow the [shared procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md) on Testings. Use [pre-release checks](PRE_RELEASE.md) for the full protocol, prerequisites, evidence and recovery checkpoints. Keep the original save backup and matching `Mods/shared/SmartUtilities_*.json*` journals together.

## Vanilla UI checks

Run every UI check with Artificial UI disabled and the game's font active. Unreal can mount a replacement font Pak independently of UE4SS. Confirm no replacement is mounted and the fresh UE4SS log shows no Artificial UI startup before taking reference or candidate captures.

- Use the game's language with the mod on `auto`. Check the first and fourth inventory headings against the adjacent dividers. In the picker, check both tabs for all four roles. The sort arrow, full slot number and native rank icon must remain separate from the text. Include Xenogard's long passive in Mexican Spanish.
- In Indonesian, check the grapple hold option and the separate mount key including its prefix. Both must fit on one line.
- With a repair bench in view, preview each tool suggestion next to the native action. Keep the owner and durability visible. In Brazilian Portuguese, show the weapons and tools pages with the throw sphere guide visible. Close the palette and verify its original position is restored.
- Preview the four removal messages, inventory lock and multiline diagnostic in Thai without changing slots. Check glyphs, line spacing and margins against the XP and base panels. Include the combined removal message in Russian.

## Maintenance Bench

On Testings, equip a damaged pickaxe in its tool slot and keep a damaged weapon in the loadout. Bring enough repair materials. Record both dynamic IDs, slot indices and durability values.

- Open the bench immediately after closing the inventory. Below Shield, expect one two-by-two group in grapple, pickaxe, axe and rod order on the first opening, before any repair or refresh. Check that empty slots and intact tools match native equipment styling. Check pointer hover and controller focus on both rows.
- Select the pickaxe. Verify its name, durability and required materials in the native details panel. Use Repair and check that only the pickaxe returns to full durability. Both IDs must remain at their original indices. Check that the pickaxe dims and the weapon remains repairable.
- With both items damaged, check the native Repair All preview for both items exactly once. Cancel, close and reopen the bench. Check for duplicate buttons and stale selection. With Utility Tools disabled after safe withdrawal and restart, expect only the native groups.

## Party Pal Presets

On Testings, record the ordered InstanceIds of all combat and utility slots. Keep an old preset containing a different mount. Use the Palbox Party Pal Presets menu or its native widget methods.

- Create a preset, swap two combat Pals and overwrite it. Read back the saved entries after both operations. Only occupied combat slots should appear, in order.
- Apply the old preset and the new one. Check the combat order changes and all four utility slots retain their exact IDs and positions, including any empty slots. Repeat after reloading the world.
- Save a mount in a combat slot, then equip that same Pal in its utility slot. Applying the preset must skip that Pal, preserve the utility slot and load the remaining combat Pals. Check displaced Pals in the Palbox. A preset with no eligible entries must leave the party unchanged.
- Dismiss each result dialog, delete disposable presets and restore the original combat order. Verify the original preset and all utility IDs again.

## Mount and glider eligibility

Check the Palbox picker and drag targets with the relevant slots unlocked. Use stored Pals without summoning them. Open the picker during the first few seconds after loading, then again after the cache is warm. Both lists should agree. Closing the menu during loading must cancel the pending picker.

- With hybrid mounts off, expect Ghangler, Ghangler Ignis and their Alpha forms under Water, Direhowl under Ground, and Elphidran Aqua under Air. Check the exact variant saddle with the saddle requirement enabled. A Pal with no native restriction must remain eligible without gear.
- With hybrids on, expect GroundOnly water specialists under Ground too, and Elphidran Aqua under Air, Ground and Water. Either Water element adds Water as a secondary role, including Broncherry Aqua and Suzaku Aqua. With hybrids off they keep Ground and Air respectively. The [classifier](../Scripts/SmartUtilities/pal_classifier.lua) prioritizes flight, then native swimmers and Pals whose base swim dash beats their ride sprint. Passive bonuses must only affect the picker statistics.
- With Require saddle enabled, check a mount without its exact saddle on both Stats and Passives. Expect the crossed saddle at the lower left of the portrait, a localized hover hint and a normal detail preview. Assign it by click and by drag-and-drop. Check the same badge and hint in Utility Pals in the Palbox and Party tab, then verify the assignment survives a reload. Reopen after obtaining the exact gear and verify the badge disappears.
- With no saved picker preference, expect **Hide unsaddled mounts** to be unchecked. On a later page, check it and expect page one with only the crossed-saddle entries removed. Keep the search, sort order and active tab. Try a search with no remaining results and clear the checkbox by mouse and controller. Check that Ground, Water and Air share the choice after a restart, regardless of Require saddle. Glider must have no checkbox.
- Confirm a glider and its Alpha form appear only under Glider. Check that a non-rideable Pal never becomes eligible through speed alone. Recheck existing assignments after changing hybrid settings. An incompatible occupant must remain available for withdrawal.

## Smart Mount flight switch

Follow the [vanilla UI procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/VANILLA_UI.md) for the party gauge. Capture the same camera view before and after, with a ground or water mount deployed, on foot and in the saddle. Check the active circle and single recall gesture on the deployed portrait, then the repeated master key or stick icon on the flying portrait below it. Change the master key and input device. Check both sprint settings, gauge visibility and menu transitions.

- With no mount out, tap for ground or water while swimming. Double tap for flight.
- From ground and water, double tap the master key or double click LS. Expect the same dismount, animated return and flight summon as the direct Air shortcut. Check the selected combat slot and both auto-mount settings. A single keyboard tap recalls after the double-tap window. Verify the controller recall gesture for each sprint setting.
- With Air out, show only recall. A double tap must leave the slot inactive. With Air empty, knocked out or missing its saddle, hide the switch and keep the source deployed on double tap. Open a menu between taps and verify no deferred action.

## Stick input and summon cost

UE4SS 4.0.0 finds objects through Unreal's hash tables. When its startup self-test fails, or on older versions, every `FindAllOf` scans the whole object array instead. Compare both with the game closed between runs by setting `bForceGUObjectArrayForIteration` in `UE4SS-settings.ini`, then restore the original file. The hash-table mode alone can hide the cost of a search. On a heavily modded install, full scans slow the game down even when idle, so compare each gesture with idle in the same mode.

- At the same camera, record idle, single click, double click and a two-second hold on LS for the reference and the candidate, in both sprint settings. Compare frame times during the gesture with idle. Repeat with keyboard sprint, then with Smart Utilities disabled: starting a sprint can drop a long frame without the mod.
- Open chat, the build menu and the pause menu during a click and between two clicks. Expect no mount action after closing them.
- Summon ground, water and flying mounts on foot and after a recall. Record the time from summon to riding. The player must end up in the saddle once, without a second Pal. With auto-mount off, the next shortcut must work at once.
- Compare LS with the direct mount shortcut and a vanilla summon at the same location. Mark the press, first deployed slot and first riding sample separately. With a full Essential inventory and Require saddle enabled, a missing variant saddle must block the summon and hide the corresponding flight hint. Disable Require saddle and verify the same mount can be summoned without changing its assignment. The badge still reflects gear ownership.

For attribution, enable `config.debug` in a test deployment and filter the UE4SS log for `Mount timing`. The values cover synchronous calls in milliseconds. `LS` measures the press checks, `party` reads the party and saddle, `summon` includes spawn, selection, activation and selection restore, and `ride` measures the native ride call. `activate` is part of `summon`. Compare these with the frame gaps above. They exclude the gesture window, timer waits and subsequent engine frames. Repeat with debug off to check for logging overhead.

## Party persistence

From the mod checkout, use the shared live Python to run `tools/live.py run party-autosave` or `tools/live.py run party-reload --label party-check`. Reinspect the latter with `tools/live.py replay party-check`. Compare all nine InstanceIds in order before, during the menu autosave and after close. For reload, compare the exit save, reloaded party and next autosave too. Skip world isolation without an explicitly authorized second fixture.

## Safe removal

1. Make room in the Palbox and bag. In every affected world and character, right-click each utility Pal in the Palbox and each tool in Inventory. Verify their destinations, close both menus, save and exit.
2. Disable Utility Pals and Utility Tools in Essentials, apply and restart. Reload each world. Withdraw any remaining occupants. Close and reopen both menus and verify that the extra slots are gone. Account for all Pals and tools, including native weapon slots.
3. Stop on missing items, unreadable slots, a recovery lock or a failed transfer. Preserve journals, backups and `UE4SS.log`. Avoid another save and recover from an intact matching backup. A timeout can follow a completed transfer.
4. Only after successful verification, save and exit each world, close Palworld and remove the mod. Detach junctions without deleting their targets. For a reinstall check, confirm preferences survive and new slots are empty.

## SLib title warning

With the game closed, compare healthy, missing, incomplete and outdated installations. Verify Close and Back dismiss the warning, disabled features remain inert and native quit confirmation works. Check the download destination for each distribution channel without loading a world. Reinstall compatible packages and restart before loading Testings.

## Base worker transfers

Record both endpoint IDs and the worker actor before moving a Pal. Reverse moves through empty and occupied slots in storage, combat and base assignments. Verify one owner, one expected actor, preserved selection, correct recall and no duplicate after reload. Reject invalid drops and full destinations. Repeat around recall cancellation, gliding and menu closure.

## Passive transfer control

Use one known defense donor with no Pal deployed and the player on foot. Compare the same donor in storage, a combat slot, storage again, a utility slot and back in storage. Record defense, attack and effects by donor. Restart between settings. Combat should apply the bonus once. The utility slot should apply it only when exclusion is off. Verify the baseline returns after each withdrawal.

## Controller and keyboard palette

Hold the palette key and alternate pages. Verify the selected Pal and HUD stay unchanged, including simultaneous hold and direction input. Release and confirm ordinary cycling resumes. Repeat with an equipped tool. Check occupied and locked slots, cancellation, grapple recovery, fishing lock, controller prompts and focus after reopening the picker. Compare the actual equipped hand after each change. Distinguish physical input from Slate replay.

## Inventory and tool recovery

Test quick equip from the bag, grenades and direct tool selection. Compare stack counts, durability and original weapon selection before and after use. Include cancellation, full bags, empty slots, changing targets, simultaneous tool candidates and a restart. Account for loot and wear. Verify Quick Stack, Sphere Pouch and the inventory skin independently when installed. Never discard an unreadable journal.

Hold the grapple shortcut and release it during the draw, during a pull, and after a missed shot. Repeat with the controller and with another utility tool already selected. Check that the original item returns exactly once and that aim ends only when the mod started or took over aiming.

Use the tool diagnostic before drawing, while holding the tool and after returning it. Direct selection keeps every item in its original slot. A loan moves the tool into a native slot and must restore both original item IDs on return. If a journal already records a loan, verify recovery before testing another selection.

### Tool slots after death

Use a backed-up Testings world with the `ItemAndEquipment` death penalty. Record the loadout container ID and the dynamic IDs of every equipped tool. Include a pickaxe and an axe. Select a native weapon and verify there is no pending edit or loan. Keep the matching tool journal with the backup.

After death, verify the original IDs in the chest and the empty utility slots after respawn. Keep the original journal intact. Run each case independently.

1. Use Take All. Palworld can split tools between the bag and native weapon slots. Right-click a recovered tool in the bag and drag another from an inactive native weapon slot. Repeat in reverse order, including a restart after looting. Each original must return exactly once, with unrelated items unchanged.
2. Leave the chest untouched. Acquire a new pickaxe and axe with different dynamic IDs. Equip them by right-click and drag and drop. After reloading, verify the new IDs in the inventory and journal, no assignments for empty slots and the original IDs still in the chest.
3. Disable Utility Tools with all extra slots empty, both before and after looting. Expect six native slots and no item moves. An active inventory resize lock must instead leave all ten slots and the journal intact. Never bypass the lock.

An empty direct-selection slot can accept a compatible replacement even if the original is gone. An unreadable slot, conflicting ID or unresolved transfer still requires [recovery](#safe-removal).

The [inventory tests](../tests/test_inventory_ui.py) cover both return orders. The [tool tests](../tests/test_tools.py) cover removal, locks and unverified items. Preserve the journal and log on any unexpected refusal. Deleting shared files can lose recovery data for other features and worlds.

## Tool suggestion

Stand between two trees, then between a tree and an ore node, all within reach. Pan the camera without moving. The prompt follows the resource in view after a short delay, never alternates near the midpoint and stays on a lone resource. Turn the player away and verify Alt calls the mount. Draw the matching tool by hand and verify the prompt leaves at once. Repeat over water with a fish shadow and a salvage barrel, on foot and mounted. F6 must name the same resource as the prompt. For scan or ranking changes, compare frame times with the previous revision along the same route through dense foliage.

## Elemental chests

On Testings, locate a locked Fire, Water or Electric chest. Record the vanilla interaction and the selected combat slot. With utility Pals and master-key gestures enabled, check the following on foot.

- Keep the original locked action visible. Switch between keyboard and controller. The same second row should show the configured master key (Alt by default) or the tool suggestion button (Y / Triangle). Turn away or open a menu. No extra row should remain.
- Tap Y / Triangle to summon on release without cycling weapons. Repeat with Utility Tools disabled. Open the weapon palette by holding the button, or start aiming during the press. Neither should summon a Pal. Away from the chest, verify normal weapon switching and tool suggestions.
- Try Kindling, Watering and Generating Electricity. The first living compatible party Pal wins, then the first compatible utility Pal in physical slot order. Check a nickname, an already deployed Pal and a fainted Pal. Repeat with tool suggestions off.
- Select a different party Pal next to the worker before summoning. The worker must become selected. Check that the center portrait, name and level match the worker and that both neighboring portraits match their slots. Cycle manually and verify the selection sticks. A refused summon must preserve the previous selection.
- With no match, the key or controller icon is red. Tapping it must not cycle weapons, draw a tool or summon a mount. Change target or replace the candidate between press and release and check the same outcome.
- With utility work blocked, summon from a utility slot. Check the original combat selection, unchanged slot IDs, no auto-mount and no unrelated work. Once the Pal unlocks the chest, only the native Open action remains. Ordinary and key-locked chests never gain a row.

## Smart Spheres capture rates

Keep the same target, sphere and bonuses. Compare the visible check and displayed rate with the native capture reticle, distinguishing estimates from rounded game values. Repeat on an alpha, cycle twice manually, change real stock and turn away. Verify fallback and prompt dismissal. Compare bag and equipped pouch totals after transfers. A simulated stock reduction alone cannot confirm consumption.
