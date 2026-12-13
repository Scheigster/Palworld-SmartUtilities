local slots = require("UtilitySlots.tool_slots")
local resource = {}
local reach_cm = 500

-- Palworld spells the harvestable blueprint families "Damagable".
function resource.role(actor, component, mesh, index)
    if actor:match("^BP_MapObject_DamagableRock%d+_C$") or actor == "PalMapObjectWeakPointOre" then
        return "pickaxe"
    end
    if actor:match("^BP_MapObject_DamagableTree_%w+_C$") or actor:match("^BP_MapObject_DamagableWood%d+_C$") then
        return "axe"
    end
    if component == "PalFoliageISMComponent" and index and index >= 0 then
        local name = mesh:lower()
        if name:find("unbreak") or name:find("stump") or name:find("fallen") or name:find("branch") then return end
        if name:find("tree") or name:match("^sm_b07_pine_") or name:find("_coco_palm_") then return "axe" end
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
