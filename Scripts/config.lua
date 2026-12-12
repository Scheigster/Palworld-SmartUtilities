-- User configuration for PalworldUtilitySlots (PoC - Palworld 1.0.5 / UE4SS v4.0.0)
-- Hotkeys are chosen to avoid colliding with BaseMonitor (F8, X) and PalDumper (F9).

return {
    -- Hotkeys (UE4SS Key names + optional ModifierKey names: "SHIFT", "CONTROL", "ALT")
    -- Uses Numpad 0..4 to avoid colliding with BaseMonitor (F8, X), PalDumper (F9),
    -- ConsoleEnablerMod (F10), FOVControl (Num5/Num6), and UE4SS Keybinds (Ctrl+Num5..9).
    probe_hotkey = "NUM_ONE",
    probe_modifiers = {},

    expand_hotkey = "NUM_TWO",
    expand_modifiers = {},

    summon_mount_hotkey = "NUM_THREE",
    summon_mount_modifiers = {},

    summon_passive_hotkey = "NUM_FOUR",
    summon_passive_modifiers = {},

    shrink_hotkey = "NUM_ZERO",
    shrink_modifiers = {},

    -- Vanilla combat party size (indices 0..4) and PoC utility slots added at indices 5..6
    base_party_size = 5,
    poc_extra_slots = 2,

    -- Optional PoC species overrides (internal Palworld CharacterID, e.g. "JetDragon", "Eagle", "Yeti", "PinkCat")
    -- Leave nil to auto-pick the best mount and Galeclaw (glider) candidate from the Palbox.
    preferred_mount_species = nil,
    preferred_passive_species = nil,

    -- Set true to pick a carry-weight Pal (Cattiva, Lunaris, Kingpaca, Broncherry, Wumpo) for slot 6
    -- instead of Galeclaw, to measure PalPlayerInventoryData:GetMaxItemWeight() / PassiveBuffedMaxWeight.
    poc_prefer_carry_weight = false,

    -- Set true to pick a collar/necklace follower (Daedream, Dazzi, Flopie) for slot 6
    -- to verify whether autonomous followers spawn from slots >= 5.
    poc_prefer_follower = false,

    -- Behavior options during PoC testing
    restore_combat_slot = true,
    poc_try_auto_mount = true,
    lock_combat_cycle = true,

    -- Apply base_party_size + poc_extra_slots to PalGameSetting.OtomoSlotNum at startup
    -- (before world load) to test whether .sav reloads slots >= 5 intact.
    -- Set false before testing Safe-Shrink -> reload without mod.
    poc_apply_otomo_size_on_startup = true,

    -- HUD notification duration in frames (~240 frames = 4s at 60fps)
    toast_duration_frames = 300,

    -- Report file name written inside the mod folder
    report_filename = "poc_report.log",

    -- Extra diagnostic logging to UE4SS.log
    debug = true,
}
