local catalogue = require("SLib.spheres")
local spheres = {
    reach_cm = 12000,
    list = catalogue.list,
    by_id = catalogue.by_id,
    normalize_id = catalogue.normalize_id,
    find = catalogue.find,
}
local normalize_id = catalogue.normalize_id

local function clamp(value, lo, hi)
    if value < lo then
        return lo
    end
    if value > hi then
        return hi
    end
    return value
end

local function fraction(value, fallback)
    if type(value) ~= "number" then
        return fallback
    end
    if value > 1 then
        value = value / 100
    end
    return clamp(value, 0, 1)
end

function spheres.estimate_rate(pal, sphere, bonuses)
    if type(pal) ~= "table" or type(sphere) ~= "table" then
        return 0, false
    end
    if type(pal.native_rates) == "table" and type(pal.native_rates[sphere.id]) == "number" then
        return clamp(pal.native_rates[sphere.id], 0, 1), true
    end
    bonuses = type(bonuses) == "table" and bonuses or {}
    local level = math.max(1, tonumber(pal.level) or 1)
    local hp = clamp(tonumber(pal.hp_ratio) or 1, 0.01, 1)
    local lifmunk = math.max(0, tonumber(bonuses.lifmunk_level) or 0)
    local status = math.max(0, tonumber(pal.status_bonus) or 0)
    local species_mod = tonumber(pal.capture_rate_correct)
    local species_shift = (species_mod and species_mod > 0) and (4.5 * math.log(species_mod)) or 0
    local penalty = (pal.boss and 6.0 or 0) + (pal.lucky and 3.5 or 0) + (pal.predator and 4.5 or 0)
    local hp_penalty = (hp ^ 0.7) * (2.5 + math.min(level, 60) * 0.18)
    local required = 2.0 + level * 0.70 + hp_penalty + penalty
    local effective = (sphere.power or 7) + lifmunk * 0.5 + status + species_shift
    local rate = 1 / (1 + math.exp(-0.28 * (effective - required)))
    local world_rate = tonumber(bonuses.world_capture_rate)
    if world_rate and world_rate > 0 then
        rate = rate * world_rate
    end
    return clamp(rate, 0, 1.0), false
end

function spheres.choose(pal, owned_counts, current_id, opts)
    if type(pal) ~= "table" or type(owned_counts) ~= "table" then
        return nil, "invalid_target"
    end
    opts = type(opts) == "table" and opts or {}
    local target_rate = fraction(opts.target_rate, 0.65)
    local current = normalize_id(current_id)
    local owned, pick = {}, nil
    for _, def in ipairs(spheres.list) do
        local count = tonumber(owned_counts[def.id]) or 0
        if count > 0 then
            owned[#owned + 1] = def.id
            if not pick or pick.below_target then
                local rate, exact = spheres.estimate_rate(pal, def, opts.bonuses)
                pick = {
                    id = def.id,
                    key = def.key,
                    tier = def.tier,
                    count = math.floor(count),
                    rate = rate,
                    exact = exact,
                    below_target = not (rate >= target_rate),
                }
            end
        end
    end
    if not pick then
        return nil, "no_spheres"
    end
    pick.already_selected = current ~= nil and pick.id == current
    pick.owned = owned
    return pick
end

function spheres.plan_cycle(owned_ids, current_id, target_id)
    if type(owned_ids) ~= "table" or #owned_ids < 2 then
        return nil, nil
    end
    local cur = normalize_id(current_id)
    local tgt = normalize_id(target_id)
    if not cur or not tgt then
        return nil, nil
    end
    if cur == tgt then
        return nil, 0
    end
    local cur_i, tgt_i
    for i, id in ipairs(owned_ids) do
        local canonical = normalize_id(id)
        if canonical == cur then
            cur_i = i
        end
        if canonical == tgt then
            tgt_i = i
        end
    end
    if not cur_i or not tgt_i then
        return nil, nil
    end
    local count = #owned_ids
    local forward = (tgt_i - cur_i) % count
    local backward = (cur_i - tgt_i) % count
    if backward < forward then
        return "previous", backward
    end
    return "next", forward
end

local shortcuts = require("SLib.shortcuts")
function spheres.key_caption(name)
    return shortcuts.caption(name, "2")
end

return spheres
