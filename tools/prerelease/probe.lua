local root, tools, world, dll, session, expected, action, param = ...
assert(not next(UEB.streams()) and (not UEB.smart_utility_test or UEB.smart_utility_test().finished))
local old = package.path
package.path = root .. "/SLib/Scripts/?.lua;" .. root .. "/SmartUtilities/Scripts/?.lua;" .. old
local a = require("SmartUtilities.ue4ss_adapter")
local context = require("SLib.context")
local input = require("SLib.input")
local pals = require("SLib.pals")
local layout = require("SLib.inventory_layout")
local spheres = require("SmartUtilities.sphere_selector")
local prompt = require("SmartUtilities.sphere_prompt")
package.path = old

local function acquire()
    local c = assert(context.get_context())
    assert(c.world == world and c.player == "0-0-0-1" and c.pc:HasAuthority())
    local toolsState = assert(a.tool_snapshot(c, true))
    local id = table.concat({ world, c.player, c.pawn_id, c.controller_id, c.token, c.box_id }, ":")
    assert(id == expected, "Unexpected session")
    local identity =
        table.concat({ id, toolsState.id, toolsState.bag_id, toolsState.address, toolsState.bag_address }, "|")
    assert(session == "" or session == identity, "Player or containers changed")
    session = identity
    return c, toolsState, id
end

local ctx, s, key = acquire()
local function valid(o)
    return o and o:IsValid()
end
local function visible(class)
    local result
    for _, widget in ipairs(FindAllOf(class) or {}) do
        if valid(widget) and widget:IsVisible() then
            assert(not result, "Ambiguous " .. class)
            result = widget
        end
    end
    return result
end

local function event(name)
    return assert(package.loadlib(dll, name))(true) or false
end

local function state(c)
    local shooter, fishing = c.pawn.ShooterComponent, c.pawn.FishingComponent
    return {
        spawned = c.holder:GetSpawnedOtomoID(),
        riding = a.on_utility_mount(c, 5),
        selected = c.holder:GetSelectedOtomoID(),
        weapon = a.selected_weapon_index(c.pc),
        frame_ms = input.frame_ms(c.pc),
        sprint_hold = input.dash_hold(),
        menu = a.menu_open(c),
        aim = valid(shooter) and shooter:IsAiming(),
        fishing = valid(fishing) and fishing:IsFishing(),
    }
end

local function container(cont)
    local size, occupied = assert(cont:Num()), {}
    for i = 0, size - 1 do
        local slot, pal = pals.inspect(cont, i, false)
        assert(slot, "Unreadable slot")
        if pal then
            occupied[tostring(i)] = assert(pal.stable_id)
        end
    end
    return { capacity = size, slots = occupied }
end

