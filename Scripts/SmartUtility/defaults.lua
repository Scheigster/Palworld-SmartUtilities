local options = require("SmartUtility.settings").defaults

return {
    language = "auto", -- auto, fr, en
    progression = "auto", -- auto, milestones, palschema, free
    debug_unlock_all = false,
    base_party_size = 5,
    allow_hybrid_mounts = true,
    require_saddle = true,
    auto_mount = true,
    context_tools = true,
    block_in_arena = true,
    block_utility_mount_attacks = options.block_utility_mount_attacks,
    force_utility_peaceful_order = options.force_utility_peaceful_order,
    exclude_utility_bonuses = options.exclude_utility_bonuses,
    double_tap_ms = 300,
    grapple_hold_ms = 350,
    toast_duration_frames = 300,
    tool_keys = { grapple = "One", pickaxe = "Two", axe = "Three", rod = "Four" },
    master_key = "LEFT_ALT",
    hotkeys = {},
    -- Exact CharacterID takes precedence over the base species.
    -- Example: MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }
    species = {},
    debug = false,
}
