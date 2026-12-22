local settings = {}
local shortcut_layout = 2

settings.actions = {
    { id = "tool_grapple", role = "grapple", key = "FOUR", previous = "ONE" },
    { id = "tool_pickaxe", role = "pickaxe", key = "FIVE", previous = "TWO" },
    { id = "tool_axe", role = "axe", key = "SIX", previous = "THREE" },
    { id = "tool_rod", role = "rod", key = "SEVEN", previous = "FOUR" },
    { id = "ground_mount", key = "ONE", previous = "FIVE", numpad = "NUM_ONE" },
    { id = "water_mount", key = "TWO", previous = "SIX", numpad = "NUM_TWO" },
    { id = "flying_mount", key = "THREE", previous = "SEVEN", numpad = "NUM_THREE" },
    { id = "smart", key = "M" },
    { id = "tool_report", key = "D" },
}
local shortcuts = require("SLib.shortcuts")
local modifiers = shortcuts.modifiers
local slots = require("SmartUtilities.slot_definitions")

settings.defaults = {
    utility_pals = true,
    utility_tools = true,
    mode_sphere = "native",
    key_sphere = "-",
    language = "auto",
    progression = "milestones",
    allow_hybrid_mounts = true,
    require_saddle = true,
    auto_mount = true,
    context_tools = true,
    smart_spheres = true,
    sphere_target_rate = 65,
    block_in_arena = true,
    double_tap_ms = 300,
    block_utility_mount_attacks = true,
    force_utility_peaceful_order = true,
    block_utility_work = true,
    exclude_utility_bonuses = true,
    grapple_hold_ms = 350,
    grapple_enabled = true,
    gestures = true,
    master_key = "LEFT_ALT",
    custom_master = "G",
}
for _, a in ipairs(settings.actions) do
    local slot = slots.by_key[a.id]
    a.mount = slot and slot.mount
    a.linked = a.role or (a.mount and a.id)
    settings.defaults["mode_" .. a.id] = a.mount and "master" or "off"
    settings.defaults["key_" .. a.id] = a.key
end

local function chord(spec)
    return { key = spec[1], modifiers = { table.unpack(spec, 2) } }
end

local function progression(mode)
    if mode == "auto" or mode == "palschema" then
        return "milestones"
    end
    return mode
end

settings.enums = {
    mode_sphere = { "native", "custom" },
    language = require("SmartUtilities.locale").choices,
    progression = { "milestones", "free" },
    master_key = { "LEFT_ALT", "LEFT_CONTROL", "LEFT_SHIFT", "custom" },
}
settings.bounds = {
    double_tap_ms = { 1, 2000 },
    grapple_hold_ms = { 1, 5000 },
    sphere_target_rate = { 20, 100, 5 },
}

local function with_defaults(values)
    local cfg = {}
    for k, v in pairs(settings.defaults) do
        if values[k] ~= nil then
            cfg[k] = values[k]
        else
            cfg[k] = v
        end
    end
    return cfg
end