local function snapshot()
    local workers = {}
    for _, wc in ipairs(assert(FindAllOf("PalIndividualCharacterContainer"))) do
        assert(valid(wc))
        local addr = wc:GetAddress()
        if addr ~= ctx.token and addr ~= ctx.box_id and wc:Num() >= 5 and wc:Num() <= 60 then
            local row = container(wc)
            if next(row.slots) then
                workers[#workers + 1] = row
            end
        end
    end
    local items = {}
    for i = -s.bag_size, s.size - 1 do
        local item = assert(s.items[i])
        items[tostring(i)] = item.id or item.name or (item.empty and "-") or "stack"
    end
    return {
        party = container(ctx.otomo_container),
        box = container(ctx.palbox_container),
        workers = workers,
        size = s.size,
        items = items,
        progression = a.progression(ctx, "milestones"),
        culture = a.culture(),
    }
end

local function sphere()
    local inv = assert(a.sphere_inventory(ctx, true))
    local target = a.sphere_target(ctx, function(fmt, ...)
        if fmt:find("failed") then
            error(fmt:format(...))
        end
    end)
    local result = {
        current = inv.current,
        counts = inv.counts,
        binding = a.sphere_change_binding(),
        loadout = tostring(inv.loadout_id),
    }
    if target then
        result.target, result.species = tostring(target.id), target.species_id
        result.boss, result.boss_bar, result.native = target.boss, target.boss_bar, target.native_rates
        local opts = { target_rate = 0.65, bonuses = target.bonuses }
        result.pick = spheres.choose(target, inv.counts, inv.current, opts)
        if result.pick then
            local pick = result.pick
            result.expected = prompt.rate_text(a.culture(), pick.rate, pick.exact)
            local reduced = {}
            for id, count in pairs(inv.counts) do
                if id ~= pick.id then
                    reduced[id] = count
                end
            end
            result.without_pick = spheres.choose(target, reduced, inv.current, opts)
            assert(not spheres.choose(target, {}, nil, opts))
        end
    end
    return result
end

local function observe()
    if action == "snapshot" then
        return snapshot()
    end
    if action == "sphere" then
        return sphere()
    end
    if action == "focus" then
        local st = assert(visible("WBP_PalStatus_C"))
        local h = st.LastHoveredPalHandle
        local p = valid(h) and assert(pals.read(h, 0, false))
        return {
            menu = tostring(st:GetAddress()),
            pal = p and p.stable_id,
            details = st.IsOnePalModel,
            list = st.WBP_MainMenu_Pal_00.isShowStatusWithList,
        }
    end
    if action == "combat" then
        local player = ctx.pc:GetDefaultPlayerCharacter()
        local stats = player:GetCharacterParameterComponent():GetIndividualParameter()
        local buffs = context.component(player, "PalPassiveSkillComponent")
        local effects = {}
        for i = 0, ctx.otomo_container:Num() - 1 do
            local slot = ctx.otomo_container:Get(i)
            if not slot:IsEmpty() then
                local h = slot:GetHandle()
                local ids = buffs:GetPassiveSkillsByGranterInstanceID(h:GetIndividualID())
                effects[tostring(i)] = {
                    id = assert(pals.read(h, i, false)).stable_id,
                    count = type(ids) == "table" and not ids.GetArrayNum and #ids or ids:GetArrayNum(),
                }
            end
        end
        return {
            order = ctx.holder:GetOtomoOrder(),
            defense = stats:GetDefense_withBuff(),
            attack = stats:GetShotAttack_withBuff(),
            effects = effects,
        }
    end
    if action == "work" then
        local index = ctx.holder:GetSpawnedOtomoID()
        assert(index >= 5 and index <= 8)
        return assert(loadfile(tools .. "/check_utility_work.lua"))(ctx, index)
    end
    if action == "status" then
        return state(ctx)
    end
    if action == "poll" then
        local t = assert(UEB.su_trace)
        assert(t.session == session and t.id == param)
        assert(not t.error, t.error)
        return t
    end
    assert(event("ready"), "Wrong build, desktop, world or thread")
    assert(not UEB.su_trace or UEB.su_trace.done, "Previous gesture incomplete")
    if action == "detail" then
        local st = assert(visible("WBP_PalStatus_C"))
        assert(tostring(st:GetAddress()) == param.menu and st.WBP_MainMenu_Pal_00.isShowStatusWithList == param.list)
        assert(assert(pals.read(st.LastHoveredPalHandle, 0, false)).stable_id == param.pal)
        local button = param.list and "back" or "confirm"
        event(button .. "_down")
        event(button .. "_up")
        return true
    end
    if action == "inventory" then
        local page = assert(layout.find_page(ctx.pc))
        assert(page:IsActivated() and page.Canvas_EquipmentSlots:GetChildrenCount() == 16)
        local b = page.CurrentSlot
        return {
            page = tostring(page:GetAddress()),
            source = valid(b) and a.drag_source(b, s),
            quick = valid(b) and b.IsEnableQuickEquip,
            bag = s.items[-2].id,
            pick = s.items[7].id,
            bag_name = s.items[-2].name,
            pick_name = s.items[7].name,
        }
    end
    if action == "quick" or action == "focus_bag" then
        local page = assert(layout.find_page(ctx.pc))
        assert(page:IsActivated() and tostring(page:GetAddress()) == param.page)
        assert(s.items[-2].name == "Pickaxe_Steal" and s.items[7].name == "Pickaxe_Steal")
        assert(s.items[-2].id == param.bag and s.items[7].id == param.pick and s.index ~= 7)
        if action == "focus_bag" then
            for _, b in ipairs(FindAllOf("WBP_PalInGameMenuItemSlotButton_C") or {}) do
                if valid(b) and b:IsVisible() and a.drag_source(b, s) == -2 then
                    (b.WBP_PalInvisibleButton or b):SetUserFocus(ctx.pc)
                    return true
                end
            end
            error("Missing bag cell")
        end
        if param.mouse then
            assert(loadfile(tools .. "/prerelease/input.lua"))()(event, param.x, param.y)
        end
        local b = page.CurrentSlot
        assert(a.drag_source(b, s) == -2 and b.IsEnableQuickEquip)
        local button = param.mouse and "right" or "y"
        event(button .. "_down")
        local suspended = not b.IsEnableQuickEquip
        event(button .. "_up")
        assert(not param.mouse or (suspended and b.IsEnableQuickEquip))
        return true
    end
    assert(not a.menu_open(ctx) and not ctx.pc.bShowMouseCursor)
    if action == "aim" then
        local origin = ctx.pc.PlayerCameraManager:GetCameraLocation()
        local nearest, distance
        for _, actor in ipairs(FindAllOf("PalCharacter") or {}) do
            if valid(actor) and not actor:IsPlayerControlled() and not actor:IsActorBeingDestroyed() then
                local cp = actor:GetCharacterParameterComponent()
                if valid(cp) and not cp:IsDead() and not cp:IsOtomo() and not cp:IsBaseCampPal() then
                    local individual = cp:GetIndividualParameter()
                    local save = valid(individual) and individual.SaveParameter
                    if
                        save
                        and not save.IsPlayer
                        and context.guid(save.OwnerPlayerUId) == "0-0-0-0"
                        and context.guid(save.BaseCampId) == "0-0-0-0"
                    then
                        local name = save.CharacterID:ToString()
                        local pos = actor:K2_GetActorLocation()
                        local x, y, z = pos.X - origin.X, pos.Y - origin.Y, pos.Z + 30 - origin.Z
                        local d = math.sqrt(x * x + y * y + z * z)
                        if (name:match("^BOSS_") ~= nil) == param and d < (distance or spheres.reach_cm) then
                            nearest = {
                                id = tostring(actor:GetAddress()),
                                species = name,
                                yaw = math.deg(math.atan(y, x)),
                                pitch = math.deg(math.atan(z, math.sqrt(x * x + y * y))),
                            }
                            distance = d
                        end
                    end
                end
            end
        end
        assert(nearest, "No matching nearby wild Pal")
        ctx.pc:SetControlRotation({ Pitch = nearest.pitch, Yaw = nearest.yaw, Roll = 0 })
        return nearest
    end
    if action == "turn" then
        local rot = ctx.pc:GetControlRotation()
        ctx.pc:SetControlRotation({ Pitch = 0, Yaw = rot.Yaw + 180, Roll = 0 })
        return true
    end
    if action == "palbox" then
        local nearest, distance
        local origin = ctx.pawn:K2_GetActorLocation()
        for _, pb in ipairs(FindAllOf("BP_BuildObject_PalBoxV2_C") or {}) do
            if valid(pb) then
                local pos = pb:K2_GetActorLocation()
                local d = (origin.X - pos.X) ^ 2 + (origin.Y - pos.Y) ^ 2 + (origin.Z - pos.Z) ^ 2
                if not distance or d < distance then
                    nearest, distance = pb, d
                end
            end
        end
        local l, f = assert(nearest):K2_GetActorLocation(), nearest:GetActorForwardVector()
        ctx.pawn:K2_SetActorLocation({ X = l.X + f.X * 180, Y = l.Y + f.Y * 180, Z = l.Z + 120 }, false, {}, true)
        ctx.pc:SetControlRotation({ Pitch = -10, Yaw = math.deg(math.atan(-f.Y, -f.X)), Roll = 0 })
        return true
    end
    assert(action == "gesture")
    local t = { session = session, id = param.id, samples = {}, done = false }
    UEB.su_trace = t
    local held = {}
    local function send(name)
        -- Wheel exports send both edges in one call.
        local down = name:match("^(.+)_down$")
        if down and down ~= "scroll" then
            held[#held + 1] = down .. "_up"
        end
        event(name)
        for j = #held, 1, -1 do
            if held[j] == name then
                table.remove(held, j)
                break
            end
        end
    end
    local function release()
        for j = #held, 1, -1 do
            acquire()
            assert(t == UEB.su_trace and event("ready"), "Unsafe release")
            event(held[j])
        end
    end
    for i, step in ipairs(param.events) do
        ExecuteInGameThreadWithDelay(step[1], function()
            if t.error or t ~= UEB.su_trace then
                return
            end
            local ok, err = pcall(function()
                local c = acquire()
                assert(os.time() < param.expires and #t.samples == i - 1)
                assert(event("ready"))
                if not step[2]:match("_up$") then
                    assert(not a.menu_open(c) and not c.pc.bShowMouseCursor)
                    if param.target and param.target ~= "" then
                        assert(tostring(assert(a.sphere_target(c)).id) == param.target, "Target changed")
                    end
                end
                if param.rod and not step[2]:match("_up$") then
                    assert(a.selected_weapon_index(c.pc) == 9, "Rod no longer selected")
                end
                if step[2] ~= "sample" then
                    send(step[2])
                end
                t.samples[i] = state(c)
                t.done = i == #param.events
            end)
            if not ok then
                t.error = tostring(err)
                local released, reason = pcall(release)
                t.done = released
                if not released then
                    t.error = t.error .. "; release blocked: " .. tostring(reason)
                end
            end
        end)
    end
    return true
end
return { session = session, key = key, result = observe() }
