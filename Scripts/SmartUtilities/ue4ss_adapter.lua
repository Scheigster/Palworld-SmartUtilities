local logic = require("SmartUtilities.slot_manager")
local classifier = require("SmartUtilities.pal_classifier")
local slots = require("SmartUtilities.slot_definitions")
local resource = require("SmartUtilities.resource_target")
local scanner = require("SmartUtilities.resource_scanner")
local reticle_distance = require("SLib.hud").reticle_distance
local resource_selector = require("SmartUtilities.resource_selector")
local report_error = require("SmartUtilities.log").write
local context = require("SLib.context")
local sessions = require("SLib.session")
local inventory = require("SLib.inventory")
local adapter = setmetatable({ get_context = context.get_context, culture = context.culture,
    local_controller = context.local_controller, class_name = context.class_name }, { __index = inventory })

local menu_stash, stash_referencer
local added_slots = {}

local ue = require("SLib.ue4ss_read")
local safe, is_valid, unwrap = ue.safe, ue.valid, ue.unwrap

local function clear_stash()
    if is_valid(stash_referencer) then
        stash_referencer.ReferencedObjects:Empty()
    end
    menu_stash = nil
end

local slot_referencer = inventory.slot_referencer

local to_text, guid_to_string, class_name_of = context.to_text, context.guid, context.class_name
local component, party_container = context.component, context.party_container

function adapter.is_in_arena(ctx)
    if ctx and (ctx.role == "server" or ctx.role == "host") then
        local lib = safe(function() return StaticFindObject("/Script/Pal.Default__PalUtility") end)
        if not is_valid(lib) or not is_valid(ctx.pawn) then return true end
        return safe(function() return lib:IsInArenaByCharacter(ctx.pawn) end) ~= false
    end
    local arena_sub = safe(function() return FindFirstOf("BP_PalArenaWorldSubsystem_C") end)
        or safe(function() return FindFirstOf("PalArenaWorldSubsystem") end)
    if not is_valid(arena_sub) then
        return false
    end
    local seq = safe(function() return arena_sub:GetLocalPlayerSequencer() end)
    if not is_valid(seq) then
        return false
    end
    local cur = safe(function() return seq:GetCurrentSequence() end)
        or safe(function() return seq.CurrentSequence end)
    if not is_valid(cur) then
        return false
    end
    local full = safe(function() return cur:GetFullName() end) or ""
    return full:find("BP_ArenaSequence_InBattle_C", 1, true) ~= nil
end

local pals = require("SLib.pals")
local inspect = pals.inspect
adapter.vitals = pals.vitals

local function matches(container, idx, id)
    local slot, pal = inspect(container, idx)
    return slot and (pal and pal.stable_id or nil) == id
end

local function refresh_glider(ctx)
    if is_valid(ctx.glider_comp) then
        pcall(function() ctx.glider_comp:RequestCheckAndUpdateCurrentGlider_ToAll() end)
    end
end

local function set_size(setting, size, limit)
    if not is_valid(setting) then return false end
    local current = safe(function() return setting.OtomoSlotNum end)
    if not current or current > limit then return false end
    return pcall(function() setting.OtomoSlotNum = size end)
end

local function update_size(size, limit)
    local applied = 0
    for _, setting in ipairs(safe(function() return FindAllOf("PalGameSetting") end) or {}) do
        if set_size(setting, size, limit) then applied = applied + 1 end
    end
    return applied
end

function adapter.expand(ctx, size)
    if menu_stash then return false end
    local container = ctx.otomo_container
    local before = safe(function() return container:Num() end)
    if not before or before < 1 then return false end
    if before >= size then return true end
    if ctx.remote then return false end
    local cls = safe(function() return StaticFindObject("/Script/Pal.PalIndividualCharacterSlot") end)
    if not is_valid(cls) then return false end
    local ok = pcall(function()
        local id = container:GetId()
        local template = container:Get(0)
        if not is_valid(template) then error("Missing combat slot") end
        for i = before, size - 1 do
            local slot = StaticConstructObject(cls, container)
            if not is_valid(slot) then error("Missing new slot") end
            slot:Setup(i, id)
            pcall(function() slot.bIsReplicateCharacterParameter = template.bIsReplicateCharacterParameter end)
            container.SlotArray[i + 1] = slot
            if ctx.role ~= "server" then added_slots[i] = ue.address(slot) end
        end
    end)
    return ok and safe(function() return container:Num() end) == size
end

local function same_slot(slot, expected)
    local address = ue.address(expected)
    return address ~= nil and ue.address(slot) == address
end

-- UE4SS v4 has no TArray:Pop. Verify the actual native objects even when writes succeed.
local function write_slots(container, array, refs, count, first, verify_from)
    if not first then array:Empty() end
    for i = first or 1, count do array[i] = refs[i] end
    assert(container:Num() == count, "Wrong slot count")
    for i = verify_from or 1, count do
        assert(same_slot(container:Get(i - 1), refs[i]), "Slot identity changed")
    end
end

local function restore_party(stash, base)
    local container, refs = stash.container, stash.references
    assert(is_valid(container), "Missing party container")
    local count = container:Num()
    assert(count <= stash.count and (stash.shrink_incomplete or count >= base), "Party size changed")
    -- After a completed menu shrink the game owns the combat slots. Only append missing extras.
    local first_saved = stash.shrink_incomplete and 1 or base + 1
    local first_missing = stash.shrink_incomplete and 1 or count + 1
    for i = first_saved, stash.count do
        assert(is_valid(refs[i]), "Invalid stashed slot")
        if i < first_missing then
            assert(same_slot(container:Get(i - 1), refs[i]), "Utility slot changed while hidden")
        end
    end
    write_slots(container, container.SlotArray, refs, stash.count, first_missing, first_saved)
    clear_stash()
end

local function reduce_party(ctx, count, base, owner, widget)
    if ctx.remote then
        if owner then
            menu_stash = { token = ctx.token, owner_class = owner, widget = widget,
                quiet_polls = 0, unchanged = true }
        end
        return false
    end
    local container = ctx.otomo_container
    -- An autosave serializes SlotArray even while a team widget is open. Rooted slots
    -- survive GC, but a Pal absent from this array loses its native save reference.
    for idx = base, count - 1 do
        if not matches(container, idx, nil) then
            if owner then
                menu_stash = { token = ctx.token, owner_class = owner, widget = widget,
                    quiet_polls = 0, unchanged = true }
            end
            return false, "Utility slot occupied or unreadable"
        end
    end
    local ok, err = pcall(function()
        assert(is_valid(container) and container:Num() == count, "Party changed before resize")
        local array = assert(container.SlotArray, "Missing party slots")
        stash_referencer = slot_referencer(stash_referencer)
        local refs = stash_referencer.ReferencedObjects
        -- Lua wrappers alone cannot keep slots alive after Empty(), including during rollback.
        for i = 1, count do
            local slot = container:Get(i - 1)
            assert(is_valid(slot), "Invalid party slot")
            refs[i] = slot
            assert(same_slot(refs[i], slot), "Unrooted party slot")
        end
        menu_stash = {
            references = refs, count = count, container = container, token = ctx.token,
            owner_class = owner or "Utility Pals", widget = widget, quiet_polls = 0, shrink_incomplete = true,
        }
        write_slots(container, array, refs, base)
        if owner then menu_stash.shrink_incomplete = false else clear_stash() end
    end)
    if not ok then
        if menu_stash then
            -- A second failure keeps the rooted slots for recover_menu on the next ticks.
            pcall(restore_party, menu_stash, base)
        else
            pcall(clear_stash)
        end
    end
    return ok, err
end

function adapter.layout_matches(ctx, base)
    return adapter.party_size(ctx) == base + #slots.list and adapter.combat_size(ctx) == base
end

