local ue = require("SLib.ue4ss_read")
local resource = require("SmartUtilities.resource_target")
local scanner = {}
local radius = resource.scan_cm

function scanner.near_water(lib, pawn, player)
    -- Palworld 1.1 object queries: SimpleWater (6) and FishingSpot (13).
    -- An unsupported query must not disable direct shadow detection.
    return ue.safe(function()
        return lib:SphereOverlapActors(pawn, player, resource.direct_fishing_reach_cm, { 6, 13 }, nil, { pawn }, {})
    end) ~= false
end

local function each(array, visit)
    if type(array) == "table" and not array.ForEach then
        for _, value in pairs(array) do
            visit(ue.unwrap(value))
        end
    else
        array:ForEach(function(_, value)
            visit(ue.unwrap(value))
        end)
    end
end

local function instance_point(component, index, kind)
    local transform = {}
    if not component:GetInstanceTransform(index, transform, true) then
        return
    end
    local base = transform.Translation
    local scale = transform.Scale3D
    if scale and scale.Z == 0 then
        return
    end
    local height = kind == "stump" and 60 or 120
    return { X = base.X, Y = base.Y, Z = base.Z + height }
end

local function actor_point(actor, role)
    local center, extent = {}, {}
    local bounds = ue.safe(function()
        actor:GetActorBounds(true, center, extent, false)
        return center.X and extent.Z
    end)
    if bounds and bounds > 0 then
        local height = role == "axe" and math.min(120, bounds) or bounds * 1.2
        return { X = center.X, Y = center.Y, Z = center.Z - bounds + height }
    end
    local base = actor:K2_GetActorLocation()
    return { X = base.X, Y = base.Y, Z = base.Z + (role == "axe" and 120 or 40) }
end

-- Only copied world positions and scalar identifiers leave the game-thread scan.
function scanner.collect(lib, pawn, player, class_name, text, report)
    local components, items, invalid, seen = {}, {}, {}, {}
    local ok = lib:SphereOverlapComponents(pawn, player, radius, { 0, 1, 3, 5 }, nil, { pawn }, components)
    if ok == false then
        return items, invalid
    end
    if ok ~= true then
        error("SphereOverlapComponents unavailable")
    end
    local inspected = 0
    local function add(id, role, kind, point, instanced, actor_class)
        if not point then
            invalid[id] = "removed"
            return
        end
        local distance = resource.distance(player, point)
        if distance <= radius then
            -- A removed foliage instance can hand its index to a different tree.
            local key = instanced and string.format("%s@%.0f/%.0f/%.0f", id, point.X, point.Y, point.Z) or id
            items[#items + 1] = {
                id = id,
                key = key,
                role = role,
                kind = kind,
                point = point,
                actor_class = actor_class,
                scan_distance = distance,
            }
        else
            invalid[id] = "distant"
        end
    end
    local function inspect(component)
        if not ue.valid(component) then
            return
        end
        inspected = inspected + 1
        local class = class_name(component)
        if resource.is_foliage(class) then
            local mesh = ue.safe(function()
                return component.StaticMesh
            end)
            if not ue.valid(mesh) then
                mesh = component:GetStaticMesh()
            end
            if not ue.valid(mesh) then
                return
            end
            local name = text(mesh:GetFName())
            local role, kind = resource.role("", class, name, 0)
            if not role then
                return
            end
            local prefix = component:GetAddress() .. "/"
            each(component:GetInstancesOverlappingSphere(player, radius, true), function(index)
                if type(index) ~= "number" or index < 0 then
                    return
                end
                add(prefix .. index, role, kind or role, instance_point(component, index, kind), true)
            end)
        else
            local actor = component:GetOwner()
            local id = ue.address(actor)
            if not id or seen[id] then
                return
            end
            seen[id] = true
            local actor_class = class_name(actor)
            local role = resource.role(actor_class, class, "", -1)
            if not role then
                return
            end
            if
                actor.bHidden == true
                or ue.safe(function()
                    return actor:IsActorBeingDestroyed()
                end)
            then
                invalid[id] = "removed"
                return
            end
            add(id, role, role, actor_point(actor, role), false, actor_class)
        end
    end
    local incomplete = false
    each(components, function(component)
        local success, err = pcall(inspect, component)
        if not success then
            incomplete = true
            if report then
                report("Nearby component skipped: %s", tostring(err))
            end
        end
    end)
    return items, invalid, incomplete or inspected == 0
end

return scanner
