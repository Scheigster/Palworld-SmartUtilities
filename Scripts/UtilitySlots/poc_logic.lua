-- Pure-Lua logic for PalworldUtilitySlots PoC (offline testable via lupa Lua 5.4).

local poc_logic = {}

local ROLE_BY_SPECIES = {
    -- Glider Pals (patch 0.5.5+: passive glider profile boost while in Otomo)
    Eagle = "glider",
    WindChimes = "glider",
    FlyingManta = "glider",
    NegativeOctopus = "glider",

    -- Carry-weight passive Pals (measurable via InventoryData:GetNowMaxWeight())
    PinkCat = "carry_weight",
    Mutant = "carry_weight",
    KingAlpaca = "carry_weight",
    SakuraSaurus = "carry_weight",
    Yeti = "carry_weight",

    -- Autonomous necklace / collar followers
    DreamDemon = "follower",
    FlowerRabbit = "follower",
    RaijinDaughter = "follower",

    -- Flying mounts
    JetDragon = "flying_mount",
    Horus = "flying_mount",
    IceHorse = "flying_mount",
    BlackGriffon = "flying_mount",
    DarkMechaDragon = "flying_mount",
    RedArmorBird = "flying_mount",
    ThunderBird = "flying_mount",
    BirdDragon = "flying_mount",
    HawkBird = "flying_mount",
    Suzaku = "flying_mount",
    HadesBird = "flying_mount",
    SkyDragon = "flying_mount",
    FairyDragon = "flying_mount",
    BlackMetalDragon = "flying_mount",
    MoonQueen = "flying_mount",
    WhiteAlienDragon = "flying_mount",

    -- Water mounts
    Serpent = "water_mount",
    BlueDragon = "water_mount",
    Umihebi = "water_mount",
    Plesiosaur = "water_mount",
    IceNarwhal = "water_mount",

    -- Ground mounts
    Garm = "ground_mount",
    FengyunDeeper = "ground_mount",
    ThunderDog = "ground_mount",
    FireKirin = "ground_mount",
    Kirin = "ground_mount",
    Deer = "ground_mount",
    Alpaca = "ground_mount",
    Boar = "ground_mount",
    FlameBuffalo = "ground_mount",
    IceDeer = "ground_mount",
    AmaterasuWolf = "ground_mount",
    Kitsun = "ground_mount",
    WeaselDragon = "ground_mount",
    SaintCentaur = "ground_mount",
    BlackCentaur = "ground_mount",
    BlueThunderHorse = "ground_mount",
    FeatherOstrich = "ground_mount",
    PurpleSpider = "ground_mount",
    NightBlueHorse = "ground_mount",
    GoldenHorse = "ground_mount",
    WhiteDeer = "ground_mount",
}

local MOUNT_PRIORITY = {
    flying_mount = 1,
    ground_mount = 2,
    water_mount = 3,
}

local PASSIVE_PRIORITY = {
    glider = 1,
    carry_weight = 2,
    follower = 3,
}

local function normalize_species_id(species_id)
    if type(species_id) ~= "string" or species_id == "" then
        return ""
    end
    local clean = species_id
    clean = clean:gsub("^BOSS_", "")
    clean = clean:gsub("^PREDATOR_", "")
    clean = clean:gsub("^GYM_", "")
    clean = clean:gsub("^RAID_", "")
    return clean
end

function poc_logic.normalize_species_id(species_id)
    return normalize_species_id(species_id)
end

function poc_logic.classify_species(species_id)
    local clean = normalize_species_id(species_id)
    if clean == "" then
        return "other"
    end
    local direct = ROLE_BY_SPECIES[clean]
    if direct then
        return direct
    end
    local base = clean:match("^(.+)_[^_]+$")
    if base and ROLE_BY_SPECIES[base] then
        return ROLE_BY_SPECIES[base]
    end
    return "other"
end

local function matches_preferred(entry, preferred_id)
    if not preferred_id or preferred_id == "" then
        return false
    end
    local target = normalize_species_id(preferred_id):lower()
    local cur = normalize_species_id(entry.species_id):lower()
    if cur == target then
        return true
    end
    local base = cur:match("^(.+)_[^_]+$")
    return base ~= nil and base == target
end

local function pick_best(entries, priority_map, preferred_id, excluded_slot, preferred_species_bonus)
    local best = nil
    local best_score = nil

    for _, entry in ipairs(entries or {}) do
        if entry and entry.slot_index ~= excluded_slot then
            local score
            if matches_preferred(entry, preferred_id) then
                score = 0
            else
                local role = poc_logic.classify_species(entry.species_id)
                score = priority_map[role] or 99
                if preferred_species_bonus then
                    local clean = normalize_species_id(entry.species_id)
                    local base = clean:match("^(.+)_[^_]+$")
                    local bonus = preferred_species_bonus[clean] or (base and preferred_species_bonus[base])
                    if bonus and score < 99 then
                        score = score - bonus
                    end
                end
            end
            local lvl = tonumber(entry.level) or 0
            local better = false
            if best == nil then
                better = true
            elseif score < best_score then
                better = true
            elseif score == best_score and lvl > (tonumber(best.level) or 0) then
                better = true
            end
            if better then
                best = entry
                best_score = score
            end
        end
    end

    return best
end

local PASSIVE_PRIORITY_CARRY_FIRST = {
    carry_weight = 1,
    glider = 2,
    follower = 3,
}

