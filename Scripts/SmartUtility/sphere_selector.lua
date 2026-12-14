local spheres = {
    reach_cm = 12000,
    list = {
        { id = "PalSphere", key = "sphere_pal", power = 7 },
        { id = "PalSphere_Mega", key = "sphere_mega", power = 14 },
        { id = "PalSphere_Giga", key = "sphere_giga", power = 20 },
        { id = "PalSphere_Tera", key = "sphere_tera", power = 26 },
        { id = "PalSphere_Master", key = "sphere_master", power = 32 },
        { id = "PalSphere_Legend", key = "sphere_legend", power = 37 },
        { id = "PalSphere_Ultimate", key = "sphere_ultimate", power = 43 },
        { id = "PalSphere_Exotic", key = "sphere_exotic", power = 48 },
        { id = "PalSphere_Ancient_1", key = "sphere_ancient_1", power = 52 },
        { id = "PalSphere_Ancient_2", key = "sphere_ancient_2", power = 56 },
    },
    by_id = {},
}

local by_lower = {}
for i, entry in ipairs(spheres.list) do
    entry.tier = i
    spheres.by_id[entry.id] = entry
    by_lower[entry.id:lower()] = entry
end

local function normalize_id(id)
    if type(id) ~= "string" then return nil end
    local trimmed = id:match("^%s*(.-)%s*$")
    if trimmed == "" then return nil end
    local found = spheres.by_id[trimmed] or by_lower[trimmed:lower()]
    return found and found.id or trimmed
end
spheres.normalize_id = normalize_id

function spheres.find(id)
    local canonical = normalize_id(id)
    return canonical and spheres.by_id[canonical] or nil
end

local function clamp(value, lo, hi)
    if value < lo then return lo end
    if value > hi then return hi end
    return value
end

local function fraction(value, fallback)
    if type(value) ~= "number" then return fallback end
    if value > 1 then value = value / 100 end
    return clamp(value, 0, 1)
end

function spheres.estimate_rate(pal, sphere, bonuses)
    if type(pal) ~= "table" or type(sphere) ~= "table" then return 0, false end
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
    if world_rate and world_rate > 0 then rate = rate * world_rate end
    return clamp(rate, 0.01, 1.0), false
end

function spheres.choose(pal, owned_counts, current_id, opts)
    if type(pal) ~= "table" or type(owned_counts) ~= "table" then return nil, "invalid_target" end
    opts = type(opts) == "table" and opts or {}
    local target_rate = fraction(opts.target_rate, 0.65)
    local min_rate = fraction(opts.min_rate, 0.15)
    local current = normalize_id(current_id)
    local owned, candidates = {}, {}
    for _, def in ipairs(spheres.list) do
        local count = tonumber(owned_counts[def.id]) or 0
        if count > 0 then
            owned[#owned + 1] = def.id
            local rate, exact = spheres.estimate_rate(pal, def, opts.bonuses)
            candidates[#candidates + 1] = {
                id = def.id, key = def.key, tier = def.tier, count = math.floor(count),
                rate = rate, exact = exact,
            }
        end
    end
    if #candidates < 2 then return nil, "few_spheres" end
    local pick
    for _, item in ipairs(candidates) do
        if item.rate >= target_rate then
            pick = item
            pick.below_target = false
            break
        end
    end
    if not pick then
        local strongest = candidates[#candidates]
        if strongest.rate < min_rate then
            return nil, "rate_too_low", strongest
        end
        pick = strongest
        pick.below_target = true
    end
    pick.already_selected = current ~= nil and pick.id == current
    pick.owned = owned
    return pick
end

function spheres.plan_cycle(owned_ids, current_id, target_id)
    if type(owned_ids) ~= "table" or #owned_ids < 2 then return nil, nil end
    local cur = normalize_id(current_id)
    local tgt = normalize_id(target_id)
    if not cur or not tgt then return nil, nil end
    if cur == tgt then return nil, 0 end
    local cur_i, tgt_i
    for i, id in ipairs(owned_ids) do
        local canonical = normalize_id(id)
        if canonical == cur then cur_i = i end
        if canonical == tgt then tgt_i = i end
    end
    if not cur_i or not tgt_i then return nil, nil end
    local count = #owned_ids
    local forward = (tgt_i - cur_i) % count
    local backward = (cur_i - tgt_i) % count
    if backward < forward then return "previous", backward end
    return "next", forward
end

local captions = {
    Zero = "0", One = "1", Two = "2", Three = "3", Four = "4",
    Five = "5", Six = "6", Seven = "7", Eight = "8", Nine = "9",
    NumPadZero = "N0", NumPadOne = "N1", NumPadTwo = "N2", NumPadThree = "N3", NumPadFour = "N4",
    NumPadFive = "N5", NumPadSix = "N6", NumPadSeven = "N7", NumPadEight = "N8", NumPadNine = "N9",
    E_AccentAigu = "2", EAcute = "2", eacute = "2", ["é"] = "2",
    MouseScrollUp = "MW↑", MouseScrollDown = "MW↓",
    MiddleMouseButton = "MMB", ThumbMouseButton = "M4", ThumbMouseButton2 = "M5",
}

function spheres.key_caption(key_name)
    if type(key_name) ~= "string" then return "2" end
    local trimmed = key_name:match("^%s*(.-)%s*$")
    if trimmed == "" or trimmed == "None" then return "2" end
    if captions[trimmed] then return captions[trimmed] end
    if #trimmed == 1 then return trimmed:upper() end
    return trimmed:sub(1, 4)
end

return spheres
