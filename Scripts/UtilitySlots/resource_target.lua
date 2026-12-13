local slots = require("UtilitySlots.tool_slots")
local resource = {}
local reach_cm = 500

function resource.is_foliage(component)
    return component == "PalFoliageISMComponentBase" or component == "PalFoliageISMComponent"
end

-- Several SpeedTree meshes omit "tree" from the asset name.
local tree_families = {
    "oak_white_desktop_", "spruce_norway_desktop_", "banyan_hero_forest_", "palm_yucca_desktop_",
    "bamboo_2_hero_", "bamboo_4_hero_", "sm_pal_b07_bamboo_2_hero_", "sm_pal_b07_ginkgo_biloba_",
    "b05_ginkgo_biloba_", "sm_b07_pine_",
}

-- Palworld spells the harvestable blueprint families "Damagable".
function resource.role(actor, component, mesh, index)
    if actor:match("^BP_MapObject_DamagableRock%d+_C$") or actor == "PalMapObjectWeakPointOre" then
        return "pickaxe"
    end
    if actor:match("^BP_MapObject_DamagableTree_%w+_C$") or actor:match("^BP_MapObject_DamagableWood%d+_C$") then
        return "axe"
    end
    if resource.is_foliage(component) and index and index >= 0 then
        local name = mesh:lower()
        if name:find("unbreak") or name:find("stump") or name:find("fallen")
            or name:find("branch") or name:find("brokentree") then return end
        if name:find("tree") or name:find("_coco_palm_") then return "axe" end
        for _, prefix in ipairs(tree_families) do
            if name:sub(1, #prefix) == prefix then return "axe" end
        end
    end
end

function resource.in_range(player, hit)
    return (hit.X - player.X)^2 + (hit.Y - player.Y)^2 + (hit.Z - player.Z)^2 <= reach_cm^2
end

function resource.can_draw(state, role)
    if not state or state.size ~= 10 or slots.blocked(state) or state.held ~= state.selected then return false end
    local stored = state.items[slots.by_key[role].home]
    return stored.id and slots.role(stored.name) == role and slots.role(state.items[state.index].name) ~= role
end

return resource
