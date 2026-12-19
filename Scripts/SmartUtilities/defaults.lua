local options = require("SmartUtilities.settings").defaults

return {
    language = options.language, -- auto, fr, en
    progression = options.progression, -- milestones, free
    debug_unlock_all = false,
    base_party_size = 5,
    allow_hybrid_mounts = options.allow_hybrid_mounts,
    require_saddle = options.require_saddle,
    auto_mount = options.auto_mount,
    context_tools = options.context_tools,
    smart_spheres = options.smart_spheres,
    sphere_target_rate = options.sphere_target_rate,
    sphere_min_rate = options.sphere_min_rate,
    block_in_arena = options.block_in_arena,
    block_utility_mount_attacks = options.block_utility_mount_attacks,
    force_utility_peaceful_order = options.force_utility_peaceful_order,
    block_utility_work = options.block_utility_work,
    exclude_utility_bonuses = options.exclude_utility_bonuses,
    double_tap_ms = options.double_tap_ms,
    grapple_hold_ms = options.grapple_hold_ms,
    toast_duration_frames = 300,
    tool_keys = { grapple = "One", pickaxe = "Two", axe = "Three", rod = "Four" },
    master_key = options.master_key,
    hotkeys = {},
    -- Exact CharacterID takes precedence over the base species.
    -- Example: MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }
    species = {},
    debug = false,
    utility_pals = options.utility_pals,
    utility_tools = options.utility_tools,
    mode_sphere = options.mode_sphere,
    key_sphere = options.key_sphere,
}
