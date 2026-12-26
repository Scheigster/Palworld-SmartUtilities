local shortcuts = require("SLib.shortcuts")
local hud = require("SLib.hud")
local ue = require("SLib.ue4ss_read")
local resource = require("SmartUtilities.resource_target")
local spheres = require("SmartUtilities.sphere_selector")
local safe, is_valid, unwrap = ue.safe, ue.valid, ue.unwrap

local engine
local adapter = {}

local reticle, reticle_retry
local sphere_bonuses_cache
local sphere_inv_cache
local stock = require("SLib.sphere_stock")
local cached_kismet, cached_layout, cached_pal_util, cached_canvas
local canvas_retry = 0

local function get_kismet()
    if not is_valid(cached_kismet) then
        cached_kismet = safe(function()
            return StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        end)
    end
    return is_valid(cached_kismet) and cached_kismet or nil
end

local function get_layout_lib()
    if not is_valid(cached_layout) then
        cached_layout = safe(function()
            return StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
        end)
    end
    return is_valid(cached_layout) and cached_layout or nil
end

local function get_pal_util()
    if not is_valid(cached_pal_util) then
        cached_pal_util = safe(function()
            return StaticFindObject("/Script/Pal.Default__PalUtility")
        end)
    end
    return is_valid(cached_pal_util) and cached_pal_util or nil
end

local on_update, hooked
local update_path = "/Game/Pal/Blueprint/UI/NPCHPGauge/WBP_PalNPCHPGaugeCanvas."
    .. "WBP_PalNPCHPGaugeCanvas_C:Update Visibility Pal HPGauges"

function adapter.on_sphere_gauges_updated(callback)
    on_update = callback
end

local function gauge_canvas(pc)
    if hud.owned(cached_canvas, pc) and safe(function()
        return cached_canvas:IsVisible()
    end) then
        return cached_canvas
    end
    if os.clock() < canvas_retry then
        return
    end
    canvas_retry = os.clock() + 0.5
    local canvas = hud.find(pc, "WBP_PalNPCHPGaugeCanvas_C", function(c)
        return c:IsVisible()
    end)
    if canvas then
        cached_canvas = canvas
        if on_update and not hooked then
            hooked = pcall(RegisterHook, update_path, function(self)
                if cached_canvas and ue.address(unwrap(self)) == ue.address(cached_canvas) then
                    on_update()
                end
            end)
        end
        return canvas
    end
end

function adapter.invalidate_sphere_stock()
    sphere_inv_cache = nil
end

function adapter.clear_sphere_cache()
    sphere_bonuses_cache, sphere_inv_cache = nil, nil
    cached_kismet, cached_layout, cached_pal_util, cached_canvas = nil, nil, nil, nil
    reticle, reticle_retry = nil, nil
    canvas_retry = 0
end

adapter.sphere_texture = require("SLib.inventory").item_texture

local function read_fixed_point(value)
    if type(value) == "number" then
        return value
    end
    if value ~= nil then
        local inner = safe(function()
            return value.Value
        end)
        if type(inner) == "number" then
            return inner
        end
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
    shortcuts.each_binding(function(name, action)
        if action == "SphereChange" then
            push(name)
        end
    end)
    if #keys == 0 then
        keys = { "Two", "E_AccentAigu" }
    end
    return { caption = spheres.key_caption(keys[1]), keys = keys }
end

function adapter.current_sphere(ctx)
    if not ctx or not is_valid(ctx.pc) then
        return nil
    end
    local owner = engine.equipment_owner(ctx.pc, ctx.pawn)
    local selector = engine.loadout_selector(ctx.pc, owner)
    if not is_valid(selector) then
        return nil
    end
    return spheres.normalize_id(engine.to_text(safe(function()
        return selector.NowEquipBallItemID
    end))),
        selector,
        ue.address(selector)
end

