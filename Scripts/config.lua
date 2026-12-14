-- DarnMenu imports gameplay settings once into Mods/shared/SmartUtility_user.lua.
-- Technical settings (party size, species, fallback HUD duration, debug) stay here.
local config = require("SmartUtility.defaults")

-- config.language = "auto"       -- auto, fr, en
-- config.progression = "auto"    -- auto, milestones, palschema, free
-- config.debug_unlock_all = false
-- config.base_party_size = 5
-- config.allow_hybrid_mounts = true
-- config.require_saddle = true
-- config.auto_mount = true
-- config.context_tools = false   -- Disable the world prompt and master-key tool selection.
-- config.smart_spheres = true    -- Show a 3D sphere prompt on aimed wild Pals.
-- config.sphere_target_rate = 65 -- Target capture rate (%) for the suggested sphere.
-- config.sphere_min_rate = 15    -- Minimum rate (%) before suggesting a sphere.
-- config.block_in_arena = true
-- config.block_utility_mount_attacks = true
-- config.force_utility_peaceful_order = true
-- config.exclude_utility_bonuses = true  -- Restart to rebuild passive effects.
-- config.double_tap_ms = 300
-- config.grapple_hold_ms = 350  -- Hold the master key to aim. Set false to disable.
-- config.toast_duration_frames = 300
-- config.debug = false
-- config.tool_instant_probe = false -- Diagnostic: inspect tool slots and allow immediate use without world reload.

-- Master key: LEFT_ALT, LEFT_CONTROL, LEFT_SHIFT, or a UE4SS letter, digit or function key.
-- config.master_key = "LEFT_ALT"
-- config.gestures = true
-- config.tool_keys.grapple = "One"
-- config.tool_keys.pickaxe = "Two"
-- config.tool_keys.axe = "Three"
-- config.tool_keys.rod = "Four"
-- config.key_ground_mount = "FIVE"
-- config.key_water_mount = "SIX"
-- config.key_flying_mount = "SEVEN"

-- Standalone bindings override the master shortcut. Set false to disable.
-- config.hotkeys.tool_pickaxe = { "P", "SHIFT" }
-- config.hotkeys.ground_mount = { "G" }
-- config.hotkeys.shrink = { "E", "CONTROL", "SHIFT" }
-- Maintenance is unbound until explicitly configured.
-- config.hotkeys.tool_report = { "D", "CONTROL", "SHIFT" }
-- config.hotkeys.tool_prepare = { "A", "CONTROL", "SHIFT" }
-- config.hotkeys.tool_remove = { "R", "CONTROL", "SHIFT" }

-- config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }
return config
