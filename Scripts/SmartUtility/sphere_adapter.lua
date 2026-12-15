local ue = require("SmartUtility.ue4ss_read")
local resource = require("SmartUtility.resource_target")
local spheres = require("SmartUtility.sphere_selector")
local safe, is_valid, unwrap = ue.safe, ue.valid, ue.unwrap

local engine
local adapter = {}

local sphere_rate_probe
local sphere_bonuses_cache
local sphere_inv_cache
local stock_reader
local sphere_sweep_objects = { 2, 3, 6, 7, 8, 9, 10 }
local cached_kismet, cached_layout, cached_pal_util, cached_pal_class, cached_item_mgr

local function get_kismet()
    if not is_valid(cached_kismet) then
        cached_kismet = safe(function() return StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end)
    end
    return is_valid(cached_kismet) and cached_kismet or nil
end

local function get_layout_lib()
    if not is_valid(cached_layout) then
        cached_layout = safe(function() return StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end)
    end
    return is_valid(cached_layout) and cached_layout or nil
end

local function get_pal_util()
    if not is_valid(cached_pal_util) then
        cached_pal_util = safe(function() return StaticFindObject("/Script/Pal.Default__PalUtility") end)
    end
    return is_valid(cached_pal_util) and cached_pal_util or nil
end

local function get_pal_class()
    if not is_valid(cached_pal_class) then
        cached_pal_class = safe(function() return StaticFindObject("/Script/Pal.PalCharacter") end)
    end
    return is_valid(cached_pal_class) and cached_pal_class or nil
end

local function each_ue_array(array, visit)
    if type(array) == "table" and not array.ForEach then
        for _, value in pairs(array) do visit(unwrap(value)) end
    elseif array and array.ForEach then
        array:ForEach(function(_, value) visit(unwrap(value)) end)
    end
end

function adapter.invalidate_sphere_stock()
    sphere_inv_cache = nil
end

function adapter.set_sphere_stock_reader(reader)
    assert(reader == nil or type(reader) == "function")
    stock_reader = reader
    adapter.invalidate_sphere_stock()
end

function adapter.clear_sphere_cache()
    sphere_bonuses_cache, sphere_inv_cache = nil, nil
    cached_kismet, cached_layout, cached_pal_util, cached_pal_class, cached_item_mgr = nil, nil, nil, nil, nil
end

function adapter.sphere_texture(image, item_id)
    if not is_valid(image) or type(item_id) ~= "string" then return false end
    if not is_valid(cached_item_mgr) then
        cached_item_mgr = safe(function() return FindFirstOf("PalItemIDManager") end)
    end
    if not is_valid(cached_item_mgr) then return false end
    local data = safe(function() return cached_item_mgr:GetStaticItemData(FName(item_id)) end)
    if not is_valid(data) then return false end
    local ok = pcall(function() image:SetBrushFromSoftTexture(data.IconTexture, false) end)
    return ok == true
end

local function read_fixed_point(value)
    if type(value) == "number" then return value end
    if value ~= nil then
        local inner = safe(function() return value.Value end)
        if type(inner) == "number" then return inner end
    end
end

local function is_zero_guid(guid)
    local s = engine.guid_to_string(guid)
    return not s or s == "0-0-0-0"
end

