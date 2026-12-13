-- Remove the leading "--" on any setting to override it.
local config = require("UtilitySlots.defaults")

-- config.language = "auto"       -- auto, fr, en
-- config.progression = "auto"    -- auto, milestones, palschema, free
config.debug_unlock_all = true   -- Ignore purchases and tower milestones. Saddle rules still apply.
-- config.base_party_size = 5
-- config.allow_hybrid_mounts = true
-- config.require_saddle = true
-- config.auto_mount = true
-- config.context_tools = false   -- Disable the world prompt and Left Alt tool selection.
-- config.block_in_arena = true
-- config.double_tap_ms = 300
-- config.grapple_hold_ms = 350  -- Hold Left Alt to aim. Set false to disable.
-- config.toast_duration_frames = 300
-- config.debug = false

-- Left Alt + Unreal FKey name (top row by default). Use false to disable.
-- config.tool_keys.grapple = "One"
-- config.tool_keys.pickaxe = "Two"
-- config.tool_keys.axe = "Three"
-- config.tool_keys.rod = "Four"
-- For a standalone UE4SS hotkey, disable the chord above and add e.g.
-- config.hotkeys.tool_pickaxe = { "NUM_EIGHT" }

-- UE4SS Key followed by ModifierKey names. Use false to disable a binding.
-- config.hotkeys.menu = { "NUM_ZERO" }
-- config.hotkeys.smart = { "LEFT_ALT" }  -- Left Alt on release. Use { "F", "ALT" } for Alt+F.
-- config.hotkeys.ground_mount = { "NUM_ONE" }
-- config.hotkeys.water_mount = { "NUM_TWO" }
-- config.hotkeys.flying_mount = { "NUM_THREE" }
-- config.hotkeys.shrink = { "NUM_ZERO", "CONTROL", "ALT" }

-- config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }
return config
