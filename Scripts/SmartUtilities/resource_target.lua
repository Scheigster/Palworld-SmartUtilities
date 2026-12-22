local slots = require("SmartUtilities.tool_slots")
local resource = { reach_cm = 500, scan_cm = 600, retain_cm = 550 }
-- Detection only. Palworld still controls the cast.
resource.water_reach_cm = 2500
resource.direct_fishing_reach_cm = 1500

function resource.is_foliage(component)
    return component == "PalFoliageISMComponentBase" or component == "PalFoliageISMComponent"
end

function resource.same(a, b)
    return a and b and a.id == b.id and a.key == b.key and a.role == b.role
end

-- Several SpeedTree and biome meshes omit "tree" from the asset name.
local tree_families = {
    "oak_white_desktop_",
    "spruce_norway_desktop_",
    "banyan_hero_forest_",
    "palm_yucca_desktop_",
    "cypress_italian_",
    "bamboo_2_hero_",
    "bamboo_4_hero_",
    "sm_pal_b07_bamboo_2_hero_",
    "sm_pal_b00_bamboo_",
    "sm_b07_pine_",
}

local pickaxe_actors = {
    PalMapObjectWeakPointOre = true,
    BP_MapObject_MeteorDrop_Damagable_C = true,
    BP_MapObject_Yakushima_Crystal_C = true,
}

-- Palworld spells the harvestable blueprint families "Damagable".
function resource.role(actor, component, mesh, index)
    if
        pickaxe_actors[actor]
        or actor:match("^BP_MapObject_DamagableRock%d+_C$")
        or actor:match("^BP_MapObject_DamagableBone%d+_C$")
    then
        return "pickaxe"
    end
    if actor:match("^BP_MapObject_DamagableTree_%w+_C$") or actor:match("^BP_MapObject_DamagableWood%d+_C$") then
        return "axe"
    end
    if resource.is_foliage(component) and index and index >= 0 then
        local name = mesh:lower()
        if name == "brokentree01" then
            return "axe", "stump"
        end
        if
            name:find("unbreak")
            or name:find("stump")
            or name:find("fallen")
            or name:find("branch")
            or name:find("brokentree")
            or name:find("grass")
            or name:find("ground_root")
        then
            return
        end
        if
            name:find("tree")
            or name:find("_coco_palm_")
            or name:find("ginkgo_biloba")
            or name:find("mushroom")
            or name:find("mashroom")
        then
            return "axe"
        end
        for _, prefix in ipairs(tree_families) do
            if name:sub(1, #prefix) == prefix then
                return "axe"
            end
        end
    end
end

function resource.distance(a, b)
    return math.sqrt((a.X - b.X) ^ 2 + (a.Y - b.Y) ^ 2 + (a.Z - b.Z) ^ 2)
end

function resource.fishing_range(player, point, over_water)
    local distance = resource.distance(player, point)
    return distance <= (over_water and resource.water_reach_cm or resource.direct_fishing_reach_cm), distance
end

function resource.fishing_radius(width, height, over_water)
    return math.min(width, height) * (over_water and 0.30 or 0.05)
end

function resource.can_draw(state, role, borrowed_home)
    if not state then
        return false, "aim_failed"
    end
    local blocked = slots.blocked(state, "tool_" .. role)
    if blocked then
        return false, blocked
    end
    if state.held ~= state.selected then
        return false, "aim_wait"
    end
    if state.selected and slots.covers(state.items[state.index].name, role) then
        return false, "aim_held"
    end
    local resolved = slots.resolve_context(state, role, borrowed_home)
    if not resolved then
        return false, "aim_missing"
    end
    return true, nil, resolved
end

return resource