function adapter.sphere_change_binding()
    local keys, seen = {}, {}
    local function push(name)
        if type(name) == "string" and name ~= "" and name ~= "None" and not seen[name] then
            seen[name] = true
            keys[#keys + 1] = name
        end
    end
    local options = safe(function() return FindFirstOf("PalOptionSubsystem") end)
    if is_valid(options) then
        pcall(function()
            local settings = unwrap(options:GetKeyConfigSettings())
            local mappings = unwrap(settings.MouseAndKeyboardActionMappings)
            local function inspect(action, value)
                if engine.to_text(unwrap(action)) ~= "SphereChange" then return end
                local mapping = unwrap(value)
                for _, field in ipairs({ "MainKey", "SecondaryKey" }) do
                    local key = unwrap(mapping[field])
                    local name = engine.to_text(key and unwrap(key.KeyName))
                    if name ~= "" and name ~= "None" then
                        push(name)
                        if name == "Two" then push("E_AccentAigu")
                        elseif name == "E_AccentAigu" or name == "EAcute" then push("Two") end
                    end
                end
            end
            if type(mappings) == "table" and not mappings.ForEach then
                for action, value in pairs(mappings) do inspect(action, value) end
            else
                mappings:ForEach(inspect)
            end
        end)
    end
    if #keys == 0 then
        keys = { "Two", "E_AccentAigu" }
    end
    return { caption = spheres.key_caption(keys[1]), keys = keys }
end

function adapter.current_sphere(ctx)
    if not ctx or not is_valid(ctx.pc) then return nil end
    local owner = engine.equipment_owner(ctx.pc, ctx.pawn)
    local selector = engine.loadout_selector(ctx.pc, owner)
    if not is_valid(selector) then return nil end
    return spheres.normalize_id(engine.to_text(safe(function() return selector.NowEquipBallItemID end))),
        selector, ue.address(selector)
end

function adapter.sphere_inventory(ctx, refresh)
    if not ctx or not is_valid(ctx.pc) or not is_valid(ctx.inv_data) then return nil end
    local current, selector, selector_id = adapter.current_sphere(ctx)
    if not selector then return nil end
    local now = os.clock()
    if not stock_reader and not refresh and sphere_inv_cache and sphere_inv_cache.token == ctx.token and sphere_inv_cache.pawn == ctx.pawn_id
        and sphere_inv_cache.loadout_id == selector_id and now < sphere_inv_cache.expires then
        return {
            loadout = selector, loadout_id = selector_id, current = current,
            counts = sphere_inv_cache.counts, owned = sphere_inv_cache.owned,
        }
    end
    adapter.invalidate_sphere_stock()
    local counts, owned = {}, {}
    local combined
    if stock_reader then
        combined = safe(function() return stock_reader(ctx) end)
        if type(combined) ~= "table" then return nil end
    end
    for _, def in ipairs(spheres.list) do
        local count
        if combined then
            local value = combined[def.id]
            count = value == nil and 0 or math.tointeger(value)
        else
            count = safe(function() return math.tointeger(ctx.inv_data:CountItemNum(FName(def.id))) end)
        end
        if not count or count < 0 then return nil end
        if count > 0 then
            counts[def.id] = count
            owned[#owned + 1] = def.id
        end
    end
    sphere_inv_cache = {
        token = ctx.token, pawn = ctx.pawn_id, loadout_id = selector_id, expires = now + 0.5,
        counts = counts, owned = owned,
    }
    return {
        loadout = selector, loadout_id = selector_id,
        current = current, counts = counts, owned = owned,
    }
end

function adapter.step_sphere(loadout, direction)
    if not is_valid(loadout) then return false end
    local ok = pcall(function()
        if direction == "previous" then
            loadout:ChangePrevBallLoadout()
        else
            loadout:ChangeNextBallLoadout()
        end
    end)
    return ok
end

local function read_player_bonuses(ctx)
    local now = os.clock()
    if sphere_bonuses_cache and sphere_bonuses_cache.token == ctx.token and now < sphere_bonuses_cache.expires then
        return sphere_bonuses_cache.value
    end
    local bonuses = {}
    local record = is_valid(ctx.player_state) and safe(function() return ctx.player_state.RecordData end)
    if is_valid(record) then
        local lv = tonumber(safe(function() return record.CaptureLevel end))
            or tonumber(safe(function() return record:GetCaptureLevel() end))
        if lv and lv > 0 then bonuses.lifmunk_level = lv end
    end
    local world_settings = safe(function() return FindFirstOf("PalGameWorldSettings") end)
    if is_valid(world_settings) then
        local rate = tonumber(safe(function() return world_settings.OptionWorldSettings.PalCaptureRate end))
        if rate and rate > 0 then bonuses.world_capture_rate = rate end
    end
    sphere_bonuses_cache = { token = ctx.token, expires = now + 30, value = bonuses }
    return bonuses
end

local function inspect_wild_pal(ctx, actor, hit, player_loc, report)
    if not is_valid(actor) then return nil end
    local actor_id = ue.address(actor)
    local owner_pawn = engine.equipment_owner(ctx.pc, ctx.pawn)
    if not actor_id or actor_id == ctx.pawn_id or actor_id == ue.address(owner_pawn) then return nil end
    if safe(function() return actor.bHidden end) == true
        or safe(function() return actor:IsActorBeingDestroyed() end) == true then return nil end
    if safe(function() return actor:IsPlayerControlled() end) == true then return nil end
    local loc = safe(function() return actor:K2_GetActorLocation() end) or (hit and hit.ImpactPoint)
    if not loc then return nil end
    local distance = resource.distance(player_loc, loc)
    if distance > spheres.reach_cm then return nil end
    local param_comp = safe(function() return actor:GetCharacterParameterComponent() end)
    if not is_valid(param_comp) then return nil end
    if safe(function() return param_comp:IsDead() end) == true then return nil end
    if safe(function() return param_comp:IsOtomo() end) == true
        or safe(function() return param_comp:IsBaseCampPal() end) == true then
        return nil
    end
    local indiv = safe(function() return param_comp:GetIndividualParameter() end)
    if not is_valid(indiv) then return nil end
    if safe(function() return indiv:IsDead() end) == true then return nil end
    local save_param = safe(function() return indiv.SaveParameter end)
    if not save_param then return nil end
    if safe(function() return save_param.IsPlayer end) == true then return nil end
    if not is_zero_guid(safe(function() return save_param.OwnerPlayerUId end)) then return nil end
    if not is_zero_guid(safe(function() return save_param.BaseCampId end)) then return nil end
    local species_id = engine.to_text(safe(function() return save_param.CharacterID end))
    if species_id == "" or species_id == "None" or species_id:match("^GYM_") then return nil end
    local pal_util = get_pal_util()
    if pal_util then
        if safe(function() return pal_util:IsOtomo(actor) end) == true
            or safe(function() return pal_util:IsBaseCampPal(actor) end) == true then
            return nil
        end
        if safe(function() return pal_util:IsCaptureable(actor) end) == false then return nil end
    end
    local level = tonumber(safe(function() return save_param.Level end))
        or tonumber(safe(function() return indiv:GetLevel() end)) or 1
    local hp = read_fixed_point(safe(function() return indiv:GetHP() end) or safe(function() return save_param.HP end))
    local max_hp = read_fixed_point(safe(function() return indiv:GetMaxHP() end)
        or safe(function() return save_param.MaxHP end))
    if hp and hp <= 0 then return nil end
    local hp_ratio = (hp and max_hp and max_hp > 0) and (hp / max_hp) or 1.0
    local z_extent = 70
    local center_out, extent = {}, {}
    if safe(function() actor:GetActorBounds(true, center_out, extent) return true end) then
        local ez = tonumber(safe(function() return extent.Z end))
        if ez and ez > 10 then z_extent = math.min(ez, 180) end
    end
    local center = { X = loc.X, Y = loc.Y, Z = loc.Z + z_extent * 0.3 }
    -- Anchor near the Pal's feet so the compact prompt sits below the Pal, clear of name and IV HUD.
    local point = { X = loc.X, Y = loc.Y, Z = loc.Z - z_extent * 0.55 }
    if report and not sphere_rate_probe then
        local setting = safe(function() return FindFirstOf("PalGameSetting") end)
        local has_setting_fn = is_valid(setting) and safe(function() return setting.CalcCaptureRate ~= nil end) == true
        local has_util_fn = is_valid(pal_util) and safe(function() return pal_util.CalcCaptureRate ~= nil end) == true
        sphere_rate_probe = string.format("PalGameSetting.CalcCaptureRate=%s PalUtility.CalcCaptureRate=%s",
            tostring(has_setting_fn), tostring(has_util_fn))
    end
    return {
        id = actor_id, species_id = species_id, level = level, hp_ratio = hp_ratio,
        boss = species_id:match("^BOSS_") ~= nil,
        lucky = safe(function() return save_param.IsRarePal end) == true,
        predator = species_id:match("^PREDATOR_") ~= nil,
        bonuses = read_player_bonuses(ctx),
        center = center, point = point, distance = distance,
    }
end

local function has_line_of_sight(lib, pawn, origin, pal, ignore)
    local cam_dist = resource.distance(origin, pal.center)
    local sight = {}
    local blocked = lib:LineTraceSingle(pawn, origin, pal.center, 0, false, ignore, 0, sight, true,
        engine.trace_color, engine.trace_color, 0)
    if blocked ~= true then return true end
    local obstacle = engine.hit_actor(sight, engine.hit_object(sight.Component))
    if ue.address(obstacle) == pal.id then return true end
    local hit_dist = sight.ImpactPoint and resource.distance(origin, sight.ImpactPoint) or 0
    return hit_dist >= cam_dist - 120, engine.class_name_of(obstacle)
end

local function sweep_pal_target(ctx, lib, player, origin, finish, ignore, report)
    local hits = {}
    local ok, contacted = pcall(function()
        return lib:SphereTraceMultiForObjects(ctx.pawn, origin, finish, 150, sphere_sweep_objects, false,
            ignore, 0, hits, true, engine.trace_color, engine.trace_color, 0)
    end)
    if not ok or type(contacted) ~= "boolean" then return nil, false, 0 end
    if not contacted then return nil, true, 0 end
    local layout = get_layout_lib()
    local width, height
    if layout then width, height = ue.viewport(layout, ctx.pc) end
    local best, seen, hit_count = nil, {}, 0
    each_ue_array(hits, function(h)
        hit_count = hit_count + 1
        local comp = engine.hit_object(h.Component)
        local actor = engine.hit_actor(h, comp)
        local id = ue.address(actor)
        if not id or seen[id] then return end
        seen[id] = true
        local pal = inspect_wild_pal(ctx, actor, h, player, report)
        if not pal then return end
        local offset = pal.distance
        if layout and width then
            local pos = {}
            if layout:ProjectWorldLocationToWidgetPosition(ctx.pc, pal.center, pos, true) then
                offset = resource.reticle_distance(pos.ScreenPosition or pos, width, height)
            end
        end
        if best and offset >= best.offset then return end
        local clear = has_line_of_sight(lib, ctx.pawn, origin, pal, ignore)
        if clear then
            pal.offset = offset
            best = pal
        end
    end)
    return best, true, hit_count
end

local function overlap_pal_target(ctx, lib, player, origin, ignore, report)
    local actors = {}
    local ok, overlapped = pcall(function()
        return lib:SphereOverlapActors(ctx.pawn, player, spheres.reach_cm, sphere_sweep_objects,
            get_pal_class(), ignore, actors)
    end)
    if not ok or overlapped ~= true then return nil, 0 end
    local layout = get_layout_lib()
    if not layout then return nil, 0 end
    local width, height = ue.viewport(layout, ctx.pc)
    if not width then return nil, 0 end
    local minor = math.min(width, height)
    local owner_id = ue.address(engine.equipment_owner(ctx.pc, ctx.pawn))
    local candidates, total = {}, 0
    -- Project positions first so non-aimed actors never pay parameter reads.
    each_ue_array(actors, function(actor)
        total = total + 1
        if not is_valid(actor) then return end
        local id = ue.address(actor)
        if not id or id == ctx.pawn_id or id == owner_id then return end
        local loc = safe(function() return actor:K2_GetActorLocation() end)
        if not loc then return end
        local distance = resource.distance(player, loc)
        if distance > spheres.reach_cm then return end
        local probe = { X = loc.X, Y = loc.Y, Z = loc.Z + 60 }
        local pos = {}
        if not layout:ProjectWorldLocationToWidgetPosition(ctx.pc, probe, pos, true) then return end
        local offset = resource.reticle_distance(pos.ScreenPosition or pos, width, height)
        local radius = minor * (distance < 1000 and 0.13 or 0.08)
        if offset <= radius then
            candidates[#candidates + 1] = { actor = actor, offset = offset }
        end
    end)
    table.sort(candidates, function(a, b) return a.offset < b.offset end)
    for _, cand in ipairs(candidates) do
        local pal = inspect_wild_pal(ctx, cand.actor, nil, player, report)
        if pal and has_line_of_sight(lib, ctx.pawn, origin, pal, ignore) then
            pal.offset = cand.offset
            return pal, total
        end
    end
    return nil, total
end

function adapter.sphere_target(ctx, report)
    if not ctx or not is_valid(ctx.pc) or not is_valid(ctx.pawn) then return nil end
    local started = report and os.clock()
    local ok, target = pcall(function()
        local camera = ctx.pc.PlayerCameraManager
        if not is_valid(camera) then return nil end
        local lib = get_kismet()
        if not lib then return nil end
        local origin, rotation = camera:GetCameraLocation(), camera:GetCameraRotation()
        local player = ctx.pawn:K2_GetActorLocation()
        local pitch, yaw = math.rad(rotation.Pitch), math.rad(rotation.Yaw)
        local horizontal = math.cos(pitch) * spheres.reach_cm
        local finish = {
            X = origin.X + horizontal * math.cos(yaw),
            Y = origin.Y + horizontal * math.sin(yaw),
            Z = origin.Z + spheres.reach_cm * math.sin(pitch),
        }
        local ignore = { ctx.pawn }
        local rider = engine.equipment_owner(ctx.pc, ctx.pawn)
        if is_valid(rider) and ue.address(rider) ~= ctx.pawn_id then ignore[#ignore + 1] = rider end

        -- Fast path: single native physics sweep along camera ray (0 hits = instant exit).
        local pal, sweep_ok, hit_count = sweep_pal_target(ctx, lib, player, origin, finish, ignore, report)
        local source = "sweep"
        if not sweep_ok then
            pal, hit_count = overlap_pal_target(ctx, lib, player, origin, ignore, report)
            source = "overlap"
        end
        if report then
            local elapsed_ms = (os.clock() - started) * 1000
            if pal then
                report("Sphere aim: source=%s hits=%d pal=%s lv=%d hp=%.0f%% boss=%s lucky=%s dist=%.0f cm dt=%.2f ms probe=(%s)",
                    source, hit_count, pal.species_id, pal.level, pal.hp_ratio * 100, tostring(pal.boss),
                    tostring(pal.lucky), pal.distance, elapsed_ms, tostring(sphere_rate_probe or "none"))
            else
                report("Sphere aim: source=%s sweep_ok=%s hits=%d none dt=%.2f ms",
                    source, tostring(sweep_ok), hit_count, elapsed_ms)
            end
        end
        return pal
    end)
    if ok then return target end
    if report then report("Sphere aim failed: %s", tostring(target)) end
end

return function(shared)
    engine = shared
    return adapter
end
