local settings = require("SmartUtility.settings")
local schema = require("SmartUtility.menu_schema")
local menu = {}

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

local function register(writers, dir, lang)
    assert(writers.write(dir .. "DarnMenu_schema_SmartUtility.lua", schema.build(lang)))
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
    local imported = not user and not text and not backup and settings.import(config)
    local cfg, issue = settings.resolve(user or imported or {})
    if not user and (text or backup) then issue = "SmartUtility_user.lua" end
    if issue then
        log("Invalid settings: %s", issue)
        cfg = settings.resolve(decode(read(last)) or backup or {}) or settings.resolve({})
    end
    for _, k in ipairs({ "species", "base_party_size", "debug", "toast_duration_frames" }) do
        cfg[k] = config[k]
        if cfg[k] == nil then cfg[k] = require("SmartUtility.defaults")[k] end
    end
    cfg.hints.file = (user or text or backup) and "shared/SmartUtility_user.lua" or "Scripts/config.lua"
    local published
    local function language()
        local locale = cfg.language == "auto" and culture and culture() or cfg.language
        local lang = locale:lower():sub(1, 2) == "fr" and "fr" or "en"
        if writers and published ~= lang then
            local success, err = pcall(register, writers, dir, lang)
            if success then published = lang else log("DarnMenu registration failed: %s", tostring(err)) end
        end
        return lang
    end
    local function remember(values)
        if not writers then return end
        local saved, err = writers.write(last, values)
        if not saved then log("DarnMenu backup failed: %s", tostring(err)) end
    end
    if writers then
        if imported and not issue and writers.readState(path).status == "missing" then
            local saved, err = writers.write(path, imported, { expectMissing = true })
            if saved then
                text, user, cfg.hints.file = read(path), imported, "shared/SmartUtility_user.lua"
            else
                log("DarnMenu import failed: %s", tostring(err))
            end
        end
        if user and not issue then remember(user) end
        if cfg.language ~= "auto" or not culture then language() end
    end
    local function poll()
        if not writers and not text then return end
        local next_text = read(path)
        if not next_text or text == next_text then return end
        text = next_text
        local values = decode(text)
        if not values then return nil, "SmartUtility_user.lua" end
        local next_cfg, err = settings.resolve(values)
        if not next_cfg then return nil, err end
        for k in pairs(schema.live) do cfg[k] = next_cfg[k] end
        remember(values)
        return true
    end
    return cfg, poll, issue, language
end

return menu
