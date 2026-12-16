local settings = {}

settings.actions = {
    { id = "tool_grapple", role = "grapple", key = "ONE" },
    { id = "tool_pickaxe", role = "pickaxe", key = "TWO" },
    { id = "tool_axe", role = "axe", key = "THREE" },
    { id = "tool_rod", role = "rod", key = "FOUR" },
    { id = "ground_mount", key = "FIVE", old = "NUM_ONE" },
    { id = "water_mount", key = "SIX", old = "NUM_TWO" },
    { id = "flying_mount", key = "SEVEN", old = "NUM_THREE" },
    { id = "smart", key = "M", optional = true },
    { id = "shrink", key = "E", modifiers = { "CONTROL", "SHIFT" } },
    { id = "tool_report", key = "D", optional = true },
}
local modifiers = { LEFT_ALT = "ALT", LEFT_CONTROL = "CONTROL", LEFT_SHIFT = "SHIFT" }
local names = { LEFT_ALT = "LeftAlt", LEFT_CONTROL = "LeftControl", LEFT_SHIFT = "LeftShift",
    INS = "Insert", DEL = "Delete", HOME = "Home", END = "End", PAGE_UP = "PageUp",
    PAGE_DOWN = "PageDown", ADD = "Add", SUBTRACT = "Subtract", MULTIPLY = "Multiply",
    DIVIDE = "Divide", DECIMAL = "Decimal" }
local labels = { LEFT_ALT = "Alt", LEFT_CONTROL = "Ctrl", LEFT_SHIFT = "Shift",
    CONTROL = "Ctrl", ALT = "Alt", SHIFT = "Shift" }
for i, word in ipairs({ "Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine" }) do
    names[word:upper()], labels[word:upper()] = word, tostring(i - 1)
    names["NUM_" .. word:upper()] = "NumPad" .. word
end

settings.defaults = {
    language = "auto", progression = "milestones", allow_hybrid_mounts = true, require_saddle = true,
    auto_mount = true, context_tools = true, smart_spheres = true, sphere_target_rate = 65, sphere_min_rate = 15,
    block_in_arena = true, double_tap_ms = 300,
    block_utility_mount_attacks = true, force_utility_peaceful_order = true,
    block_utility_work = true, exclude_utility_bonuses = true,
    grapple_hold_ms = 350, grapple_enabled = true, gestures = true, master_key = "LEFT_ALT",
    custom_master = "G",
}
for _, a in ipairs(settings.actions) do
    settings.defaults["mode_" .. a.id] = a.optional and "off" or a.modifiers and "custom" or "master"
    settings.defaults["key_" .. a.id] = a.modifiers and { key = a.key, modifiers = a.modifiers } or a.key
end

local function chord(spec)
    return { key = spec[1], modifiers = { table.unpack(spec, 2) } }
end

local function progression(mode)
    if mode == "auto" or mode == "palschema" then return "milestones" end
    return mode
end