local function resolve(user)
    local cfg = with_defaults(user)
    cfg.progression = progression(cfg.progression)
    for k, values in pairs(settings.enums) do
        local found = false
        for _, v in ipairs(values) do
            if cfg[k] == v then
                found = true
            end
        end
        if not found then
            return nil, k
        end
    end
    for k, limits in pairs(settings.bounds) do
        if type(cfg[k]) ~= "number" or not math.tointeger(cfg[k]) or cfg[k] < limits[1] or cfg[k] > limits[2] then
            return nil, k
        end
    end
    for k, v in pairs(settings.defaults) do
        if type(v) == "boolean" and type(cfg[k]) ~= "boolean" then
            return nil, k
        end
    end
    if not shortcuts.valid_key(cfg.custom_master) then
        return nil, "custom_master"
    end
    if not cfg.grapple_enabled then
        cfg.grapple_hold_ms = false
    end
    local active = {}
    for _, action in ipairs(settings.actions) do
        local tool = action.role or action.id == "tool_report"
        if (tool and cfg.utility_tools) or (not tool and cfg.utility_pals) then
            active[#active + 1] = action
        end
    end
    if type(cfg.key_sphere) ~= "string" then
        return nil, "key_sphere"
    end
    if cfg.smart_spheres and cfg.mode_sphere == "custom" and cfg.key_sphere ~= "-" then
        active[#active + 1] = { id = "sphere" }
    end
    local master_active = cfg.utility_tools or cfg.utility_pals
    if not master_active then
        cfg.master_key = "LEFT_ALT"
    end
    local resolved, issue, draft = shortcuts.resolve(cfg, active)
    if not master_active then
        cfg.bindings.master_key = nil
    end
    if not resolved then
        return nil, issue, draft
    end
    -- The sphere key is sampled live and must never register a permanent UE4SS binding.
    cfg.sphere_input, cfg.hotkeys.sphere = cfg.bindings.key_sphere, nil
    return cfg
end

local function keep_custom_shortcuts(user, previous)
    local _, _, draft = resolve(user)
    if not draft then
        return
    end
    for _, action in ipairs(settings.actions) do
        local key = "key_" .. action.id
        if
            action.mount
            and draft.duplicates[key]
            and user["mode_" .. action.id] == "master"
            and user[key] == action.key
            and (previous[key] == nil or previous[key] == action.previous)
        then
            user[key] = action.previous
        end
    end
end

function settings.import(config)
    if config.hotkeys ~= nil and type(config.hotkeys) ~= "table" then
        return nil, "hotkeys"
    end
    if config.tool_keys ~= nil and type(config.tool_keys) ~= "table" then
        return nil, "tool_keys"
    end
    if config.debug_unlock_all ~= nil and type(config.debug_unlock_all) ~= "boolean" then
        return nil, "debug_unlock_all"
    end
    local user = with_defaults(config)
    user.shortcut_layout = shortcut_layout
    user.progression = config.debug_unlock_all and "free" or progression(user.progression)
    if config.grapple_hold_ms == false then
        user.grapple_enabled, user.grapple_hold_ms = false, 350
    end
    if not modifiers[user.master_key] then
        user.custom_master, user.master_key = user.master_key, "custom"
    end
    for _, a in ipairs(settings.actions) do
        local spec = (config.hotkeys or {})[a.id]
        local mode, key = "mode_" .. a.id, "key_" .. a.id
        if a.role then
            local tool = (config.tool_keys or {})[a.role]
            if tool == false then
                user[mode] = "off"
            elseif type(tool) == "string" then
                user[mode], user[key] = "master", tool:upper()
            elseif tool ~= nil then
                return nil, key
            end
        end
        if spec == false then
            user[mode] = "off"
            if a.id == "smart" then
                user.gestures = false
            end
        elseif spec then
            if type(spec) ~= "table" or #spec < 1 or #spec > 4 then
                return nil, a.id
            end
            for i in pairs(spec) do
                if math.type(i) ~= "integer" or i < 1 or i > #spec then
                    return nil, a.id
                end
            end
            local old = a.numpad and spec[1] == a.numpad and #spec == 1
            if a.id == "smart" then
                old = spec[1] == "LEFT_ALT" or (spec[1] == "F" and spec[2] == "ALT" and #spec == 2)
                if not old then
                    user.gestures = false
                end
            end
            if not old then
                user[mode], user[key] = "custom", chord(spec)
            end
        end
    end
    keep_custom_shortcuts(user, config)
    return user
end

-- Old profiles saved every default. Only replace unchanged master chords.
function settings.migrate(user)
    if user.shortcut_layout ~= nil or not user.mode_ground_mount then
        return
    end
    ---@type table<string, boolean|string|number>
    local migrated = { shortcut_layout = shortcut_layout }
    for k, v in pairs(user) do
        migrated[k] = v
    end
    for _, action in ipairs(settings.actions) do
        local mode, key = "mode_" .. action.id, "key_" .. action.id
        if action.previous and user[mode] == "master" and user[key] == action.previous then
            migrated[mode], migrated[key] = settings.defaults[mode], action.key
        end
    end
    keep_custom_shortcuts(migrated, user)
    return migrated
end

function settings.resolve(user)
    return resolve(settings.migrate(user) or user)
end

return settings
