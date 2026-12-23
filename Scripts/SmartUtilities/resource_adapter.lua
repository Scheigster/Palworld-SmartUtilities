local hud = require("SLib.hud")
local ue = require("SLib.ue4ss_read")
local resource = require("SmartUtilities.resource_target")
local scanner = require("SmartUtilities.resource_scanner")
local safe, is_valid = ue.safe, ue.valid

local engine
local adapter = {}

local function hidden_ore_mesh(comp, kind)
    -- Collision-only shapes can be hidden even on a live deposit.
    return kind == "StaticMeshComponent"
        and safe(function()
            return comp.bHiddenInGame == true or comp.bVisible == false
        end)
end

local function resource_id(foliage, comp, actor, instance)
    if not foliage then
        return ue.address(actor)
    end
    local address = ue.address(comp)
    if address and instance ~= nil then
        return address .. "/" .. tostring(instance)
    end
end

local function classify_hit(hit, player, report, aim)
    local point = hit.ImpactPoint
    local distance = resource.distance(player, point)
    local in_range = distance <= resource.reach_cm
    if not in_range and not report then
        return
    end
    local comp = engine.hit_object(hit.Component)
    local actor = engine.hit_actor(hit, comp)
    local actor_class, component_class = engine.class_name_of(actor), engine.class_name_of(comp)
    local foliage = resource.is_foliage(component_class)
    local mesh = comp and safe(function()
        return comp.StaticMesh
    end)
    if foliage and not is_valid(mesh) then
        mesh = safe(function()
            return comp:GetStaticMesh()
        end)
    end
    local name = is_valid(mesh) and engine.to_text(mesh:GetFName()) or ""
    local role, detail = resource.role(actor_class, component_class, name, hit.Item)
    if role == "pickaxe" and hidden_ore_mesh(comp, component_class) then
        role = nil
    end
    if aim then
        aim.distance = distance
        aim.kind = detail or role
        if not role then
            local ground = component_class == "LandscapeHeightfieldCollisionComponent"
                or actor_class == "LandscapeStreamingProxy"
            aim.kind = ground and "ground" or actor_class == "BP_SimpleWater_C" and "water" or "obstacle"
            aim.reason = "aim_" .. aim.kind .. "_hint"
        elseif not in_range then
            aim.reason = "aim_far"
        end
    end
    if report then
        report(
            "Tool aim: source=ray actor=%s component=%s mesh=%s item=%s in_range=%s role=%s",
            actor_class,
            component_class,
            name,
            tostring(hit.Item),
            tostring(in_range),
            role or "none"
        )
    end
    if not in_range or not role then
        return
    end
    local id = resource_id(foliage, comp, actor, hit.Item)
    if not id then
        return
    end
    -- HitResult belongs to the call. Keep only the identity and a copy of the world position.
    return {
        role = role,
        kind = detail or role,
        id = id,
        actor_class = actor_class,
        point = { X = point.X, Y = point.Y, Z = point.Z },
    }
end

local fish_cache
function adapter.clear_resource_cache()
    fish_cache = nil
end

-- This cache only avoids actor discovery. Visibility and reach are read again for the current pawn.
local function fish_current(ctx)
    return fish_cache
        and fish_cache.pawn == ctx.pawn_id
        and fish_cache.token == ctx.token
        and os.clock() < fish_cache.expires
end

local function fishing_actors(ctx, refresh, over_water)
    -- FindAllOf walks the global object array. Cache discovery only, never visibility or position.
    if refresh or not fish_current(ctx) then
        fish_cache = {
            pawn = ctx.pawn_id,
            token = ctx.token,
            expires = os.clock() + 1,
            shadows = safe(function()
                return FindAllOf("PalFishShadow")
            end) or {},
        }
    end
    -- The salvage mesh can be non-blocking. Both barrel ranks own this component.
    if over_water and not fish_cache.barrels then
        fish_cache.barrels = {}
        local parts = safe(function()
            return FindAllOf("PalMapObjectTreasureBoxSalvageParameterComponent")
        end)
        for _, part in ipairs(parts or {}) do
            local actor = is_valid(part) and safe(function()
                return part:GetOwner()
            end)
            if is_valid(actor) then
                table.insert(fish_cache.barrels, actor)
            end
        end
    end
    return fish_cache.shadows, over_water and fish_cache.barrels or {}
