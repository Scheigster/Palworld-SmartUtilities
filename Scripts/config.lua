-- Remove the leading "--" on any setting to override it.
local config = require("UtilitySlots.defaults")

-- config.language = "auto"       -- auto, fr, en
-- config.progression = "auto"    -- auto, milestones, palschema, free
config.debug_unlock_all = true   -- Ignore purchases and tower milestones. Saddle rules still apply.
config.pickaxe_poc = true        -- Test copy only. F6 inspects, Ctrl+F6 prepares, Ctrl+F5 removes.
-- config.base_party_size = 5
-- config.allow_hybrid_mounts = true
-- config.require_saddle = true
-- config.auto_mount = true
-- config.block_in_arena = true
-- config.double_tap_ms = 300
-- config.toast_duration_frames = 300
-- config.debug = false

-- UE4SS Key followed by ModifierKey names. Use false to disable a binding.
-- config.hotkeys.menu = { "NUM_ZERO" }
-- config.hotkeys.smart = { "LEFT_ALT" }  -- Left Alt on release. Use { "F", "ALT" } for Alt+F.
-- config.hotkeys.ground_mount = { "NUM_ONE" }
-- config.hotkeys.water_mount = { "NUM_TWO" }
-- config.hotkeys.flying_mount = { "NUM_THREE" }
-- config.hotkeys.shrink = { "NUM_ZERO", "CONTROL", "ALT" }

-- config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }
return config