local PASSIVE_PRIORITY_FOLLOWER_FIRST = {
    follower = 1,
    glider = 2,
    carry_weight = 3,
}

local GLIDER_SPECIES_BONUS = {
    Eagle = 0.5,
}

function poc_logic.pick_poc_candidates(palbox_entries, opts)
    local preferred_mount = opts and opts.preferred_mount or nil
    local preferred_passive = opts and opts.preferred_passive or nil
    local prefer_follower = (opts and opts.prefer_follower) == true
    local prefer_carry = (not prefer_follower) and ((opts and opts.prefer_carry_weight) == true)
    local passive_map = prefer_follower and PASSIVE_PRIORITY_FOLLOWER_FIRST
        or (prefer_carry and PASSIVE_PRIORITY_CARRY_FIRST or PASSIVE_PRIORITY)
    local passive_bonus = (not prefer_follower and not prefer_carry) and GLIDER_SPECIES_BONUS or nil

    local mount = pick_best(palbox_entries, MOUNT_PRIORITY, preferred_mount, nil, nil)
    local passive = pick_best(
        palbox_entries,
        passive_map,
        preferred_passive,
        mount and mount.slot_index or nil,
        passive_bonus
    )
    return mount, passive
end

function poc_logic.plan_utility_recall(otomo_entries, base_party_size, selected_slot, spawned_slot, is_riding)
    local base = tonumber(base_party_size) or 5
    local sel = tonumber(selected_slot)
    local spawned = tonumber(spawned_slot)
    local seen = {}
    local slots_to_inactivate = {}

    for _, entry in ipairs(otomo_entries or {}) do
        local idx = entry and tonumber(entry.slot_index) or nil
        if idx and idx >= base then
            if entry.has_actor == true or (spawned ~= nil and idx == spawned) then
                if not seen[idx] then
                    seen[idx] = true
                    slots_to_inactivate[#slots_to_inactivate + 1] = idx
                end
            end
        end
    end

    if spawned ~= nil and spawned >= base and not seen[spawned] then
        seen[spawned] = true
        slots_to_inactivate[#slots_to_inactivate + 1] = spawned
    end

    table.sort(slots_to_inactivate)

    local should_dismount = (is_riding == true)
    local reset_selected_slot = (sel ~= nil and sel >= base)
    local needs_delay = should_dismount or (#slots_to_inactivate > 0)

    return {
        should_dismount = should_dismount,
        reset_selected_slot = reset_selected_slot,
        slots_to_inactivate = slots_to_inactivate,
        needs_delay = needs_delay,
    }
end

function poc_logic.build_evacuation_plan(otomo_entries, palbox_occupied_set, palbox_capacity, base_party_size)
    local base = tonumber(base_party_size) or 5
    local cap = tonumber(palbox_capacity) or 0
    local occupied = palbox_occupied_set or {}

    local utility_entries = {}
    for _, entry in ipairs(otomo_entries or {}) do
        if entry and tonumber(entry.slot_index) and tonumber(entry.slot_index) >= base then
            utility_entries[#utility_entries + 1] = entry
        end
    end
    table.sort(utility_entries, function(a, b)
        return (tonumber(a.slot_index) or 0) < (tonumber(b.slot_index) or 0)
    end)

    local free_slots = {}
    for idx = 0, cap - 1 do
        if not occupied[idx] then
            free_slots[#free_slots + 1] = idx
            if #free_slots >= #utility_entries then
                break
            end
        end
    end

    local plan = {}
    local missing = 0
    for i, entry in ipairs(utility_entries) do
        local dest = free_slots[i]
        if dest ~= nil then
            plan[#plan + 1] = {
                from_otomo_slot = entry.slot_index,
                to_palbox_slot = dest,
                species_id = entry.species_id or "",
                display_name = entry.display_name or entry.species_id or ("Slot#" .. tostring(entry.slot_index)),
            }
        else
            missing = missing + 1
        end
    end

    return plan, missing
end

function poc_logic.next_combat_slot(current_slot, direction, base_party_size)
    local base = math.max(1, math.floor(tonumber(base_party_size) or 5))
    local step = (tonumber(direction) or 1) >= 0 and 1 or -1
    local cur = math.floor(tonumber(current_slot) or 0)
    if cur < 0 or cur >= base then
        return step > 0 and 0 or (base - 1)
    end
    return (cur + step) % base
end

function poc_logic.srgb_to_linear(r, g, b, a)
    local function ch(v)
        local c = math.max(0.0, math.min(1.0, (tonumber(v) or 0) / 255.0))
        if c <= 0.04045 then
            return c / 12.92
        end
        return ((c + 0.055) / 1.055) ^ 2.4
    end
    return {
        R = ch(r),
        G = ch(g),
        B = ch(b),
        A = a == nil and 1.0 or tonumber(a) or 1.0,
    }
end

function poc_logic.format_report(tag, timestamp, sections)
    local out = {
        string.format("============================================================"),
        string.format("PalworldUtilitySlots PoC Report [%s] - %s", tostring(tag or "RUN"), tostring(timestamp or "")),
        string.format("============================================================"),
    }

    for _, sec in ipairs(sections or {}) do
        out[#out + 1] = ""
        out[#out + 1] = "=== " .. tostring(sec.title or "SECTION") .. " ==="
        for _, line in ipairs(sec.lines or {}) do
            out[#out + 1] = tostring(line)
        end
    end

    out[#out + 1] = ""
    return table.concat(out, "\n")
end

return poc_logic
