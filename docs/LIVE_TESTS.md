# Live tests — SmartUtilities

Smart Utilities uses the existing UE4SS `Mods/shared` directory. If the state journal path is unavailable, close the game, check the directory and its permissions, and restore access before reloading. Preserve all journals and backups. Never remove the directory to simulate a failure in a live installation.

The [shared procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md) covers setting up UEBridge 1.2.0, starting an isolated session with `launch`, opening the `view` window, driving save copies, and stopping with `quit`. Keep that procedure in the shared guide.

This guide covers the scenarios, autosave probe, and observations specific to SmartUtilities.

For a release candidate, start with the [pre-release test plan](PRE_RELEASE.md). Historical world names, package versions and controls below describe past runs. Check today's authorized world in the shared procedure before using any example.

Jump to [startup](#slib-title-warning-december-20-2026), [worker swaps](#base-worker-transfers-december-19-2026), [bonuses](#passive-transfer-control), [Slate](#isolated-slate-replay), [spheres](#smart-spheres-capture-rates-december-20-2026), [autosave](#smartutilities-scenarios) or [controller input](#controller-and-keyboard-palette).

## QuickEquip from the bag, December 20, 2026

Steam Windows 1.1 build 27199634, Smart Utilities `328389f`, 2560 × 1440, isolated solo copy. Input came from synthetic Slate mouse and gamepad events. The driver focused the native inner button before sending Y. The test did not cover physical controllers or Steam Input.

1. Start with the journaled steel pickaxe in inactive weapon slot 0, its tool slot 7 empty and the displaced rifle in Common. Drag the pickaxe home. Remove and re-equip it first by right-click, then with Y. Check the same DynamicId at both endpoints and leave weapon slot 0 empty until equipping the rifle.
2. Equip the rifle with Y. Save, reload and verify all nine equipped items. Record a clean backup here.
3. Give the test copy a second steel pickaxe. Compare both DynamicIds and all unaffected loadout positions after each exchange. Right-click twice, then press Y twice without moving focus. Swap once more and reload with the two pickaxes exchanged.

Both round trips and the final exchange passed. The mouse button suspended native QuickEquip on press and restored it on release. The focused bag slot retained the controller guard between exchanges. Both pickaxes and the eight other equipped items kept their expected identities after reload. The clean backup and its tool journal were restored after quitting.

## Equipped grenades and Utility Tools, December 20, 2026

Steam Windows 1.1 build 27199634, isolated secondary copy, synthetic Slate input. Before the fix, a stack of three `FragGrenade` items produced `Unknown loadout contents`. A single grenade produced `Uninitialized item ID`. Both GUIDs in the grenade's dynamic ID were zero. The slot reported a maximum stack above one.

1. Capture the original inventory. Equip grenades in the first weapon slot with a pickaxe and grapple in their utility slots. Try one grenade and a stack of three, first holding another weapon and then holding the grenades.
2. For this direct shortcut test, disable the Water binding and assign Alt + 2 to the pickaxe before launching. Send Alt + 2 twice through the Slate helper (`alt_down`, `two_down`, `two_up`, `alt_up` per press). Verify the selected slot and held actor switch to the pickaxe and back. Compare all ten slots and the grenade count after each switch.
3. With the stack selected, hold Alt until the grapple is equipped, then release without firing. Check that the grenades return. Equip the pickaxe again and reload the copy. Compare saved inventories and press Alt + 2 to return to the same grenade slot.
4. Restore the original equipment and remove only the test items. Reload and compare with the initial capture.

All four combinations passed. The reload with the pickaxe selected preserved all 205 occupied inventory slots. The restored copy matched the original 204 occupied slots.

## SLib title warning, December 20, 2026

Steam Windows 1.1 build 27199634, UE4SS 4.0.0, 2048 × 1152, English and French. Keep the game at the title screen throughout. Close it before each package change. Keep the original mod folders and journals outside the loader while substituting test packages. Restore them after testing.

1. With SLib missing and the folder named `SmartUtilities`, verify the native dialog appears after both loading overlays disappear. Activate the left button through the popup's click delegate. Check the Nexus files URL in `UE4SS.log`. Open the normal quit confirmation and verify its original labels.
2. With the folder named `PalworldSmartUtilities` and Workshop SLib 1.11, verify the installed and minimum versions and the Steam Workshop button. Exercise the download and Close actions on separate starts.
3. Rename the test package to an unrecognized name. Exercise Back and the right button on separate starts. Both hooks must unregister after dismissal. Only the right button should request the Steam page.
4. Remove `targets.lua` from a disposable SLib 1.12 copy and check the reinstall prompt. Restore a complete 1.12 and verify normal startup without a warning.

All four scenarios passed through UEBridge. Both download requests reached Unreal's `LaunchURL`. Close and Back requested no URL. The healthy startup logged all three modules enabled and native combat filters ready. The tests used local package layouts. They did not exercise Workshop subscription enforcement, external browser navigation or physical controller input.

## Base worker transfers, December 19, 2026

Steam Windows 1.1 build 27199634, secondary solo copy. On `7142bd7`, the generic container swap moved both IDs but failed to spawn the incoming worker. After reloading with Galeclaw in the base, moving it to the glider slot left both a base controller and a party controller active. Both failures reproduced with BasePalSpawnImprovements enabled and disabled.

1. At the base, use a native worker transfer to free the last worker slot. Record the original occupant and the glider's InstanceId. Wait for the worker to leave before testing.
2. Call `adapter.apply` with the worker container address, slot address and both expected IDs. After two seconds, verify the worker's handle resolves to a live actor with a base controller and the glider slot is empty. Reverse the transfer. Check that the base actor is gone and `TryGetGliderIndividualHandleFromOtomoHolder()` returns the original glider. Check active actors independently of slot handles to catch orphans.
3. Put a second Galeclaw in the worker slot from storage. Swap the two Pals twice. After each transfer check both handles, the glider selection and exactly one active controller of each type.
4. Restore the original slots, reload and compare all saved character containers against the baseline. Restore the reserved copy and settings after exiting.

The worker-specific request passed a probe in both configurations. With BasePalSpawnImprovements enabled, the integrated adapter passed two empty-slot round trips and one occupied-slot round trip. All 717 unique IDs matched their original slots across the party, storage and three bases after reload and exit.

Manual checks on `36d9f4f` confirmed that dragging Galeclaw into an empty worker slot produced an interactive Pal after closing the Palbox. Moving it back removed the worker and restored gliding. Swapping two Galeclaw in both directions also preserved gliding without leaving a ghost worker.

Dragging an incompatible base worker over the glider slot turned the slot red. Cancelling the drag left both Pals in their original slots.

## Slot removal and reinstallation on b48db06, December 19, 2026

After restarting Palworld, the player confirmed that both revised DarnMenu hints were clearer. Each hint now tells the player to remove the Pals or tools before disabling that module.

Steam Windows 1.1 build 27199634, isolated desktop. Restore the populated secondary copy **and its matching journals** before each independent test. Verify both inventories and character containers after exiting. The counts below include 69 base workers in addition to the party and Palbox.

| Disabled modules | Party / equipment after reload | Checks |
| --- | --- | --- |
| Utility Pals | 5 / 10 | Four Slate right-clicks returned four Pals to storage. With one Pal remaining, closing the Palbox preserved nine slots. The grapple action selected the tool and restored the original revolver. |
| Utility Tools | 9 / 6 | DarnMenu was outside the Mods directory. With a full bag, the rod stayed in place and the loadout retained ten slots. Freeing one place allowed removal. The glider handle still matched Galeclaw. |
| Both | 5 / 6 | Closing the Palbox reduced the party first. Closing the inventory after withdrawing all four tools reduced the loadout. Reload and exit preserved both capacities. |

With the Smart Utilities Lua mod directory outside Mods, only the secondary copy was loaded through the shared driver. The other installed mods, including separate PalSchema resources, stayed in place. The autosave, exit save and pre-removal save matched across all five character containers and six inventories. All 717 Pal IDs were unique, the four returned tools kept their IDs, and no quantities changed. The driver verified 204 occupied inventory slots and replayed the archive offline.

Reinstalling and enabling both modules brought back eight empty slots. Free progression and auto-mount off were preserved. In a separate run, emptying the slots **before** disabling both modules left capacities at 9/10 until restart. The 5/6 save after restart matched the disable-first run across all character and item containers.

One intermediate test restored the populated world without its tool journal. The tools were still present but could not be withdrawn with the module off. Restoring the matching journal and world together resolved this. Check the original file list when restoring fixtures, including files deleted by a successful resize.

The full copy has 3,840 occupied storage slots and a separate Sphere Pouch resize lock. A right-click requested one free place and kept the Pal in the party. All 3,918 Pal IDs, their positions and all six inventories matched the baseline. This copy tests refusal and isolation only. Do not remove the mod from a world in this state.

One switch from the secondary copy to the full copy triggered a GameThread hang in UE4SS during loading. The stack did not identify a specific mod. The isolated process was stopped and both saves were checked before resuming. A fresh launch into the full copy and the return to the secondary copy succeeded. Repeating the Pal withdrawals and grapple selection with only Utility Pals disabled, then running `switch full secondary`, also passed. After testing, all 281 backed-up files matched their original hashes.

## Module settings and uninstallation, December 19, 2026

Steam Windows 1.1 build 27199634, DarnMenu 1.8.11, 2560 × 1440, isolated desktop, secondary solo copy only. The following checks supersede the earlier Safe-Shrink instructions. The original populated save, journals and settings were backed up, restored and verified by hash. Keep the captures private.

- Start with four utility Pals, four tools and four free bag slots. On the previous build, perform individual Palbox returns and tool edits via the adapter. Save and exit without resizing, remove Smart Utilities from Mods, and reload. The next autosave and exit save both retained nine party slots and ten weapon slots. All 648 Pal IDs and item identities and quantities were accounted for. Removing the mod with empty extra slots does not restore native capacities.
- Restore the populated baseline. Disable both slot modules and restart. The removal prompt identified both destinations. Slate right-clicks returned four Pals. Closing the Palbox reduced the party to five while the tool loadout stayed at ten. Right-click all four tools and close the inventory. The exit save contained five party slots and six weapon slots, 643 stored Pals, all five combat Pals and unchanged item identities and quantities.
- With both slot modules off and a wild FlyingManta in view, the gauge displayed R and 87%. The native A key cycled from Tera to PalSphere_Master while the Mega suggestion remained visible. R selected Mega. Changing the custom key to A in the test profile without restarting updated the caption to A and restored the jump from Giga to Mega. Slate input exercises Unreal input, not a physical keyboard.
- Restart with all modules on. The extra slots returned empty. Check Essentials and collapsed sections in English and French. The French gauge displayed R and 87 %. All 648 Pal IDs were preserved. One Yakisoba was missing from FoodEquip after the additional session. After restoring the original copy all six inventories, party and Palbox matched exactly.

## Release candidate checks, December 19, 2026

Steam Windows 1.1 build 27199634, English, isolated solo desktop and read-only viewer. The starting packages were Smart Utilities 92ed065 (RC1 SHA-256 prefix `9B78AE15A623CA49`) and SLib 268dcb7 (1.11, `7D349FE64E788933`). Saves, item and Pal identifiers, screenshots and reports stay private. All indices below start at zero.

### Package and save checks

- Extract both archives into a clean staging directory and install their Mods subdirectories without the development junctions or journals. Other local mods were present, including PalSchema, PalBoxReorganized128x30 and PalboxSearchbar. The first launch loaded DarnMenu despite the change to mods.txt. Subsequent runs without DarnMenu used a directory moved outside Mods while Palworld was closed.
- The secondary copy started with five party slots and six weapon slots. The first autosave had nine and ten. The driver verified 204 occupied item slots across six inventories. The five combat IDs, all 643 stored Pal IDs, item IDs and counts matched the original. Switching to the full copy without its journals correctly raised the recovery warnings. The party-menu autosave, exit, reload and next save retained the nine IDs in order (`rc19party`, also replayed offline). The exit comparison found all 3,849 distinct Pals and identical inventories. Restore the matching journals before testing normal assignments on a populated copy.
- Further runs used a private test callback appended to the installed main script. It passed action names to the existing shortcut handler on the GameThread after checking the reserved world, local player and authority. The callback bypassed keyboard recognition. No test callback or observer ships in either archive.
- With DarnMenu absent, switch from the full copy to the restored secondary copy. With seven defeated towers, all roles were available. Slate clicks on the four empty slots and the picker rows assigned Starryon, Elphidran Aqua, Frostallion and Galeclaw. The Lua `tool_edit` action moved the grapple, pickaxe, axe and rod from Common indices 134–137. Split one Wood into a vacant slot to leave three free destinations. Two shrink actions produced a refusal for one missing slot, leaving all eight occupants in place. Merge the stack again.
- Wait until all nine records are on disk before starting the party scenario. An earlier attempt correctly rejected the five-record baseline. The repeat (`rc19filled2`) passed menu autosave, exit, reload and fresh autosave. The inventory reopened with all four tools and 15 equipment canvas children. The 648 distinct Pal IDs and the multiset of item types, DynamicIds and quantities matched the original.
- Invoke shrink twice with four free destinations. The player received all four tools in Common and all four Pals in storage. The journal recorded evacuation. After quitting, move Smart Utilities out of Mods, disable the observer and launch the secondary copy again. The native inventory reopened with 11 equipment canvas children. The driver verified 204 occupied slots at the next save (`rc19vanilla`). Both exit saves matched the original five party slots, 643 occupied box positions and all six item inventories, including exact positions and capacities. The full copy retained its lab dependencies throughout. On that copy the lab's resize lock prevented shrink before the Palbox capacity check.

- On the full copy, a separate read-only call to the evacuation planner returned zero moves and four missing destinations for 3,840 occupied positions. The `world-isolation` round trip through the secondary copy and its offline replay passed with 70 occupied item slots on return (`rc19worlds`).
- For a final clean install on the restored secondary copy, disable 26 optional mod markers and move DarnMenu, DarnToasts, SmartPalFeeding, PalboxSearchbar, PalInsight and MapCollectablesNative outside Mods. Keep the existing game packages, PalSchema, QoLSchema and lab dependencies. The secondary copy had no pouch or lab equipment container. All 43 Smart Utilities and 32 SLib files matched the extracted packages before launch, without the callback, observer or prior Smart Utilities settings. The empty tool slots appeared in the inventory. The autosave confirmed 9/10 capacities, unchanged Pal IDs, all 204 occupied item slots and unchanged quantities (`rc19minimal`).

### Passive transfer control

Use the same Galeclaw with `TrainerDEF_UP_1` from Palbox index 634. Read the player's buffed defense, shot attack and per-granter effects through `report_combat` after each confirmed native swap. Keep the player on foot with no Pal deployed. Return the donor to the box between the two placements. Restart the process between settings.

| Exclude utility bonuses | In box | Combat 0 | Back in box | Glider 8 | Back in box |
| --- | --- | --- | --- | --- | --- |
| On | 745 | 820 | 745 | 745 | 745 |
| Off | 745 | 820 | 745 | 820 | 745 |

Shot attack stayed at 147. The donor had one effect at 820 and zero at 745. The control does not establish behavior for other passives, partner skills or mounted donors.

### Direct combat and glider swaps, December 19, 2026

**Before the fix.** With the full copy's nine saved slots, move the donor from Palbox 634 to combat 0 in place of Anubis. Drag it onto the other Galeclaw in glider 8 and drag it back. The two InstanceIds returned to their original slots, but defense went 820 → 745 → 745. Both reserve actors were missing from `TryGetOtomoActorBySlotIndex` after the swap. Closing the menu did not help. The adapter reproduced the loss with either setting. A trip through storage or a reload restored the effect.

**Isolation.** On the same copy, the native swap alone restored 820, including with the glider refresh. Replaying holder updates with the previous handles lost both actors. The secondary copy starts with five saved slots. Without a notification for the newly added glider slot, its actor was missing and defense dropped to 745 even with filtering off. A manual refresh without the previous handle led to two donor effects (894 defense) on a later swap. For direct party swaps the adapter now calls `OnUpdateSlot` once with the previous handle only for slots it added on this map. The game handles the loaded slots.

**Retest on Steam Windows 1.1 build 27199634.** Use matching journals on the full copy and a fresh Smart Utilities record on the secondary copy. On secondary, first assign the second Galeclaw from Palbox 642 to glider 8. Use the same two InstanceIds on both copies. Restart between settings. On each copy repeat the Slate round trip twice, then close the menu. Read defense and the donor's effect count after each drop.

| Exclude utility bonuses | Combat 0 | Glider 8 | Combat 0 again | Menu closed |
| --- | --- | --- | --- | --- |
| On | 820 / 1 | 745 / 0 | 820 / 1 | 820 / 1 |
| Off | 820 / 1 | 820 / 1 | 820 / 1 | 820 / 1 |

Both actors resolved after each drop. The second Galeclaw granted zero effects and the slot 3 control kept one. Shot attack stayed at 147 and the deployed index stayed at −1. On the full copy, `adapter.apply` reproduced both rows and the Palbox control above still passed. After returning the Pals to their starting slots, exit saves matched all 3,849 Pal positions on full and 648 on secondary. Item contents matched across all six inventories. The secondary weapon loadout grew from six slots to ten. These results cover the two solo copies and this passive.

### Input and gameplay

- At 2560 × 1440, the isolated Slate replay passed all inventory steps and the last Exotic throw with the matching Sphere Pouch lab. A focus check interrupted the first throw. After a successful status check, releasing the button produced one observed projectile and a Giga selection. A fresh run from the restored save passed the entire combined script, including both stock readers during aim and after release.
- On the full Palbox, right-clicking Ground left its occupant in place and logged one missing slot. Dropping outside cancelled a live drag. Dragging Celaray from box index 39 onto the occupied glider and dragging it back restored both original IDs. Occupied Ground opened the picker, Passives displayed the traits, and a second Ground click closed the picker. The synthetic Shift event did not register as held in the player controller.
- The Smart action mounted Starryon on land and recalled it on the second call. The flying action mounted Frostallion. Slate Space during a fall activated the assigned Galeclaw and the character landed. After a later flying mount recall the separate Sphere Pouch lab suspended its session at `pouch_inventory.lua:79` (authorization). Quit and restore the copy before further lab tests. This run does not establish uninterrupted pouch support across possession changes.
- Direct actions selected the grapple, axe and rod and stowed each back to weapon 1. The held DynamicId matched the selected slot. Slate aim and fire produced a real grapple pull, with movement reporting grappling and then returning to idle. An out-of-band pickaxe swap triggered the identity guard. After reversing it and using the inventory drag instead, the pickaxe in slot 7 yielded 131 Stone, 14 Paldium Fragments and 6 Ore from a deposit.
- On the secondary copy, the slot 9 rod entered aim and then fishing through Slate right and left buttons at a Beginner Fishing Spot. The rod module acquired a JellyfishFairy shadow. The stow action was blocked during fishing and restored weapon 4 once fishing ended. No successful catch was verified.
- Open the native pause menu and use Slate to select Darn Mod Options, Smart Utilities, Free and Auto-mount off, then Apply. The generated user file recorded both changes. While swimming, Smart summoned Elphidran Aqua in slot 6 without mounting. Recall it, enable Auto-mount through the same page, apply and repeat. The player possessed the water mount and the next Smart call recalled it. Both copies had seven towers, so incremental unlocks remain a separate check.
- With a level 32 Mammorest in view, the HUD showed A, the Legendary Sphere icon and an estimated 82% (81.7% in diagnostics). A Slate A press changed Giga directly to Legendary. A second press selected Ultimate. A Slate double tap of Left Alt mounted Frostallion, and a single tap recalled it. Holding Left Alt aimed the grapple. Releasing it without firing returned to the pickaxe. Firing before release kept the grapple equipped during the pull, then restored the same pickaxe.
- With the clean install and all eight sphere stacks in Common on the secondary copy, aim at a level 10 Woolipop. The suggestion showed 87%. One Slate A press changed Hyper to Giga without changing any counts.
- Slate events bypass Windows and the physical UE4SS key bindings. Injecting the French top-row key code and apostrophe with Alt did not set Unreal's Four key. The gesture triggered a mount instead of equipping the rod. Verify the actual AZERTY Alt+4 shortcut, order wheel, Shift-click and evacuation chord with a physical keyboard. No co-op session was used.

The final driver quit completed. Both reserved copies, the mod tree and settings matched all 1,031 baseline file hashes. The three Scripts junctions were back in place. UEBridge and the observer were disabled.

## Pal controls, HUD and input, December 18, 2026

Follow the [vanilla UI procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/VANILLA_UI.md). Compare Smart Utilities 631436b with SLib 1.9 to the migration to [SLib 1.10](https://github.com/Scheigster/Palworld-SLib/blob/8d838c7bf878e6d34f8a32dee7fd796f8f860702/docs/CONTROLS.md). Use the same restored full solo copy for both runs. Steam 1.1 build 27199634, English, 2560 × 1440, 1920 × 1080 layout units, PalboxSearchbar, PalBoxReorganized128x30, Base Monitor, Pal Dumper and the matching Sphere Pouch lab. Restart the process between runs. Keep captures and backups private.

1. At the base, compare the selected combat Pal and both utility portraits in the local party gauge. From UEBridge, attempting another party claim while Smart Utilities used the gauge returned nil. Two requests on the first mount skill row yielded opacity 1, 0, 0, 1 before masking, while masked, after one release and after both. This tests the real widget without riding. Changing native weapon index 1 to 2 resolved the panel bound to the current loadout and its visible VerticalBox_List.
2. Open the Palbox through the native capsule. Capture the four utility slots. In the probe state, mount the picker on the same live screen with assignments disabled. The root stayed in CanvasPanel_0 of WBP_IngameMenu_PalBox. Both runs showed 19 Ground choices. Highlighting row five used the native Pal detail. Trigger the Passives button, advance to page two, then sort by name. Chillet came first on page one. Focusing search suspended cancel and blocked shortcuts. The Starryon query survived a speed sort and closing returned keyboard focus to Ground.
3. In the separate probe state add the two monorepo mods' Scripts directories to package.path. Run [pal_consumers.lua](https://github.com/Scheigster/Palworld-SLib/blob/8d838c7bf878e6d34f8a32dee7fd796f8f860702/tools/pal_consumers.lua) once with the verified context. All 69 Base Monitor workers, 9 party Pals and 3,840 Palbox entries matched by InstanceId, species and level. The first and last party and box passives matched Pal Dumper. The export is a one-off comparison. A Lua test counts passive reads through ten picker refreshes.
4. Face the ore beside a loose stone. The stone retained the interaction. The separate Multicutter row stayed clear of it. Across 32 samples (25 ms requested), two camera turns away hid the row within 43 and 31 ms of game time. Turning back showed it within 43 and 218 ms. The listener stayed visible. The final delay includes target reacquisition.
5. Aim at Alpha Univolt and Flambelle. The boss suggestion used CanvasPanel_BossHP with key A and 85% in both runs. Wild stats and lighting vary. The ordinary gauge showed no suggestion with Giga selected. In the migrated run, cycle to Tera while looking away. A separate capture shows 97% under Flambelle. For one stable actor, compare projection, gauge, added row and ancestor visibility over two turns away and back. The gauge reported visible even off screen. The suggestion matched the projected, visible target in 48/48 samples (40 ms requested, first observed changes within 46–75 ms). These bounds are sample intervals, not frame timings.

UEBridge used GameThread calls and UMG events. Keyboard layout, modifier and gesture combinations were tested offline. No physical input or host session was used. The conflict formatter moved unchanged into SLib after the live run and was retested offline. Both exits used the live driver. The reserved save and Smart Utilities state were restored and checked by hash, then the bridge was disabled.

## Physical input observer

[manual_observer.lua](../tools/manual_observer.lua) is an optional test script for [SLib #1](https://github.com/Scheigster/Palworld-SLib/issues/1). Keep it outside the distributed mod. Run it in a separate UE4SS Lua mod on a backed-up test world. Close Palworld before installing or disabling the observer. For a manual run, leave UEBridge disabled.

Copy the file next to the test mod's `Scripts/main.lua`. In that entry point, set the exact uppercase world directory GUID and select `inventory` or `exotic`. Use a separate compatible co-op host copy without the Sphere Pouch lab for inventory tests. Exotic mode covers both inventory and throwing on an authorized solo copy with the matching lab.

```lua
local world = "REPLACE_WITH_RESERVED_WORLD_GUID"
local mode = "inventory"
local here = assert(debug.getinfo(1, "S").source:match("^@(.*)[/\\]main.lua$"))
local mods = here .. "/../.."
package.path = mods .. "/SLib/Scripts/?.lua;" .. mods .. "/SmartUtilities/Scripts/?.lua;"
    .. mods .. "/SpherePouch/Scripts/?.lua;" .. package.path
local on_thread
if mode == "exotic" then
    on_thread = assert(package.loadlib(mods .. "/SpherePouch/PouchLab/owner.dll", "su_owner_on_thread"))
end
assert(loadfile(here .. "/manual_observer.lua"))(world, mode, on_thread)
```

Keep the `[SU-Observe]` lines from `UE4SS.log` before restarting. Allow a second between actions. The probe records changes, including the hovered button's QuickEquip flag, lift state, tool identities and local move/swap calls. Hover the same bag tool again after cancelling a right press. Compare both endpoints after each drop. An unavailable sample or a missing session start makes the affected interval inconclusive.

For Exotic, start with an empty sphere inventory in Common and a single Exotic among the equipped stacks. Select it with SphereChange, hold ThrowObject for two seconds and release once towards open space. Record the HUD and physical input separately. The observer samples both stock readers, held weapon, aim and projectile addresses during selection and briefly after auto-switch. Sampling can miss a short-lived projectile. A native count trace is required to identify the actual ammunition check. Never call that check from the observer.

On Steam 1.1 build 27199634, the observer recorded one move per leg for a scripted grapple round trip. A separate Blueprint throw changed both Exotic totals from one to zero in the same sample as one projectile and automatic Giga selection. These checks exercised the observer only.
### Physical solo results, December 18, 2026

The player recorded the solo run with the observer and native diagnostics enabled. All five inventory gestures and the three last-Exotic checks passed. The five co-op host checks were removed from the scope of SLib #1 at the player's request. This run establishes no co-op result.

- At 00:07–00:11 the grapple followed the cursor and returned to its slot twice. Both lifts ended without a move request. The pouch button stayed visible.
- Leaving the bag button restored QuickEquip on the same widget before the next click. Each completed right click issued one move. At 00:56 the grapple was back in its tool slot.
- At 01:14–01:19 a cancelled pickaxe drag left both items in place. The round trip at 01:40–01:52 issued one swap per leg. All 57 inventory samples in the recorded sequence matched the expected item identities and positions.
- At 02:07 the open pouch showed six stacks including one Exotic. The two physical Exotic throws at 02:45 and 03:02 each produced a single projectile and simultaneous zero counts in both readers before recovery. The selected type switched to Giga each time.

## Isolated Slate replay

This developer-only fixture exercises the actual Slate handlers for [SLib #1](https://github.com/Scheigster/Palworld-SLib/issues/1). It sends no Windows input. It moves items and throws a sphere on a **disposable, backed-up solo copy**. Restore that copy and the mod state after quitting. The DLL stays outside Mods. No release script installs it.

Use the shared live driver and its visible read-only viewer. Configure the `full` alias, install the matching Sphere Pouch lab including the ThrowObject fix, and enable the observer above as `SUObserve` in `exotic` mode. Enable UEBridge for this replay. The driver requires Steam 1.1 build 27199634 on the inactive test desktop. Build with Visual Studio x64 using the exact reserved folder GUID. Use a new output file.

```powershell
./tools/Build-SlateInput.ps1 -TestWorld $guid -Output "$env:TEMP/slate.dll"
$python = "../../.venv-live/Scripts/python.exe"
& $python tools/live.py launch
& $python tools/live.py load full
& $python tools/slate_input.py "$env:TEMP/slate.dll" both
& $python tools/live.py quit
```

Check the fixture before replay. Use the English 2560 × 1440 default layout with the four utility slots and the pouch. Start with menus closed and a clear throwing direction. Use a steel pickaxe in weapon 0, weapon 1 available, GrapplingGun4 in tool 6, LaserMiningTool in tool 7 and Common slot 1 empty. The pointer positions are fixed. The script selects weapon 1 if weapon 0 is active and opens the inventory with the HUD listener. For the throw, bind SphereChange to A and ThrowObject to the middle mouse button, with no modifiers. Put one Exotic and the other five stacks including Giga inside the pouch, with no spheres in Common.

Choose `inventory`, `throw` or `both`. Inspect the log before restarting. A failed assertion invalidates the run. Quit and restore the fixture before retrying. Disable the observer and UEBridge when finished.

On December 18, both the ordinary lab and the diagnostic build passed the combined replay. A held drag kept the pouch visible. Two left clicks lifted and cancelled the grapple. Leaving the bag button restored QuickEquip without a request. Each right click sent one move. Dropping outside both slots cancelled the drag, and each completed leg sent one swap. Item identities returned to baseline. A selected Exotic remained at one throughout aiming. One observed projectile coincided with both readers at zero and the switch to Giga before recovery. See the physical solo results above for the separate player recording.

## Deferred operations and Sphere Pouch, December 18, 2026

Smart Utilities captures the party holder for ordinary callbacks and also the Palbox for swaps. A mount recall accepts the expected rider after dismount while checking the same controller, party, holder, actor and deployed Pal. SLib 1.9 schedules observations only. Smart Utilities retains the tool journal, activity checks, hand state and timeout logs.

On a backed-up solo clone with the matching Sphere Pouch lab, compare Smart Spheres counts to Common and the equipped child. A three-unit transfer produced 3 + 47 Giga and Smart Spheres reported 50. The same ticket could not be committed again. Returning the stack restored 0 + 50. Selecting Exotic exposed the last unit. The Blueprint event produced one projectile, both readers lost that unit, and Giga became current again after the throw and on reload. The physical run is documented above. See the [Sphere Pouch test record](https://github.com/Scheigster/Palworld-SpherePouch/blob/main/docs/SPHERE_POUCH_PROGRESS.md).

## In-game interfaces

Follow the [shared vanilla UI integration procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/VANILLA_UI.md). For Smart Spheres, compare a wild Pal and an Alpha Pal with several sphere types available and a sphere other than the recommended one equipped. Check the prompt under the former's HP bar and on the latter's boss bar. Move the crosshair away until the bar closes, aim at the target again, then switch between the two Pals. Check bar visibility, Pal identity, and recommendation together. Equip the suggestion. The mission check replaces the shortcut while the sphere and percentage stay in place. Cycle twice and check that the recommendation remains visible without forcing a switch back. Repeat with one sphere type, then with none.

### Smart Spheres capture rates, December 20, 2026

Steam 1.1 build 27199634, English, isolated secondary copy, 2560 × 1440 at 1920 × 1080 layout units, SLib 1.12 or later and Sphere Pouch. Compare the same wild Pal and the same player-owned capture prism with the local `WBP_CaptureReticle_C:GetAimingDisplayPercent` result. Keep the bonus state fixed. On the reserved copy only, vary HP and restore it in the same GameThread call. Verify the original HP after the probe.

- A level 4 Lifmunk and a basic Pal Sphere gave 64.2685%, 88.1166% and 93.7792% at full, half and one tenth HP. The mod displayed 64%, 88% and 94% in the formatting probe, then 64% after restoration. These are aiming percentages, not measured outcomes from repeated throws.
- `GetHP().Value` and `GetMaxHP_withBuff().Value` were both 695000 at full HP, while `GetMaxHP()` returned 695. Check that the fallback uses consistent units.
- The active enemy gauge showed the Mega Sphere and 86% (85.5502% native). Advancing the loadout selected Mega, replaced the A key with the green mission check, then advanced to Giga on the next change. The same row kept the Mega icon and 86% throughout.
- With the local loadout map, a level 4 Flambelle showed a Pal Sphere at 70%. Two further manual steps selected Mega then Giga. The same three HP samples returned 69.8733%, 95.8011% and 100% in the reticle and 70%, 96% and 100% in the mod. Turning away removed the target.
- Level 40 Alpha Needoll showed Exotic at 77% (77.0450% native) on the boss bar before and after the switch from Giga. On the full copy, a sphere without a loaded prism showed an approximate rate until its prism became available.

### Inventory coexistence, December 18, 2026

Steam Windows 1.1 build 27199634, English, isolated solo desktop. Both reserved copies were backed up. SmartUtilityTest with utilities evacuated supplied the vanilla equipment reference. SU Palbox Pleine supplied the populated reference and migrated view with the installed Sphere Pouch lab modules and a verified equipped pouch. Compare SLib 1.7 and Smart Utilities with the startup packaging fix against [SLib 1.8](https://github.com/Scheigster/Palworld-SLib/commit/4d15bb8b9f086000646e50084311730d3dc6003a) and the updated QuickEquip guard.

1. Open Inventory through the local input listener. Compare full screens and native-size details at 1920 × 1080 (Slate 1) and 2560 × 1440 (1.333). On the local `WBP_InventoryEquipment_C`, the head button sits in a SizeBox under `VerticalBox_Head`. The tools retained X 362 and Y 0, 134, 264 and 400 on `Canvas_EquipmentSlots`. Check the broken Multicutter and the fishing rod label. Local captures use the prefixes `vanilla`, `before` and `final` with the screen height.
2. Run the [preview consumer](https://github.com/Scheigster/Palworld-SLib/blob/4d15bb8b9f086000646e50084311730d3dc6003a/tools/inventory_demo.lua) in the separate UEBridge Lua state. Record only the selected keys. Poll after Smart Utilities attaches. Reverse the order by polling immediately when Quick Stack closes, before the deferred Smart Utilities refresh. Inspect `SLib.inventory.diagnostics(ctx)` and the sections at X -72 (scale 0.76). The compact column left the character, bag and weapons clear in both orders. See local `grid`, `reverse` and `returned` captures.
3. Trigger the UMG button delegates. The preview emitted reserve and sample1 through sample4 once each. Folding released Shield. Closing the preview restored the primary anchors on the next full poll. In the compact position, the native grapple button lifted slot 6 and cancelled on the second click. The six inventories matched across `grid18before` and `grid18after` (176 occupied slots).
4. Separately, lift the inactive pickaxe at index 0 and send two consecutive native click events to the Multicutter at index 7. Check both identities and the cleared cursor. Repeat in reverse. Each pair produced one assignment confirmation and one observed exchange. Native sort moved 113 Common positions across the test series with unchanged identities and totals. Quick Stack reduced the equipment canvas from 16 to 11 children, then restored 16. Selecting Party released the four tool anchors. Returning to Inventory restored them. Samples were taken 0.9 to 1.7 seconds after the actions.
5. Close the menu, return through the title and reload. The six inventories matched across `grid18before`, `grid18reloaded` and `grid18last`. Inspect the next inventory opening separately from save verification.

**Inventory crash after reload.** On the original 1.7 and 1.8 builds, the combined path intermittently crashed with a null read in Palworld (+0x4ccf781, +0x4cbdfc3, +0x4cb9cb0, +0x4cbb4cb). To reproduce on the populated copy, open Inventory, close it, reload through the title, wait nine seconds and reopen Inventory. Repeat in the same process. This also failed without resizing, Quick Stack, Party or the preview.

On this build, the caller passes the texture in RSI. At the fault, the saved RSI at RSP + 0x38 matched the `T_itemicon_Weapon_GrapplingGun` address recorded by a temporary `SetBrushFromTexture` hook in two runs. A separate trace inside SLib's `prime_icon` matched the same crash signature and texture address in a third run. The texture UObject was valid while its render resource was still null. [SLib now leaves icon loading to native Setup](https://github.com/Scheigster/Palworld-SLib/commit/3b4a57c2b368aa563716468ebc9a78e830f381ee).

**Retest with the fix.** Six consecutive reloads in one process passed. Three used 1440p → 1080p → 1440p, Quick Stack open and close, Party → Inventory and menu close. Two used the reduced path. The last repeated the combined path with the preview mounted and closed before Quick Stack. At 1.7 seconds after each reopen, tab 8 had 16 equipment canvas children and visible images with the expected grapple, Multicutter, axe and rod textures. Across the six inventories, the final save differed from the pre-diagnosis backup only in the Yakisoba count in FoodEquip[0] (15 to 14). All 176 occupied slots retained their identities. The offline pouch audit matched the equipped identity, child and six quantities.

This earlier run used UEBridge and UMG for all clicks and lifts. The later player recording covers physical clicks and drag-and-drop in solo play. The isolated desktop accepts no Windows input. Both configured worlds are solo.

### Stats and Passives views, December 17, 2026

On “SU Palbox Pleine” (Steam 1.1 build 27199634, English, 2,560 × 1,440, with PalboxSearchbar and PalBoxReorganized128x30), open the Ground slot at the base. The probe mounted the mod view in the player's Palbox with swaps disabled. It activated buttons through their UMG events.

- Compare the four `WBP_MainMenu_Pal_Skill_Passive` widgets in Starryon #556's details with its row. The picker badges matched the native names, order, and colors. On the first pages for Ground, Water, Air, and Glider, the probe verified 13, 5, 3, and 6 badges respectively. All had visibility 3 and the correct IDs. Check the long names “Stronghold Strategist” and “Remarkable Craftsmanship.”
- Filter for “Starryon,” sort by stamina, go to page 2, and switch between Passives and Stats and back. The 14 badges on the page kept their order. Searching for “Serenity” returned no Pals, even though #559 has that passive.
- Close from Passives and reopen the picker. The slot regained focus and the list opened on Stats. The French controls were checked with the game in English. Badge localization follows the game's language. Physical inputs and other resolutions still need verification.

### Picker on an occupied slot, December 17, 2026

On “SU Palbox Pleine” (Steam 27199634, English, 2,560 × 1,440, Slate scale 1.333, PalboxSearchbar active), the UEBridge probe mounted the mod view again in the active Palbox and simulated a left-click on the occupied Ground slot. Pressing enabled drag and drop. Releasing opened the picker with 19 candidates after the callback returned. A second click closed the picker and left the Palbox open.

When `OnDragDetected` fired between press and release, the picker stayed closed. The occupant's InstanceId stayed the same. The probe called the handlers without performing a drop or sending physical input. The Lua tests cover drops, clicks with and without Shift, and the locked slot.

### Role icons, December 16, 2026

On “SU Palbox Pleine” (Steam 27199634, English, 2,560 × 1,351), open the Palbox, then the Party tab, then return to the Palbox. In the vanilla details view, `Image_PartnerSkill` and `Image_PartnerSkill_Sq` are separate from the frames. Check the four image assets beneath the bars in Ground, Water, Air, Glider order. The `T_icon_skill_pal_017`, `019`, `018`, and `008` textures match the slot role, even for hybrid mounts.

After a full restart, both panels showed all four silhouettes without backgrounds or frames. UEBridge found the images at visibility 3 (no input interception), with visible ancestors. Reopening the Palbox created a new panel with all four images. The post-transition samples do not measure the interval between frames. The Lua tests cover selection and lock tints and the fallback to the localized label when a texture is missing.

### Locked slots and notifications, December 16, 2026

On the “SmartUtilityTest” copy (Steam 27199634, English, 2,560 × 1,351 window, application scale 1), inspect the sixth weapon slot in the inventory. In `WBP_PalInGameMenuItemSlotButton`, `CanvasPanelLineLock` contains a dark background and a centered `Line_Lock` at −45°, measuring 108 × 1.5 for a square of side 76. Both tints have an alpha of 0.3. The panel opacity is 1 on the locked slot and 0 on the adjacent unlocked slot.

The copy has seven wins and its extra slots have been evacuated. The probe mounted the mod view on the player's screens and fed zero to four wins into `view.rows` without changing player data. After restarting without the merchant pack, the Palbox and Party tab showed four, three, two, one, and zero diagonals, respectively. Each 72 × 1.5 line follows the portrait diameter, ignores input, and is attached to the view panel. At each threshold change, the probe read ancestor visibility in the same GameThread call. The old panel was detached and the new one was visible. This check does not measure the interval between frames. The Lua tests cover clicks, returning a Pal from a relocked slot, and tool slots with zero wins.

After restarting again without DarnToasts, the probe ran the `notify` function in `main.lua` with the SLib HUD. Outside debug mode, `ko` stayed silent and `confirm_shrink` showed the shortcut. In debug mode, `ko` displayed `[SmartUtilities] Pal knocked out`. No evacuation was started.

### HUD after switching worlds, December 16, 2026

Launch `secondary` with no mount, then run `switch full` without quitting the game. In “SmartUtilityTest,” wait for the vanilla selector on its own. In “SU Palbox Pleine,” check the Starryon and Frostallion textures in the local player's visible gauge. Repeat with `switch secondary` followed by `switch full`. The Lua test also covers leaving a world with only the glider assigned.

Before the fix, in two attempts, the second world contained all three mounts but the visible gauge showed no portraits. Three `WBP_Ingame_PalHPGauge_C` instances coexisted. The player's first gauge had a valid parent and local visibility 4, but `IsVisible()` returned false. Compare the addresses of the chosen and visible gauges. Inspect children only in the visible gauge. A probe that traversed every instance coincided with a UE4SS access violation.

After the fix, both arrivals in `full` showed both portraits on the visible gauge, with three and then five instances in memory. Returning to `secondary` hid both portraits.

At 2,560 × 1,440, set Ground to zero HP on the copy and summon Air. In the party menu and then the Palbox, check Ground's red-tinted portrait with no ring and empty HP bar, and Air's cyan ring. After recalling Air, check Ground's red HUD background and restore its HP. No disappearance was observed during 90 samples on summon and 90 on recall, requested every 16 ms.

### HUD column, December 16, 2026

On “SU Palbox Pleine,” at 2,560 × 1,440 in French, compare a combat Pal and the Ground mount at zero HP. Both portraits use the native red `Image_PalDying` background. The two mounts occupy a 92-local-unit column, with one key for Ground and two for Air. Frostallion's Alpha icon is hidden in the utility HUD and visible in the Palbox and party menu alongside favorite locks. After summoning, one portrait remains visible with its cyan ring. No disappearance was observed across 90 samples on mounting and 90 on dismounting, spaced at least 16 ms apart. At 1,920 × 1,080, also check that Water replaces Ground while swimming.

### Persistent HUD and double tap, December 16, 2026

On the “SU Palbox Pleine” copy in French at 2,560 × 1,440, check the portraits to the right of the combat selector while away from tool targets. The UEBridge probe ran the Smart Mount logic with one call or two calls 80 ms apart. The Lua tests cover key events, including a second press started before the 300 ms window expired and released afterward, with the grapple disabled. No Windows keyboard events were sent.

| Player state | Single tap | Double tap |
| --- | --- | --- |
| On foot on the ground | Ground (5) | Air (7) |
| Falling above water | Ground (5) | Air (7) |
| Swimming | Water (6) | Air (7) |
| On the ground with Ground knocked out | Rejected, red portrait | Air (7) |

For Ground and Air, track the native parent, its added child, the summoned slot, and mount state while mounting and dismounting. After the fix, the portrait stayed visible across 90 samples per transition, requested every 16 ms over about 2.6 seconds of game time. After dismounting, check that the cyan portrait stays until recall, then that both choices return. In the party menu and Palbox, simultaneously check Ground at zero HP with no text on the bar and Air summoned. Restore HP on the copy.

At 1,920 × 1,080, the second test confirmed both portraits while on foot, mounting Air while Ground was knocked out, and the same indicators in the party menu and Palbox. After returning to 2,560 × 1,440, all nine slots were present, Ground was healed, and no mount was summoned.

### Mounts and feeding, December 16, 2026 (before the persistent HUD)

“SU Palbox Pleine” copy, Steam 1.1 build 27199634, French. Close all menus. Record the nine InstanceIds and feed bag quantities (FoodEquip container). On the copy only, lower the fullness of one stowed utility Pal with `SetFullStomach`, then wait for native feeding before moving on to the next. Do not trigger a feeding action. Smart Pal Feeding was active during the test.

| Slot | Fullness before feeding | Fullness after feeding | Yakisoba remaining |
| --- | ---: | ---: | ---: |
| Ground | 12 | 333 | 24 |
| Water | 10 | 200 | 23 |
| Air | 10 | 331 | 22 |
| Glider | 10 | 150 | 21 |

The bag initially contained 25 yakisoba and one stew. At each step, a single portion disappeared and the other eight fullness values stayed the same. The stew stayed in the bag. Frostallion's fullness also dropped while it was summoned.

For the recall test, set Starryon's HP to zero on the copy and check `IsDead()`. Injure Frostallion slightly to make the fill in its HP bar visible. Summon it, mount, and dismount without recalling it. Check the selected combat portrait, the utility portrait, and its key prompt. Open Pals in Party and then the base Palbox. Check the bars, red and cyan rings, and Alpha and favorite badges, then close the menus. Trigger the Smart Mount branch away from tool targets and check that the portrait disappears and the selected Pal stays the same. Restore both Pals' HP on the copy.

The test covered the local HUD and both menus at 1,920 × 1,080 (scale 1) and 1,600 × 900 (0.833). The probe recorded mount state, summoned slot, and portrait presence in the native gauge canvas. The portrait returned at the first sample after dismounting (16 to 24 ms of game time across two tests) and disappeared at the first sample after recall (17 to 42 ms). These times bound the observations. The probe called the mod's Smart Mount function via UEBridge. The Lua tests cover pressing and releasing Alt. No Windows keyboard events were sent.

An engine crash while switching from inventory to party after changing resolution did not recur after restarting, across four openings of the party menu and two of the Palbox at 1,600 × 900. The cause is unknown.

### Pal picker, December 17, 2026

On “SU Palbox Pleine” (Steam 1.1 build 27199634, English, 2,560 × 1,440), open the manager at the base. The probe mounted the mod view in the active Palbox canvas with assignments disabled. PalboxSearchbar and PalBoxReorganized128x30 were active.

- All four roles kept the same vertical center. The 420-unit panel starts at 330 in the 1,080-unit-high viewport, even with the extra 49 units for the button that switches base Pals. The picker overlays part of the base list until it closes.
- Click headings via UMG. Reversing the stamina sort changed the first result from Starryon (230) to Pyrin Noct (100). Sorting by name put Chillet first. Sorting by speed from page 2 returned to page 1. The “Starryon” search persisted when the sort changed.
- Focus the search field, enter and clear the filter with `SetText`. The actions registered on `WBP_PalStorageMenu` dropped from five to two, then returned to five after focus moved or the picker closed. The Ground slot regained focus. Reopening restored the default sort. The probe sends no physical keystrokes, including Backspace.

### Prompts, Palbox, and inventory, December 16, 2026

Test on “SU Palbox Pleine” (Steam 1.1 build 27199634, French, 2560 × 1440, Slate scale 1.333). PalboxSearchbar and PalBoxReorganized128x30 were active. The game was fully restarted after each rendering change. Captures are stored outside the repository.

- **Prompts.** Aim at a deposit near a stone you can pick up. Confirm that the stone owns the interaction. The Multicutter's passive `WBP_Ingame_Interact` row should then stay in the local HUD canvas. Back up just past 5 m without losing the target. “Approche-toi” and “Pierre” occupied two 48-unit rows without overlap. Open and close the inventory, then turn the camera to 175° and back to 0°. Over 33 samples in 1.020 s, the parent stayed visible during rotation. The row disappeared and reappeared at the first sample after each turn, 19 ms and 25 ms later, respectively. These are observation bounds in game time. No deposit with its own interaction was found. Attachment to `IndicatorVerticalBox` was simulated by passing the active chest's identity to the view. Pickaxe, axe, and fishing rod variants were also injected into the view.
- **Picker.** Open the manager from the base Palbox, then open the Ground picker. With 19 choices, clicking the arrow through UMG opened the second page. The “Starryon” filter returned to page 1 and kept focus. A search with no results, closing, and reopening were verified. The Ground slot button regained focus after each of the two closures. The `WBP_Menu_btn` and `WBP_Common_NumArrow` decorations are passive. Clicks use SLib's deferred buttons.
- **Utility slots.** On the actual menu, the probe forced the missing saddle, recovery, hover, and both drop outcomes. Check the `FocusedFrame` disc behind the portrait, the lock, and that both the header prompt and the warning under the slots are readable at the same time. No Pals were swapped during this test.
- **Inventory.** Capture the four native slots. In the probe view only, hide those four sections and simulate unavailable tool buttons. All four fallback sections reused `Canvas_EquipmentSlots`. Check focus on the pickaxe and the repair icon on the Multicutter at 0/850. The probe requested focus on the UMG button. Physical drag-and-drop gestures and other resolutions still need in-game testing.

## SmartUtilities scenarios

Run from the root of `Palworld-SmartUtilities` with the shared `Palworld-Mods` virtual environment. `tools/live.py` resolves `PALWORLD_MODS_ROOT` or the workspace root (`../..` under `MyMods`, or `../Palworld-Mods` for sibling clones) and reads `Palworld-Mods/live.local.toml` unless overridden locally. The commands start in the world under test and return there on success. Use `--label` to name the archive.

```powershell
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py run party-autosave
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py run party-reload --label party-check
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py run world-isolation --other secondary
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py replay party-check
```

| Scenario | Expected evidence |
| --- | --- |
| `party-autosave` | All nine InstanceIds stay in order during the party menu autosave and after closing the menu. |
| `party-reload` | Same check, followed by comparison with the exit save, the reloaded party, and a fresh autosave. |
| `world-isolation` | The two copies have distinct inventories. Each matches its exit save, and the first inventory is restored on return. |

## Standalone party autosave probe (`tools/live_autosave.py`)

Prepare a dedicated solo copy with five combat Pals and all four utility slots assigned. Run the command with the world loaded, menus closed, and the game in the background.

```powershell
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live_autosave.py `
  --copy $testWorldFolder `
  --ue4ss $ue4ssRoot `
  --game-dir $palworldInstall `
  --game-pid (Get-Process Palworld-Win64-Shipping).Id `
  --oodle $oodleDll `
  --artifacts $newReportDirectory
```

The driver checks the player, world, and all nine IDs before opening the inventory through its native action and selecting the Party tab. The CLI requires two files to be rewritten after observing the open menu, then copies and decodes the autosave and closes the menu. The test passes if all nine IDs stay in their slots in both the save and the in-memory party. A menu interruption, a change of world or container, or a different save stops the test.

## Historical observations and validation

### Utility Pal work, December 16, 2026

On Palworld Steam Windows 1.1 (27199634), load the “SU Palbox Pleine” copy near the refrigerator. Check for `Native combat filters ready` and confirm that the new option under **Gameplay** is enabled on a profile without a `block_utility_work` key. Summon without mounting. At each sample, check `GetSpawnedOtomoID()`, the slot actor, its `CharacterParameterComponent:GetWork()`, `IsAssignedFixed()`, and its controller's action via `ActionsComp:GetCurrentAction_BP()`.

The [work probe](../tools/check_utility_work.lua) fails if a job is reserved, even when the Pal is still playing its follow animation. On the copy verified by the driver, use `Driver.call` to run `return assert(loadfile(path))(ctx, 6)` with the absolute probe path and the current `SLib.context`. With a five-Pal combat party, use index 6 for Water and 7 for Air. Repeat the read for at least 15 seconds to cover wake-up.

1. Frostallion in slot 8 kept following (`BP_AIAction_OtomoFollow_C`) without taking work. When the setting was disabled in game, the same actor joined the refrigerator in six seconds (`BP_AIAction_Worker_Working_C`, `PalWorkOnlyJoin`). After re-enabling it, Frostallion released the workstation and resumed following without being recalled.
2. At the same refrigerator, call `SetOtomoWorkActionFixedAssign` on the Pal's AI root. With blocking enabled, there was no assignment. With blocking disabled, `IsAssignedFixed()` returned true. Re-enabling the setting cleared the assignment and restored following. Mounting and recalling were also checked with blocking enabled.
3. Anubis in slot 1 took a production job (`PalWorkProgress`) even with utility Pal work blocked.
4. The water mount in slot 7 (`FairyDragon_Water`) could reserve a plantation while following the player. With the reservation filter enabled, none of the 14 samples after summoning showed a job. After disabling it, the Pal joined a plantation and worked there.
5. With blocking enabled, a direct order at the logging site (`BP_BuildObject_StationDeforest2_C`) left the water mount unassigned. With blocking disabled, the same Pal entered `BP_AIAction_Worker_Working_C` with a fixed assignment. After re-enabling blocking, the next two reads confirmed that it had released the workstation.

These tests cover solo play at a base. Cutting a tree while exploring, gathering in the wild, cooking, and playing with a second player need separate verification.

### Direct tool selection, December 17, 2026

On the solo “SU Palbox Pleine” copy (Palworld 1.1 Steam 27199634, English, 2,560 × 1,440), record all ten IDs in `WeaponLoadout`, the selected index, and the equipped item. The selector starts with six entries in `spawnedWeaponsArray`. Selecting slot 9 at this stage yields the correct index and a placeholder actor. After expansion to ten entries, `OnUpdateWeaponLoadoutSlot` prepares the target slot's actor. Wait for its index and DynamicId to be confirmed before selecting the slot. Then check the identity of the equipped item.

- With a full loadout, select the grapple, Multicutter, rod, and axe in sequence, then stow the axe. Check the return to the original item and all ten slots after each action. Scrolling in either native direction from the axe brought the selection back into the unlocked range.
- With an empty loadout, select an empty native slot, trigger the contextual cutting command, and try each shortcut through its Lua action. The Multicutter takes priority for cutting. Stowing each tool restored empty hands. After the items were put back, the save comparison found zero inventory changes across 182 occupied slots.
- Save with the axe equipped, reload, and then fully restart. Check that the actor is recreated and matches the same item instance.
- In the player's `WBP_Ingame_WeaponChange_C`, check the children of `VerticalBox_List` and the focus of `CachedSelectedWeaponListWidget`. The list keeps its five rows or the empty-hands row. One additional native row gains focus and disappears when the tool is stowed.

The driver calls Lua actions on the GameThread. Physical inputs, gathering, firing the grapple, fishing, and co-op still need to be validated with this selection method.

### Multicutter and catalog, December 15, 2026

Observed on Palworld 1.1 Steam, build 27199634, using the “SU Palbox Pleine” copy. UEBridge read the loaded tables. Mesh references and English strings were cross-checked against the game package.

- `DT_ItemDataTable` contains one `LaserMiningTool`. Its texture is `T_itemicon_Weapon_LaserMiningTool`. Playable grapples range from `GrapplingGun` to `GrapplingGun5`. The six rods combine `FishingRod_01`, `02`, or `03` with suffix `_1` or `_2`. The Old, Good, Super, Legendary, and Test entries are unplayable.
- `BP_MapObject_DamagableRock0018_C` references `Chromium`. Classes 0020, 0021, and 0022 reference `SM_SkyIslandOre`, `SM_WorldTreeRock`, and `SM_MagmaRock` respectively. `BP_MapObject_DamagableWood0001_C` references `Wood_Ancient` and `SM_pal_b09_Hickory_Pignut_Undergrowth`. Class-based rules cover these actors. Both Jungle Pines in biome b09 have `Unbreak` foliage types.
- Solmora and Solmora Lux use `KingSunfish` and `KingSunfish_Thunder`, with their respective `SkillUnlock_` saddles. Both have 1,300 fast swim speed and 220 stamina. The Pal and passive tables retain the speed and stamina records for ground (1,900 and 400), water (3,000 and 410), and flying mounts (3,300 and 350). Among the seven Tier4 glider Blueprints, Eagle remains the fastest at 1,700.
- The ten playable spheres retain their order. Cross-referencing Blueprint `CaptureSphereType` with `PalGameSetting.CaptureSphereLevelMap` yields 7, 14, 20, 27, 33, 38, 44, 50, 58, and 64. Hyper has type 5 and Ultra type 4. `PalSphere_Ancient_1` maps to Astrale / Sol, and `PalSphere_Ancient_2` to Antique / Ancient.

The Multicutter tested had 0/850 durability. Lua actions on the GameThread verified slot selection and swaps with the bag, reloading with the tool in slots 7 and 8, equipping from both slots near an oak and an ore deposit, and restoring the Multicutter after canceling the grapple from slot 8. The French label at size 14 measures 171 Slate units. Captures show the entire prompt and its disappearance when the tool is equipped.

Evacuating tools returned the Multicutter to the bag and shrank the loadout to six slots. After the tools were put back and the game autosaved, their IDs matched the initial capture. Only the yakisoba count dropped by one. Hook test doubles cover mouse and keyboard gestures. The driver sends no Windows input.

### Scenario timings, December 15, 2026

Starting from “SU Palbox Pleine,” three `wait-save` commands interleaved with two `switch` commands through “SmartUtilityTest,” then a before-and-after `diff`, took a combined 140.37 s in the CLI. The `world-isolation --other secondary` run took 80.99 s and its first replay took 0.50 s. Both runs recovered the original 203 occupied slots. The manual sequence waits for three autosaves. The scenario also uses both exit saves. Timing depends on the save cycle.

The Codex log for the six successful calls shows 809 uncached input tokens and 362 generated tokens, versus 611 and 119 for the combined call. These figures cover the turns issuing commands with the same launcher and exclude setup, diagnosis of interrupted tests, and replay. Each turn's context affects caching.

In-game checks covered both party scenarios and inventory isolation.

### Transition timings, December 15, 2026

On Palworld 1.0.5, title-screen buttons became enabled 2.28 s before the loading screen disappeared during a restart. Starting a game during that transition left the game stuck at the title screen. The driver waits for `WBP_LoadingScreen_C` and `WBP_LoadingScreen_Transition_C` to become invisible before continuing.

Starting from “SU Palbox Pleine,” two runs of `switch secondary full` through “SmartUtilityTest” took 39.75 s and 40.61 s in the CLI, with 71 and 73 internal Lua calls. Each report confirms two exit saves and both expected worlds with menus closed. Restarting through Steam and loading the first copy took 45.38 s, including putting the window back in the background. Reloading through the title screen took 21.11 s, and returning to the title screen alone took 4.64 s.

The second standalone command used one tool call and 112 generated tokens in the Codex log. Including the next turn, which read the compact result and requested the report, the two turns totaled 358 uncached input tokens and 133 generated tokens. The historical measurement of 113 s, 11 calls, 6,043 uncached input tokens, and 1,293 generated tokens also included checks and parallel searches. The comparison measures the practical cost of both workflows, with factors beyond the CLI itself.

### In-game validation, December 14, 2026

On “SU Palbox Pleine,” the driver opened the party menu at 21:16:38 with Palworld in the background. The 21:17:01 autosave contained the same nine InstanceIds in the same slots as the reference save. The driver closed the menu at 21:17:02 and found the same party in memory.

A follow-up reload through the title screen via UEBridge wrote a new save at 21:23:44, which the game then loaded. All nine InstanceIds occupied the same slots in the menu autosave, exit save, reloaded party, and 21:27:20 autosave. Indices 5 through 8 matched the four assignments in `state_store.json`, in ground mount, water mount, flying mount, and glider order. None of these Pals appeared among the 3,840 Pals in the Palbox.

After reloading, `WBP_PalStatus_C.displayHandles` contained only the five combat Pals, in party order. UMG reported five visible rows and a hidden sixth row in `PalPanels`. All nine IDs stayed in place while the menu was open and after it closed. In the 21:29:50 autosave, the party, Palbox, bag, and equipment loadout matched the reference taken before returning to the title screen.

## Controller and keyboard palette

### Utility slots and picker, December 20, 2026

Steam 27199634, English, 2560 × 1440, SLib 1.12, isolated secondary copy with synthetic Slate input. PalBoxReorganized128x30, PalboxSearchbar and Sphere Pouch were installed. Start with the controller active and the first combat Pal focused. The first direction can switch devices without navigating.

1. In the base Palbox, go down past both presets. Previously the last preset wrapped to the first Pal. Check all four utility slots horizontally and go up to the batch preset. X opens details. Y moves a Pal to storage and leaves focus on the empty slot.
2. Press A to open Ground. Previously the picker had no focused row and Back closed the Palbox. Check the first row and its live preview, move down, then right and confirm the page arrow. Check the first row of page two. Go left and confirm to return. Go up from the first row to the sort buttons, then up again to the view tabs. Switch to Passives. RB must leave the underlying box alone. Close with B, Escape or the cross and check the originating slot. Repeat on Water.
3. Assign a different Ground Pal. Check the two changed positions and focus on Ground. In Party, open the second combat Pal with A and return with B. Go down past the fifth Pal to Glider. For Glider, Air, Water and Ground, press A then B. Check that the focus brackets and model return to the same utility Pal. Press A again to reopen it, then navigate back to a combat Pal and repeat.
4. In Inventory, move right from the first bag item to the grapple. Check the same Remove guide as on native equipment. Previously Y did nothing here and Equip from the bag put the grapple into a weapon slot. Use Y on the grapple, then on its bag slot. Compare item identities in all ten loadout slots.

These paths passed. The driver focused the bag button directly before sending Equip. All 648 occupied Party and Palbox positions and all nine equipped item IDs matched after saving and reloading. The session also confirmed Ground and Air summon and recall, weapon palette selection and the LT + Y toggle away from native prompts. The base upgrade interaction took priority at the Palbox. The portable layout was covered offline. Physical controllers and Steam Input remain unverified.

In the Party retest, B originally returned from both Glider and Ground to the second combat Pal. After the fix, the focused button and preview handle matched the original utility Pal for all four roles. Reopening Ground and Air and returning from the second and fifth combat Pals also passed. All nine saved Party IDs remained in order after exit.

Use the reserved Testings copy on the isolated desktop. Build the Slate helper with `./tools/Build-SlateInput.ps1 -TestWorld $testingsGuid -Output $dll` for a fresh path outside the mod. Use its exported button events through the shared driver with default bindings. Record the actual controller state and native panel activation before sending directions. A first synthetic Y after loading has occasionally failed to open the panel, including before integration.

- Toggle sprint on the controller. Hold LS for 350 ms to summon or recall Ground or Water. With hold-to-sprint, tap LS for at most 180 ms instead. The single tap waits 300 ms for a possible second press. For Air, try two clicks of up to 300 ms each with a gap of at most 300 ms. Test a 210 ms click followed by an 80 ms click, then reverse them. A lone 210 ms click must not summon a mount in either sprint mode. Compare frame time on the player controller with the injected times.
- Start with a weapon and tap Y at an axe prompt. Alternate between ore and a tree several times, tapping Y once at each new prompt. Trace `SetDisableChangeWeaponFlag` for `SmartUtilitiesGamepad`, weapon changes and the selected index. Check that the flag is set on press and cleared on release. Expect axe → pickaxe (8 → 7) and pickaxe → axe (7 → 8) without an intermediate weapon. Check the held item and index again after one second. Compare the same transitions with Left Alt.
- Move off the target, switch resources or aim at another tree instance between Y-down and Y-up. Check that the flag clears and no stale or replacement tool is drawn. Tap again at a fresh prompt. Try two quick taps on the same target and check that the second does not reserve Y once the right tool is equipped.
- Draw the pickaxe with Left Alt. While the keyboard preview is still visible, aim at a tree and tap Y. Check that the axe stays equipped. Repeat without changing targets and check that Y returns to a weapon. The preview shares the native panel with the palette.
- With no prompt, tap Y and check native weapon cycling without a change-weapon lock. Repeat when the required slot is empty, the held tool already fits, and a held multicutter covers either resource. Check that the multicutter is never replaced by a dedicated tool. Native interactions can still take priority.
- On foot, hold Y until the weapon palette appears. Check the right direction on the focused row. Press right to browse equipped tools, then use down and up to loop through them. Check the left direction on the highlighted tool. Keep the palette open for over two seconds. Check that the selected sphere and weapon stay unchanged and the build menu stays closed.
- Press left to cancel and browse weapons again. Reopen tools, highlight a different tool and release Y to equip it. Empty tool slots are skipped.
- With a tool in hand and a different tool suggested, hold Y to open the tools directly on the held item. Left stows the tool and returns to the weapons alone. Release Y and check that the original suggestion does not override the manual choice. With distinct adjacent Pals, compare the selected party index, the center portrait's `TargetSlot` and the visible party gauge's `Text_PalName` before and after each direction. Check again after the animation and verify normal cycling after releasing Y.
- With default controls, use Alt + 1, 2 and 3 to call or recall Ground, Water and Air. Verify that Alt + 4 and Alt + V no longer select tools. Check a customized binding again after restarting.
- With an empty grapple slot and another tool equipped, hold Alt. Check the lower-right palette, the unchanged weapon and the native timeout. Release Alt and check that no mount is called.
- Hold Alt to aim the grapple. Scroll down to cancel aim and equip the pickaxe, then up to equip the grapple without aiming. Verify the highlighted tool, release Alt and check that the wheel returns to weapons. Repeat before the hold threshold and with empty tool slots.
- With quick grapple disabled, aim and tap Y to establish the native cycle. Enable quick grapple. Check Switch weapon and Grapple (Hold) together during LT. Tap Y and verify the same cycle with aim preserved. Hold Y for the configured delay and check Previous weapon. Tap Y to restore the previous item exactly once. Without a grapple, check that LT and Y are left to the game.
- On foot, hold LT then hold Y, press both together, then try Y first. Keep LT held and release Y. Check that the grapple is in hand and aiming. Release LT to cancel, or press RT to fire. Check the original weapon again after the pull. Verify LT alone still aims the weapon.
- Hold Y until the weapon palette opens, then hold LT. The grapple should equip even if the palette was already visible. Release Y to close the palette while keeping LT held.
- With a rod equipped, aim at a clear wall. Check that LT shows bait, then hold, tap and hold Y without releasing LT. Confirm the selected indices 9, 6, 9, 6 and aim at each step. Release LT to restore the rod. Repeat and fire RT at a reachable wall. Verify active grappling and restoration. Leave active fishing and catch battles alone.
- Face the same oak with an ordinary weapon. Change input using V and a short L3 with toggle sprint. Check the same interaction row and party gauge before and after each switch. Repeat on a mounted Pal and with hold-to-sprint enabled.

### Contextual Y and Slate, December 21, 2026

Steam 27405241, SLib 1.12, UEBridge 1.2.0, isolated desktop. The original Testings save contained an orphaned Sphere Pouch. The run used a disposable copy with that item excluded and Sphere Pouch disabled. The original save and journals were restored after exit.

Six consecutive axe and pickaxe transitions at 48 and 90 ms produced one weapon change each. The controller flag went on and off once per tap. The selected index and held item still matched after one second. Changing from ore to a tree during the press cancelled the pending selection. A rapid second tap returned to a weapon. Empty slots, a held multicutter, manual stow, LT aim, grapple restoration and switching pages passed. Y also worked during the keyboard preview after the fix.

Slate accepted the reserved GUID and rejected a different one. Keyboard, controller buttons, analog movement, mouse movement and right-click aim were exercised. The six inventories matched across both reloads, first with 106 occupied slots and then with 107 after adding the test multicutter. All nine party IDs retained their positions. Physical controllers and Steam Input remain unverified.

### Tool selection verification, December 20, 2026

Steam 27199634, English, 2560 × 1440, isolated secondary copy with synthetic Slate input. With the controller grapple override disabled, a short Y press during LT changed the multicutter to the assault rifle with aim still active. Holding Y opened the native list. With the override enabled, the same tap switched weapons. Holding Y drew the grapple. A tap returned to the rifle once and another tap advanced to the next weapon. The rod sequence also retained aim until LT was released.

Alt + 2 previously displayed five weapon rows. After the change, the four tool rows were visible with the pickaxe focused at the first check about 150 ms after release. The native panel and rows had closed by the check after 2.3 seconds. Down during quick aim selected the pickaxe and stopped aiming. Up reselected the grapple without aiming. Scrolling after releasing Alt returned to a native weapon. Releasing V while keeping Alt down also allowed immediate scrolling from pickaxe to axe. Physical controllers and Steam Input remain unverified.

### Transient party changes during palette navigation

1. On the isolated secondary copy, trace the local holder's `IncrementSelectOtomoID` and `DecrementSelectOtomoID` before and after each call. Also trace `On Update Otomo Index` on the player's visible `WBP_Ingame_PalHPGauge_C`. Record the holder ID, cached selection index, name and timestamp at each event.
2. Hold Y and alternate right and left four times. Check that the palettes alternate, every sample retains the initial slot and name, and no status update occurs. Release Y. Right should now select the next Pal and trigger a status update. Repeat on that Pal and use left to return.
3. Inject Y and right in one frame. Check that the Pal stays selected even before the palette appears. Also equip the pickaxe through the tools page and repeat the navigation starting with it equipped.

### December 20, 2026 verification

Steam 27199634, English, 2560 × 1440, isolated secondary copy with synthetic Slate input. Before integration, LT showed the bait picker and set IsAiming while IsFishing and IsCatchBattle stayed false. Y reached the controller but the fishing guard rejected the grapple. Starting rod aim again before Y-up could also swallow that release. Verified repeated toggles, cancellation and RT traction against a wall with return to the rod.

The projected WBP_Ingame_Interact row stayed on the same canvas and the party gauge retained its identity during gamepad, keyboard and gamepad input at an oak. The row and button panel stayed visible for 40 GameThread samples spaced 8–25 ms apart. The native icon matched the first keyboard sample and followed the return to controller by one sample (13 ms). On Ground, the same mount stayed possessed through both switches. Verified Ground and Air summon and recall, both sprint settings, contextual axe, separate pages, keyboard wheel, both key release orders and Escape. Four horizontal inputs including a same-frame Y and right produced no status updates, followed by two normal updates after release. Physical controllers and Steam Input remain unverified.
