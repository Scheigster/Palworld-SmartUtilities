local settings = require("SmartUtility.settings")
local schema = require("SmartUtility.menu_schema")
local menu = {}

local function technical_settings(cfg, config)
    cfg.base_party_size = config.base_party_size
    if cfg.base_party_size == nil then cfg.base_party_size = 5 end
    cfg.species, cfg.debug, cfg.toast_duration_frames = {}, config.debug == true, 300
    cfg.enable_tool_slots = config.enable_tool_slots ~= false
    local frames = config.toast_duration_frames
    local issue
    if frames ~= nil then
        if math.type(frames) == "integer" and frames > 0 then cfg.toast_duration_frames = frames
        else issue = "toast_duration_frames" end
    end
    if config.species == nil then return issue end
    if type(config.species) ~= "table" then return "species" end
    local roles = require("SmartUtility.slot_definitions").by_key
    for id, profile in pairs(config.species) do
        if type(id) == "string" and type(profile) == "table"
            and (profile.primary == nil or roles[profile.primary])
            and (profile.saddle == nil or profile.saddle == false or type(profile.saddle) == "string") then
            cfg.species[id] = profile
        else issue = "species" end
    end
    return issue
end

local function read(path)
    local f = io.open(path, "rb")
    if not f then return end
    local text = f:read("a")
    f:close()
    return text
end

local function decode(text)
    if not text then return end
    if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end
    local chunk = load(text, "SmartUtility_user", "t", {})
    if not chunk then return end
    local ok, value = pcall(chunk)
    if ok and type(value) == "table" then return value end
end

local function register(writers, dir, lang, conflicts, pouch)
    assert(writers.write(dir .. "DarnMenu_schema_SmartUtility.lua", schema.build(lang, conflicts, pouch)))
    local path = dir .. "DarnMenu_schema_index.lua"
    local state = writers.readState(path)
    local names = state.value or {}
    for _, name in ipairs(names) do if name == "SmartUtility" then return end end
    names[#names + 1] = "SmartUtility"
    assert(writers.write(path, names, { expectedRaw = state.primaryRaw, expectMissing = not state.primaryRaw }))
end

function menu.open(root, config, log, culture)
    local dir = root .. "/../shared/"
    local path, last = dir .. "SmartUtility_user.lua", dir .. "SmartUtility_last.lua"
    local chunk = loadfile(root .. "/../DarnMenu/Scripts/writers.lua")
    local ok, writers = pcall(function() return chunk and chunk() end)
    if not ok or type(writers) ~= "table" or not writers.readState or not writers.write then writers = nil end
    local text = read(path)
    local user = decode(text)
    local backup = not user and decode(read(path .. ".bak"))
    local imported, import_issue
    if not user and not text and not backup then imported, import_issue = settings.import(config) end
    local cfg, issue, draft = settings.resolve(user or imported or {})
    issue = issue or import_issue
    if not user and (text or backup) then issue = "SmartUtility_user.lua" end
    if issue then
        if not draft or not writers then log("Invalid settings: %s", issue) end
        cfg = settings.resolve(decode(read(last)) or backup or {}) or settings.resolve({})
    end
    local technical_issue = technical_settings(cfg, config)
    cfg.hints.file = (user or text or backup) and "shared/SmartUtility_user.lua" or "Scripts/config.lua"
    local selected, native, published = draft or cfg, {}, nil
    local pouch = false
    local function refresh(bindings, available)
        if available ~= nil then pouch = available == true end
        native = bindings or native
        local locale = cfg.language == "auto" and culture and culture() or cfg.language
        local lang = locale:lower():sub(1, 2) == "fr" and "fr" or "en"
        if not writers then return lang end
        local conflicts, signature = schema.conflicts(lang, selected, native)
        if pouch then signature = signature .. "\npouch" end
        if published ~= signature then
            local success, err = pcall(register, writers, dir, lang, conflicts, pouch)
            if success then published = signature else log("DarnMenu registration failed: %s", tostring(err)) end
        end
        return lang
    end
    local function remember(values)
        if not writers then return end
        local success, saved, err = pcall(writers.write, last, values)
        if not success or not saved then log("DarnMenu backup failed: %s", tostring(err or saved)) end
    end
    if writers then
        if imported and not issue then
            local success, err = pcall(function()
                if writers.readState(path).status ~= "missing" then return end
                assert(writers.write(path, imported, { expectMissing = true }))
                text, user, cfg.hints.file = read(path), imported, "shared/SmartUtility_user.lua"
            end)
            if not success then log("DarnMenu import failed: %s", tostring(err)) end
        end
        if user and not issue then remember(user) end
        if cfg.language ~= "auto" or not culture then refresh() end
    end
    local function poll()
        if not writers and not text then return end
        local next_text = read(path)
        if not next_text or text == next_text then return end
        text = next_text
        local values = decode(text)
        if not values then return nil, "SmartUtility_user.lua" end
        local next_cfg, err, pending = settings.resolve(values)
        if pending then
            selected = pending
            if not writers then log("Invalid settings: %s", err) end
            refresh()
            return
        end
        if not next_cfg then return nil, err end
        selected = next_cfg
        for k in pairs(schema.live) do cfg[k] = next_cfg[k] end
        remember(values)
        return true, nil, refresh()
    end
    if draft then issue = nil end
    return cfg, poll, issue or technical_issue, refresh
end

return menu
