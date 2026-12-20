local settings = require("SmartUtilities.settings")
local schema = require("SmartUtilities.menu_schema")
local menu = {}

local function technical_settings(cfg, config)
    cfg.base_party_size = config.base_party_size
    if cfg.base_party_size == nil then cfg.base_party_size = 5 end
    cfg.species, cfg.debug, cfg.toast_duration_frames = {}, config.debug == true, 300
    local frames = config.toast_duration_frames
    local issue
    if frames ~= nil then
        if math.type(frames) == "integer" and frames > 0 then cfg.toast_duration_frames = frames
        else issue = "toast_duration_frames" end
    end
    if config.species == nil then return issue end
    if type(config.species) ~= "table" then return "species" end
    local roles = require("SmartUtilities.slot_definitions").by_key
    for id, profile in pairs(config.species) do
        if type(id) == "string" and type(profile) == "table"
            and (profile.primary == nil or roles[profile.primary])
            and (profile.saddle == nil or profile.saddle == false or type(profile.saddle) == "string") then
            cfg.species[id] = profile
        else issue = "species" end
    end
    return issue
end

local function migrate_profile(root)
    local chunk = loadfile(root .. "/../DarnMenu/Scripts/writers.lua")
    if not chunk then return end
    local writers = chunk()
    local path = root .. "/../shared/SmartUtilities_user.lua"
    local state = writers.readState(path)
    if state.status ~= "ok" then return end
    local profile = settings.migrate(state.value)
    if profile and settings.resolve(profile) then
        assert(writers.write(path, profile, { expectedRaw = state.primaryRaw }))
    end
end

function menu.open(root, config, log, culture)
    local ok, err = pcall(migrate_profile, root)
    if not ok then log("Shortcut migration failed: %s", tostring(err)) end
    return require("SLib.darn_menu").open("SmartUtilities", root, config, log, culture,
        settings, schema, technical_settings)
end

return menu
