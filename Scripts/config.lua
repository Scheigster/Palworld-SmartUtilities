-- DarnMenu imports gameplay settings once into Mods/shared/SmartUtilities_user.lua.
-- Technical settings (party size, species, HUD duration, debug) stay here.
local config = require("SmartUtilities.defaults")

-- config.language = "auto"       -- auto or a Palworld locale, e.g. zh-Hans, zh-Hant, es-MX
-- config.progression = "milestones" -- milestones, free
-- config.debug_unlock_all = false
-- config.base_party_size = 5
-- config.allow_hybrid_mounts = true
-- config.require_saddle = true
-- config.auto_mount = true
-- config.context_tools = false   -- Disable the world prompt and master-key tool selection.
-- config.utility_pals = true
-- config.utility_tools = true
-- config.mode_sphere = "native" -- native or custom
-- config.key_sphere = "-" -- Single key in custom mode, e.g. "R". A dash follows the game.
-- config.smart_spheres = true    -- Show a 3D sphere prompt on aimed wild Pals.
-- config.sphere_target_rate = 65 -- Target capture rate (%) for the suggested sphere.
-- config.block_in_arena = true
-- config.block_utility_mount_attacks = true
-- config.force_utility_peaceful_order = true
-- config.block_utility_work = true
-- config.exclude_utility_bonuses = true  -- Restart to rebuild passive effects.
-- config.double_tap_ms = 300
-- config.grapple_hold_ms = 350  -- config.gestures = true
-- Hold the master key to aim. Set false to disable.
-- config.toast_duration_frames = 300
-- config.debug = false

-- Master key: LEFT_ALT, LEFT_CONTROL, LEFT_SHIFT, or a UE4SS letter, digit or function key.
-- config.master_key = "LEFT_ALT"
-- config.gestures = true
-- Hold the master key and scroll to select tools. Direct tool shortcuts are optional.
-- config.tool_keys.grapple = "Four"
-- config.tool_keys.pickaxe = "Five"
-- config.tool_keys.axe = "Six"
-- config.tool_keys.rod = "Seven"
-- config.key_ground_mount = "ONE"
-- config.key_water_mount = "TWO"
-- config.key_flying_mount = "THREE"

-- Standalone bindings override the master shortcut. Set false to disable.
-- config.hotkeys.tool_pickaxe = { "P", "SHIFT" }
-- config.hotkeys.ground_mount = { "G" }
-- The diagnostic shortcut is optional.
-- config.hotkeys.tool_report = { "D", "CONTROL", "SHIFT" }

-- config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }
return config
