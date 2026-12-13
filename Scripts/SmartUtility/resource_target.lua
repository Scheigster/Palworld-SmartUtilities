local slots = require("SmartUtility.tool_slots")
local resource = {}
local reach_cm = 500
resource.reach_cm = reach_cm
resource.scan_cm = 600
resource.retain_cm = 550
-- Provisional shore range until the rod's native cast limit is confirmed in game.
local fishing_reach_cm = 1500

function resource.is_foliage(component)
    return component == "PalFoliageISMComponentBase" or component == "PalFoliageISMComponent"
end

function resource.same(a, b)
    return a and b and a.id == b.id and a.key == b.key and a.role == b.role
end

-- Several SpeedTree and biome meshes omit "tree" from the asset name.
local tree_families = {
    "oak_white_desktop_", "spruce_norway_desktop_", "banyan_hero_forest_", "palm_yucca_desktop_",
    "cypress_italian_", "bamboo_2_hero_", "bamboo_4_hero_", "sm_pal_b07_bamboo_2_hero_",
    "sm_pal_b00_bamboo_", "sm_b07_pine_",
}

local pickaxe_actors = {
    PalMapObjectWeakPointOre = true,
    BP_MapObject_MeteorDrop_Damagable_C = true,
    BP_MapObject_Yakushima_Crystal_C = true,
}

-- Palworld spells the harvestable blueprint families "Damagable".
function resource.role(actor, component, mesh, index)
    if pickaxe_actors[actor]
        or actor:match("^BP_MapObject_DamagableRock%d+_C$")
        or actor:match("^BP_MapObject_DamagableBone%d+_C$") then
        return "pickaxe"
    end
    if actor:match("^BP_MapObject_DamagableTree_%w+_C$") or actor:match("^BP_MapObject_DamagableWood%d+_C$") then
        return "axe"
    end
    if resource.is_foliage(component) and index and index >= 0 then
        local name = mesh:lower()
        if name == "brokentree01" then return "axe" end
        if name:find("unbreak") or name:find("stump") or name:find("fallen")
            or name:find("branch") or name:find("brokentree")
            or name:find("grass") or name:find("ground_root") then return end
        if name:find("tree") or name:find("_coco_palm_") or name:find("ginkgo_biloba")
            or name:find("mushroom") or name:find("mashroom") then return "axe" end
        for _, prefix in ipairs(tree_families) do
            if name:sub(1, #prefix) == prefix then return "axe" end
        end
    end
end

local function distance_squared(a, b)
    return (a.X - b.X)^2 + (a.Y - b.Y)^2 + (a.Z - b.Z)^2
end

function resource.in_range(player, hit)
    return distance_squared(player, hit) <= reach_cm^2
end

function resource.distance(player, point)
    return math.sqrt(distance_squared(player, point))
end

function resource.fishing_range(player, point)
    local distance = resource.distance(player, point)
    return distance <= fishing_reach_cm, distance
end

function resource.fishing_radius(width, height, over_water)
    return math.min(width, height) * (over_water and 0.20 or 0.05)
end

function resource.reticle_distance(pos, width, height)
    return math.sqrt((pos.X - width / 2)^2 + (pos.Y - height / 2)^2)
end

function resource.sweep_end(player, origin, limit)
    -- Never sweep beyond the first obstacle or farther than the camera offset plus tool reach.
    local length = math.sqrt(distance_squared(origin, limit))
    local max_length = math.sqrt(distance_squared(origin, player)) + reach_cm
    local scale = length > max_length and max_length / length or 1
    return {
        X = origin.X + (limit.X - origin.X) * scale,
        Y = origin.Y + (limit.Y - origin.Y) * scale,
        Z = origin.Z + (limit.Z - origin.Z) * scale,
    }
end

function resource.shoulder_sweep(player, origin, limit, yaw, margin, camera_margin, lane)
    local fx, fy = math.cos(yaw), math.sin(yaw)
    local dx, dy = player.X - origin.X, player.Y - origin.Y
    local depth = dx * fx + dy * fy
    local offset = -dx * fy + dy * fx
    local length = (limit.X - origin.X) * fx + (limit.Y - origin.Y) * fy
    if depth < 0 or length <= depth or math.abs(offset) < 1 then return end

    -- Span both aim lines, with extra room beyond the reticle for thin trunks.
    local direction = offset < 0 and -1 or 1
    local shift = (offset + direction * (margin - camera_margin)) / 2
    local width = (math.abs(offset) + margin + camera_margin) / 2
    local finish_depth = length
    if lane == "close" then
        -- Recover a surface before the normal sweeps start inside a nearby trunk.
        finish_depth = math.min(length, depth + 35)
        depth = math.max(0, depth - 85)
        shift = offset / 2
        width = math.abs(shift) + 50
    elseif lane then
        -- Leave the pawn's immediate surroundings and probe each sightline separately.
        depth = depth + 35
        if length <= depth then return end
        shift = lane == "player" and offset or 0
        width = 50
    end
    local x, y = origin.X - fy * shift, origin.Y + fx * shift
    return {
        start = { X = x + fx * depth, Y = y + fy * depth, Z = origin.Z + (limit.Z - origin.Z) * depth / length },
        finish = { X = x + fx * finish_depth, Y = y + fy * finish_depth,
            Z = origin.Z + (limit.Z - origin.Z) * finish_depth / length },
        half = { X = 1, Y = width, Z = margin },
        offset = offset,
    }
end

function resource.beside_or_ahead(player, point, yaw)
    -- A trunk beside the pawn can have its camera-facing bark slightly behind the pawn's center.
    return (point.X - player.X) * math.cos(yaw) + (point.Y - player.Y) * math.sin(yaw) >= -25
end

function resource.can_draw(state, role)
    if not state then return false, "aim_failed" end
    local blocked = slots.blocked(state)
    if blocked then return false, blocked end
    if state.held ~= state.selected then return false, "aim_wait" end
    if slots.role(state.items[state.index].name) == role then return false, "aim_held" end
    if state.size ~= 10 then return false, "aim_missing" end
    local stored = state.items[slots.by_key[role].home]
    if not stored.id or slots.role(stored.name) ~= role then return false, "aim_missing" end
    return true
end

return resource
