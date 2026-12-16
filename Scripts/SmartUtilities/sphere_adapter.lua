local ue = require("SLib.ue4ss_read")
local resource = require("SmartUtilities.resource_target")
local spheres = require("SmartUtilities.sphere_selector")
local safe, is_valid, unwrap = ue.safe, ue.valid, ue.unwrap

local engine
local adapter = {}

local sphere_rate_probe
local sphere_bonuses_cache
local sphere_inv_cache
local stock = require("SLib.sphere_stock")
local cached_kismet, cached_layout, cached_pal_util, cached_canvas
local canvas_retry = 0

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

local on_update, hooked
local update_path = "/Game/Pal/Blueprint/UI/NPCHPGauge/WBP_PalNPCHPGaugeCanvas."
    .. "WBP_PalNPCHPGaugeCanvas_C:Update Visibility Pal HPGauges"

function adapter.on_sphere_gauges_updated(callback)
    on_update = callback
end

local function gauge_canvas(pc)
    local function owned(canvas)
        return is_valid(canvas) and ue.address(canvas:GetOwningPlayer()) == ue.address(pc)
    end
    if owned(cached_canvas) then return cached_canvas end
    if os.clock() < canvas_retry then return end
    canvas_retry = os.clock() + 0.5
    for _, canvas in ipairs(FindAllOf("WBP_PalNPCHPGaugeCanvas_C") or {}) do
        if owned(canvas) then
            cached_canvas = canvas
            if on_update and not hooked then
                hooked = pcall(RegisterHook, update_path, function(self)
                    if cached_canvas and ue.address(unwrap(self)) == ue.address(cached_canvas) then on_update() end
                end)
            end
            return canvas
        end
    end
end

function adapter.invalidate_sphere_stock()
    sphere_inv_cache = nil
end

function adapter.clear_sphere_cache()
    sphere_bonuses_cache, sphere_inv_cache = nil, nil
    cached_kismet, cached_layout, cached_pal_util, cached_canvas = nil, nil, nil, nil
    canvas_retry = 0
end

adapter.sphere_texture = require("SLib.inventory").item_texture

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
    local stock_reader = stock.reader(ctx)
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
    sphere_inv_cache = not stock_reader and {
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

local function inspect_wild_pal(ctx, actor, loc, player_loc, report)
    if not is_valid(actor) then return nil end
    local actor_id = ue.address(actor)
    local owner_pawn = engine.equipment_owner(ctx.pc, ctx.pawn)
    if not actor_id or actor_id == ctx.pawn_id or actor_id == ue.address(owner_pawn) then return nil end
    if safe(function() return actor.bHidden end) == true
        or safe(function() return actor:IsActorBeingDestroyed() end) == true then return nil end
    if safe(function() return actor:IsPlayerControlled() end) == true then return nil end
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
        center = center, distance = distance,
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
    return hit_dist >= cam_dist - 120
end

-- The HUD owns both the binding and the lifetime of a nameplate. Several can
-- be visible in combat, but only the one closest to the reticle gets the key.
local function visible_target(ctx, previous, report)
    local canvas = gauge_canvas(ctx.pc)
    if not canvas or not canvas:IsVisible() then return end
    local layout = get_layout_lib()
    if not layout then return end
    local width, height = ue.viewport(layout, ctx.pc)
    if not width then return end
    local candidates = {}
    local function consider(key, value, boss)
        local widget = unwrap(value)
        if not is_valid(widget) or not widget:IsVisible() then return end
        if not boss and widget.chachedFriendFlag then return end
        local gauge = boss and widget.WBP_IngameBossHP or widget.WBP_EnemyGauge
        local actor = unwrap(key)
        if not is_valid(gauge) or not gauge:IsVisible() or not is_valid(actor) then return end
        local loc = actor:K2_GetActorLocation()
        local pos = ue.project(layout, ctx.pc, loc, width, height)
        if pos then
            candidates[#candidates + 1] = {
                actor = actor, gauge = gauge, loc = loc, boss = boss,
                offset = resource.reticle_distance(pos, width, height),
            }
        end
    end
    canvas.DisplayedPalGaugeMap:ForEach(function(key, value) consider(key, value, false) end)
    if canvas.DisplayedBossUGaugeMap then
        canvas.DisplayedBossUGaugeMap:ForEach(function(key, value) consider(key, value, true) end)
    end
    if #candidates == 0 then return end
    table.sort(candidates, function(a, b) return a.offset < b.offset end)
    local function matches(candidate)
        return previous and previous.id == ue.address(candidate.actor)
            and ue.address(previous.gauge) == ue.address(candidate.gauge)
    end
    if matches(candidates[1]) then return previous end
    local lib = get_kismet()
    local camera = ctx.pc.PlayerCameraManager
    if not lib or not is_valid(camera) then return end
    local origin, player = camera:GetCameraLocation(), ctx.pawn:K2_GetActorLocation()
    local ignore = { ctx.pawn }
    local rider = engine.equipment_owner(ctx.pc, ctx.pawn)
    if is_valid(rider) and ue.address(rider) ~= ctx.pawn_id then ignore[2] = rider end
    for _, candidate in ipairs(candidates) do
        local pal = inspect_wild_pal(ctx, candidate.actor, candidate.loc, player, report)
        if pal and has_line_of_sight(lib, ctx.pawn, origin, pal, ignore) then
            pal.gauge, pal.boss_bar = candidate.gauge, candidate.boss
            return pal
        end
    end
end

function adapter.sphere_target(ctx, report, previous)
    if not ctx or not is_valid(ctx.pc) or not is_valid(ctx.pawn) then return end
    local ok, target = pcall(visible_target, ctx, previous, report)
    if not ok then
        if report then report("Sphere aim failed: %s", tostring(target)) end
        return
    end
    if report then
        if target then
            report("Sphere aim: pal=%s lv=%d dist=%.0f cm probe=(%s)",
                target.species_id, target.level, target.distance, tostring(sphere_rate_probe or "none"))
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
