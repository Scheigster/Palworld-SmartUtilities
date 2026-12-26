local slots = require("SmartUtilities.slot_definitions")
local manager = require("SmartUtilities.slot_manager")
local classifier = require("SmartUtilities.pal_classifier")
local travel = require("SmartUtilities.travel_stats")
local policy = require("SmartUtilities.unlock_policy")
local t = require("SmartUtilities.i18n").t
local view = {}

function view.describe(cfg, state, lang, pal, role)
    local species = pal.species_name or pal.species_id
    local name = pal.display_name
    if name ~= species then
        name = name .. " (" .. species .. ")"
    end
    local detail = t(lang, "level", pal.level or 0)
    if pal.dead then
        detail = detail .. "  ·  " .. t(lang, "ko")
    end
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
        local name, detail, missing = t(lang, "empty"), "", nil
        if pal then
            name, detail, missing = view.describe(cfg, state, lang, pal, role)
        end
        if not unlocked then
            local progress = state.towers and t(lang, "towers", state.towers, role.towers)
                or (t(lang, "no_progress") .. "  ·  ? / " .. role.towers)
            if not pal then
                name = t(lang, "locked")
            end
            detail = (pal and detail .. "\n" or "") .. progress
        end
        rows[#rows + 1] = {
            role = role,
            name = name,
            detail = detail,
            unlocked = unlocked,
            pal = pal,
            missing_saddle = missing,
        }
    end
    return rows
end

-- Each picker snapshot replaces the rows along with their localized names.
local function matches(row, term)
    if not row.search_text then
        local pal = row.pal
        row.search_text = table.concat({ pal.display_name, pal.species_id, pal.species_name or "" }, " "):lower()
    end
    return row.search_text:find(term, 1, true)
end

function view.search(choices, query, hide_unsaddled)
    if query == "" and not hide_unsaddled then
        return choices
    end
    local found, term = {}, query:lower()
    for _, row in ipairs(choices) do
        if not (hide_unsaddled and row.missing_saddle) and (term == "" or matches(row, term)) then
            found[#found + 1] = row
        end
    end
    return found
end

function view.sort_choices(rows, column, ascending)
    local function value(row)
        if column == "name" then
            if not row.sort_name then
                row.sort_name = row.pal.display_name:lower()
            end
            return row.sort_name
        end
        return row[column]
    end
    table.sort(rows, function(a, b)
        local left, right = value(a), value(b)
        if left ~= right then
            if not left or not right then
                return right == nil
            end
            if ascending then
                return left < right
            end
            return left > right
        end
        if a.speed ~= b.speed then
            return (a.speed or 0) > (b.speed or 0)
        end
        if a.reserve ~= b.reserve then
            return (a.reserve or 0) > (b.reserve or 0)
        end
        return a.pal.slot_index < b.pal.slot_index
    end)
end

function view.choices(cfg, state, key, column, ascending)
    local role = slots.by_key[key]
    local rows = {}
    local counts = {}
    for _, pal in ipairs(state.box) do
        local id = pal.stable_id
        if id then
            counts[id] = (counts[id] or 0) + 1
        end
    end
    for _, pal in ipairs(state.box) do
        local reason = manager.validate(key, pal, cfg, state, false)
        if counts[pal.stable_id] == 1 and (not reason or reason == "expedition") then
            if state.read_travel then
                state.read_travel(pal)
            end
            local speed, reserve = travel.values(pal, key)
            local speed_fraction, reserve_fraction = travel.fractions(key, speed, reserve)
            rows[#rows + 1] = {
                pal = pal,
                blocked = reason,
                missing_saddle = role.mount and state.owned and classifier.missing_saddle(pal, state.owned, cfg) or nil,
                speed = speed,
                reserve = reserve,
                speed_fraction = speed_fraction,
                reserve_fraction = reserve_fraction,
            }
        end
    end
    view.sort_choices(rows, column or "speed", ascending)
    return rows
end

return view
