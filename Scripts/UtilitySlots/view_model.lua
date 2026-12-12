local slots = require("UtilitySlots.slot_definitions")
local manager = require("UtilitySlots.slot_manager")
local classifier = require("UtilitySlots.pal_classifier")
local policy = require("UtilitySlots.unlock_policy")
local t = require("UtilitySlots.i18n").t
local view = {}

function view.describe(cfg, state, lang, pal, role)
    local species = pal.species_name or pal.species_id
    local name = pal.display_name
    if name ~= species then name = name .. " (" .. species .. ")" end
    local detail = t(lang, "level", pal.level or 0)
    if pal.dead then detail = detail .. "  ·  " .. t(lang, "ko") end
    if role.mount then
        local gear = classifier.saddled(pal, state.owned, cfg)
        detail = detail .. "  ·  " .. t(lang, gear and "gear" or "saddle")
    end
    return name, detail
end

function view.rows(cfg, state, lang)
    local rows = {}
    for _, role in ipairs(slots.list) do
        local pal = manager.find(state.party, slots.index(role.key, cfg.base_party_size))
        local unlocked = policy.unlocked(role, cfg.progression, state)
        local name, detail = t(lang, "empty"), ""
        if pal then name, detail = view.describe(cfg, state, lang, pal, role) end
        if not unlocked then
            local cost = t(lang, "coins", role.coins)
            if policy.mode(cfg.progression, state) == "milestones" then
                cost = state.towers and t(lang, "towers", state.towers, role.towers) or (t(lang, "no_progress") .. "  ·  ? / " .. role.towers)
            end
            if not pal then name = t(lang, "locked") end
            detail = (pal and detail .. "\n" or "") .. cost
        end
        rows[#rows + 1] = { role = role, name = name, detail = detail, unlocked = unlocked, pal = pal }
    end
    return rows
end

function view.search(cfg, state, key, query)
    local found = {}
    for _, pal in ipairs(state.box) do
        local text = table.concat({ pal.display_name, pal.species_id, pal.species_name or "" }, " "):lower()
        if text:find(query:lower(), 1, true) and classifier.accepts(pal, key, cfg) then
            found[#found + 1] = pal
        end
    end
    return found
end

return view
