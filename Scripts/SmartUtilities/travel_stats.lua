local travel = {}

-- DT_PassiveSkill_Main, Palworld 1.1. FName casing depends on load order.
local movement =
    { movespeed_up_1 = 10, movespeed_up_2 = 20, movespeed_up_3 = 30, legend = 20, worldtree_movespeed = 50 }
local swimming = { swimspeed_up_1 = 30, swimspeed_up_2 = 40, swimspeed_up_3 = 50 }
local stamina = { stamina_up_1 = 50, stamina_up_2 = 25, stamina_up_3 = 75, stamina_down_1 = -25 }

local function positive(value)
    if type(value) == "number" and value > 0 and value < math.huge then
        return value
    end
end

local function adjusted(value, bonus)
    if positive(value) then
        return value * (100 + bonus) / 100
    end
end

local function best_bonus(...)
    local bonuses = {}
    for _, group in ipairs({ ... }) do
        for _, bonus in pairs(group) do
            if bonus > 0 then
                bonuses[#bonuses + 1] = bonus
            end
        end
    end
    table.sort(bonuses, function(a, b)
        return a > b
    end)
    local total = 0
    for i = 1, math.min(4, #bonuses) do
        total = total + bonuses[i]
    end
    return total
end

-- Independent speed and stamina records across vanilla mounts, including hybrids.
-- DT_PalMonsterParameter (1.1), plus BP_Glider_Eagle_Tier4.
local sprint, swim, endurance = best_bonus(movement), best_bonus(movement, swimming), best_bonus(stamina)
local records = {
    ground_mount = { adjusted(1900, sprint), adjusted(400, endurance) },
    flying_mount = { adjusted(3300, sprint), adjusted(350, endurance) },
    water_mount = { adjusted(3000, swim), adjusted(410, endurance) },
    glider = { 1700, 5 },
}

function travel.fractions(key, speed, reserve)
    local record = records[key]
    return math.min(1, (speed or 0) / record[1]), math.min(1, (reserve or 0) / record[2])
end

function travel.values(pal, key)
    if key == "glider" then
        return positive(pal.glide), positive(pal.rank)
    end
    local water = key == "water_mount"
    local speed_bonus, stamina_bonus = 0, 0
    for _, skill in ipairs(pal.passives or {}) do
        local id = skill:lower()
        speed_bonus = speed_bonus + (movement[id] or 0)
        if water then
            speed_bonus = speed_bonus + (swimming[id] or 0)
        end
        stamina_bonus = stamina_bonus + (stamina[id] or 0)
    end
    local base = pal.sprint
    if water then
        base = pal.swim_dash
    end
    return adjusted(base, speed_bonus), adjusted(pal.stamina, stamina_bonus)
end

return travel