function adapter.remove_empty_party_slots(ctx, base)
    local container = ctx.otomo_container
    if not adapter.layout_matches(ctx, base) then return false end
    for idx = 0, base - 1 do
        if not inspect(container, idx) then return false end
    end
    if not reduce_party(ctx, base + #slots.list, base) then return false end
    if not ctx.role then update_size(base, base + #slots.list) end
    return true
end

local function worker_container(ctx)
    if not is_valid(ctx.pawn) then return end
    local check = safe(function() return ctx.pawn.InsideBaseCampCheckComponent end)
    if not is_valid(check) then check = component(ctx.pawn, "PalInsideBaseCampCheckComponent") end
    if not is_valid(check) then return end
    local camp = safe(function() return check:GetInsideBaseCampModel() end)
    if not is_valid(camp) then return end
    local director = safe(function() return camp.WorkerDirector end)
    if not is_valid(director) then director = safe(function() return camp:GetWorkerDirector() end) end
    return party_container(director), camp
end

local function camp_member(ctx, camp)
    if not is_valid(camp) or not is_valid(ctx.player_state) then return false end
    local uid = safe(function() return ctx.player_state:GetPlayerUId() end)
        or safe(function() return ctx.player_state.PlayerUId end)
    if not uid or guid_to_string(uid) ~= ctx.player then return false end
    local group = guid_to_string(safe(function() return camp:GetGroupIdBelongTo() end))
    if not group or group == "0-0-0-0" then return false end
    local guild = safe(function() return ctx.player_state.GuildBelongTo end)
    if not is_valid(guild) then return false end
    local id = safe(function() return guild:GetId() end) or safe(function() return guild.ID end)
    return guid_to_string(id) == group
end

local function workplace(container, camp)
    if not is_valid(camp) or not is_valid(container) then return end
    return safe(function()
        local base = assert(guid_to_string(camp:GetId()))
        local point = assert(guid_to_string(camp:GetOwnerMapObjectInstanceId()))
        local id = assert(guid_to_string(container:GetId()))
        if base == "0-0-0-0" or point == "0-0-0-0" or id == "0-0-0-0" then return end
        return table.concat({base,point,id}, "/")
    end)
end

local function other_endpoint(ctx, step)
    if step.other_party then return ctx.otomo_container, step.other_party end
    if step.worker then
        local container, camp = worker_container(ctx)
        if ue.address(container) ~= step.worker_container_id
            or (ctx.remote and (not step.workplace or workplace(container, camp) ~= step.workplace)) then return end
        return container, step.worker, camp
    end
    return ctx.palbox_container, step.box
end

local function updated(holder, slot, index, old, within_party)
    if not is_valid(holder) or not is_valid(slot) then return end
    -- Loaded slots already notify the holder. Replaying a previous handle
    -- can retire its new reserve actor in the opposite party slot.
    if within_party and (not added_slots[index] or added_slots[index] ~= ue.address(slot)) then return end
    local handle = old and old.handle
    pcall(function() holder:OnUpdateSlot(slot, handle) end)
    if within_party then return end
    pcall(function() holder:UpdateSlotInServer(index, handle) end)
    pcall(function() holder:UpdateSlot(index, handle) end)
end

local function swap(ctx, step)
    local other, index, camp = other_endpoint(ctx, step)
    local target, old = inspect(ctx.otomo_container, step.party)
    local source, incoming = inspect(other, index)
    if step.worker and ue.address(source) ~= step.slot_address then return false end
    if not target or not source or (incoming and incoming.expedition) or (old and old.stable_id) ~= step.outgoing
        or (incoming and incoming.stable_id) ~= step.incoming then return false end
    local a = safe(function() return target:GetSlotId() end)
    local b = safe(function() return source:GetSlotId() end)
    if not a or not b or not is_valid(ctx.net_container) then return false end
    local from, to = a, b
    if step.incoming then from, to = b, a end
    local sent, err
    if step.worker then
        -- The generic swap moves the IDs but leaves worker actors unchanged.
        local net = safe(function() return ctx.net_container:GetOwner():GetBaseCamp() end)
        if not is_valid(net) then return false end
        local base = safe(function() return camp:GetId() end)
        local point = safe(function() return camp:GetOwnerMapObjectInstanceId() end)
        local base_id, point_id = guid_to_string(base), guid_to_string(point)
        if not base_id or base_id == "0-0-0-0" or not point_id or point_id == "0-0-0-0" then return false end
        if ctx.role == "host" and (not camp_member(ctx, camp) or not ctx.reserve_worker or not ctx.reserve_worker(
            os.time(), workplace(other, camp), index, step.incoming, step.outgoing)) then return false end
        sent, err = pcall(function() net:RequestSwapWorkerSlot_ToServer(base, from, to, point) end)
    else
        sent, err = pcall(function() ctx.net_container:RequestSwap_ToServer_Rep(from, to) end)
    end
    if not sent then report_error("Party swap failed at slot %d: %s", step.party, tostring(err)) end
    if ctx.remote then return true end
    -- A callback can throw after the native transfer. Always reconcile the actual endpoints.
    if not matches(ctx.otomo_container, step.party, step.incoming)
        or not matches(other, index, step.outgoing) then return false end
    updated(ctx.holder, target, step.party, old, step.other_party ~= nil)
    if step.other_party then updated(ctx.holder, source, index, incoming, true) end
    return true
end

local function sync_page(ctx, index)
    if not index or not is_valid(ctx.player_state) then return end
    local storage = safe(function() return ctx.player_state:GetPalStorage() end)
    if not is_valid(storage) then return end
    local page = safe(function() return storage:GetPageIndexByDataIndex(index) end)
    if math.type(page) == "integer" and page >= 0 then
        pcall(function() ctx.player_state:RequestPalBoxSyncPage_ToServer(page) end)
    end
end

local function send_transfer(ctx, step, base, later, finish, scope)
    if not scope:matches(ctx) or not adapter.layout_matches(ctx, base)
        or not swap(ctx, step) then return finish(ctx, false) end
    sync_page(ctx, step.box)
    -- Either endpoint can replicate first. Never send a compensating RPC for a timeout.
    local moves = require("SLib.item_transfer")
    moves.observe(later, { 50, 100, 150, 300, 500, 1000 }, function(fresh)
        if scope:matches(fresh) and fresh.remote and adapter.layout_matches(fresh, base) then
            return fresh
        end
    end, function(fresh)
        local other, index = other_endpoint(fresh, step)
        return other and matches(fresh.otomo_container, step.party, step.incoming)
            and matches(other, index, step.outgoing)
    end, function(_, fresh, _, confirmed) finish(fresh, confirmed == true) end)
end

function adapter.preflight(ctx, step, later, finish)
    local scope = sessions.capture(ctx, "holder_id", "box_id", "connection")
    if not scope or not ctx.remote or not ctx.pair then return finish(ctx, false) end
    local id = ctx.pair:request(step)
    if not id then return finish(ctx, false) end
    local function check(fresh, attempts)
        if not scope:matches(fresh) or not fresh.remote then return finish(fresh, false) end
        local allowed = fresh.pair:result(id, os.time())
        if allowed ~= nil or attempts == 0 then return finish(fresh, allowed == true, scope) end
        later(150, function(next_ctx) check(next_ctx, attempts - 1) end)
    end
    check(ctx, 22)
end

function adapter.transfer(ctx, step, base, later, finish)
    if not ctx.remote then return finish(ctx, adapter.apply(ctx, { step }, base)) end
    if step.party < base or step.party >= base + #slots.list
        or step.party == step.other_party or not adapter.layout_matches(ctx, base) then
        return finish(ctx, false)
    end
    if step.worker then
        local container, camp = worker_container(ctx)
        step.workplace = workplace(container, camp)
        if not step.workplace or ue.address(container) ~= step.worker_container_id then return finish(ctx, false) end
    end
    adapter.preflight(ctx, step, later, function(fresh, allowed, scope)
        if not allowed then
            if scope then sync_page(fresh, step.box) end
            return finish(fresh, false)
        end
        send_transfer(fresh, step, base, later, finish, scope)
    end)
end

function adapter.apply(ctx, steps, base)
    if ctx.remote then return false end
    if menu_stash or not adapter.layout_matches(ctx, base) then return false end
    for _, step in ipairs(steps) do
        local other, index = other_endpoint(ctx, step)
        if (step.other_party or step.worker) and #steps ~= 1 then return false end
        if step.other_party and (index < 0 or step.party == index) then return false end
        if step.party < base or not matches(ctx.otomo_container, step.party, step.outgoing)
            or not matches(other, index, step.incoming) then return false end
    end
    for i, step in ipairs(steps) do
        if not adapter.layout_matches(ctx, base) then return false end
        if not swap(ctx, step) then
            for j = i - 1, 1, -1 do
                local prev = steps[j]
                if not adapter.layout_matches(ctx, base) or not swap(ctx, {
                    party = prev.party, box = prev.box, incoming = prev.outgoing, outgoing = prev.incoming
                }) then
                    report_error("Party rollback incomplete. Check the party and Palbox.")
                    break
                end
            end
            refresh_glider(ctx)
            return false
        end
    end
    refresh_glider(ctx)
    return true
end


-- The 1.0 SDK assigns EPalPlayerInventoryType::WeaponLoadout the value 3.
local weapon_kind = 3
local tool_slots = require("SmartUtilities.tool_slots")

local function dynamic_identity(item)
    local world = assert(guid_to_string(item.DynamicId.CreatedWorldId), "Missing item world")
    local id = assert(guid_to_string(item.DynamicId.LocalIdInCreatedWorld), "Missing item ID")
    if id == "0-0-0-0" then
        assert(world == "0-0-0-0", "Incomplete item ID")
        return nil
    end
    return world .. "/" .. id
end

local function item_identity(item)
    local id = dynamic_identity(item)
    assert(id, "Uninitialized item ID")
    return id
end

local function inspect_item(slot, index, container_id, native_weapon)
    assert(is_valid(slot), "Invalid loadout slot")
    local id = slot:GetSlotId()
    assert(id.SlotIndex == index and guid_to_string(id.ContainerId) == container_id, "Wrong loadout slot")
    local empty, count = slot:IsEmpty(), slot:GetStackCount()
    if empty == true and count == 0 then return { name = "-" } end
    assert(empty == false and math.type(count) == "integer" and count > 0, "Unknown loadout contents")
    local item = slot:GetItemId()
    local name, identity = to_text(item.StaticId), dynamic_identity(item)
    if identity then
        assert(count == 1, "Unexpected dynamic item stack")
        return { name = name, id = identity }
    end
    assert(native_weapon and index >= 0 and index < 6 and name ~= "" and name ~= "None"
        and not tool_slots.is_tool(name), "Uninitialized item ID")
    local max = slot:GetMaxStack()
    assert(math.type(max) == "integer" and max > 1 and count <= max, "Invalid weapon stack")
    -- A stack can be selected and restored by slot and type, never transferred as a unique item.
    return { name = name, id = "stack:" .. index .. ":" .. name, stack = true }
end

-- Negative keys encode Common inventory indices (-1 is bag slot zero).
-- Normal stackables have no DynamicId. Only a verified empty is a destination.
local function inspect_bag(inv, state, seen)
    local out = {}
    local result = inv:TryGetContainerFromInventoryType(0, out)
    local bag = result == true and out.OutContainer or result
    if not is_valid(bag) then return end
    local id = assert(guid_to_string(bag:GetId()))
    assert(id ~= state.id and id ~= "0-0-0-0")
    local count = assert(math.tointeger(bag:Num()))
    assert(count >= 0 and count <= 1024)
    state.bag, state.bag_id, state.bag_size, state.bag_address = bag, id, count, assert(bag:GetAddress())
    for i = 0, count - 1 do
        local slot = bag:Get(i)
        assert(is_valid(slot))
        local entry = { name = "-" }
        if slot:IsEmpty() == true then
            entry = inspect_item(slot, i, id)
            entry.empty = true
        elseif slot:GetStackCount() == 1 and tool_slots.is_tool(to_text(slot:GetItemId().StaticId)) then
            entry = inspect_item(slot, i, id)
            assert(entry.id and not seen[entry.id], "Duplicate tool identity")
            seen[entry.id] = true
        else
            entry.occupied = true
        end
        state.items[-i - 1] = entry
    end
end

local function fishing_component(ctx, owner)
    owner = owner or ctx.pawn
    local fishing = safe(function() return owner.FishingComponent end)
    if not is_valid(fishing) then fishing = component(owner, "PalFishingComponent") end
    if not is_valid(fishing) then fishing = component(ctx.pc, "PalFishingComponent") end
    if is_valid(fishing) then return fishing end
end

local function fishing_state(ctx, owner, state)
    local fishing = fishing_component(ctx, owner)
    if not fishing then return end
    state.fishing = safe(function()
        if fishing:IsFishing() == false and fishing:IsCatchBattle() == false then
            state.rod_aim = fishing:IsAiming()
            return state.rod_aim
        end
        return true
    end)
end

function adapter.stop_rod_aim(ctx, expected)
    return safe(function()
        local shooter = ctx.pawn.ShooterComponent
        if not is_valid(shooter) then return end
        local weapon = shooter:GetHasWeapon()
        if not is_valid(weapon) or item_identity(weapon:GetItemId()) ~= expected then return end
        shooter:EndAim(false)
        local state = adapter.tool_snapshot(ctx)
        return state and state.selected == expected and state.held == expected and state.fishing == false
    end)
end

local function equipment_owner(pc, pawn)
    -- Possessing a mount changes pc.Pawn, but the rider still owns the loadout.
    local player = safe(function() return pc:GetDefaultPlayerCharacter() end)
    if is_valid(player) then return player end
    return pawn
end
adapter.equipment_owner = equipment_owner

local function loadout_selector(pc, owner)
    local selector = safe(function() return pc:GetLoadoutSelectorComponent() end)
    if not is_valid(selector) then
        owner = owner or equipment_owner(pc, safe(function() return pc.Pawn end))
        if is_valid(owner) then selector = safe(function() return owner.LoadoutSelectorComponent end) end
    end
    if is_valid(selector) then return selector end
end

function adapter.selected_weapon_index(pc)
    if not is_valid(pc) then return end
    return safe(function()
        local selector = loadout_selector(pc)
        if selector then return selector:GetNowSelectedIndex(weapon_kind) end
    end)
end

function adapter.tool_snapshot(ctx, with_bag)
    local ok, state = pcall(function()
        local inv, out = ctx.inv_data, {}
        assert(is_valid(inv) and is_valid(ctx.pc) and is_valid(ctx.pawn), "Missing player inventory")
        local result = inv:TryGetContainerFromInventoryType(weapon_kind, out)
        local container = result == true and out.OutContainer or result
        assert(is_valid(container), "WeaponLoadout unavailable")
        local owner = equipment_owner(ctx.pc, ctx.pawn)
        local selector = assert(loadout_selector(ctx.pc, owner), "Missing loadout selector")
        local id = assert(guid_to_string(container:GetId()), "Missing container ID")
        assert(id ~= "0-0-0-0", "Invalid container ID")
        local size = assert(math.tointeger(container:Num()))
        assert(size >= 1 and size <= 32, "Unexpected loadout size")
        local state = {
            id = id, address = assert(ue.address(container)), container = container, selector = selector,
            world = ctx.world, player = ctx.player, pawn = ctx.pawn_id, token = ctx.token, controller = ctx.controller_id,
            role = ctx.role, remote = ctx.remote, size = size, unlocked = assert(math.tointeger(inv:GetUnlockedWeaponSlotNum())),
            index = assert(math.tointeger(selector:GetNowSelectedIndex(weapon_kind))), items = {},
        }
        state.direct = size == 10 and selector.spawnedWeaponsArray ~= nil
        local seen = {}
        for i = 0, size - 1 do
            local entry = inspect_item(container:Get(i), i, id, true)
            if entry.id then
                assert(not seen[entry.id], "Duplicate item identity")
                seen[entry.id] = true
            end
            state.items[i] = entry
        end
        if with_bag then inspect_bag(inv, state, seen) end
        local selected = selector:GetNowSelectedItemSlot(weapon_kind)
        if is_valid(selected) and state.index >= 0 and state.items[state.index] then
            state.selected = inspect_item(selected, state.index, id, true).id
        end
        state.riding = adapter.movement(ctx).riding
        fishing_state(ctx, owner, state)
        state.grappling = safe(function()
            local movement = owner.CharacterMovement
            if is_valid(movement) then return movement:IsGrappling() end
        end)
        state.held = safe(function()
            local shooter = owner.ShooterComponent
            if not is_valid(shooter) then return end
            local held = shooter:GetHasWeapon()
            if not is_valid(held) then
                state.hand_actor = "none"
                return
            end
            local identity = safe(function()
                local item = held:GetItemId()
                local entry = state.items[state.index]
                local dynamic = dynamic_identity(item)
                if dynamic then return dynamic end
                if entry and entry.stack and held:GetLoadoutSelectorIndex() == state.index
                    and to_text(item.StaticId) == entry.name then return entry.id end
            end)
            if not identity then state.hand_actor = safe(function() return held:GetFullName() end) end
            return identity
        end)
        return state
    end)
    if ok then return state end
    return nil, state
end

local function tool_storage()
    local tool_referencer, tool_slot_pins, tool_rollback

    local function clear_tool_refs()
        tool_rollback = nil
        if is_valid(tool_referencer) then tool_referencer.ReferencedObjects:Empty() end
    end

    local function clear_tool_pins()
        if is_valid(tool_slot_pins) then tool_slot_pins.ReferencedObjects:Empty() end
    end

    local function recover_tools(ctx, log)
        local pending = tool_rollback
        if not pending then return true end
        if not ctx or ctx.world ~= pending.world or ctx.player ~= pending.player or ctx.pawn_id ~= pending.pawn
            or ctx.token ~= pending.token or ctx.controller_id ~= pending.controller or not is_valid(pending.container) then
            log("Tool rollback lost its owner or container. Check the loadout before saving.")
            clear_tool_refs()
            clear_tool_pins()
            return false
        end
        local ok, err = pcall(function()
            local inv, out = ctx.inv_data, {}
            assert(is_valid(inv), "Missing inventory")
            local result = inv:TryGetContainerFromInventoryType(weapon_kind, out)
            local c = result == true and out.OutContainer or result
            assert(same_slot(c, pending.container) and guid_to_string(c:GetId()) == pending.id, "Loadout changed")
            local refs, count = tool_referencer.ReferencedObjects, c:Num()
            assert(count <= pending.size, "Unexpected loadout size")
            for i = 1, count do assert(same_slot(c:Get(i - 1), refs[i]), "Loadout slot changed") end
            write_slots(c, c.ItemSlotArray, refs, pending.size, count + 1)
            if pending.size == 6 then clear_tool_pins() end
            clear_tool_refs()
        end)
        if ok then log("Original loadout restored after interrupted resize")
        elseif not pending.warned then
            log("Tool rollback pending. Do not save: %s", tostring(err))
            pending.warned = true
        end
        return ok
    end

    local function resize_tools(state, size)
        if state.remote then return false, "Server owns the loadout" end
        if tool_rollback then return false, "Tool rollback pending" end
        local ok, err = pcall(function()
            local c, n = state.container, state.size
            assert(is_valid(c) and c:Num() == n and state.index < 6)
            assert((n == 6 and size == 10) or (n >= 7 and n <= 10 and size == 6))
            tool_referencer = slot_referencer(tool_referencer)
            local refs = tool_referencer.ReferencedObjects
            for i = 0, n - 1 do
                local slot = c:Get(i)
                local entry = inspect_item(slot, i, state.id, true)
                assert(entry.id == state.items[i].id and (i < 6 or not entry.id), "Slot changed during resize")
                refs[i + 1] = slot
                assert(same_slot(refs[i + 1], slot), "Unrooted loadout slot")
            end
            if size > n then
                local class, id = refs[1]:GetClass(), c:GetId()
                assert(is_valid(class))
                for i = n, size - 1 do
                    local slot = StaticConstructObject(class, c)
                    assert(is_valid(slot))
                    slot.SlotIndex = i
                    for _, key in ipairs({ "A", "B", "C", "D" }) do slot.ContainerId.ID[key] = id.ID[key] end
                    assert(not inspect_item(slot, i, state.id).id, "New slot is not empty")
                    refs[i + 1] = slot
                    assert(same_slot(refs[i + 1], slot), "Unrooted new slot")
                end
                -- UPalItemContainer belongs to a UE GC cluster, so ItemSlotArray does not
                -- keep newly constructed slots alive until the container is rebuilt on load.
                tool_slot_pins = slot_referencer(tool_slot_pins)
                local pins = tool_slot_pins.ReferencedObjects
                pins:Empty()
                for i = n + 1, size do
                    pins[i - n] = refs[i]
                    assert(same_slot(pins[i - n], refs[i]), "Could not pin new loadout slot")
                end
            end
            local array = c.ItemSlotArray
            local written, issue = pcall(write_slots, c, array, refs, size, size > n and n + 1 or nil)
            if not written then
                tool_rollback = { container = c, size = n, id = state.id, token = state.token, pawn = state.pawn,
                    controller = state.controller, world = state.world, player = state.player }
                write_slots(c, array, refs, n)
                tool_rollback = nil
                error("Could not resize loadout; original layout restored: " .. tostring(issue))
            end
            if size < n then clear_tool_pins() end
        end)
        if not tool_rollback then
            if not ok and size > state.size then clear_tool_pins() end
            clear_tool_refs()
        end
        return ok, err
    end

    return {resize=resize_tools, recover=recover_tools, clear_pins=clear_tool_pins,
        clear_refs=clear_tool_refs, pending=function() return tool_rollback end}
end

local local_tools, server_tools = tool_storage(), {}
local function resources(owner)
    if not owner or owner.role ~= "server" then return local_tools end
    local key = owner.world .. "/" .. owner.player
    server_tools[key] = server_tools[key] or tool_storage()
    return server_tools[key]
end

function adapter.recover_tools(ctx, log)
    return resources(ctx).recover(ctx, log)
end

function adapter.resize_tools(state, size)
    return resources(state).resize(state, size)
end

local function tool_index(state, slot)
    local container, i = guid_to_string(slot.ContainerId), math.tointeger(slot.SlotIndex)
    if not container or not i or i < 0 then return end
    if container == state.bag_id then
        if i < state.bag_size then return -1 - i end
    elseif container == state.id and i < state.unlocked and i ~= state.index then
        return i
    end
end

local function widget_source(widget, state)
    local slot = adapter.inventory_slot(widget)
    if not is_valid(slot) or slot:IsEmpty() ~= false or slot:GetStackCount() ~= 1 then return end
    local index = tool_index(state, slot:GetSlotId())
    if index then return index, slot:GetItemId() end
end

local function matching_source(state, index, item)
    local entry = state.items[index]
    if entry and entry.id and entry.id == item_identity(item) then return index end
end

function adapter.drag_source(widget, state)
    return safe(function()
        return matching_source(state, widget_source(widget, state))
    end)
end

local function read_bag_tool(widget, state)
    local source, item = widget_source(widget, state)
    if not source or source >= 0 then return end
    local name = to_text(item.StaticId)
    if tool_slots.is_tool(name) then return source, item_identity(item), name end
end

function adapter.bag_tool(widget, state)
    local ok, source, id, name = pcall(read_bag_tool, widget, state)
    if ok then return source, id, name end
end

function adapter.drop_destination(widget, state)
    local slot = adapter.inventory_slot(widget)
    return safe(function()
        if not is_valid(slot) then return end
        local id = slot:GetSlotId()
        local index = tool_index(state, id)
        local before = state.items[index]
        if not before or (not before.id and not tool_slots.is_free(state, index)) then return end
        local actual = inspect_item(slot, id.SlotIndex, index < 0 and state.bag_id or state.id)
        if actual.id == before.id then return index end
    end)
end

function adapter.tool_button(ui, index)
    if not is_valid(ui.state.container) then return end
    return adapter.inventory_button(ui, function()
        local slot = ui.state.container:Get(index)
        if inspect_item(slot, index, ui.state.id).id ~= ui.state.items[index].id then return end
        return slot
    end)
end

-- The HUD model also handles click-to-place without a Slate drag.
-- nil means no lift, false means a lift we must leave alone.
function adapter.tool_lift(pc, state)
    local model = inventory.lift_model(pc)
    if not is_valid(model) then return end
    local lifted = safe(function() return model:IsLift() end)
    if lifted == false then return nil, model end
    if lifted ~= true then return false, model end
    local home
    local source = safe(function()
        local slot, info = model.SourceItemSlotId, model.SourceLiftItemInfo
        if info.Num ~= 1 then return end
        local i = math.tointeger(slot.SlotIndex)
        if i and i >= 6 and i < state.size and guid_to_string(slot.ContainerId) == state.id then
            home = matching_source(state, i, info.ItemId)
            return
        end
        return matching_source(state, tool_index(state, slot), info.ItemId)
    end)
    return source or false, model, home
end

function adapter.click_stored_tool(state, button, index, model, cancel)
    return safe(function()
        local ctx = adapter.get_context()
        if not ctx or ctx.token ~= state.token or ctx.pawn_id ~= state.pawn then return end
        local live = adapter.tool_snapshot(ctx)
        if not live or live.address ~= state.address or live.id ~= state.id or live.size ~= 10
            or live.items[index].id ~= state.items[index].id then return end
        local slot = live.container:Get(index)
        local bound = ue.address(inventory.inventory_slot(button))
        if not bound or bound ~= ue.address(slot) then return end
        if cancel then model:ResetLiftItem()
        else inventory.lift_slot(model, slot) end
    end)
end

function adapter.move_tool(ctx, state, source, target, log, lifted)
    return pcall(function()
        assert(not state.items[source].stack and not state.items[target].stack, "Cannot transfer weapon stacks")
        local displaced = state.items[target].id
        local net = adapter.item_channel(ctx, displaced)
        local container = state.container
        assert(is_valid(container) and container:Num() == state.size)
        local function endpoint(index)
            if index < 0 then
                assert(is_valid(state.bag) and state.bag:Num() == state.bag_size)
                return state.bag:Get(-index - 1), -index - 1, state.bag_id
            end
            assert((index < state.unlocked or index >= 6) and index ~= state.index)
            return container:Get(index), index, state.id
        end
        local a, ai, aid = endpoint(source)
        local b, bi, bid = endpoint(target)
        local function clear_lift()
            local index, model = adapter.tool_lift(ctx.pc, state)
            -- Only a verified drag can outlive the native cursor. The endpoints
            -- are still checked against the pickup identities below.
            assert(is_valid(model), "Lift model unavailable")
            if lifted ~= "drag" or index ~= nil then
                assert(index == source, "Lifted item changed")
                model:ResetLiftItem()
                assert(is_valid(model) and model:IsLift() == false, "Cannot clear lifted item")
            end
        end
        local from, to = inventory.checked_pair(ctx,
            { slot = a, index = ai, container = aid, id = assert(state.items[source].id), count = 1 },
            { slot = b, index = bi, container = bid, id = displaced, count = displaced and 1 or 0 },
            item_identity, log, lifted and clear_lift)
        assert(is_valid(state.selector) and state.selector:GetNowSelectedIndex(weapon_kind) == state.index)
        assert(is_valid(ctx.inv_data) and ctx.inv_data:GetUnlockedWeaponSlotNum() == state.unlocked)
        if displaced then
            log("Tools RequestSwap_ToServer: from=%d to=%d displaced=%s", source, target, displaced)
        else
            log("Tools RequestMove_ToServer: from=%d to=%d count=1", source, target)
        end
        adapter.request_item_move(net, from, to, 1, displaced)
    end)
end

local function direct_slot(state, index)
    assert(state.direct and is_valid(state.selector) and is_valid(state.container))
    assert(state.container:Num() == 10 and state.selector:GetNowSelectedIndex(weapon_kind) == state.index)
    local slot = state.container:Get(index)
    assert(inspect_item(slot, index, state.id, true).id == state.items[index].id)
    return slot
end

function adapter.tool_actor_ready(state, index)
    return safe(function()
        local actors = state.selector.spawnedWeaponsArray
        -- UE4SS can grow a TArray even on an out-of-bounds read.
        if index >= #actors then return false end
        local actor = actors[index + 1]
        return is_valid(actor) and actor:GetLoadoutSelectorIndex() == index
            and item_identity(actor:GetItemId()) == state.items[index].id
    end) == true
end

function adapter.prepare_tool(state, index)
    return pcall(function()
        local slot = direct_slot(state, index)
        local role = assert(tool_slots.list[index - 5])
        assert(state.items[index].id and tool_slots.accepts(role.key, state.items[index].name))
        local actors = state.selector.spawnedWeaponsArray
        assert(#actors == 6 or #actors == 10, "Unexpected loadout actor count")
        -- The selector builds its actor list before the extra inventory slots exist.
        if #actors == 6 then
            local empty = CreateInvalidObject()
            for i = 7, 10 do actors[i] = empty end
            assert(#actors == 10)
        end
        state.selector:OnUpdateWeaponLoadoutSlot(slot)
    end)
end

function adapter.select_direct(state, index)
    return pcall(function()
        direct_slot(state, index)
        assert((index >= 0 and index < state.unlocked) or
            (tool_slots.list[index - 5] and adapter.tool_actor_ready(state, index)))
        state.selector:SetWeaponLoadoutIndex(index)
    end)
end

function adapter.select_tool(state, index)
    return pcall(function()
        assert(is_valid(state.container) and is_valid(state.selector))
        assert(index >= 0 and index < state.unlocked and index < 6)
        local slot = state.container:Get(index)
        assert(inspect_item(slot, index, state.id, true).id == assert(state.items[index].id))
        state.selector:SetWeaponLoadoutIndex(index)
    end)
end

function adapter.tool_details(ctx, state, index)
    local container = index < 0 and state.bag or state.container
    if not is_valid(container) or not is_valid(ctx.pc) then return {} end
    local slot = safe(function() return container:Get(index < 0 and -index - 1 or index) end)
    if not is_valid(slot) then return {} end
    local item = safe(function() return slot:GetItemId() end)
    if not item then return {} end
    local info = {}
    local manager = safe(function() return FindFirstOf("PalItemIDManager") end)
    if is_valid(manager) then
        local data = safe(function() return manager:GetStaticItemData(item.StaticId) end)
        if is_valid(data) then
            info.weight = safe(function() return data:GetWorldScaledWeight(ctx.pc) end)
                or safe(function() return data.Weight end)
            info.rarity = safe(function() return data.Rarity end)
            info.max = safe(function() return data.Durability end)
        end
    end
    local dynamic = safe(function()
        local out = {}
        local found = slot:TryGetDynamicItemData(out)
        if found == true then return out.OutDynamicItemData end
        return found
    end)
    if not is_valid(dynamic) then dynamic = safe(function() return slot.DynamicItemData end) end
    if is_valid(dynamic) then
        info.durability = safe(function() return dynamic:GetDurability() end)
            or safe(function() return dynamic.Durability end)
        local max = safe(function() return dynamic:GetMaxDurability() end)
            or safe(function() return dynamic.MaxDurability end)
        if max and max > 0 then info.max = max end
    end
    return info
end

function adapter.tool_texture(image, name)
    if not is_valid(image) then return end
    local manager = safe(function() return FindFirstOf("PalItemIDManager") end)
    if not is_valid(manager) then return end
    local data = safe(function() return manager:GetStaticItemData(FName(name)) end)
    if is_valid(data) then return pcall(function() image:SetBrushFromSoftTexture(data.IconTexture, false) end) end
end

function adapter.essential_items(ctx)
    local inv = ctx.inv_data
    local owned, out = {}, {}
    if not is_valid(inv) then return owned end
    local enum = safe(function() return StaticFindObject("/Script/Pal.EPalPlayerInventoryType") end)
    local kind = is_valid(enum) and safe(function()
        return enum:GetValueByName(FName("EPalPlayerInventoryType::Essential"))
    end) or 2
    if kind < 0 then kind = 2 end
    local result = safe(function() return inv:TryGetContainerFromInventoryType(kind, out) end)
    local container = is_valid(result) and result or out.OutContainer
    if not is_valid(container) then container = safe(function() return inv:GetContainerFromInventoryType(kind) end) end
    if is_valid(container) then
        local items = safe(function() return container:GetItemSlotArray() end) or safe(function() return container.ItemSlotArray end)
        pcall(function()
            items:ForEach(function(_, value)
                local slot = unwrap(value)
                if is_valid(slot) and (safe(function() return slot:GetStackCount() end) or 0) > 0 then
                    local id = to_text(safe(function() return slot:GetItemId().StaticId end))
                    owned[id], owned[id:lower()] = true, true
                end
            end)
        end)
    end
    return owned
end

local function tower_count(player)
    local record = safe(function() return player:GetRecordData() end) or safe(function() return player.RecordData end)
    if not is_valid(record) then return nil end
    local flags = safe(function() return record.TowerBossDefeatFlag end)
    if not flags then return nil end
    local count, seen = 0, {}
    local ok = pcall(function()
        flags.Items:ForEach(function(_, item)
            local flag = unwrap(item)
            local key = to_text(flag.Key)
            if flag.Value == true and not seen[key] then
                count, seen[key] = count + 1, true
            end
        end)
    end)
    if ok then return count end
    local lib = safe(function() return StaticFindObject("/Script/Pal.Default__PalPlayerRecordDataUtility") end)
    if is_valid(lib) then return safe(function() return lib:GetRecordData_BoolCount(flags) end) end
end

function adapter.progression(ctx, progression_mode)
    if progression_mode == "free" then return {} end
    local state = { towers = tower_count(ctx.player_state) }
    if not progression_mode then state.owned = adapter.essential_items(ctx) end
    return state
end

local function describe(pal, database, names, parameters)
    local id = pal.species_id
    if names[id] == nil and is_valid(database) then
        local out = {}
        pcall(function() database:GetLocalizedCharacterName(FName(id), out) end)
        names[id] = to_text(out.OutText)
        local row = is_valid(parameters) and safe(function() return parameters:FindRow(id) end)
        local blueprint = row and safe(function() return row.BPClass end)
        names[id .. ":class"] = to_text(blueprint or safe(function() return database:GetBPClassName(FName(id)) end))
    end
    pal.family = names[id .. ":class"]
    pal.species_name = names[id] and names[id] ~= "" and names[id] or id
    if pal.display_name == id then pal.display_name = pal.species_name end
    local actor = safe(function() return pal.handle:TryGetIndividualActor() end)
    if is_valid(actor) then
        local marker = component(actor, "PalRideMarkerComponent")
        pal.ride_marker = is_valid(marker) and safe(function() return marker.RidePositionType end) ~= nil
        local movement = safe(function() return actor.CharacterMovement end)
        if is_valid(movement) then
            pal.fly = safe(function() return movement.NavAgentProps.bCanFly end)
            pal.swim = safe(function() return movement.NavAgentProps.bCanSwim end)
            pal.walk = safe(function() return movement.NavAgentProps.bCanWalk end)
        end
    end
end

local function describer()
    local db = safe(function() return FindFirstOf("PalDatabaseCharacterParameter") end)
    local parameters = safe(function()
        return StaticFindObject("/Game/Pal/DataTable/Character/DT_PalMonsterParameter.DT_PalMonsterParameter")
    end)
    local names = {}
    return function(pal) describe(pal, db, names, parameters) end
end

-- Filtered cells can be rebound without changing their widget or display index.
function adapter.palbox_cell(ctx, button, combat, base)
    if not is_valid(button) then return end
    local visual = combat and button or safe(function() return button.WBP_PalCommonCharacterSlot end)
    if not is_valid(visual) then return end
    local target = safe(function() return visual.TargetSlot end)
    if not is_valid(target) then return end
    local index = math.tointeger(safe(function() return target:GetSlotIndex() end))
    if not index or (combat and index >= base) then return end
    local target_id = ue.address(target)
    if not target_id then return end
    local container = ctx.palbox_container
    if combat then container = ctx.otomo_container end
    local slot, pal = inspect(container, index)
    -- Storage and Base Pals share the button Blueprint and have independent slot indices.
    local worker_container_id
    if not combat and ue.address(slot) ~= target_id then
        container = worker_container(ctx)
        worker_container_id = ue.address(container)
        if not worker_container_id then return end
        slot, pal = inspect(container, index)
    end
    if ue.address(slot) ~= target_id then return end
    if pal then
        local enrich = describer()
        enrich(pal)
    else
        pal = { slot_index = index }
    end
    pal.slot_address, pal.worker_container_id = target_id, worker_container_id
    return pal
end

function adapter.favorite_index(pal)
    if not pal or not is_valid(pal.handle) then return end
    local param = safe(function() return pal.handle:TryGetIndividualParameter() end)
    if is_valid(param) then return safe(function() return param:GetFavoriteIndex() end) end
end

function adapter.party_preview(origin, pal)
    if not pal then return end
    local ctx = adapter.get_context()
    if not ctx or ctx.token ~= origin.token or ctx.pawn_id ~= origin.pawn_id or ctx.box_id ~= origin.box_id
        or ctx.player ~= origin.player or ctx.world ~= origin.world then return end
    local slot, current = inspect(ctx.otomo_container, pal.slot_index)
    if current and current.stable_id == pal.stable_id then return slot, current.handle end
end

local function preview_handle(status, handle)
    -- The native hover renders the skin and partner skill, but also binds Drop Pal.
    -- Its unhover only unregisters that action and leaves the preview intact.
    status:UnhoveredAnyPalPanel_Internal()
    local ok, err = pcall(function() status:HoveredAnyPalPanel_Internal(handle) end)
    status:UnhoveredAnyPalPanel_Internal()
    if not ok then error(err) end
end

function adapter.preview_team_pal(ctx, status, pal)
    local _, handle = adapter.party_preview(ctx, pal)
    if is_valid(handle) and is_valid(status) then preview_handle(status, handle) end
end

local back_hooked, locked_list

local function restore_team_editing(status)
    if not locked_list or not is_valid(status) then return end
    local list = safe(function() return status.WBP_MainMenu_Pal_00 end)
    if ue.address(list) ~= locked_list then return end
    if pcall(function() list:SetLockEdit(false) end) then locked_list = nil end
end

function adapter.open_team_pal(ctx, status, pal)
    local _, handle = adapter.party_preview(ctx, pal)
    if not back_hooked or not is_valid(handle) or not is_valid(status) then return end
    local list = status.WBP_MainMenu_Pal_00
    local id = ue.address(list)
    if not id or list.isShowStatusWithList ~= false then return end
    if not same_slot(status.LastHoveredPalHandle, handle) then preview_handle(status, handle) end
    -- The native click handler requires a combat index. Use its transition
    -- directly so the Party capture and displayHandles stay in place.
    local ok, err = pcall(function()
        if list["Is Lock"] == false then
            locked_list = id
            list:SetLockEdit(true)
        end
        if list["Is Lock"] ~= true then return end
        list:ListToStatus(handle)
        if list.isShowStatusWithList then status["Setup Input Action"](status) end
    end)
    if is_valid(list) and list.isShowStatusWithList == false then restore_team_editing(status) end
    if not ok then error(err) end
end

function adapter.box_preview(ctx, index, id)
    return pals.find(ctx.palbox_container, index, id)
end

local function glider_speed(id, rank)
    local family = id:match("^[^_]+")
    if not family or not rank or rank < 1 or rank > 5 then return end
    local suffix = id == "WindChimes" and rank == 1 and "_Base" or ("_Tier%d"):format(rank - 1)
    local name = "BP_Glider_" .. id .. suffix
    local asset = "/Game/Pal/Blueprint/Equipment/Glider/" .. family .. "/" .. name
    local path = asset .. ".Default__" .. name .. "_C"
    local obj = safe(function() return StaticFindObject(path) end)
    if not is_valid(obj) then
        pcall(function() LoadAsset(asset .. "." .. name .. "_C") end)
        obj = safe(function() return StaticFindObject(path) end)
    end
    if is_valid(obj) then return safe(function() return obj.GliderMaxSpeed end) end
end

-- Only the open picker needs movement data. Cache plain numbers per species for this snapshot.
local function travel_reader(key)
    local cache, tables = {}, {}
    if key ~= "glider" then
        for _, name in ipairs({ "DT_PalMonsterParameter", "DT_PalMonsterParameter_Common" }) do
            local path = "/Game/Pal/DataTable/Character/" .. name .. "." .. name
            local data = safe(function() return StaticFindObject(path) end)
            if is_valid(data) then tables[#tables + 1] = data end
        end
    end
    return function(pal)
        pal.passives = pals.details(pal, pals.passives)
        local id = classifier.species(pal)
        if key == "glider" then
            if not classifier.accepts(pal, key, {}) then return end
            local tag = id .. "/" .. tostring(pal.rank)
            if cache[tag] == nil then cache[tag] = glider_speed(id, pal.rank) or false end
            pal.glide = cache[tag] or nil
            return
        end
        local stats = cache[pal.species_id]
        if not stats then
            stats = {}
            for _, data in ipairs(tables) do
                local row = is_valid(data) and safe(function()
                    return data:FindRow(pal.species_id) or data:FindRow(id)
                end)
                if row then
                    stats.sprint = safe(function() return row.RideSprintSpeed end)
                    stats.swim_dash = safe(function() return row.SwimDashSpeed end)
                    stats.stamina = safe(function() return row.Stamina end)
                    break
                end
            end
            cache[pal.species_id] = stats
        end
        pal.sprint, pal.swim_dash, pal.stamina = stats.sprint, stats.swim_dash, stats.stamina
    end
end

function adapter.party_unchanged(ctx, state)
    return safe(function()
        local party = ctx.otomo_container
        if party:Num() ~= state.size or ctx.palbox_container:Num() ~= state.capacity then return false end
        local next_pal = 1
        for i = 0, state.size - 1 do
            local slot, pal = party:Get(i), state.party[next_pal]
            if not is_valid(slot) or slot:GetSlotIndex() ~= i then return false end
            if pal and pal.slot_index == i then
                if slot:IsEmpty() ~= false or not is_valid(pal.handle) then return false end
                local handle = slot:GetHandle()
                if ue.address(handle) ~= ue.address(pal.handle)
                    or guid_to_string(handle:GetIndividualID().InstanceId) ~= pal.stable_id then return false end
                next_pal = next_pal + 1
            elseif slot:IsEmpty() ~= true then
                return false
            end
        end
        return true
    end)
end

function adapter.snapshot(ctx, with_box, picker_key)
    local state = adapter.progression(ctx)
    local enrich = describer()
    state.arena = adapter.is_in_arena(ctx)
    state.party, state.box, state.occupied = {}, {}, {}
    state.size = safe(function() return ctx.otomo_container:Num() end)
    state.capacity = safe(function() return ctx.palbox_container:Num() end)
    if not state.size or not state.capacity or state.capacity < 1 then return nil end
    for i = 0, state.size - 1 do
        local slot, pal = inspect(ctx.otomo_container, i)
        if not slot then return nil end
        if pal then
            enrich(pal)
            state.party[#state.party + 1] = pal
        end
    end
    if with_box then
        local travel = picker_key and travel_reader(picker_key)
        state.read_travel = travel
        for i = 0, state.capacity - 1 do
            local slot, pal = inspect(ctx.palbox_container, i)
            -- Unreadable Palbox entries are never valid destinations.
            if not slot or pal then state.occupied[i] = true end
            if pal then
                enrich(pal)
                state.box[#state.box + 1] = pal
            end
        end
    end
    return state
end

local function is_player_riding(ctx)
    local rider, controller
    if is_valid(ctx.rider_comp) then rider = safe(function() return ctx.rider_comp:IsRiding() end) end
    if rider == true then return true end
    if is_valid(ctx.pc) then controller = safe(function() return ctx.pc:IsRiding() end) end
    if controller == true then return true end
    if rider == false or controller == false then return false end
    return nil
end

local function spawned_slot(holder)
    if not is_valid(holder) then return nil end
    local index = safe(function() return holder:GetSpawnedOtomoID() end)
    if type(index) == "number" and math.tointeger(index) and index >= -1 then return index end
    return nil
end

adapter.spawned_slot = spawned_slot

function adapter.mount_candidate(ctx, key, base)
    local _, pal = inspect(ctx.otomo_container, slots.index(key, base))
    return pal
end

function adapter.deployed_mount(ctx, base)
    local index = spawned_slot(ctx.holder)
    if not slots.mount_at(index, base) or not adapter.layout_matches(ctx, base) then return end
    local _, pal = inspect(ctx.otomo_container, index)
    if not pal or pal.dead then return end
    local actor = ue.address(safe(function() return pal.handle:TryGetIndividualActor() end))
    if actor and actor == ue.address(safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(index) end)) then
        return pal
    end
end

function adapter.mount_transition(ctx, previous, base)
    local rider = ue.address(safe(function() return ctx.pc:GetDefaultPlayerCharacter() end))
    if not rider or not previous or not ctx.pawn_id then return false end
    local mount = adapter.deployed_mount(ctx, base)
    if not mount then return false end
    local actor = ue.address(safe(function() return mount.handle:TryGetIndividualActor() end))
    local riding = is_player_riding(ctx)
    if riding then return previous == rider and ctx.pawn_id == actor end
    return riding == false and ctx.pawn_id == rider and (previous == rider or previous == actor)
end

function adapter.on_utility_mount(ctx, base)
    local index = spawned_slot(ctx.holder)
    if not slots.mount_at(index, base) or not ctx.pawn_id or not adapter.layout_matches(ctx, base) then return false end
    return safe(function()
        local function controlled(i)
            return ue.address(ctx.holder:TryGetOtomoActorBySlotIndex(i)) == ctx.pawn_id
        end
        if not controlled(index) then return false end
        for i = 0, base - 1 do
            if controlled(i) then return false end
        end
        return true
    end)
end

function adapter.report_combat(ctx, base, log)
    local player = safe(function() return ctx.pc:GetDefaultPlayerCharacter() end)
    local param = safe(function() return player:GetCharacterParameterComponent():GetIndividualParameter() end)
    local buffs = component(player, "PalPassiveSkillComponent")
    local defense = safe(function() return param:GetDefense_withBuff() end)
    local attack = safe(function() return param:GetShotAttack_withBuff() end)
    local order = safe(function() return ctx.holder:GetOtomoOrder() end)
    log("Combat: spawned=%s order=%s defense=%s attack=%s", spawned_slot(ctx.holder) or "unknown",
        order or "unknown", defense or "unknown", attack or "unknown")
    for i = 0, base + #slots.list - 1 do
        local slot, pal = inspect(ctx.otomo_container, i)
        if pal then
            local effects = safe(function()
                local id = pal.handle:GetIndividualID()
                local skills = buffs:GetPassiveSkillsByGranterInstanceID(id)
                if type(skills) == "table" and not skills.GetArrayNum then return #skills end
                return skills:GetArrayNum()
            end)
            log("Player bonuses: slot=%d pal=%s effects=%s", i, pal.species_id, effects or "unknown")
        elseif not slot then
            log("Player bonuses: slot=%d unreadable", i)
        end
    end
end

-- The wheel writes a player-wide order, even while the rider possesses a different pawn.
function adapter.utility_orders(cfg, log)
    local base, peaceful = cfg.base_party_size, 2
    local saved, writing, warned
    local function utility(holder, container, index)
        if not index or not slots.list[index - base + 1] then return false end
        local _, pal = inspect(container, index)
        if not pal then return false end
        local actor = ue.address(safe(function() return pal.handle:TryGetIndividualActor() end))
        local deployed = safe(function() return holder:TryGetOtomoActorBySlotIndex(index) end)
        return actor and actor == ue.address(deployed)
    end
    local function valid_order(value)
        return value == 0 or value == 1 or value == peaceful
    end
    local function read(holder)
        local value = safe(function() return holder:GetOtomoOrder() end)
        if valid_order(value) then return value end
        if not warned then log("Cannot read the Otomo order") warned = true end
    end
    local function request(holder, value)
        writing = true
        local ok = pcall(function() holder:RequestSetOtomoOrder(value) end)
        writing = false
        return ok and read(holder) == value
    end
    local function same(ctx)
        return saved and ctx and saved.holder == ue.address(ctx.holder) and saved.token == ctx.token
            and saved.world == ctx.world and saved.player == ctx.player and saved.controller == ue.address(ctx.pc)
    end
    local function restore(holder)
        if not saved then return end
        local order = read(holder)
        if order == nil then return end
        if order ~= peaceful or saved.order == peaceful or request(holder, saved.order) then saved = nil end
    end
    local function sync(ctx, summoning)
        if not same(ctx) then saved = nil end
        if not ctx then return end
        if not cfg.force_utility_peaceful_order then return restore(ctx.holder) end
        local index = spawned_slot(ctx.holder)
        if not index then return end
        if index >= base then
            if not utility(ctx.holder, ctx.otomo_container, index) then return end
        elseif index ~= -1 or not summoning then
            return restore(ctx.holder)
        end
        local order = read(ctx.holder)
        if order == nil then return end
        if not saved then
            saved = { holder = ue.address(ctx.holder), controller = ue.address(ctx.pc),
                token = ctx.token, world = ctx.world, player = ctx.player, order = order }
        elseif order ~= peaceful then
            saved.order = order
        end
        if order ~= peaceful and not request(ctx.holder, peaceful) and not warned then
            log("Peaceful order not confirmed, retrying after deployment")
            warned = true
        end
    end
    local ok = pcall(RegisterHook, "/Script/Pal.PalOtomoHolderComponentBase:RequestSetOtomoOrder",
        function(self, arg)
            if writing or not saved or not cfg.force_utility_peaceful_order then return end
            local holder, value = unwrap(self), unwrap(arg)
            if ue.address(holder) ~= saved.holder or not valid_order(value) then return end
            local container = party_container(holder)
            if ue.address(container) ~= saved.token or not utility(holder, container, spawned_slot(holder)) then return end
            saved.order = value
            if value ~= peaceful then pcall(function() arg:set(peaceful) end) end
        end)
    if not ok then log("Order wheel hook unavailable, using periodic checks") end
    local function leave(owner)
        local ctx = saved and (owner or adapter.get_context())
        if same(ctx) then restore(ctx.holder) end
        saved = nil
    end
    return sync, leave
end

function adapter.swimming(ctx)
    local swimming = safe(function() return ctx.pawn:IsSwimming() end)
    if swimming then return true end
    local movement = safe(function() return ctx.pawn.CharacterMovement end)
    return is_valid(movement) and safe(function() return movement:IsSwimming() end) or false
end

function adapter.movement(ctx)
    local movement = safe(function() return ctx.pawn.CharacterMovement end)
    return {
        riding = is_player_riding(ctx),
        swimming = adapter.swimming(ctx),
        falling = is_valid(movement) and safe(function() return movement:IsFalling() or movement:IsFlying() end),
        spawned = spawned_slot(ctx.holder),
    }
end

local function hit_object(ref)
    if not ref then return end
    local obj = safe(function() return ref:Get() end) or ref
    if is_valid(obj) then return obj end
end

local trace_color = { R = 0, G = 0, B = 0, A = 0 }

local function hit_actor(hit, comp)
    return hit_object(safe(function() return hit.HitObjectHandle.Actor end))
        or hit_object(safe(function() return hit.HitObjectHandle.ReferenceObject end))
        or (comp and safe(function() return comp:GetOwner() end))
end

local function hidden_ore_mesh(comp, kind)
    -- Collision-only shapes can be hidden even on a live deposit.
    return kind == "StaticMeshComponent" and safe(function()
        return comp.bHiddenInGame == true or comp.bVisible == false
    end)
end

local function classify_hit(hit, player, report, aim)
    local point = hit.ImpactPoint
    local distance = resource.distance(player, point)
    local in_range = distance <= resource.reach_cm
    if not in_range and not report then return end
    local comp = hit_object(hit.Component)
    local actor = hit_actor(hit, comp)
    local actor_class, component_class = class_name_of(actor), class_name_of(comp)
    local foliage = resource.is_foliage(component_class)
    local mesh = comp and safe(function() return comp.StaticMesh end)
    if foliage and not is_valid(mesh) then
        mesh = safe(function() return comp:GetStaticMesh() end)
    end
    local name = is_valid(mesh) and to_text(mesh:GetFName()) or ""
    local role, detail = resource.role(actor_class, component_class, name, hit.Item)
    if role == "pickaxe" and hidden_ore_mesh(comp, component_class) then role = nil end
    if aim then
        aim.distance = distance
        aim.kind = detail or role
        if not role then
            local ground = component_class == "LandscapeHeightfieldCollisionComponent" or actor_class == "LandscapeStreamingProxy"
            aim.kind = ground and "ground" or actor_class == "BP_SimpleWater_C" and "water" or "obstacle"
            aim.reason = "aim_" .. aim.kind .. "_hint"
        elseif not in_range then
            aim.reason = "aim_far"
        end
    end
    if report then
        report("Tool aim: source=ray actor=%s component=%s mesh=%s item=%s in_range=%s role=%s",
            actor_class, component_class, name, tostring(hit.Item), tostring(in_range), role or "none")
    end
    if not in_range or not role then return end
    local id = foliage and (comp:GetAddress() .. "/" .. hit.Item) or actor:GetAddress()
    -- HitResult belongs to the call. Keep only the identity and a copy of the world position.
    return { role = role, kind = detail or role, id = id, actor_class = actor_class,
        point = { X = point.X, Y = point.Y, Z = point.Z } }
end

local fish_cache
function adapter.clear_resource_cache()
    fish_cache = nil
end

local function fish_current(ctx)
    return fish_cache and fish_cache.pawn == ctx.pawn_id and fish_cache.token == ctx.token
        and os.clock() < fish_cache.expires
end

local function fishing_actors(ctx, refresh, over_water)
    -- FindAllOf walks the global object array. Cache discovery only, never visibility or position.
    if refresh or not fish_current(ctx) then
        fish_cache = { pawn = ctx.pawn_id, token = ctx.token, expires = os.clock() + 1,
            shadows = safe(function() return FindAllOf("PalFishShadow") end) or {} }
    end
    -- The salvage mesh can be non-blocking. Both barrel ranks own this component.
    if over_water and not fish_cache.barrels then
        fish_cache.barrels = {}
        local parts = safe(function() return FindAllOf("PalMapObjectTreasureBoxSalvageParameterComponent") end)
        for _, part in ipairs(parts or {}) do
            local actor = is_valid(part) and safe(function() return part:GetOwner() end)
            if is_valid(actor) then table.insert(fish_cache.barrels, actor) end
        end
    end
    return fish_cache.shadows, over_water and fish_cache.barrels or {}
end

function adapter.refresh_fishing(ctx, water)
    fishing_actors(ctx, false, water)
end

local function report_fishing(ctx, shadows, barrels, report)
    local fishing = fishing_component(ctx, equipment_owner(ctx.pc, ctx.pawn))
    local rod = fishing and safe(function() return fishing:GetFishingRodModule() end)
    local native = is_valid(rod) and safe(function() return rod:GetTargetFishShadow() end)
    report("Fishing aim: shadows=%d barrels=%d component=%s module=%s native=%s", #shadows, #barrels,
        tostring(fishing ~= nil), tostring(is_valid(rod)), tostring(is_valid(native) and native:GetAddress() or "none"))
end

local function fishing_target(ctx, player, origin, lib, surface, class, report, ignore, scan)
    local direct_barrel = class:match("^BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank%d+_C$") ~= nil
    local over_water = class == "BP_SimpleWater_C"
    local shadows, barrels
    if direct_barrel then
        shadows, barrels = {}, { surface }
    elseif scan and (not fish_current(ctx) or (over_water and not fish_cache.barrels)) then
        scan.discover = over_water
        return
    else
        shadows, barrels = fishing_actors(ctx, report, over_water)
    end
    if report then report_fishing(ctx, shadows, barrels, report) end
    if #shadows == 0 and #barrels == 0 then return end
    -- The shadow can lie below the water mesh. Keep banks and other scenery in the sight trace.
    if over_water then ignore[#ignore + 1] = surface end
    local world = ctx.pawn:GetWorld()
    if not is_valid(world) then return end
    local layout = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
    if not is_valid(layout) then return end
    local width, height = ue.viewport(layout, ctx.pc)
    if not width then return end
    local world_id = world:GetAddress()
    local water_target = over_water or direct_barrel
    local radius = resource.fishing_radius(width, height, water_target)
    if radius <= 0 then return end
    local best, nearest, failure
    local function consider(actor, kind)
        local loc = actor:K2_GetActorLocation()
        local in_range, distance = resource.fishing_range(player, loc, water_target)
        if not in_range and not report then return end
        local owner = actor:GetWorld()
        if not is_valid(owner) or owner:GetAddress() ~= world_id then return end
        if not in_range then return distance, "out of range" end
        if actor.bHidden ~= false or actor:IsActorBeingDestroyed() ~= false then
            return distance, "hidden or despawning"
        end
        local point = { X = loc.X, Y = loc.Y, Z = loc.Z }
        local pos = {}
        if not layout:ProjectWorldLocationToWidgetPosition(ctx.pc, point, pos, true) then
            return distance, "projection failed"
        end
        local offset = reticle_distance(pos.ScreenPosition or pos, width, height)
        if offset > radius then return distance, "off reticle", offset end
        if best and offset >= best.offset then return end
        local sight = {}
        -- A direct hit already confirms visibility. The barrel origin can be below the water.
        local blocked = not direct_barrel and lib:LineTraceSingle(ctx.pawn, origin, point, 0, false,
            ignore, 0, sight, true, trace_color, trace_color, 0)
        if blocked ~= false then
            local obstacle = hit_actor(sight, hit_object(sight.Component))
            if not is_valid(obstacle) or obstacle:GetAddress() ~= actor:GetAddress() then
                if report then return distance, "blocked=" .. class_name_of(obstacle), offset end
                return
            end
        end
        best = { role = "rod", kind = kind, id = actor:GetAddress(), point = point, offset = offset, distance = distance }
    end
    local function inspect_fishing_target(actor, kind)
        if is_valid(actor) then
            local ok, distance, reason, offset = pcall(consider, actor, kind)
            if not ok then
                failure = distance
            elseif report and distance then
                -- Prefer the closest projected target. Fall back to player distance if none projects.
                if not nearest or (offset and (not nearest.offset or offset < nearest.offset))
                    or (not offset and not nearest.offset and distance < nearest.distance) then
                    nearest = { distance = distance, reason = reason, offset = offset }
                end
            end
        end
    end
    for _, actor in ipairs(barrels) do inspect_fishing_target(actor, "salvage") end
    for _, actor in ipairs(shadows) do inspect_fishing_target(actor, "rod") end
    if report then
        if failure then report("Fishing aim failed: %s", tostring(failure)) end
        if best then
            report("Fishing aim: role=rod kind=%s id=%s distance=%.0f cm offset=%.1f radius=%.1f",
                best.kind, tostring(best.id), best.distance, best.offset, radius)
        elseif nearest and nearest.offset then
            report("Fishing aim: closest to reticle distance=%.0f cm %s offset=%.1f radius=%.1f",
                nearest.distance, nearest.reason, nearest.offset, radius)
        elseif nearest then
            report("Fishing aim: nearest=%.0f cm %s", nearest.distance, nearest.reason)
        end
    end
    return best
end

local function reachability(lib, pawn, player, item)
    local point = item.point
    local result = "blocked"
    for _, height in ipairs({40, 0}) do
        local from = { X = player.X, Y = player.Y, Z = player.Z + height }
        local hit = {}
        local blocked = lib:LineTraceSingle(pawn, from, point, 0, false, {}, 0, hit, true,
            trace_color, trace_color, 0)
        if blocked == false then
            -- An ore actor can still overlap the scan after its mineable collision is gone.
            if item.role ~= "pickaxe" then return "clear" end
            if result == "blocked" then result = "no_contact" end
        elseif blocked then
            local comp = hit_object(hit.Component)
            local kind = class_name_of(comp)
            local id = resource.is_foliage(kind) and (comp:GetAddress() .. "/" .. tostring(hit.Item))
                or ue.address(hit_actor(hit, comp))
            if id == item.id then
                if item.role ~= "pickaxe" or not hidden_ore_mesh(comp, kind) then return "contact", kind end
                result = "hidden"
            end
        end
    end
    return result
end

local function pawn_sweeps(lib, pawn, player, yaw, items, invalid)
    local seen = {}
    for _, item in ipairs(items) do seen[item.id] = true end
    local start = { X = player.X, Y = player.Y, Z = player.Z + 30 }
    for _, offset in ipairs({0, -25, 25, -50, 50, -75, 75, -100, 100}) do
        local angle = math.rad(yaw + offset)
        local finish = { X = start.X + resource.scan_cm * math.cos(angle),
            Y = start.Y + resource.scan_cm * math.sin(angle), Z = start.Z }
        local hit = {}
        if lib:SphereTraceSingle(pawn, start, finish, 32, 0, false, {}, 0, hit, true,
            trace_color, trace_color, 0) and not hit.bStartPenetrating then
            local item = classify_hit(hit, player)
            if item and not seen[item.id] and not invalid[item.id] then
                seen[item.id] = true
                items[#items + 1] = item
            end
        end
    end
end

local function nearby_target(tracker, lib, ctx, player, origin, rotation, report, aim)
    local pawn = ctx.pawn
    local yaw = pawn:K2_GetActorRotation().Yaw
    local ok, items, invalid, incomplete = pcall(scanner.collect, lib, pawn, player, class_name_of, to_text, report)
    if not ok then
        if report then report("Nearby overlap unavailable: %s", tostring(items)) end
        items, invalid, incomplete = {}, {}, true
    end
    if incomplete then
        local swept, err = pcall(pawn_sweeps, lib, pawn, player, yaw, items, invalid)
        if not swept and report then report("Nearby sweeps unavailable: %s", tostring(err)) end
    end
    local visible, blocked, count = {}, 0, #items
    local layout = #items > 0 and StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
    local width, height
    if is_valid(layout) then width, height = ue.viewport(layout, ctx.pc) end
    for _, item in ipairs(items) do
        if not report and not resource_selector.score(item, player, yaw, origin, rotation, resource.same(tracker.current, item)) then
            invalid[item.id] = "outside_cone"
            goto continue
        end
        local sight, hit_component = reachability(lib, pawn, player, item)
        local status = sight
        if sight == "no_contact" or sight == "hidden" then
            count = count - 1
            invalid[item.id] = sight
        elseif sight == "blocked" then
            blocked = blocked + 1
            invalid[item.id] = sight
        elseif not width or ue.project(layout, ctx.pc, item.point, width, height) then
            status = "visible"
            visible[#visible + 1] = item
        else
            status = "offscreen"
        end
        if report then
            report("Nearby candidate: id=%s kind=%s distance=%.0f cm status=%s trace=%s actor=%s component=%s",
                tostring(item.key or item.id), item.kind, resource.distance(player, item.point), status, sight,
                item.actor_class or "-", hit_component or "-")
        end
        ::continue::
    end
    local now = os.clock()
    local target = tracker:update(now, player, yaw, origin, rotation, visible, invalid)
    if report then
        report("Nearby resources: count=%d visible=%d selected=%s actionable=%s incomplete=%s",
            count, #visible, tostring(target and (target.key or target.id)), tostring(target and target.actionable),
            tostring(incomplete))
    end
    if aim then
        aim.count = count
        if target then
            aim.kind, aim.distance, aim.age = target.kind, target.distance, now - target.since
        elseif count > 0 and #visible == 0 then
            aim.reason = blocked == count and "aim_blocked" or "aim_offscreen"
        end
    end
    return target, not incomplete or #items > 0
end

function adapter.resource_target(ctx, report, pressed, aim, tracker, scan)
    if not is_valid(ctx.pc) or not is_valid(ctx.pawn) then return end
    -- A fishing target can leave the actor list before its cached UObject becomes invalid.
    if pressed and pressed.role == "rod" then fish_cache = nil end
    local ok, target = pcall(function()
        local pawn = ctx.pc.Pawn
        if not is_valid(pawn) or pawn:GetAddress() ~= ctx.pawn_id then return end
        local camera = ctx.pc.PlayerCameraManager
        if not is_valid(camera) then return end
        local motion = adapter.movement(ctx)
        if motion.riding or motion.swimming or motion.falling then
            if tracker then tracker:reset() end
            if not motion.riding then
                if aim then aim.reason = "aim_on_foot" end
                return
            end
        end
        local lib = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        if not is_valid(lib) then return end
        local origin, rotation = camera:GetCameraLocation(), camera:GetCameraRotation()
        local player = pawn:K2_GetActorLocation()
        if scan then
            local pose = scan.pose
            scan.idle = pose and pose.x == player.X and pose.y == player.Y and pose.z == player.Z
                and pose.pitch == rotation.Pitch and pose.yaw == rotation.Yaw
            scan.pose = { x = player.X, y = player.Y, z = player.Z, pitch = rotation.Pitch, yaw = rotation.Yaw }
        end
        local scanned = false
        if tracker and not motion.riding then
            local success, nearby, complete = pcall(nearby_target, tracker, lib, ctx, player, origin, rotation, report, aim)
            if success then
                if nearby then return nearby end
                scanned = complete
            elseif report then
                report("Nearby scan unavailable: %s", tostring(nearby))
            end
        end
        -- Only fishing, diagnostics and the direct fallback still need the camera ray.
        local pitch, yaw = math.rad(rotation.Pitch), math.rad(rotation.Yaw)
        local horizontal = math.cos(pitch) * 5000
        local finish = { X = origin.X + horizontal * math.cos(yaw), Y = origin.Y + horizontal * math.sin(yaw),
            Z = origin.Z + 5000 * math.sin(pitch) }
        local hit, ignore = {}, {}
        if motion.riding then
            local rider = equipment_owner(ctx.pc, pawn)
            if rider:GetAddress() ~= ctx.pawn_id then ignore[1] = rider end
        end
        local contact = lib:LineTraceSingle(pawn, origin, finish, 0, false, ignore, 0, hit, true,
            trace_color, trace_color, 0)
        local land_fallback = not motion.riding and not scanned
        if contact and (land_fallback or (report and aim and not aim.reason)) then
            local direct = classify_hit(hit, player, report, aim)
            if land_fallback and direct then return direct end
            if direct and aim then aim.reason = "aim_none" end
        elseif not contact and report then
            report("Tool aim: source=ray no blocking hit")
        end
        local surface = hit_actor(hit, hit_object(hit.Component))
        local class = class_name_of(surface)
        local fishing
        if report or class == "BP_SimpleWater_C" or class:find("Fish") or scanner.near_water(lib, pawn, player) then
            fishing = fishing_target(ctx, player, origin, lib, surface, class, report, ignore, scan)
        end
        if motion.riding and not fishing and aim and aim.kind ~= "water" then
            aim.kind, aim.reason = nil, "tool_riding"
        end
        return fishing
    end)
    if ok then return target end
    if aim then aim.kind, aim.reason = nil, "aim_failed" end
    if report then report("Tool aim failed: %s", tostring(target)) end
end

function adapter.same_deployed_pal(ctx, index, id)
    return spawned_slot(ctx.holder) == index and matches(ctx.otomo_container, index, id)
end

local function otomo_actor(ctx, index)
    return safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(index) end)
end

local function selected_slot(holder)
    local index = safe(function() return holder:GetSelectedOtomoID() end)
    if type(index) == "number" then return math.tointeger(index) end
end

local function recall_ticket(ctx, pawn)
    local scope = sessions.capture(ctx, "holder_id")
    if not scope or not pawn or ue.address(ctx.pc) ~= ctx.controller_id then return end
    return { controller = ctx.controller_id, pawn = pawn, scope = scope }
end

local function same_recall_owner(ctx, ticket)
    return ticket.scope:matches(ctx, ticket.pawn) and ue.address(ctx.pc) == ticket.controller
end

function adapter.dismount_for_recall(ctx, index)
    local player = safe(function() return ctx.pc:GetDefaultPlayerCharacter() end)
    local rider = component(player, "PalRiderComponent")
    if not is_valid(rider) or not is_valid(safe(function() return player:GetActionComponent() end)) then return end
    local _, pal = inspect(ctx.otomo_container, index)
    local actor = ue.address(otomo_actor(ctx, index))
    local ticket = recall_ticket(ctx, ue.address(player))
    if not pal or not actor or not ticket or (ctx.pawn_id ~= actor and ctx.pawn_id ~= ticket.pawn) then return end
    ticket.dismount = true
    ticket.index, ticket.id, ticket.actor = index, pal.stable_id, actor
    if safe(function() return rider:GetOff(false, false) end) then return ticket end
end

function adapter.recall_ready(ctx, ticket)
    if not same_recall_owner(ctx, ticket) or (ctx.pawn_id ~= ticket.pawn and ctx.pawn_id ~= ticket.actor)
        or ue.address(safe(function() return ctx.pc:GetDefaultPlayerCharacter() end)) ~= ticket.pawn
        or not adapter.same_deployed_pal(ctx, ticket.index, ticket.id)
        or ue.address(otomo_actor(ctx, ticket.index)) ~= ticket.actor then
        return nil
    end
    local riding = is_player_riding(ctx)
    if riding == nil then return nil end
    return ctx.pawn_id == ticket.pawn and not riding
end

function adapter.mount_recall(base, later, log)
    local kind = 68 -- EPalActionType::ReturnOtomoPal
    local pending
    -- OnEndAction calls ThrowPalByOutSide, which summons the selection if it differs
    -- from PreHandle. Match that argument only for our recall, leaving E and the HUD alone.
    local installed, err = pcall(RegisterHook, "/Script/Pal.PalPlayerController:ThrowPalByOutSide",
        function(self, _, previous)
            if not pending or ue.address(unwrap(self)) ~= pending.controller
                or ue.address(unwrap(previous)) ~= pending.handle then return end
            local ticket = pending
            pending = nil
            local ctx = safe(adapter.get_context)
            if not same_recall_owner(ctx, ticket) or ctx.pawn_id ~= ticket.pawn then return end
            ticket.returned = true
            local selected = selected_slot(ctx.holder)
            if not selected or selected < 0 or selected >= base then return end
            local handle = safe(function() return ctx.holder:GetOtomoIndividualHandle(selected) end)
            if not is_valid(handle) then return end
            local ok, issue = pcall(function() previous:set(handle) end)
            if not ok then log("Cannot suppress summon after mount recall: %s", tostring(issue)) end
        end)
    if not installed then
        log("Animated mount recall unavailable: %s", tostring(err))
        return
    end

    local function play(ctx, index)
        local actor = otomo_actor(ctx, index)
        local actions = safe(function() return ctx.pawn:GetActionComponent() end)
        if not is_valid(actor) or not is_valid(actions) then return false end
        local function active_or_queued() return actions:IsActiveActionType(kind, true) end
        if safe(active_or_queued) then return true end
        local ticket = recall_ticket(ctx, ctx.pawn_id)
        if not ticket then return false end
        ticket.handle = ue.address(safe(function() return ctx.holder:GetOtomoIndividualHandle(index) end))
        if not ticket.handle then return false end
        local action = safe(function() return actions:PlayActionByType(actor, kind) end)
        if not is_valid(action) and not (is_valid(actions) and safe(active_or_queued)) then return false end
        pending = ticket
        later(3000, function() if pending == ticket then pending = nil end end)
        return true, ticket
    end
    return play, function() pending = nil end
end

local function ensure_dismounted(ctx)
    local riding = is_player_riding(ctx)
    if not riding then return riding == false end
    local rider = ctx.rider_comp
    if not is_valid(rider) then
        rider = component(safe(function() return ctx.pc:GetDefaultPlayerCharacter() end), "PalRiderComponent")
    end
    if not is_valid(rider) then return false end
    pcall(function() rider:GetOff(true, false) end)
    riding = is_player_riding(ctx)
    if riding and is_valid(rider) then
        pcall(function() rider:DettachRiderNoAnimation() end)
        riding = is_player_riding(ctx)
    end
    return riding == false
end

function adapter.recall(ctx, base, dismount, spawned, recall_combat)
    local holder = ctx.holder
    spawned = spawned or spawned_slot(holder)
    local utility = spawned ~= nil and spawned >= base
    if (dismount or utility or recall_combat) and not ensure_dismounted(ctx) then return end
    if ctx.remote then
        if utility or recall_combat then pcall(function() ctx.pc:InactiveOtomo() end) end
        return
    end
    local function recall_slot(i)
        local _, pal = inspect(ctx.otomo_container, i)
        if pal and is_valid(pal.handle) then
            local actor = otomo_actor(ctx, i)
            if not is_valid(actor) then actor = safe(function() return pal.handle:TryGetIndividualActor() end) end
            pcall(function() holder["Inactivate Otomo By Handle"](holder, pal.handle, false, {}) end)
            if is_valid(actor) then pcall(function() holder:InactiveActor(actor, false, {}) end) end
        end
    end
    if recall_combat then recall_slot(spawned) end
    for i = base, (safe(function() return ctx.otomo_container:Num() end) or 0) - 1 do
        recall_slot(i)
    end
    if utility or recall_combat then pcall(function() holder:SetActivateOtomoID_ToALL(-1) end) end
    if (selected_slot(holder) or 0) >= base then
        pcall(function() ctx.pc:SetOtomoSlot(0) end)
    end
end

function adapter.summon(ctx, index, base)
    local holder, pc = ctx.holder, ctx.pc
    local restore = selected_slot(holder) or 0
    if restore < 0 or restore >= base then restore = 0 end
    if not ctx.remote and not is_valid(otomo_actor(ctx, index)) then
        pcall(function() holder:SpawnOtomo(index) end)
    end
    local ok = pcall(function()
        pc:SetOtomoSlot(index)
        if not ctx.remote and holder:GetSelectedOtomoID() ~= index then error("Selection refused") end
        pc:ActivateCurrentOtomoNearThePlayer()
    end)
    pcall(function() pc:SetOtomoSlot(restore) end)
    return ok
end

function adapter.try_ride(ctx, index, id)
    if is_player_riding(ctx) ~= false or not adapter.same_deployed_pal(ctx, index, id) then return end
    if not is_valid(ctx.rider_comp) then return "wait" end
    local actor = otomo_actor(ctx, index)
    local marker = component(actor, "PalRideMarkerComponent")
    if not is_valid(marker) then return "wait" end
    pcall(function() ctx.rider_comp:Ride(marker, false) end)
end

local pressed = inventory.pressed

local function grapple_module(pawn, weapon)
    local player_id, weapon_id = ue.address(pawn), ue.address(weapon)
    if not player_id or not weapon_id then return end
    local owned
    for _, module in ipairs(safe(function() return FindAllOf("PalGrapplingGunModule") end) or {}) do
        if is_valid(module) then
            if ue.address(safe(function() return module:GetOuter() end)) == weapon_id then return module end
            if ue.address(safe(function() return module.ActionCharacter end)) == player_id then owned = module end
        end
    end
    return owned
end

function adapter.start_grapple_aim(ctx, id, take_over)
    local requested, aiming
    local ok, result = pcall(function()
        assert(is_valid(ctx.pawn), "missing player")
        local shooter = ctx.pawn.ShooterComponent
        assert(is_valid(shooter), "missing shooter")
        local weapon = shooter:GetHasWeapon()
        assert(is_valid(weapon) and item_identity(weapon:GetItemId()) == id, "grapple changed")
        requested, aiming = shooter:IsRequestAiming(), shooter:IsAiming()
        assert(type(requested) == "boolean" and type(aiming) == "boolean", "aim state unavailable")
        -- A borrowed tool or an LT chord owns the aim until it is returned.
        -- Alt over an already aimed, manually equipped grapple leaves native aim alone.
        local aim = { shooter = shooter, weapon = weapon, pawn = ctx.pawn,
            module = grapple_module(ctx.pawn, weapon), owned = take_over or not aiming,
            requested = requested, already_aiming = aiming }
        if not aiming then shooter:StartAim() end
        return aim
    end)
    if ok then return result end
    return nil, ("%s (requested=%s aiming=%s)"):format(result, tostring(requested), tostring(aiming))
end

function adapter.end_grapple_aim(aim, log)
    if not aim or not aim.owned or not is_valid(aim.shooter) then return end
    local ok, issue = pcall(function() aim.shooter:EndAim(false) end)
    if not ok then log("Grapple EndAim failed: %s", tostring(issue)) end
end

function adapter.same_grapple(aim, pc)
    return safe(function()
        if not is_valid(pc) or not is_valid(pc.Pawn) or ue.address(pc.Pawn) ~= ue.address(aim.pawn) then return false end
        if not is_valid(aim.shooter) or ue.address(pc.Pawn.ShooterComponent) ~= ue.address(aim.shooter) then return false end
        return is_valid(aim.weapon) and ue.address(aim.shooter:GetHasWeapon()) == ue.address(aim.weapon)
    end) == true
end

local reserved = { "LeftControl", "RightControl", "LeftAlt", "RightAlt", "LeftShift", "RightShift",
    "Tab", "Escape", "F4", "NumPadZero" }
local master_digits = { "One", "Two", "Three", "Four", "Five", "Six", "Seven" }

function adapter.grapple_activity(aim, pc, gamepad)
    local left = is_valid(pc) and pressed(pc, gamepad and "Gamepad_RightTrigger" or "LeftMouseButton") == true
    local movement = is_valid(aim.pawn) and safe(function() return aim.pawn.CharacterMovement end)
    local pulling
    if is_valid(movement) then pulling = safe(function() return movement:IsGrappling() end) end
    local module = aim.module
    if is_valid(module) then
        local state = safe(function() return module.GrapplingGunState end)
        if (type(state) == "number" and state ~= 0) or safe(function() return module:IsGrapplingAction() end) then
            return left, true
        end
    end
    return left, pulling
end

local shortcuts = require("SLib.shortcuts")
adapter.held = shortcuts.held

function adapter.master_input(pc, master, keys, tracking)
    return shortcuts.sample(pc, master, keys, tracking, reserved, #master_digits)
end

function adapter.master_blocking_key(pc, master)
    for _, name in ipairs(reserved) do
        if name ~= master and pressed(pc, name) then return name end
    end
    for _, name in ipairs(master_digits) do
        if name ~= master and pressed(pc, name) then return name end
    end
    return "unknown"
end

-- Reserve Pal Orders before the digit reaches the native wheel.
local orders_owner, orders_warning, reserve_orders
function adapter.guard_orders(pc, log)
    local enable = pc ~= nil
    if enable and (orders_owner or reserve_orders == false) then return end
    local owner = pc or orders_owner
    if not owner then return end
    if not is_valid(owner) then orders_owner = nil return end
    local ok, err = pcall(function() owner:SetDisablePartnerInstructionsFlag(FName("SmartUtilities"), enable) end)
    if ok then
        if orders_warning == nil then log("Pal orders reserved on the master key") end
        orders_owner, orders_warning = pc, false
    elseif not orders_warning then
        log("Cannot set Pal orders flag to %s: %s", tostring(enable), tostring(err))
        orders_warning = true
    end
end

function adapter.native_bindings(keys, log, master)
    local watched, bindings = { [master] = true }, {}
    for _, name in pairs(keys) do if name then watched[name] = true end end
    -- If the profile isn't exposed, protect the default Four chord.
    reserve_orders = watched.Four == true
    local orders
    local ok, err = shortcuts.each_binding(function(name, label)
        bindings[name] = bindings[name] or {}
        bindings[name][label] = true
        if label == "PartnerPalInstructions" then orders = orders or watched[name] == true end
    end)
    if not ok then
        if err then log("Unable to read native bindings: %s", tostring(err)) end
        return
    end
    if orders ~= nil then reserve_orders = orders end
    return bindings
end

function adapter.in_transition(ctx)
    local health = safe(function() return ctx.pawn:GetCharacterParameterComponent() end)
    local teleport = component(ctx.pawn, "PalSyncTeleportComponent")
    return (is_valid(health) and safe(function() return health:IsDead() end))
        or (is_valid(teleport) and safe(function() return teleport:IsTeleporting() end))
        or safe(function() return ctx.pawn:IsDead() end)
end

function adapter.inventory_input(ctx)
    if not is_valid(ctx.pc) then return false end
    if safe(function() return ctx.pc.bShowMouseCursor end) then return true end
    local service = safe(function() return FindFirstOf("PalHUDService") end)
    return is_valid(service) and safe(function() return service:IsAnyOverlayUIActive() end) == true
end

local native_menu_open = context.menu_open
adapter.cursor_menu_open = context.cursor_menu_open

function adapter.menu_open(ctx)
    return menu_stash ~= nil or native_menu_open(ctx)
end

function adapter.stash_utility_slots_for_ui(base_party_size, owner_class, log_fn, widget, error_log)
    if menu_stash then
        return false
    end
    local base = tonumber(base_party_size) or 5
    local ctx = adapter.get_context()
    if not ctx or not ctx.token or not is_valid(ctx.otomo_container) then
        return false
    end
    local cur_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    local combat = adapter.combat_size(ctx)
    if cur_num <= base or cur_num > base + #slots.list or combat ~= base then
        return false
    end
    local ok, err = reduce_party(ctx, cur_num, base, owner_class or "UI", widget)
    if menu_stash and menu_stash.unchanged then
        if log_fn then log_fn("Menu guard [%s]: keeping native party intact", menu_stash.owner_class) end
        return false
    end
    if ok and log_fn then
        log_fn("Menu guard [%s]: stashed %d utility slot(s) (Otomo Num -> %d)",
            tostring(owner_class), cur_num - base, base)
    elseif not ok then
        local report_stash_error = error_log or log_fn
        if report_stash_error then report_stash_error("Menu guard stash error: %s", tostring(err)) end
    end
    return ok
end

function adapter.restore_utility_slots_after_ui(base_party_size, log_fn, leaving_map, error_log)
    local stash = menu_stash
    if not stash then
        return false
    end

    local base = tonumber(base_party_size) or 5
    local ctx = not leaving_map and adapter.get_context()
    if not leaving_map and (not ctx or ctx.token ~= stash.token) then return false end
    if stash.unchanged then
        menu_stash = nil
        return true
    end
    if not is_valid(stash.container) then
        pcall(clear_stash)
        return false
    end

    local ok, err = pcall(restore_party, stash, base)
    if ok and ctx then refresh_glider(ctx) end
    if ok and log_fn then
        log_fn("Menu guard [%s]: restored %d utility slot(s) (Otomo Num -> %d)",
            stash.owner_class, stash.count - base, stash.count)
    elseif not ok and (error_log or log_fn) then
        (error_log or log_fn)("Menu guard restore error: %s", tostring(err))
    end
    return ok
end

local PARTY_MENU_CLASSES = {
    WBP_MainMenu_Pal_00_C = true,
    WBP_Menu_PalList_C = true,
}

local STATUS = "/Game/Pal/Blueprint/UI/PalStatus/WBP_PalStatus.WBP_PalStatus_C:"

-- SelectPalTab passes GetAllIndividualHandle to Setup, which aborts above
-- five handles. Only replace a complete local party list, never a Pal detail.
local function combat_handles(ctx, displayed, base)
    local count, length = adapter.party_size(ctx), #displayed
    if count < base or count > base + #slots.list or length > count then return end
    local limit = adapter.combat_size(ctx)
    if limit ~= base then return end
    local combat, seen = {}, 0
    for i = 0, count - 1 do
        local slot, pal = inspect(ctx.otomo_container, i)
        if not slot then return end
        if pal or length == count then
            seen = seen + 1
            if seen > length then return end
            local handle = unwrap(displayed[seen])
            if pal then
                if not same_slot(handle, pal.handle) then return end
                if i < base then combat[#combat + 1] = pal.handle end
            elseif is_valid(handle) then return end
        end
    end
    if seen == length then return combat end
end

local hooked_bp_widget_classes = {}

function adapter.install_party_menu_guard(cfg, log_fn, error_log, later, on_team, close_team, leave)
    local base = (cfg and cfg.base_party_size) or 5
    local status_hooked, updating_status, pending_status

    local function on_status_setup(param)
        if updating_status then return end
        local widget = unwrap(param)
        restore_team_editing(widget)
        local origin = adapter.get_context()
        if not is_valid(widget) or not origin then return end
        local ticket = { owner = ue.address(widget) }
        pending_status = ticket
        -- Wait for the Blueprint to finish writing displayHandles. Never
        -- retain the remote function argument or change the saved SlotArray.
        later(1, function()
            if pending_status ~= ticket then return end
            pending_status = nil
            local ctx = adapter.get_context()
            if not ctx or ctx.token ~= origin.token or ctx.pawn_id ~= origin.pawn_id or ctx.box_id ~= origin.box_id
                or ctx.player ~= origin.player or ctx.world ~= origin.world or not ticket.owner
                or ue.address(widget) ~= ticket.owner then return end
            local displayed = safe(function() return widget.displayHandles end)
            if not displayed then return end
            local combat = combat_handles(ctx, displayed, base)
            if not combat or #combat > 5 then
                if #displayed <= 5 then return end
                return error_log("Party status: cannot match %d displayed handles to the local party", #displayed)
            end
            if #combat ~= #displayed then
                updating_status = true
                local ok, err = pcall(function()
                    widget:Setup(combat)
                    assert(is_valid(widget) and #widget.displayHandles == #combat, "Unexpected display handle count")
                end)
                updating_status = false
                if not ok then return error_log("Party status setup failed: %s", tostring(err)) end
                if log_fn then log_fn("Party status: showing %d combat Pals", #combat) end
            end
            if on_team then on_team(widget, ctx) end
        end)
    end

    local retries, retry_pending = 0, false
    local function bind_status()
        if status_hooked then return end
        status_hooked = pcall(RegisterHook, STATUS .. "Setup", on_status_setup)
        if status_hooked then
            back_hooked = pcall(RegisterHook, STATUS .. "BackToList", function(param)
                restore_team_editing(unwrap(param))
            end)
            if not back_hooked then error_log("Party BackToList hook unavailable. Utility details disabled.") end
            pcall(RegisterHook, STATUS .. "Destruct", function(param)
                local widget = unwrap(param)
                restore_team_editing(widget)
                local id = ue.address(widget)
                if pending_status and pending_status.owner == id then pending_status = nil end
                if close_team then close_team(id) end
            end)
        end
        if status_hooked or retry_pending then return end
        if not later or retries >= 3 then return error_log("Party status Setup hook unavailable") end
        retries, retry_pending = retries + 1, true
        later(250 * retries, function()
            retry_pending = false
            bind_status()
        end)
    end

    local function on_widget_open(widget_param)
        local w = unwrap(widget_param)
        if not is_valid(w) then
            return
        end
        local cname = class_name_of(w)
        if PARTY_MENU_CLASSES[cname] then
            adapter.stash_utility_slots_for_ui(base, cname, log_fn, w, error_log)
        end
    end

    local function on_widget_close(widget_param)
        local w = unwrap(widget_param)
        if not is_valid(w) then
            return
        end
        local cname = class_name_of(w)
        if menu_stash and (cname == menu_stash.owner_class or cname == "WBP_InGameMainMenu_C") then
            adapter.restore_utility_slots_after_ui(base, log_fn, false, error_log)
        end
    end

    local function hook_bp_class_if_needed(w, cname)
        if hooked_bp_widget_classes[cname] or not is_valid(w) then
            return
        end
        local cls = safe(function() return w:GetClass() end)
        local full = is_valid(cls) and safe(function() return cls:GetFullName() end) or nil
        if not full then
            return
        end
        -- "WidgetBlueprintGeneratedClass /Game/.../WBP_Foo.WBP_Foo_C" -> "/Game/.../WBP_Foo.WBP_Foo_C"
        local cls_path = full:match("^%S+%s+(.+)$") or full
        hooked_bp_widget_classes[cname] = true

        local ok_s = pcall(function() RegisterHook(cls_path .. ":OnSetup", on_widget_open) end)
        local ok_c = pcall(function() RegisterHook(cls_path .. ":Construct", on_widget_open) end)
        local ok_cl = pcall(function() RegisterHook(cls_path .. ":OnClosed", on_widget_close) end)
        local ok_d = pcall(function() RegisterHook(cls_path .. ":Destruct", on_widget_close) end)
        if log_fn then
            log_fn("Menu guard bound BP hooks for %s (OnSetup=%s Construct=%s OnClosed=%s Destruct=%s)",
                cname, tostring(ok_s), tostring(ok_c), tostring(ok_cl), tostring(ok_d))
        end
    end

    -- 1) Native C++ lifecycle hooks (not shadowed by Blueprint overrides)
    local ok_act = pcall(function()
        RegisterHook("/Script/CommonUI.CommonActivatableWidget:ActivateWidget", on_widget_open)
    end)
    local ok_deact = pcall(function()
        RegisterHook("/Script/CommonUI.CommonActivatableWidget:DeactivateWidget", on_widget_close)
    end)
    local ok_close = pcall(function()
        RegisterHook("/Script/Pal.PalUserWidgetStackableUI:Close", on_widget_close)
    end)
    local map_ok, map_error = pcall(RegisterLoadMapPreHook, function()
        pending_status = nil
        locked_list = nil
        added_slots = {}
        if local_tools.pending() and not adapter.recover_tools(adapter.get_context(), error_log) and local_tools.pending() then
            error_log("Leaving map with an incomplete loadout. Restore the save backup before playing.")
            local_tools.clear_refs()
        end
        local_tools.clear_pins()
        if leave then
            local ok, err = pcall(leave)
            if not ok then error_log("Map cleanup failed: %s", tostring(err)) end
        end
        adapter.guard_orders(nil, log_fn or error_log)
        adapter.restore_utility_slots_after_ui(base, log_fn, true, error_log)
        if not adapter.paired_client and cfg.utility_pals ~= false then update_size(base + #slots.list, base + #slots.list) end
    end)
    if not map_ok then error_log("Map cleanup hook unavailable: %s", tostring(map_error)) end

    -- 2) Native NotifyOnNewObject fires BEFORE Blueprint Construct/OnSetup
    local ok_notify = type(NotifyOnNewObject) == "function" and pcall(function()
        NotifyOnNewObject("/Script/Pal.PalUserWidget", function(obj)
            if not is_valid(obj) then return end
            local cname = class_name_of(obj)
            if cname == "WBP_PalStatus_C" then bind_status() end
            if PARTY_MENU_CLASSES[cname] then
                hook_bp_class_if_needed(obj, cname)
                adapter.stash_utility_slots_for_ui(base, cname, log_fn, obj, error_log)
            end
        end)
    end)

    -- 3) Also bind immediately if any of the widgets are already loaded in memory
    if is_valid(safe(function() return StaticFindObject(STATUS .. "Setup") end)) then bind_status() end
    for cname in pairs(PARTY_MENU_CLASSES) do
        local existing = safe(function() return FindFirstOf(cname) end)
        if is_valid(existing) then
            hook_bp_class_if_needed(existing, cname)
        end
    end

    if log_fn then
        log_fn("Menu guard native hooks: Activate=%s Deactivate=%s Close=%s NotifyNew=%s",
            tostring(ok_act), tostring(ok_deact), tostring(ok_close), tostring(ok_notify))
    end
    return ok_act or ok_deact or ok_close or ok_notify
end

function adapter.install_startup_otomo_size_hook(cfg, log_fn)
    local base = (cfg and cfg.base_party_size) or 5
    local target_size = base + #slots.list
    local applied = update_size(target_size, target_size)

    local ok_notify = type(NotifyOnNewObject) == "function" and pcall(function()
        NotifyOnNewObject("/Script/Pal.PalGameSetting", function(obj)
            if set_size(obj, target_size, target_size) and log_fn then
                log_fn("Startup hook: set PalGameSetting.OtomoSlotNum=%d on new instance", target_size)
            end
        end)
    end)

    if log_fn then
        log_fn("Startup OtomoSlotNum=%d hook: applied=%d NotifyNew=%s",
            target_size, applied, tostring(ok_notify))
    end
    return applied > 0 or ok_notify
end

function adapter.install_combat_cycle_guard(cfg, log_fn)
    local base = (cfg and cfg.base_party_size) or 5
    local function clamp_if_needed(direction)
        local ctx = adapter.get_context()
        if not ctx or not is_valid(ctx.holder) then
            return
        end
        if not adapter.layout_matches(ctx, base) then return end
        local cur = tonumber(safe(function() return ctx.holder:GetSelectedOtomoID() end))
        if cur ~= nil and (cur >= base or cur < 0) then
            local clamped = logic.next_combat_slot(cur, direction, base)
            pcall(function() ctx.pc:SetOtomoSlot(clamped) end)
            if log_fn then
                log_fn("Combat cycle clamped slot %d -> %d", cur, clamped)
            end
        end
    end

    local function bind_post_cycle_hook(fn_path, direction)
        return pcall(function()
            RegisterHook(fn_path, function() end, function() clamp_if_needed(direction) end)
        end)
    end

    local ok_pc_inc = bind_post_cycle_hook("/Script/Pal.PalPlayerController:OnOtomoChangeIncrement", 1)
    local ok_pc_dec = bind_post_cycle_hook("/Script/Pal.PalPlayerController:OnOtomoChangeDecrement", -1)
    local ok_h_inc = bind_post_cycle_hook("/Script/Pal.PalOtomoHolderComponentBase:IncrementSelectOtomoID", 1)
    local ok_h_dec = bind_post_cycle_hook("/Script/Pal.PalOtomoHolderComponentBase:DecrementSelectOtomoID", -1)
    if log_fn then
        log_fn("Combat cycle guard hooks: PC(inc=%s dec=%s) Holder(inc=%s dec=%s)",
            tostring(ok_pc_inc), tostring(ok_pc_dec), tostring(ok_h_inc), tostring(ok_h_dec))
    end
    return (ok_pc_inc or ok_h_inc) and (ok_pc_dec or ok_h_dec)
end


function adapter.menu_stashed(ctx)
    if menu_stash and ctx.token ~= menu_stash.token then
        pcall(clear_stash)
    end
    return menu_stash ~= nil
end

-- A controller restart can skip the Blueprint close event. Wait for two gameplay
-- polls so that a widget being constructed cannot be mistaken for a closed menu.
function adapter.recover_menu(ctx, base, log_fn)
    if not adapter.menu_stashed(ctx) then return true end
    local stash = menu_stash
    local active = is_valid(stash.widget) and safe(function() return stash.widget:IsActivated() end)
    -- A cached CommonUI page can stay activated after it disappears. Only release
    -- this stale guard when no physical slots were removed.
    local hidden = active and stash.unchanged and safe(function() return stash.widget:IsVisible() end) == false
    if adapter.in_transition(ctx) or native_menu_open(ctx) or (active and not hidden) then
        stash.quiet_polls = 0
        return false
    end
    stash.quiet_polls = stash.quiet_polls + 1
    if stash.quiet_polls < 2 then return false end
    if hidden and log_fn then log_fn("Menu guard [%s]: releasing hidden team page", stash.owner_class) end
    return adapter.restore_utility_slots_after_ui(base, nil, false, stash.quiet_polls == 2 and log_fn or nil)
end

function adapter.party_size(ctx)
    return safe(function() return ctx.otomo_container:Num() end) or 0
end

function adapter.combat_size(ctx)
    return safe(function() return ctx.holder:GetMaxOtomoNum() end)
end

local sphere_adapter = require("SmartUtilities.sphere_adapter")({
    equipment_owner = equipment_owner, loadout_selector = loadout_selector,
    to_text = to_text, guid_to_string = guid_to_string, class_name_of = class_name_of,
    hit_actor = hit_actor, hit_object = hit_object, trace_color = trace_color,
})
for key, method in pairs(sphere_adapter) do adapter[key] = method end

function adapter.dedicated()
    local lib = safe(function() return StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end)
    local instance = safe(function() return FindFirstOf("PalGameInstance") end)
    if is_valid(lib) and is_valid(instance) then
        return safe(function() return lib:IsDedicatedServer(instance) end)
    end
end

local function within(index, limit)
    return math.type(index) == "integer" and index >= 0 and index < limit
end

-- Check stable identities without resolving species metadata for the whole Palbox.
local function unique_storage(ctx, state, workers)
    local seen = {}
    for _, pal in ipairs(state.party) do seen[pal.stable_id] = true end
    local function scan(container, size)
        if not size then return false end
        for i = 0, size - 1 do
            local slot, pal = inspect(container, i)
            if not slot then return false end
            if pal then
                if seen[pal.stable_id] then return false end
                seen[pal.stable_id] = true
            end
        end
        return true
    end
    return scan(ctx.palbox_container, state.capacity)
        and (not workers or scan(workers, safe(function() return workers:Num() end)))
end

function adapter.authorize_transfer(ctx, cfg, q, reserve_worker, now)
    if ctx.role ~= "server" or ctx.remote or not is_valid(ctx.pc)
        or safe(function() return ctx.pc:HasAuthority() end) ~= true
        or adapter.in_transition(ctx) or adapter.is_in_arena(ctx) then return false end
    if q.home ~= nil then
        if q.worker ~= nil or q.party ~= nil or q.other_party ~= nil or q.box ~= nil then return false end
        return tool_slots.can_edit(adapter.tool_snapshot(ctx, true), q, cfg.utility_tools)
    end
    if not within(q.party, 9) or q.party < 5 or (q.incoming and not cfg.utility_pals) then return false end
    local state, motion = adapter.snapshot(ctx, false), adapter.movement(ctx)
    if not state or state.size ~= 9 or logic.ambiguous_party(state) or not motion.spawned
        or motion.spawned >= 5 or motion.spawned == q.other_party or motion.riding ~= false then return false end
    local workers, camp = worker_container(ctx)
    if not unique_storage(ctx, state, workers) then return false end
    local key = slots.list[q.party - 4].key
    if q.other_party ~= nil then
        if q.box or q.worker or not within(q.other_party, 9) then return false end
        return logic.reorder(cfg, state, key, {slot_index=q.other_party, stable_id=q.incoming}, q.outgoing) ~= nil
    end
    local container, index = ctx.palbox_container, q.box
    if q.worker ~= nil then
        if q.box or not camp_member(ctx, camp) then return false end
        if not q.workplace or workplace(workers, camp) ~= q.workplace then return false end
        container, index = workers, q.worker
    end
    if not is_valid(container) or not within(index, safe(function() return container:Num() end) or 0) then
        return false
    end
    local slot, pal = inspect(container, index)
    if not slot or (pal and pal.stable_id) ~= q.incoming then return false end
    local old = logic.find(state.party, q.party)
    if (old and old.stable_id) ~= q.outgoing then return false end
    if pal then
        describer()(pal)
        if logic.validate(key, pal, cfg, state, false) then return false end
    elseif not old then return false end
    if q.worker ~= nil and reserve_worker then
        return reserve_worker(now, q.workplace, index, q.incoming, q.outgoing)
    end
    return true
end

function adapter.prepare_mounts(ctx, cfg, pending)
    if ctx.role ~= "server" or ctx.remote or not is_valid(ctx.pc)
        or safe(function() return ctx.pc:HasAuthority() end) ~= true then return end
    local state = adapter.snapshot(ctx, false)
    if not state or state.size ~= 9 or logic.ambiguous_party(state) then return end
    for i = 5, 7 do
        local pal = logic.find(state.party, i)
        local role = slots.mount_at(i, 5)
        if not pal then
            pending[i] = nil
        elseif pending[i] ~= pal.stable_id and not logic.validate(role.key, pal, cfg, state, true)
            and not is_valid(otomo_actor(ctx, i)) and is_valid(ctx.holder) then
            if pcall(function() ctx.holder:SpawnOtomo(i) end) then pending[i] = pal.stable_id end
        end
    end
end

function adapter.prepare_server_tools(state, pending)
    if state.role ~= "server" or state.remote or not state.direct or state.size ~= 10 then return end
    local selector = ue.address(state.selector)
    if not selector then return end
    if pending.selector ~= selector or pending.container ~= state.address then
        pending.selector, pending.container, pending.tools = selector, state.address, {}
    end
    for _, role in ipairs(tool_slots.list) do
        local index = role.home
        local item = state.items[index]
        if not item.id then
            pending.tools[index] = nil
        elseif pending.tools[index] ~= item.id and tool_slots.accepts(role.key, item.name) then
            pending.tools[index] = item.id
            if not adapter.tool_actor_ready(state, index) then adapter.prepare_tool(state, index) end
        end
    end
end

function adapter.align_hand(state, hand)
    if not state or state.role ~= "server" or state.remote or not state.direct
        or type(hand) ~= "table" or hand.loadout ~= state.id or not within(hand.index, 6)
        or hand.index >= state.unlocked or state.items[hand.index].id or state.held
        or state.hand_actor ~= "none" or state.riding ~= false or state.fishing ~= false
        or state.grappling ~= false or not tool_slots.list[state.index-5]
        or not state.selected or hand.tool ~= state.selected or state.items[state.index].id ~= state.selected then return false end
    local slot = safe(function() return direct_slot(state, state.index) end)
    if not is_valid(slot) then return false end
    return adapter.select_direct(state, hand.index)
end

local function serve(ctx, cfg, pending, log, hand)
    if adapter.in_transition(ctx) or adapter.is_in_arena(ctx) or not adapter.recover_tools(ctx, log) then return end
    local size, tools = adapter.party_size(ctx), adapter.tool_snapshot(ctx)
    if not tools or (tools.size ~= 6 and tools.size ~= 10) or (size ~= 5 and size ~= 9)
        or adapter.combat_size(ctx) ~= 5 then return end
    if cfg.utility_tools then adapter.prepare_server_tools(tools, pending) end
    if type(hand) == "table" and math.type(hand.id) == "integer" and hand.id > (pending.stow or 0)
        and math.type(hand.time) == "integer" and math.abs(os.time() - hand.time) <= 1
        and tools.hand_actor == "none" then
        pending.stow = hand.id
        adapter.align_hand(tools, hand)
    end
    if not cfg.utility_pals and size == 9 then
        local motion = adapter.movement(ctx)
        if motion.spawned == -1 and motion.riding == false then
            adapter.remove_empty_party_slots(ctx, 5)
        end
    end
    if not cfg.utility_tools and tools.size == 10 and tools.index < 6 then
        local empty = true
        for i = 6, 9 do if tools.items[i].id then empty = false end end
        if empty and not tools.fishing and not tools.grappling then adapter.resize_tools(tools, 6) end
    end
    if cfg.utility_pals and size == 5 then
        if not adapter.expand(ctx, 9) then return end
        log("Extended party for paired player")
    end
    if cfg.utility_tools and tools.size == 6 and tools.index < 6 then
        local ok, err = adapter.resize_tools(tools, 10)
        if not ok then return log("Server loadout unavailable: %s", tostring(err)) end
        log("Extended loadout for paired player")
    end
    if cfg.utility_pals then adapter.prepare_mounts(ctx, cfg, pending) end
    if cfg.utility_tools then return tool_slots.server_hand(tools, os.time()) end
end

local function inventory_guid(inv, kind)
    return safe(function()
        local out = {}
        local result = inv:TryGetContainerFromInventoryType(kind, out)
        local container = result == true and out.OutContainer or result
        if not is_valid(container) then return end
        local id = guid_to_string(container:GetId())
        if id ~= "0-0-0-0" then return id end
    end)
end

local function resolve_peer(role, profile, peer)
    local found
    for _, pc in ipairs(safe(function() return FindAllOf("PalPlayerController") end) or {}) do
        local ctx = context.network_context(pc, role, peer)
        if ctx and ctx.world == profile.world and ctx.player == profile.player then
            if found then return end
            found = ctx
        end
    end
    return found
end

function adapter.pair(config, cfg, log, network, root)
    local protocol = require("SmartUtilities.multiplayer")
    local profiles = protocol.profiles(config)
    local authority = config.role ~= "client"
    local peers, identity, expires = {}, nil, 0
    local host = config.role == "host"
    local reserve_worker = authority and protocol.worker_guard()
    local publish, update, attacks
    if root and authority and cfg.utility_pals then
        local combat = require("SmartUtilities.combat")
        publish = combat.owners(root)
        local problem
        update, problem, attacks = combat.open(root, cfg)
        assert(publish({}))
        assert(update and not problem, problem)
        if not host then log("Dedicated combat filters ready") end
    end
    network = network or protocol.network(require("SmartUtilities.peer").open(root, authority), profiles, authority)
    for player, profile in pairs(profiles) do
        local state = {profile=profile, pending={}}
        if authority and cfg.utility_pals and (not host or player ~= config.player) then
            state.sync, state.leave = adapter.utility_orders(cfg, log)
        end
        peers[player] = state
    end
    local function roster()
        local contexts = {}
        for _, pc in ipairs(safe(function() return FindAllOf("PalPlayerController") end) or {}) do
            local ctx = context.network_context(pc, "server")
            if not ctx and host then ctx = context.network_context(pc, "host") end
            if ctx then
                if is_valid(ctx.inv_data) then
                    ctx.loadout_guid = inventory_guid(ctx.inv_data, weapon_kind)
                    ctx.bag_guid = inventory_guid(ctx.inv_data, 0)
                end
                contexts[#contexts+1] = ctx
            end
        end
        return protocol.owners(contexts, config.world, cfg.utility_tools)
    end
    local function poll(state, now, available, owners, players)
        local profile = state.profile
        profile.policy = protocol.policy(cfg)
        local channel = available and network.channels[profile.player] or nil
        local pair = state.pair
        if not pair or pair.channel ~= channel then
            pair = channel and protocol.new(profile, authority and "server" or "client", channel)
            state.pair, state.pending = pair, {}
        end
        if authority then
            local ctx = players[profile.player]
            if ctx and ctx.role ~= "server" then ctx = nil end
            local ready
            if ctx and pair then
                local previous = pair.session
                ready = pair:announce(ctx, now, function(q)
                    return adapter.authorize_transfer(ctx, cfg, q, reserve_worker, now)
                end)
                if previous ~= pair.session then state.pending = {} end
            elseif pair then
                pair.owner = nil
            end
            if ready then
                pair.weapon = serve(ctx, cfg, state.pending, log, pair.hand)
                if publish and adapter.layout_matches(ctx, 5) and not adapter.in_transition(ctx)
                    and not adapter.is_in_arena(ctx) then
                    owners[#owners+1] = {ctx.controller_id, ctx.holder_id, ctx.token}
                end
            end
            if state.sync then
                if ready and adapter.layout_matches(ctx, 5) and not adapter.in_transition(ctx)
                    and not adapter.is_in_arena(ctx) then state.sync(ctx)
                elseif ctx then state.leave(ctx)
                else state.sync(nil) end
            end
            return
        end
        local offer = pair and pair:offer(now)
        local ctx = offer and resolve_peer("client", profile, offer)
        if not ctx then
            if pair then pair.owner = nil end
            return
        end
        local tools = pair.stow and adapter.tool_snapshot(ctx)
        local hand = tools and tool_slots.unarmed(tools) and {index=tools.index, loadout=tools.id} or nil
        if pair:accept(ctx, offer, now, hand) then
            identity, expires = {offer=offer, pair=pair, scope=sessions.capture(ctx, "holder_id", "box_id")}, offer.time + 4
        end
    end
    local function heartbeat()
        identity = nil
        local ok, err = pcall(network.poll, network)
        if not ok then log("Network unavailable: %s", tostring(err)) end
        local players = authority and safe(roster) or {}
        local local_host = host and players[config.player]
        if local_host and local_host.role ~= "host" then local_host = nil end
        local available = ok and (not authority or (host and local_host ~= nil)
            or (not host and adapter.dedicated() == true))
        local owners = {}
        if publish and local_host and adapter.layout_matches(local_host, 5)
            and not adapter.in_transition(local_host) and not adapter.is_in_arena(local_host) then
            owners[1] = {local_host.controller_id, local_host.holder_id, local_host.token}
        end
        for player, state in pairs(peers) do
            if not host or player ~= config.player then
                local success, problem = pcall(poll, state, os.time(), available, owners, players)
                if not success then log("Pairing failed: %s", tostring(problem)) end
            end
        end
        if publish and not publish(owners) then log("Ambiguous combat owners") end
        ExecuteInGameThreadWithDelay(300, heartbeat)
    end
    if not authority or host then
        adapter.paired_client = true
        adapter.get_context = function()
            if host then
                local ctx = (safe(roster) or {})[config.player]
                if not ctx or ctx.role ~= "host" then return end
                ctx.reserve_worker = reserve_worker
                return ctx
            end
            if not identity or os.time() > expires then return end
            local ctx = resolve_peer("client", config, identity.offer)
            if not identity.scope or not identity.scope:same_owner(ctx)
                or (cfg.utility_pals and not adapter.layout_matches(ctx, 5)) then return end
            ctx.pair, ctx.connection = identity.pair, identity.pair.session
            return ctx
        end
        adapter.local_controller = function(param)
            local ctx = adapter.get_context()
            return ctx and ctx.controller_id == ue.address(unwrap(param))
        end
    end
    ExecuteInGameThreadWithDelay(250, heartbeat)
    return update, attacks
end

return adapter