end

function adapter.refresh_fishing(ctx, water)
    fishing_actors(ctx, false, water)
end

local function report_fishing(ctx, shadows, barrels, report)
    local fishing = engine.fishing_component(ctx, engine.equipment_owner(ctx.pc, ctx.pawn))
    local rod = fishing and safe(function()
        return fishing:GetFishingRodModule()
    end)
    local native = is_valid(rod) and safe(function()
        return rod:GetTargetFishShadow()
    end)
    report(
        "Fishing aim: shadows=%d barrels=%d component=%s module=%s native=%s",
        #shadows,
        #barrels,
        tostring(fishing ~= nil),
        tostring(is_valid(rod)),
        tostring(is_valid(native) and native:GetAddress() or "none")
    )
end

local function viewport(ctx, view)
    if view.layout == nil then
        local layout = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
        view.layout = is_valid(layout) and layout or false
        if view.layout then
            view.width, view.height = ue.viewport(view.layout, ctx.pc)
        end
    end
    return view.layout, view.width, view.height
end

local function closest_to_reticle(ctx, view, surface, class, report, ignore, defer)
    local player, origin, lib = view.player, view.camera, view.lib
    local direct_barrel = class:match("^BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank%d+_C$") ~= nil
    local over_water = class == "BP_SimpleWater_C"
    local shadows, barrels
    if direct_barrel then
        shadows, barrels = {}, { surface }
    elseif defer and (not fish_current(ctx) or (over_water and not fish_cache.barrels)) then
        return nil, over_water
    else
        shadows, barrels = fishing_actors(ctx, report, over_water)
    end
    if report then
        report_fishing(ctx, shadows, barrels, report)
    end
    if #shadows == 0 and #barrels == 0 then
        return
    end
    -- The shadow can lie below the water mesh. Keep banks and other scenery in the sight trace.
    if over_water then
        ignore[#ignore + 1] = surface
    end
    local world = ctx.pawn:GetWorld()
    if not is_valid(world) then
        return
    end
    local layout, width, height = viewport(ctx, view)
    if not layout or not width then
        return
    end
    ---@cast layout SU.Layout
    local world_id = world:GetAddress()
    local water_target = over_water or direct_barrel
    local radius = resource.fishing_radius(width, height, water_target)
    if radius <= 0 then
        return
    end
    local best, nearest, failure
    local function consider(actor, kind)
        local loc = actor:K2_GetActorLocation()
        local in_range, distance = resource.fishing_range(player, loc, water_target)
        if not in_range and not report then
            return
        end
        local owner = actor:GetWorld()
        if not is_valid(owner) or owner:GetAddress() ~= world_id then
            return
        end
        if not in_range then
            return distance, "out of range"
        end
        if actor.bHidden ~= false or actor:IsActorBeingDestroyed() ~= false then
            return distance, "hidden or despawning"
        end
        local point = { X = loc.X, Y = loc.Y, Z = loc.Z }
        local pos = {}
        if not layout:ProjectWorldLocationToWidgetPosition(ctx.pc, point, pos, true) then
            return distance, "projection failed"
        end
        local offset = hud.reticle_distance(pos.ScreenPosition or pos, width, height)
        if offset > radius then
            return distance, "off reticle", offset
        end
        if best and offset >= best.offset then
            return
        end
        local sight = {}
        -- A direct hit already confirms visibility. The barrel origin can be below the water.
        local blocked = not direct_barrel
            and lib:LineTraceSingle(
                ctx.pawn,
                origin,
                point,
                0,
                false,
                ignore,
                0,
                sight,
                true,
                engine.trace_color,
                engine.trace_color,
                0
            )
        if blocked ~= false then
            local obstacle = engine.hit_actor(sight, engine.hit_object(sight.Component))
            if not is_valid(obstacle) or obstacle:GetAddress() ~= actor:GetAddress() then
                if report then
                    return distance, "blocked=" .. engine.class_name_of(obstacle), offset
                end
                return
            end
        end
        best =
            { role = "rod", kind = kind, id = actor:GetAddress(), point = point, offset = offset, distance = distance }
    end
    local function inspect_fishing_target(actor, kind)
        if is_valid(actor) then
            local ok, distance, reason, offset = pcall(consider, actor, kind)
            if not ok then
                failure = distance
            elseif report and distance then
                -- Prefer the closest projected target. Fall back to player distance if none projects.
                if
                    not nearest
                    or (offset and (not nearest.offset or offset < nearest.offset))
                    or (not offset and not nearest.offset and distance < nearest.distance)
                then
                    nearest = { distance = distance, reason = reason, offset = offset }
                end
            end
        end
    end
    for _, actor in ipairs(barrels) do
        inspect_fishing_target(actor, "salvage")
    end
    for _, actor in ipairs(shadows) do
        inspect_fishing_target(actor, "rod")
    end
    if report then
        if failure then
            report("Fishing aim failed: %s", tostring(failure))
        end
        if best then
            report(
                "Fishing aim: role=rod kind=%s id=%s distance=%.0f cm offset=%.1f radius=%.1f",
                best.kind,
                tostring(best.id),
                best.distance,
                best.offset,
                radius
            )
        elseif nearest and nearest.offset then
            report(
                "Fishing aim: closest to reticle distance=%.0f cm %s offset=%.1f radius=%.1f",
                nearest.distance,
                nearest.reason,
                nearest.offset,
                radius
            )
        elseif nearest then
            report("Fishing aim: nearest=%.0f cm %s", nearest.distance, nearest.reason)
        end
    end
    return best
end

function adapter.resource_sight(view, item)
    local lib, pawn, player = view.lib, view.pawn, view.player
    local point = item.point
    local result = "blocked"
    for _, height in ipairs({ 40, 0 }) do
        local from = { X = player.X, Y = player.Y, Z = player.Z + height }
        local hit = {}
        local blocked = lib:LineTraceSingle(
            pawn,
            from,
            point,
            0,
            false,
            {},
            0,
            hit,
            true,
            engine.trace_color,
            engine.trace_color,
            0
        )
        if blocked == false then
            -- An ore actor can still overlap the scan after its mineable collision is gone.
            if item.role ~= "pickaxe" then
                return "clear"
            end
            if result == "blocked" then
                result = "no_contact"
            end
        elseif blocked then
            local comp = engine.hit_object(hit.Component)
            local kind = engine.class_name_of(comp)
            local foliage = resource.is_foliage(kind)
            local id = resource_id(foliage, comp, not foliage and engine.hit_actor(hit, comp), hit.Item)
            if id and id == item.id then
                if item.role ~= "pickaxe" or not hidden_ore_mesh(comp, kind) then
                    return "contact", kind
                end
                result = "hidden"
            end
        end
    end
    return result
end

local function pawn_sweeps(lib, pawn, player, yaw, items, invalid)
    local seen = {}
    for _, item in ipairs(items) do
        seen[item.id] = true
    end
    local start = { X = player.X, Y = player.Y, Z = player.Z + 30 }
    for _, offset in ipairs({ 0, -25, 25, -50, 50, -75, 75, -100, 100 }) do
        local angle = math.rad(yaw + offset)
        local finish = {
            X = start.X + resource.scan_cm * math.cos(angle),
            Y = start.Y + resource.scan_cm * math.sin(angle),
            Z = start.Z,
        }
        local hit = {}
        if
            lib:SphereTraceSingle(
                pawn,
                start,
                finish,
                32,
                0,
                false,
                {},
                0,
                hit,
                true,
                engine.trace_color,
                engine.trace_color,
                0
            ) and not hit.bStartPenetrating
        then
            local item = classify_hit(hit, player)
            if item and not seen[item.id] and not invalid[item.id] then
                seen[item.id] = true
                items[#items + 1] = item
            end
        end
    end
end

-- The view holds UObjects. It belongs to the current call and must never be kept across ticks.
function adapter.resource_view(ctx)
    if not is_valid(ctx.pc) or not is_valid(ctx.pawn) then
        return
    end
    local pawn = ctx.pc.Pawn
    if not is_valid(pawn) or pawn:GetAddress() ~= ctx.pawn_id then
        return
    end
    local camera = ctx.pc.PlayerCameraManager
    if not is_valid(camera) then
        return
    end
    local motion = engine.movement(ctx)
    local view = { pawn = pawn, riding = motion.riding }
    view.on_foot = not (motion.riding or motion.swimming or motion.falling)
    if not view.on_foot and not view.riding then
        return view
    end
    local lib = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    if not is_valid(lib) then
        return
    end
    ---@cast lib SU.System
    view.lib = lib
    view.camera, view.rotation = camera:GetCameraLocation(), camera:GetCameraRotation()
    view.player = pawn:K2_GetActorLocation()
    return view
end

-- Returns copied items, the ids known to be gone, and whether the scan missed something.
function adapter.nearby_resources(view, report)
    local lib, pawn, player = view.lib, view.pawn, view.player
    view.yaw = pawn:K2_GetActorRotation().Yaw
    local ok, items, invalid, incomplete =
        pcall(scanner.collect, lib, pawn, player, engine.class_name_of, engine.to_text, report)
    if not ok then
        if report then
            report("Nearby overlap unavailable: %s", tostring(items))
        end
        items, invalid, incomplete = {}, {}, true
    end
    if incomplete then
        local swept, err = pcall(pawn_sweeps, lib, pawn, player, view.yaw, items, invalid)
        if not swept and report then
            report("Nearby sweeps unavailable: %s", tostring(err))
        end
    end
    return items, invalid, incomplete
end

function adapter.resource_on_screen(ctx, view, point)
    local layout, width, height = viewport(ctx, view)
    -- An unreadable viewport must not hide every resource.
    return not width or ue.project(layout, ctx.pc, point, width, height) ~= nil
end

function adapter.camera_ray(ctx, view, report)
    local origin, rotation = view.camera, view.rotation
    local pitch, yaw = math.rad(rotation.Pitch), math.rad(rotation.Yaw)
    local horizontal = math.cos(pitch) * 5000
    local finish = {
        X = origin.X + horizontal * math.cos(yaw),
        Y = origin.Y + horizontal * math.sin(yaw),
        Z = origin.Z + 5000 * math.sin(pitch),
    }
    local hit, ignore = {}, {}
    if view.riding then
        local rider = engine.equipment_owner(ctx.pc, view.pawn)
        if rider:GetAddress() ~= ctx.pawn_id then
            ignore[1] = rider
        end
    end
    local color = engine.trace_color
    local contact = view.lib:LineTraceSingle(view.pawn, origin, finish, 0, false, ignore, 0, hit, true, color, color, 0)
    if not contact and report then
        report("Tool aim: source=ray no blocking hit")
    end
    return { contact = contact, hit = hit, ignore = ignore }
end

function adapter.ray_resource(view, ray, report, aim)
    return classify_hit(ray.hit, view.player, report, aim)
end

-- With defer, a stale actor list is left for refresh_fishing on a later tick. The second
-- result is then a boolean: whether that discovery must include salvage barrels.
function adapter.fishing_target(ctx, view, ray, report, defer)
    local surface = engine.hit_actor(ray.hit, engine.hit_object(ray.hit.Component))
    local class = engine.class_name_of(surface)
    if
        report
        or class == "BP_SimpleWater_C"
        or class:find("Fish")
        or scanner.near_water(view.lib, view.pawn, view.player)
    then
        return closest_to_reticle(ctx, view, surface, class, report, ray.ignore, defer)
    end
end

return function(shared)
    engine = shared
    return adapter
end
