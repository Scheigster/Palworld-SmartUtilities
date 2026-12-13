local slots = require("SmartUtility.slot_definitions")
local manager = require("SmartUtility.slot_manager")
local classifier = require("SmartUtility.pal_classifier")
local policy = require("SmartUtility.unlock_policy")
local t = require("SmartUtility.i18n").t
local view = {}

function view.describe(cfg, state, lang, pal, role)
    local species = pal.species_name or pal.species_id
    local name = pal.display_name
    if name ~= species then name = name .. " (" .. species .. ")" end
    local detail = t(lang, "level", pal.level or 0)
    if pal.dead then detail = detail .. "  ·  " .. t(lang, "ko") end
    local missing
    if role.mount then
        missing = classifier.missing_saddle(pal, state.owned, cfg)
        detail = detail .. "  ·  " .. t(lang, missing and "saddle" or "gear")
    end
    return name, detail, missing
end

function view.rows(cfg, state, lang)
    local rows = {}
    for _, role in ipairs(slots.list) do
        local pal = manager.find(state.party, slots.index(role.key, cfg.base_party_size))
        local unlocked = policy.unlocked(role, cfg.progression, state)
        local name, detail, missing = t(lang, "empty"), ""
        if pal then name, detail, missing = view.describe(cfg, state, lang, pal, role) end
        if not unlocked then
            local cost = t(lang, "coins", role.coins)
            if policy.mode(cfg.progression, state) == "milestones" then
                cost = state.towers and t(lang, "towers", state.towers, role.towers) or (t(lang, "no_progress") .. "  ·  ? / " .. role.towers)
            end
            if not pal then name = t(lang, "locked") end
            detail = (pal and detail .. "\n" or "") .. cost
        end
        rows[#rows + 1] = { role = role, name = name, detail = detail, unlocked = unlocked, pal = pal,
            missing_saddle = missing }
    end
    return rows
end

function view.search(choices, query)
    if query == "" then return choices end
    local found, term = {}, query:lower()
    for _, row in ipairs(choices) do
        local pal = row.pal
        local text = table.concat({ pal.display_name, pal.species_id, pal.species_name or "" }, " "):lower()
        if text:find(term, 1, true) then found[#found + 1] = row end
    end
    return found
end

local function positive(value)
    if type(value) == "number" and value > 0 and value < math.huge then return value end
end

function view.choices(cfg, state, key)
    local rows, fastest, largest = {}, 1, key == "glider" and 5 or 1
    local counts = {}
    for _, pal in ipairs(state.box) do
        local id = pal.stable_id
        if id then counts[id] = (counts[id] or 0) + 1 end
    end
    for _, pal in ipairs(state.box) do
        if counts[pal.stable_id] == 1 and not manager.validate(key, pal, cfg, state, false) then
            local speed = positive(pal.sprint)
            if key == "water_mount" then speed = positive(pal.swim_dash) end
            local reserve = positive(pal.stamina)
            if key == "glider" then speed, reserve = positive(pal.glide), positive(pal.rank) end
            fastest, largest = math.max(fastest, speed or 0), math.max(largest, reserve or 0)
            rows[#rows + 1] = { pal = pal, speed = speed, reserve = reserve }
        end
    end
    for _, row in ipairs(rows) do
        row.speed_fraction = (row.speed or 0) / fastest
        row.reserve_fraction = (row.reserve or 0) / largest
    end
    table.sort(rows, function(a, b)
        if a.speed ~= b.speed then return (a.speed or 0) > (b.speed or 0) end
        if a.reserve ~= b.reserve then return (a.reserve or 0) > (b.reserve or 0) end
        return a.pal.slot_index < b.pal.slot_index
    end)
    return rows
end

return view