function settings.import(config)
    if config.hotkeys ~= nil and type(config.hotkeys) ~= "table" then return nil, "hotkeys" end
    if config.tool_keys ~= nil and type(config.tool_keys) ~= "table" then return nil, "tool_keys" end
    if config.debug_unlock_all ~= nil and type(config.debug_unlock_all) ~= "boolean" then
        return nil, "debug_unlock_all"
    end
    local user = {}
    for k, v in pairs(settings.defaults) do
        user[k] = v
        if config[k] ~= nil then user[k] = config[k] end
    end
    user.progression = config.debug_unlock_all and "free" or progression(user.progression)
    if config.grapple_hold_ms == false then user.grapple_enabled, user.grapple_hold_ms = false, 350 end
    if not modifiers[user.master_key] then user.custom_master, user.master_key = user.master_key, "custom" end
    for _, a in ipairs(settings.actions) do
        local spec = (config.hotkeys or {})[a.id]
        local mode, key = "mode_" .. a.id, "key_" .. a.id
        if a.role then
            local tool = (config.tool_keys or {})[a.role]
            if tool == false then user[mode] = "off"
            elseif type(tool) == "string" then user[key] = tool:upper()
            elseif tool ~= nil then return nil, key end
        end
        if spec == false then
            user[mode] = "off"
            if a.id == "smart" then user.gestures = false end
        elseif spec then
            if type(spec) ~= "table" or #spec < 1 or #spec > 4 then return nil, a.id end
            for i in pairs(spec) do
                if math.type(i) ~= "integer" or i < 1 or i > #spec then return nil, a.id end
            end
            local old = a.old and spec[1] == a.old and #spec == 1
            if a.id == "smart" then
                old = spec[1] == "LEFT_ALT" or (spec[1] == "F" and spec[2] == "ALT" and #spec == 2)
                if not old then user.gestures = false end
            elseif a.id == "shrink" then
                old = spec[1] == "NUM_ZERO" and #spec == 3 and
                    ((spec[2] == "CONTROL" and spec[3] == "ALT") or (spec[3] == "CONTROL" and spec[2] == "ALT"))
            end
            if not old then user[mode], user[key] = "custom", chord(spec) end
        end
    end
    return user
end

settings.enums = {
    language = { "auto", "fr", "en" }, progression = { "milestones", "free" },
    master_key = { "LEFT_ALT", "LEFT_CONTROL", "LEFT_SHIFT", "custom" },
}
settings.bounds = {
    double_tap_ms = { 1, 2000 }, grapple_hold_ms = { 1, 5000 },
    sphere_target_rate = { 20, 100, 5 }, sphere_min_rate = { 1, 50, 5 },
}

local function valid_key(key)
    if type(key) ~= "string" or modifiers[key] then return false end
    local fn = tonumber(key:match("^F([1-9]%d?)$"))
    return names[key] or key:match("^[A-Z]$") or (fn and fn <= 24) or (Key and Key[key])
end

function settings.resolve(user)
    local cfg = { linked = {}, physical = {}, hotkeys = {}, hints = {} }
    for k, v in pairs(settings.defaults) do
        cfg[k] = v
        if user[k] ~= nil then cfg[k] = user[k] end
    end
    cfg.progression = progression(cfg.progression)
    for k, values in pairs(settings.enums) do
        local found = false
        for _, v in ipairs(values) do if cfg[k] == v then found = true end end
        if not found then return nil, k end
    end
    for k, limits in pairs(settings.bounds) do
        if type(cfg[k]) ~= "number" or not math.tointeger(cfg[k]) or cfg[k] < limits[1] or cfg[k] > limits[2] then
            return nil, k
        end
    end
    for k, v in pairs(settings.defaults) do
        if type(v) == "boolean" and type(cfg[k]) ~= "boolean" then return nil, k end
    end
    if not valid_key(cfg.custom_master) then return nil, "custom_master" end
    if not cfg.grapple_enabled then cfg.grapple_hold_ms = false end
    local master = cfg.master_key == "custom" and cfg.custom_master or cfg.master_key
    local used, issue = {}, nil
    cfg.master, cfg.modifier, cfg.caption = names[master] or master, modifiers[master], labels[master] or master
    cfg.bindings, cfg.duplicates = { master_key = cfg.master }, {}
    for _, a in ipairs(settings.actions) do
        local mode, value = cfg["mode_" .. a.id], cfg["key_" .. a.id]
        local key = type(value) == "table" and value.key or value
        local mods = {}
        if type(value) == "table" and value.modifiers ~= nil then mods = value.modifiers end
        if not valid_key(key) or type(mods) ~= "table" then return nil, a.id end
        local seen, count = {}, 0
        for i, mod in pairs(mods) do
            if math.type(i) ~= "integer" or i < 1 or i > 3 or seen[mod]
                or (mod ~= "ALT" and mod ~= "SHIFT" and mod ~= "CONTROL") then return nil, a.id end
            seen[mod], count = true, count + 1
        end
        for i = 1, count do if not mods[i] then return nil, a.id end end
        local prefix = {}
        if mode == "master" and (a.old or a.role) then
            prefix[1] = cfg.modifier or master
            cfg.linked[a.role or a.id] = names[key] or key
            cfg.physical[a.role or a.id] = key
            cfg.hints[a.id] = cfg.caption .. "+" .. (labels[key] or key)
        elseif mode == "custom" then
            local spec, parts = { key }, {}
            for _, mod in ipairs(mods) do
                prefix[#prefix + 1] = mod
                spec[#spec + 1], parts[#parts + 1] = mod, labels[mod]
            end
            cfg.hotkeys[a.id] = spec
            if a.id == "shrink" then cfg.confirm_key = names[key] or key end
            parts[#parts + 1] = labels[key] or key
            cfg.hints[a.id] = table.concat(parts, "+")
        elseif mode ~= "off" then return nil, a.id end
        if mode ~= "off" then
            local path = "key_" .. a.id
            cfg.bindings[path] = names[key] or key
            table.sort(prefix)
            prefix[#prefix + 1] = key
            local signature = table.concat(prefix, "+")
            if not cfg.modifier and (#prefix == 1 or mode == "master") then signature = key end
            local other = key == master and "master_key" or used[signature]
            if other then
                local peer = other == "master_key" and other or "key_" .. other
                cfg.duplicates[path], cfg.duplicates[peer] = peer, cfg.duplicates[peer] or path
                issue = issue or other .. " / " .. a.id
            else
                used[signature] = a.id
            end
        end
    end
    -- A conflicting draft is for display only. Never activate or back it up.
    if issue then return nil, issue, cfg end
    return cfg
end

return settings