function adapter.sphere_inventory(ctx, refresh)
    if not ctx or not is_valid(ctx.pc) or not is_valid(ctx.inv_data) then
        return nil
    end
    local current, selector, selector_id = adapter.current_sphere(ctx)
    if not selector then
        return nil
    end
    local now = os.clock()
    local stock_reader = stock.reader(ctx)
    if
        not stock_reader
        and not refresh
        and sphere_inv_cache
        and sphere_inv_cache.token == ctx.token
        and sphere_inv_cache.pawn == ctx.pawn_id
        and sphere_inv_cache.loadout_id == selector_id
        and now < sphere_inv_cache.expires
    then
        return {
            loadout = selector,
            loadout_id = selector_id,
            current = current,
            counts = sphere_inv_cache.counts,
            owned = sphere_inv_cache.owned,
        }
    end
    adapter.invalidate_sphere_stock()
    local counts, owned = {}, {}
    local combined
    if stock_reader then
        combined = safe(function()
            return stock_reader(ctx)
        end)
        if type(combined) ~= "table" then
            return nil
        end
    end
    for _, def in ipairs(spheres.list) do
        local count
        if combined then
            local value = combined[def.id]
            count = value == nil and 0 or math.tointeger(value)
        else
            count = safe(function()
                return math.tointeger(ctx.inv_data:CountItemNum(FName(def.id)))
            end)
        end
        if not count or count < 0 then
            return nil
        end
        if count > 0 then
            counts[def.id] = count
            owned[#owned + 1] = def.id
        end
    end
    sphere_inv_cache = not stock_reader
        and {
            token = ctx.token,
            pawn = ctx.pawn_id,
            loadout_id = selector_id,
            expires = now + 0.5,
            counts = counts,
            owned = owned,
        }
    return {
        loadout = selector,
        loadout_id = selector_id,
        current = current,
        counts = counts,
        owned = owned,
    }
end

function adapter.step_sphere(loadout, direction)
    if not is_valid(loadout) then
        return false
    end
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
    local record = is_valid(ctx.player_state) and safe(function()
        return ctx.player_state.RecordData
    end)
    if is_valid(record) then
        local lv = tonumber(safe(function()
            return record.CaptureLevel
        end)) or tonumber(safe(function()
            return record:GetCaptureLevel()
        end))
        if lv and lv > 0 then
            bonuses.lifmunk_level = lv
        end
    end
    local world_settings = safe(function()
        return FindFirstOf("PalGameWorldSettings")
    end)
    if is_valid(world_settings) then
        local rate = tonumber(safe(function()
            return world_settings.OptionWorldSettings.PalCaptureRate
        end))
        if rate and rate > 0 then
            bonuses.world_capture_rate = rate
        end
    end
    sphere_bonuses_cache = { token = ctx.token, expires = now + 30, value = bonuses }
    return bonuses
end

-- The aiming reticle applies capture bonuses and converts the roll to a HUD percentage.
local function aiming_rates(ctx, actor, owner, owner_id)
    if not hud.owned(reticle, ctx.pc) then
        local now = os.clock()
        if reticle_retry and now < reticle_retry then
            return
        end
        reticle = hud.find(ctx.pc, "WBP_CaptureReticle_C")
        reticle_retry = now + 1
        if not reticle then
            return
        end
    end
    if not owner_id then
        return
    end
    local loadout = engine.loadout_selector(ctx.pc, owner)
    if not is_valid(loadout) then
        return
    end
    local prisms = safe(function()
        return loadout:GetPalSphereActorMap()
    end)
    if type(prisms) ~= "table" then
        return
    end
    local rates = {}
    for key, value in pairs(prisms) do
        local prism = unwrap(value)
        local id = spheres.normalize_id(safe(function()
            return engine.to_text(unwrap(key))
        end))
        if
            id
            and is_valid(prism)
            and ue.address(safe(function()
                return prism:GetOwner()
            end)) == owner_id
        then
            local percent = safe(function()
                local result = {}
                reticle:GetAimingDisplayPercent(prism, actor, result, {})
                return result.Rate
            end)
            if type(percent) == "number" and percent >= 0 and percent <= 100 then
                rates[id] = percent / 100
            end
        end
    end
    return rates
end

local function inspect_wild_pal(ctx, actor, loc, player_loc, owner_id)
    if not is_valid(actor) then
        return nil
    end
    local actor_id = ue.address(actor)
    if not actor_id or actor_id == ctx.pawn_id or actor_id == owner_id then
        return nil
    end
    if
        safe(function()
            return actor.bHidden
        end) == true
        or safe(function()
            return actor:IsActorBeingDestroyed()
        end) == true
    then
        return nil
    end
    if safe(function()
        return actor:IsPlayerControlled()
    end) == true then
        return nil
    end
    local distance = resource.distance(player_loc, loc)
    if distance > spheres.reach_cm then
        return nil
    end
    local param_comp = safe(function()
        return actor:GetCharacterParameterComponent()
    end)
    if not is_valid(param_comp) then
        return nil
    end
    if safe(function()
        return param_comp:IsDead()
    end) == true then
        return nil
    end
    if
        safe(function()
            return param_comp:IsOtomo()
        end) == true or safe(function()
            return param_comp:IsBaseCampPal()
        end) == true
    then
        return nil
    end
    local indiv = safe(function()
        return param_comp:GetIndividualParameter()
    end)
    if not is_valid(indiv) then
        return nil
    end
    if safe(function()
        return indiv:IsDead()
    end) == true then
        return nil
    end
    local save_param = safe(function()
        return indiv.SaveParameter
    end)
    if not save_param then
        return nil
    end
    if safe(function()
        return save_param.IsPlayer
    end) == true then
        return nil
    end
    if not is_zero_guid(safe(function()
        return save_param.OwnerPlayerUId
    end)) then
        return nil
    end
    if not is_zero_guid(safe(function()
        return save_param.BaseCampId
    end)) then
        return nil
    end
    local species_id = engine.to_text(safe(function()
        return save_param.CharacterID
    end))
    if species_id == "" or species_id == "None" or species_id:match("^GYM_") then
        return nil
    end
    local pal_util = get_pal_util()
    if pal_util then
        if
            safe(function()
                return pal_util:IsOtomo(actor)
            end) == true
            or safe(function()
                return pal_util:IsBaseCampPal(actor)
            end) == true
        then
            return nil
        end
        if safe(function()
            return pal_util:IsCaptureable(actor)
        end) == false then
            return nil
        end
    end
    local level = tonumber(safe(function()
        return save_param.Level
    end)) or tonumber(safe(function()
        return indiv:GetLevel()
    end)) or 1
    -- GetHP and GetMaxHP_withBuff use FixedPoint64. GetMaxHP returns whole HP.
    local hp = read_fixed_point(safe(function()
        return indiv:GetHP()
    end)) or read_fixed_point(safe(function()
        return save_param.HP
    end))
    local max_hp = read_fixed_point(safe(function()
        return indiv:GetMaxHP_withBuff()
    end))
    if not max_hp then
        local base = safe(function()
            return indiv:GetMaxHP()
        end)
        max_hp = type(base) == "number" and base * 1000 or read_fixed_point(base)
    end
    if hp and hp <= 0 then
        return nil
    end
    local hp_ratio = (hp and max_hp and max_hp > 0) and (hp / max_hp) or 1.0
    local z_extent = 70
    local center_out, extent = {}, {}
    if safe(function()
        actor:GetActorBounds(true, center_out, extent)
        return true
    end) then
        local ez = tonumber(safe(function()
            return extent.Z
        end))
        if ez and ez > 10 then
            z_extent = math.min(ez, 180)
        end
    end
    local center = { X = loc.X, Y = loc.Y, Z = loc.Z + z_extent * 0.3 }
    return {
        id = actor_id,
        species_id = species_id,
        level = level,
        hp_ratio = hp_ratio,
        boss = species_id:match("^BOSS_") ~= nil,
        lucky = safe(function()
            return save_param.IsRarePal
        end) == true,
        predator = species_id:match("^PREDATOR_") ~= nil,
        bonuses = read_player_bonuses(ctx),
        center = center,
        distance = distance,
    }
end

local function has_line_of_sight(lib, pawn, origin, pal, ignore)
    local cam_dist = resource.distance(origin, pal.center)
    local sight = {}
    local blocked = lib:LineTraceSingle(
        pawn,
        origin,
        pal.center,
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
    if blocked ~= true then
        return true
    end
    local obstacle = engine.hit_actor(sight, engine.hit_object(sight.Component))
    if ue.address(obstacle) == pal.id then
        return true
    end
    local hit_dist = sight.ImpactPoint and resource.distance(origin, sight.ImpactPoint) or 0
    return hit_dist >= cam_dist - 120
end

local function closer(a, b)
    return a.offset < b.offset
end

-- The HUD owns both the binding and the lifetime of a nameplate. Several can
-- be visible in combat, but only the one closest to the reticle gets the key.
local function visible_target(ctx, previous)
    local canvas = gauge_canvas(ctx.pc)
    if not canvas or not canvas:IsVisible() then
        return
    end
    local layout = get_layout_lib()
    if not layout then
        return
    end
    local candidates = {}
    local closest, tied
    for _, candidate in ipairs(hud.gauges(canvas, layout, ctx.pc) or {}) do
        if not candidate.friendly then
            candidates[#candidates + 1] = candidate
            if previous then
                if not closest or candidate.offset < closest.offset then
                    closest, tied = candidate, false
                elseif candidate.offset == closest.offset then
                    tied = true
                end
            end
        end
    end
    if #candidates == 0 then
        return
    end
    -- Equal offsets must keep Lua's original sort order, including for a cached target.
    if tied then
        table.sort(candidates, closer)
        closest = candidates[1]
    end
    if
        previous
        and previous.id == ue.address(closest.actor)
        and ue.address(previous.gauge) == ue.address(closest.gauge)
    then
        return previous
    end
    if not tied and #candidates > 1 then
        table.sort(candidates, closer)
    end
    local lib = get_kismet()
    local camera = ctx.pc.PlayerCameraManager
    if not lib or not is_valid(camera) then
        return
    end
    local origin, player = camera:GetCameraLocation(), ctx.pawn:K2_GetActorLocation()
    local ignore = { ctx.pawn }
    local rider = engine.equipment_owner(ctx.pc, ctx.pawn)
    local owner_id = ue.address(rider)
    if owner_id and owner_id ~= ctx.pawn_id then
        ignore[2] = rider
    end
    for _, candidate in ipairs(candidates) do
        local pal = inspect_wild_pal(ctx, candidate.actor, candidate.loc, player, owner_id)
        if pal and has_line_of_sight(lib, ctx.pawn, origin, pal, ignore) then
            pal.native_rates = aiming_rates(ctx, candidate.actor, rider, owner_id)
            pal.gauge, pal.boss_bar = candidate.gauge, candidate.boss
            return pal
        end
    end
end

function adapter.sphere_target(ctx, report, previous)
    if not ctx or not is_valid(ctx.pc) or not is_valid(ctx.pawn) then
        return
    end
    local ok, target = pcall(visible_target, ctx, previous)
    if not ok then
        if report then
            report("Sphere aim failed: %s", tostring(target))
        end
        return
    end
    if report then
        if target then
            report(
                "Sphere aim: pal=%s lv=%d dist=%.0f cm hp=%.1f%%",
                target.species_id,
                target.level,
                target.distance,
                target.hp_ratio * 100
            )
        else
            report("Sphere aim: no eligible visible gauge")
        end
    end
    return target
end

return function(shared)
    engine = shared
    return adapter
end
