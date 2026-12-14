local logic = require("SmartUtility.slot_manager")
local classifier = require("SmartUtility.pal_classifier")
local slots = require("SmartUtility.slot_definitions")
local resource = require("SmartUtility.resource_target")
local scanner = require("SmartUtility.resource_scanner")
local spheres = require("SmartUtility.sphere_selector")
local report_error = require("SmartUtility.log").write
local adapter = {}

local menu_stash, stash_referencer

local ue = require("SmartUtility.ue4ss_read")
local safe, is_valid, unwrap = ue.safe, ue.valid, ue.unwrap

local function clear_stash()
    if is_valid(stash_referencer) then
        stash_referencer.ReferencedObjects:Empty()
    end
    menu_stash = nil
end

local function slot_referencer(existing)
    if is_valid(existing) then return existing end
    local class = StaticFindObject("/Script/Engine.ObjectReferencer")
    local outer = StaticFindObject("/Engine/Transient")
    assert(is_valid(class) and is_valid(outer), "Missing slot referencer class or package")
    local flags = EObjectFlags.RF_Transient | EObjectFlags.RF_MarkAsRootSet
    local ref = StaticConstructObject(class, outer, 0, flags)
    assert(is_valid(ref), "Could not construct slot referencer")
    return ref
end

local function to_text(value)
    if value == nil then
        return ""
    end
    if type(value) == "string" then
        return value
    end
    local ok, s = pcall(function()
        return value:ToString()
    end)
    if ok and type(s) == "string" then
        return s
    end
    return tostring(value)
end

local function guid_to_string(guid)
    if not guid then
        return nil
    end
    local target = guid
    local nested = safe(function() return guid.ID end)
    if nested ~= nil then
        target = nested
    end
    local a = safe(function() return target.A end)
    local b = safe(function() return target.B end)
    local c = safe(function() return target.C end)
    local d = safe(function() return target.D end)
    if not math.tointeger(a) or not math.tointeger(b) or not math.tointeger(c) or not math.tointeger(d) then
        return nil
    end
    return string.format("%s-%s-%s-%s", tostring(a), tostring(b), tostring(c), tostring(d))
end

local function class_name_of(obj)
    if not is_valid(obj) then
        return "<invalid>"
    end
    local cls = safe(function() return obj:GetClass() end)
    if is_valid(cls) then
        return to_text(safe(function() return cls:GetFName() end))
    end
    return "<unknown>"
end
adapter.class_name = class_name_of


local function component(actor, name)
    local cls = safe(function() return StaticFindObject("/Script/Pal." .. name) end)
    if is_valid(actor) and is_valid(cls) then return safe(function() return actor:GetComponentByClass(cls) end) end
end

local function party_container(holder)
    if not is_valid(holder) then return end
    return safe(function() return holder:GetCharacterContainer() end)
        or safe(function() return holder.CharacterContainer end)
        or safe(function() return holder.TargetContainer end)
end

function adapter.local_controller(param)
    local controller = unwrap(param)
    if not is_valid(controller) then return false end
    local local_player = safe(function() return controller:IsLocalPlayerController() end)
    if local_player == nil then local_player = safe(function() return controller:IsLocalController() end) end
    return local_player == true and safe(function() return controller:HasAuthority() end) == true
end

function adapter.get_context()
    local pc
    for _, controller in ipairs(safe(function() return FindAllOf("PalPlayerController") end) or {}) do
        if adapter.local_controller(controller) then
            pc = controller
            break
        end
    end
    if not pc then return nil end
    local player_state = safe(function() return pc.PlayerState end)
    if not is_valid(player_state) then
        return nil, "Missing PlayerState"
    end

    local pawn = safe(function() return pc.Pawn end)
        or safe(function() return pc:K2_GetPawn() end)

    local holder = safe(function() return pc.BP_OtomoPalHolderComponent end)
        or safe(function() return player_state:GetOtomoHolderComponent() end)
        or safe(function() return pc:GetOtomoHolderComponent() end)
        or safe(function() return player_state.OtomoHolderComponent end)
    if not is_valid(holder) and is_valid(pawn) then
        local hcls = safe(function() return StaticFindObject("/Script/Pal.PalOtomoHolderComponentBase") end)
        if is_valid(hcls) then
            holder = safe(function() return pawn:GetComponentByClass(hcls) end)
        end
    end

    local otomo_container = party_container(holder)

    local storage = safe(function() return player_state:GetPalStorage() end)
        or safe(function() return player_state.PalStorage end)
    local palbox_container = is_valid(storage) and (
        safe(function() return storage.TargetContainer end)
        or safe(function() return storage:GetCharacterContainer() end)
    ) or nil

    local inv_data = safe(function() return player_state:GetInventoryData() end)

    local transmitter = safe(function() return pc:GetTransmitter() end) or safe(function() return pc.Transmitter end)
    local net = is_valid(transmitter) and safe(function() return transmitter:GetCharacterContainer() end)
    if not is_valid(net) then
        local candidates = safe(function() return FindAllOf("PalNetworkCharacterContainerComponent") end) or {}
        if #candidates == 1 and is_valid(candidates[1]) then
            local owner = ue.address(safe(function() return candidates[1]:GetOwner() end))
            if owner and owner == ue.address(pc) then net = candidates[1] end
        end
    end
    if not is_valid(pawn) or not is_valid(otomo_container) or not is_valid(palbox_container)
        or not is_valid(holder) or not is_valid(net) then return nil end

    local instance = safe(function() return FindFirstOf("PalGameInstance") end)
    local world = is_valid(instance) and to_text(safe(function() return instance:GetSelectedWorldSaveDirectoryName() end)) or ""
    world = world:match("([^/\\]+)[/\\]?$")
    if not world or #world ~= 32 or not world:match("^%x+$") then return nil end
    local player = guid_to_string(safe(function() return player_state:GetPlayerUId() end)
        or safe(function() return player_state.PlayerUId end))
    if not player or player == "0-0-0-0" then return nil end
    return {
        pc = pc, pawn = pawn, player_state = player_state, holder = holder,
        otomo_container = otomo_container, palbox_container = palbox_container,
        inv_data = inv_data, net_container = net, world = world, player = player,
        glider_comp = component(pawn, "PalGliderComponent"),
        rider_comp = component(pawn, "PalRiderComponent"),
        token = ue.address(otomo_container),
        controller_id = ue.address(pc),
        holder_id = ue.address(holder),
        box_id = ue.address(palbox_container),
        pawn_id = ue.address(pawn),
    }
end

function adapter.is_in_arena()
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

local function on_expedition(param, save)
    local assigned = safe(function() return param:IsAssignedToExpedition() end)
    if type(assigned) == "boolean" then return assigned end
    local id = guid_to_string(safe(function() return save.MapObjectConcreteInstanceIdAssignedToExpedition end))
    return id ~= nil and id ~= "0-0-0-0"
end

local function passive_ids(param, save)
    local list = safe(function() return save.PassiveSkillList end)
        or safe(function() return param:GetPassiveSkillList() end)
    if not list then return end
    local ids = {}
    local ok = pcall(function()
        list:ForEach(function(_, value)
            ids[to_text(unwrap(value)):lower()] = true
        end)
    end)
    if ok then return ids end
end

local function read_slot_entry(slot, idx, with_passives)
    if not is_valid(slot) then
        return nil
    end
    local handle = safe(function() return slot:GetHandle() end)
    if not is_valid(handle) then
        return nil
    end
    local param = safe(function() return handle:TryGetIndividualParameter() end)
    if not is_valid(param) then
        return nil
    end
    local save_param = safe(function() return param.SaveParameter end)
    local species_id = save_param and to_text(safe(function() return save_param.CharacterID end)) or ""
    local nickname = save_param and to_text(safe(function() return save_param.NickName end)) or ""
    local level = (save_param and tonumber(safe(function() return save_param.Level end)))
        or tonumber(safe(function() return param:GetLevel() end))
        or 0
    local id_struct = safe(function() return handle:GetIndividualID() end)
        or safe(function() return param.IndividualId end)
    local stable_id = guid_to_string(id_struct and (safe(function() return id_struct.InstanceId end) or id_struct) or nil)
    local display_name = (nickname ~= "" and nickname) or species_id

    if not stable_id or stable_id == "0-0-0-0" then return nil end
    local hp = safe(function() return param:GetHP() end) or safe(function() return save_param.HP end)
    if hp and type(hp) ~= "number" then hp = safe(function() return hp.Value end) end
    return {
        slot_index = idx, handle = handle, species_id = species_id, display_name = display_name,
        stable_id = stable_id, level = level, rank = tonumber(safe(function() return save_param.Rank end)),
        expedition = on_expedition(param, save_param),
        passives = with_passives and passive_ids(param, save_param) or nil,
        dead = safe(function() return param:IsDead() end) == true or (hp ~= nil and hp <= 0),
    }
end

local function inspect(container, idx, with_passives)
    if not is_valid(container) or idx < 0 or idx >= (safe(function() return container:Num() end) or 0) then return end
    local slot = safe(function() return container:Get(idx) end)
    if not is_valid(slot) or safe(function() return slot:GetSlotIndex() end) ~= idx then return end
    local empty = safe(function() return slot:IsEmpty() end)
    if empty == true then return slot, nil end
    local pal = empty == false and read_slot_entry(slot, idx, with_passives)
    if pal then return slot, pal end
end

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
            owner_class = owner or "Safe-Shrink", widget = widget, quiet_polls = 0, shrink_incomplete = true,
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

local function shrink_empty(ctx, base)
    local container = ctx.otomo_container
    if not adapter.layout_matches(ctx, base) then return false end
    for idx = 0, base - 1 do
        if not inspect(container, idx) then return false end
    end
    if not reduce_party(ctx, base + #slots.list, base) then return false end
    update_size(base, base + #slots.list)
    return true
end

local function other_endpoint(ctx, step)
    if step.other_party then return ctx.otomo_container, step.other_party end
    return ctx.palbox_container, step.box
end

local function updated(holder, slot, index, old)
    if not is_valid(holder) or not is_valid(slot) then return end
    local handle = old and old.handle
    pcall(function() holder:OnUpdateSlot(slot, handle) end)
    pcall(function() holder:UpdateSlotInServer(index, handle) end)
    pcall(function() holder:UpdateSlot(index, handle) end)
end

local function swap(ctx, step)
    local other, index = other_endpoint(ctx, step)
    local target, old = inspect(ctx.otomo_container, step.party)
    local source, incoming = inspect(other, index)
    if not target or not source or (incoming and incoming.expedition) or (old and old.stable_id) ~= step.outgoing
        or (incoming and incoming.stable_id) ~= step.incoming then return false end
    local a = safe(function() return target:GetSlotId() end)
    local b = safe(function() return source:GetSlotId() end)
    if not a or not b or not is_valid(ctx.net_container) then return false end
    local from, to = a, b
    if step.incoming then from, to = b, a end
    local sent, err = pcall(function() ctx.net_container:RequestSwap_ToServer_Rep(from, to) end)
    if not sent then report_error("Party swap failed at slot %d: %s", step.party, tostring(err)) end
    -- A callback can throw after the native transfer. Always reconcile the actual endpoints.
    if not matches(ctx.otomo_container, step.party, step.incoming)
        or not matches(other, index, step.outgoing) then return false end
    updated(ctx.holder, target, step.party, old)
    if step.other_party then updated(ctx.holder, source, index, incoming) end
    return true
end

function adapter.apply(ctx, steps, base, shrink)
    if menu_stash or not adapter.layout_matches(ctx, base) then return false end
    for _, step in ipairs(steps) do
        local other, index = other_endpoint(ctx, step)
        if step.other_party and (index < 0 or step.party == index or shrink or #steps ~= 1) then return false end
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
    local ok = not shrink or shrink_empty(ctx, base)
    refresh_glider(ctx)
    return ok
end


-- The 1.0 SDK assigns EPalPlayerInventoryType::WeaponLoadout the value 3.
local weapon_kind = 3
local tool_slots = require("SmartUtility.tool_slots")

local function item_identity(item)
    local world = assert(guid_to_string(item.DynamicId.CreatedWorldId), "Missing item world")
    local id = assert(guid_to_string(item.DynamicId.LocalIdInCreatedWorld), "Missing item ID")
    assert(id ~= "0-0-0-0", "Uninitialized item ID")
    return world .. "/" .. id
end

local function inspect_item(slot, index, container_id)
    assert(is_valid(slot), "Invalid loadout slot")
    local id = slot:GetSlotId()
    assert(id.SlotIndex == index and guid_to_string(id.ContainerId) == container_id, "Wrong loadout slot")
    local empty, count = slot:IsEmpty(), slot:GetStackCount()
    if empty == true and count == 0 then return { name = "-" } end
    assert(empty == false and count == 1, "Unknown loadout contents")
    local item = slot:GetItemId()
    return { name = to_text(item.StaticId), id = item_identity(item) }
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
        elseif slot:GetStackCount() == 1 and tool_slots.role(to_text(slot:GetItemId().StaticId)) then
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

local function fishing_active(ctx, owner)
    local fishing = fishing_component(ctx, owner)
    if fishing then
        return safe(function() return fishing:IsFishing() or fishing:IsAiming() or fishing:IsCatchBattle() end)
    end
end

local function equipment_owner(pc, pawn)
    -- Possessing a mount changes pc.Pawn, but the rider still owns the loadout.
    local player = safe(function() return pc:GetDefaultPlayerCharacter() end)
    if is_valid(player) then return player end
    return pawn
end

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
            size = size, unlocked = assert(math.tointeger(inv:GetUnlockedWeaponSlotNum())),
            index = assert(math.tointeger(selector:GetNowSelectedIndex(weapon_kind))), items = {},
        }
        local seen = {}
        for i = 0, size - 1 do
            local entry = inspect_item(container:Get(i), i, id)
            if entry.id then
                assert(not seen[entry.id], "Duplicate item identity")
                seen[entry.id] = true
            end
            state.items[i] = entry
        end
        if with_bag then inspect_bag(inv, state, seen) end
        local selected = safe(function() return selector:GetNowSelectedItemSlot(weapon_kind) end)
        if is_valid(selected) and state.index >= 0 and state.items[state.index] then
            state.selected = inspect_item(selected, state.index, id).id
        end
        state.riding = adapter.movement(ctx).riding
        state.fishing = fishing_active(ctx, owner)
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
            local identity = safe(function() return item_identity(held:GetItemId()) end)
            if not identity then state.hand_actor = safe(function() return held:GetFullName() end) end
            return identity
        end)
        return state
    end)
    if ok then return state end
    return nil, state
end

local tool_referencer, tool_slot_pins, tool_rollback

local function clear_tool_refs()
    tool_rollback = nil
    if is_valid(tool_referencer) then tool_referencer.ReferencedObjects:Empty() end
end

local function clear_tool_pins()
    if is_valid(tool_slot_pins) then tool_slot_pins.ReferencedObjects:Empty() end
end

function adapter.recover_tools(ctx, log)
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
        clear_tool_refs()
    end)
    if ok then log("Original loadout restored after interrupted resize")
    elseif not pending.warned then
        log("Tool rollback pending. Do not save: %s", tostring(err))
        pending.warned = true
    end
    return ok
end

function adapter.resize_tools(state, size)
    if tool_rollback then return false, "Tool rollback pending" end
    local ok, err = pcall(function()
        local c, n = state.container, state.size
        assert(is_valid(c) and c:Num() == n and state.index < 6)
        assert((n == 6 and size == 10) or (n >= 7 and n <= 10 and size == 6))
        tool_referencer = slot_referencer(tool_referencer)
        local refs = tool_referencer.ReferencedObjects
        for i = 0, n - 1 do
            local slot = c:Get(i)
            local entry = inspect_item(slot, i, state.id)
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
        -- UPalItemContainer belongs to a UE GC cluster, so ItemSlotArray does not
        -- keep newly constructed slots alive until the container is rebuilt on load.
        if size > n then
            tool_slot_pins = slot_referencer(tool_slot_pins)
            local pins = tool_slot_pins.ReferencedObjects
            pins:Empty()
            for i = n + 1, size do
                pins[i - n] = refs[i]
                assert(same_slot(pins[i - n], refs[i]), "Could not pin new loadout slot")
            end
        else
            clear_tool_pins()
        end
    end)
    if not tool_rollback then clear_tool_refs() end
    return ok, err
end

local function resolves_slot(manager, slot)
    if not is_valid(manager) or not is_valid(slot) then return nil end
    return safe(function()
        local out = {}
        local found = manager:TryGetSlot(slot:GetSlotId(), out)
        if found == false then return false end
        local resolved = found == true and out.Slot or found
        if is_valid(resolved) then return resolved:GetAddress() == slot:GetAddress() end
    end)
end

local probe_dumped = {}

local function collect_members(obj, kind)
    local seen, names = {}, {}
    local cls = safe(function() return obj:GetClass() end)
    local depth = 0
    while is_valid(cls) and depth < 8 do
        local cname = to_text(safe(function() return cls:GetFName() end))
        if depth > 0 and not cname:find("Pal", 1, true) then break end
        pcall(function()
            local iter = kind == "fn" and cls.ForEachFunction or cls.ForEachProperty
            if not iter then return end
            iter(cls, function(member)
                local name = to_text(safe(function() return member:GetFName() end))
                if name ~= "" and not seen[name] then
                    seen[name] = true
                    names[#names + 1] = name
                end
            end)
        end)
        cls = safe(function() return cls:GetSuperStruct() end)
        depth = depth + 1
    end
    table.sort(names)
    return names
end

local function describe_array(arr)
    if not arr then return "nil" end
    local values = {}
    local ok = pcall(function()
        if type(arr.ForEach) == "function" then
            arr:ForEach(function(_, elem)
                local v = safe(function() return elem:get() end)
                if v == nil then v = elem end
                values[#values + 1] = to_text(v)
            end)
        else
            local n = safe(function() return arr:GetArrayNum() end) or #arr
            for i = 1, n do values[#values + 1] = to_text(arr[i]) end
        end
    end)
    if not ok then return "unreadable" end
    return #values == 0 and "[]" or ("[" .. table.concat(values, ",") .. "]")
end

local function describe_permission(slot)
    local perm = safe(function() return slot.Permission end)
    if not perm then return "nil" end
    local parts = {}
    for _, key in ipairs({ "TypeA", "TypeB", "ItemStaticIds" }) do
        local v = safe(function() return perm[key] end)
        if v ~= nil then
            local rendered = (type(v) == "userdata" or type(v) == "table") and describe_array(v) or tostring(v)
            parts[#parts + 1] = key .. "=" .. rendered
        end
    end
    if #parts == 0 then return tostring(perm) end
    return table.concat(parts, " ")
end

local function dump_class_once(tag, obj, log)
    local cname = class_name_of(obj)
    if cname == "" or probe_dumped[tag .. ":" .. cname] then return end
    probe_dumped[tag .. ":" .. cname] = true
    local funcs = collect_members(obj, "fn")
    local props = collect_members(obj, "prop")
    log("Tools probe %s class=%s funcs=[%s]", tag, cname, table.concat(funcs, ", "))
    log("Tools probe %s class=%s props=[%s]", tag, cname, table.concat(props, ", "))
end

function adapter.probe_tools(ctx, state, log, phase)
    if not state or not is_valid(state.container) or not log then return end
    local c = state.container
    local inv = ctx and ctx.inv_data
    local weight = safe(function() return inv.NowWeight end)
    if weight == nil then
        local raw = safe(function() return inv:GetNowWeight() end)
        weight = safe(function() return raw.Value end) or raw
    end
    local pinned = is_valid(tool_slot_pins) and (safe(function() return tool_slot_pins.ReferencedObjects:GetArrayNum() end)
        or safe(function() return #tool_slot_pins.ReferencedObjects end)) or 0
    log("Tools probe [%s]: size=%d unlocked=%d index=%d pinned=%s weight=%s",
        tostring(phase), state.size, state.unlocked, state.index, tostring(pinned), tostring(weight))
    dump_class_once("container", c, log)
    local slot0 = safe(function() return c:Get(0) end)
    if is_valid(slot0) then dump_class_once("slot", slot0, log) end
    local manager = safe(function()
        local utility = StaticFindObject("/Script/Pal.Default__PalUtility")
        if is_valid(utility) then return utility:GetItemContainerManager(ctx.pc) end
    end)
    local resolved = {}
    for i = 0, state.size - 1 do
        local slot = safe(function() return c:Get(i) end)
        resolved[#resolved + 1] = string.format("%d=%s", i, tostring(resolves_slot(manager, slot)))
    end
    log("Tools probe TryGetSlot [%s]: manager=%s %s", tostring(phase), tostring(is_valid(manager)), table.concat(resolved, " "))
    local inspect_indices = state.size >= 7 and { 0, 6 } or { 0 }
    for _, i in ipairs(inspect_indices) do
        local slot = safe(function() return c:Get(i) end)
        if is_valid(slot) then
            local sid = safe(function() return slot:GetSlotId() end)
            local empty = safe(function() return slot:IsEmpty() end)
            local count = safe(function() return slot:GetStackCount() end)
            local item = safe(function() return slot:GetItemId() end)
            local dyn = safe(function() return slot:TryGetDynamicItemData() end)
            if dyn == nil then dyn = safe(function() return slot.DynamicItemData end) end
            log("Tools probe slot %d [%s]: class=%s slot_index=%s cid=%s empty=%s count=%s item=%s dyn=%s perm={%s}",
                i, tostring(phase), class_name_of(slot),
                tostring(sid and sid.SlotIndex), tostring(sid and guid_to_string(sid.ContainerId)),
                tostring(empty), tostring(count), tostring(item and to_text(item.StaticId)),
                tostring(is_valid(dyn)), describe_permission(slot))
        end
    end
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

local function tool_source(state, slot, item, count)
    if count ~= 1 then return end
    local i = tool_index(state, slot)
    local entry = state.items[i]
    if entry and entry.id and entry.id == item_identity(item) then return i end
end

-- The native widget can finish the lift before the next game-thread poll.
-- Resolve its actual slot while the drag operation still owns the payload.
local function widget_slot(widget)
    if not is_valid(widget) then return end
    local slot = safe(function()
        local inner = widget.MyItemSlotWidget
        if is_valid(inner) then return inner.targetSlot end
    end)
    if not is_valid(slot) then
        slot = safe(function()
            local out = {}
            local result = widget:GetTargetSlot(out)
            return out.targetSlot or out.TargetSlot or result
        end)
    end
    if is_valid(slot) then return slot end
    return widget
end

function adapter.drag_source(widget, state)
    local slot = widget_slot(widget)
    return safe(function()
        if not is_valid(slot) or slot:IsEmpty() ~= false then return end
        return tool_source(state, slot:GetSlotId(), slot:GetItemId(), slot:GetStackCount())
    end)
end

function adapter.drop_destination(widget, state)
    local slot = widget_slot(widget)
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

local item_widgets = "/Game/Pal/Blueprint/UI/Thumbnails/Item/"
local slot_class = item_widgets .. "WBP_PalInGameMenuItemSlotButton.WBP_PalInGameMenuItemSlotButton_C"
local slot_button = item_widgets .. "Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"

-- Setup binds the icon, weight, durability events and common HUD info window
-- to the very same UPalItemSlot, including a tool on loan to the loadout.
function adapter.tool_button(ui, index)
    if not is_valid(ui.widget_lib) or not is_valid(ui.pc) or not is_valid(ui.state.container) then return end
    return safe(function()
        local cls = StaticFindObject(slot_class)
        if not is_valid(cls) then return end
        local btn = ui.widget_lib:Create(ui.pc, cls, ui.pc)
        if not is_valid(btn) or not is_valid(btn.MyItemSlotWidget) then return end
        local slot = ui.state.container:Get(index)
        if inspect_item(slot, index, ui.state.id).id ~= ui.state.items[index].id then return end
        btn.IsEnableQuickEquip, btn.IsUsableSlot, btn.IsEnableDragDrop = false, false, false
        btn.bShouldDisplayItemInfo = true
        btn:Setup(slot)
        local bound = btn.MyItemSlotWidget.targetSlot
        if is_valid(bound) and bound:GetAddress() == slot:GetAddress() then return btn end
    end)
end

local input_installed = false
function adapter.install_tool_input(handlers)
    if input_installed then return end
    input_installed = true
    local function install(path, callback)
        local ok, err = pcall(RegisterHook, path, function(self, _, event, operation)
            local success, issue = pcall(callback, unwrap(self), event, unwrap(operation))
            if not success then report_error("Inventory input: %s", tostring(issue)) end
        end)
        if not ok then report_error("Inventory hook %s: %s", path, tostring(err)) end
    end
    -- OnDragCancelled is a delegate of UDragDropOperation. The source binds
    -- its exported Blueprint function to that delegate in OnDragDetected.
    install(slot_button .. "OnDragDetected", handlers.start)
    install(slot_button .. "OnDrop", handlers.drop)
    install(slot_button .. "OnDropCanceled_Internal", handlers.finish)
    install(slot_button .. "OnClicked_Internal", handlers.click)
    install(slot_button .. "OnPreviewMouseButtonDown", handlers.preview)
    install(slot_button .. "OnMouseButtonUp", handlers.release)
    install(slot_button .. "OnUnhovered_Internal", handlers.leave)
    install("/Script/UMG.UserWidget:OnPreviewMouseButtonDown", handlers.preview)
    install("/Game/Pal/Blueprint/UI/UserInterface/MainMenu/InventoryEquipment/WBP_InventoryEquipment."
        .. "WBP_InventoryEquipment_C:ToggleQuickStackPanel", handlers.panel_changed)
end

function adapter.pointer_button(event)
    return safe(function()
        local lib = StaticFindObject("/Script/Engine.Default__KismetInputLibrary")
        if not is_valid(lib) then return false end
        local key = lib:PointerEvent_GetEffectingButton(unwrap(event))
        return to_text(key.KeyName)
    end)
end

function adapter.right_button_event(event)
    return adapter.pointer_button(event) == "RightMouseButton"
end

-- The HUD model also handles click-to-place without a Slate drag.
-- nil means no lift, false means a lift we must leave alone.
function adapter.tool_lift(pc, state)
    local model = safe(function()
        if not is_valid(pc) then return end
        local utility = StaticFindObject("/Script/Pal.Default__PalUtility")
        if not is_valid(utility) then return end
        local hud = utility:GetHUDService(pc)
        if is_valid(hud) then return hud:GetLiftSlotModel() end
    end)
    if not is_valid(model) then return end
    local lifted = safe(function() return model:IsLift() end)
    if lifted == false then return nil, model end
    if lifted ~= true then return false, model end
    local source = safe(function()
        local slot, info = model.SourceItemSlotId, model.SourceLiftItemInfo
        return tool_source(state, slot, info.ItemId, info.Num)
    end)
    return source or false, model
end

function adapter.move_tool(ctx, state, source, target, log, lifted)
    return pcall(function()
        local displaced = state.items[target].id
        local method = displaced and "RequestSwap_ToServer" or "RequestMove_ToServer"
        local fn = StaticFindObject("/Script/Pal.PalNetworkItemComponent:" .. method)
        assert(is_valid(fn), "Missing " .. method)
        local params = {}
        fn:ForEachProperty(function(prop)
            params[#params + 1] = to_text(prop:GetFName()):lower()
        end)
        local signature = table.concat(params, ",")
        local expected_signature = displaced and "requestid,slota,slotb" or "requestid,to,froms"
        assert(signature == expected_signature, "Unexpected " .. method .. " parameters: " .. signature)
        local tx = safe(function() return ctx.pc:GetTransmitter() end) or ctx.pc.Transmitter
        assert(is_valid(tx), "Missing transmitter")
        local net = tx:GetItem()
        assert(is_valid(net), "Missing item network component")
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
        local manager = safe(function()
            local utility = StaticFindObject("/Script/Pal.Default__PalUtility")
            if is_valid(utility) then return utility:GetItemContainerManager(ctx.pc) end
        end)
        local from, to = resolves_slot(manager, a), resolves_slot(manager, b)
        log("Tools TryGetSlot: source=%s target=%s", tostring(from), tostring(to))
        if is_valid(manager) then
            assert(from and to, "Item manager could not resolve the same slots")
        end
        if lifted then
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
        local expected = assert(state.items[source].id)
        assert(inspect_item(a, ai, aid).id == expected, "Source changed")
        assert(inspect_item(b, bi, bid).id == displaced, "Target changed")
        assert(is_valid(state.selector) and state.selector:GetNowSelectedIndex(weapon_kind) == state.index)
        assert(is_valid(ctx.inv_data) and ctx.inv_data:GetUnlockedWeaponSlotNum() == state.unlocked)
        local function part() return math.random(-2147483648, 2147483647) end
        local request = { A = part(), B = part(), C = part(), D = part() }
        if displaced then
            log("Tools RequestSwap_ToServer: from=%d to=%d displaced=%s", source, target, displaced)
            net:RequestSwap_ToServer(request, a:GetSlotId(), b:GetSlotId())
        else
            log("Tools RequestMove_ToServer: from=%d to=%d count=1", source, target)
            net:RequestMove_ToServer(request, b:GetSlotId(), { { SlotId = a:GetSlotId(), Num = 1 } })
        end
    end)
end

function adapter.select_tool(state, index)
    return pcall(function()
        assert(is_valid(state.container) and is_valid(state.selector))
        assert(index >= 0 and index < state.unlocked and index < 6)
        local slot = state.container:Get(index)
        assert(inspect_item(slot, index, state.id).id == assert(state.items[index].id))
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
    local ui = safe(function() return StaticFindObject("/Script/Pal.Default__PalUIUtility") end)
    if is_valid(ui) then
        info.label = safe(function()
            local out = {}
            ui:GetItemName(ctx.pc, item.StaticId, out)
            if out.outName then return to_text(out.outName) end
        end)
    end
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

local function essential_items(inv)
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

function adapter.progression(ctx, unlock_only)
    if unlock_only == "free" then return {} end
    if unlock_only == "milestones" then return { towers = tower_count(ctx.player_state) } end
    if unlock_only == "palschema" then return { owned = essential_items(ctx.inv_data) } end
    local data = safe(function() return FindFirstOf("PalItemIDManager") end)
    local pack = is_valid(data)
    for _, role in ipairs(slots.list) do
        if not pack or not is_valid(safe(function() return data:GetStaticItemData(FName(role.item)) end)) then
            pack = false
            break
        end
    end
    if unlock_only == "auto" then
        if pack then return { owned = essential_items(ctx.inv_data), pack = true } end
        return { towers = tower_count(ctx.player_state), pack = false }
    end
    return { owned = essential_items(ctx.inv_data), towers = tower_count(ctx.player_state), pack = pack }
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
    local container = ctx.palbox_container
    if combat then container = ctx.otomo_container end
    local slot, pal = inspect(container, index)
    local address = ue.address(slot)
    if not address or address ~= ue.address(target) then return end
    if not pal then return { slot_index = index } end
    local enrich = describer()
    enrich(pal)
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

function adapter.preview_team_pal(ctx, status, pal)
    local _, handle = adapter.party_preview(ctx, pal)
    if not is_valid(handle) or not is_valid(status) then return end
    -- The native hover renders the skin and partner skill, but also binds Drop Pal.
    -- Its unhover only unregisters that action and leaves the preview intact.
    status:UnhoveredAnyPalPanel_Internal()
    local ok, err = pcall(function() status:HoveredAnyPalPanel_Internal(handle) end)
    status:UnhoveredAnyPalPanel_Internal()
    if not ok then error(err) end
end

function adapter.open_team_pal(ctx, pal)
    local _, handle = adapter.party_preview(ctx, pal)
    if not is_valid(handle) then return end
    local utility = StaticFindObject("/Script/Pal.Default__PalUtility")
    local class = StaticFindObject("/Script/Pal.PalHUDDispatchParameter_MonsterDetail")
    if not is_valid(utility) or not is_valid(class) then return end
    local hud = utility:GetHUDService(ctx.pc)
    if not is_valid(hud) then return end
    local param = hud:CreateDispatchParameterForK2Node(ctx.pc, class)
    if not is_valid(param) then return end
    param.IndividualHandle, param.IsEditable = handle, false
    hud:ShowCommonUI(2, param) -- MonsterDetail
end

function adapter.box_preview(ctx, index, id)
    local box = ctx.palbox_container
    if not id or not is_valid(box) then return end
    local slot, pal = inspect(box, index)
    if pal and pal.stable_id == id then return slot, pal.handle, index end
    -- Sorting can move a choice outside the visible page and the current search.
    local count = safe(function() return box:Num() end) or 0
    for i = 0, count - 1 do
        if i ~= index then
            slot, pal = inspect(box, i)
            if pal and pal.stable_id == id then return slot, pal.handle, i end
        end
    end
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

function adapter.snapshot(ctx, with_box, picker_key)
    local state = adapter.progression(ctx)
    local enrich = describer()
    state.arena = adapter.is_in_arena()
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
        local with_passives = picker_key and picker_key ~= "glider"
        for i = 0, state.capacity - 1 do
            local slot, pal = inspect(ctx.palbox_container, i, with_passives)
            -- Unreadable Palbox entries are never valid destinations.
            if not slot or pal then state.occupied[i] = true end
            if pal then
                enrich(pal)
                if travel then travel(pal) end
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

function adapter.on_utility_mount(ctx, base)
    local index = spawned_slot(ctx.holder)
    local role = index and slots.list[index - base + 1]
    if not role or not role.mount or not ctx.pawn_id or not adapter.layout_matches(ctx, base) then return false end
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
                return buffs:GetPassiveSkillsByGranterInstanceID(id):GetArrayNum()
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
    local function leave()
        local ctx = saved and adapter.get_context()
        if same(ctx) then restore(ctx.holder) end
        saved = nil
    end
    return sync, leave
end

function adapter.movement(ctx)
    local movement = safe(function() return ctx.pawn.CharacterMovement end)
    return {
        riding = is_player_riding(ctx),
        swimming = safe(function() return ctx.pawn:IsSwimming() end)
            or (is_valid(movement) and safe(function() return movement:IsSwimming() end)),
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
    local actor_class, kind = class_name_of(actor), class_name_of(comp)
    local foliage = resource.is_foliage(kind)
    local mesh = comp and safe(function() return comp.StaticMesh end)
    if foliage and not is_valid(mesh) then
        mesh = safe(function() return comp:GetStaticMesh() end)
    end
    local name = is_valid(mesh) and to_text(mesh:GetFName()) or ""
    local role, detail = resource.role(actor_class, kind, name, hit.Item)
    if role == "pickaxe" and hidden_ore_mesh(comp, kind) then role = nil end
    if aim then
        aim.distance = distance
        aim.kind = detail or role
        if not role then
            local ground = kind == "LandscapeHeightfieldCollisionComponent" or actor_class == "LandscapeStreamingProxy"
            aim.kind = ground and "ground" or actor_class == "BP_SimpleWater_C" and "water" or "obstacle"
            aim.reason = "aim_" .. aim.kind .. "_hint"
        elseif not in_range then
            aim.reason = "aim_far"
        end
    end
    if report then
        report("Tool aim: source=ray actor=%s component=%s mesh=%s item=%s in_range=%s role=%s",
            actor_class, kind, name, tostring(hit.Item), tostring(in_range), role or "none")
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

local function fishing_actors(ctx, refresh, over_water)
    -- FindAllOf walks the global object array. Cache discovery only, never visibility or position.
    local now = os.clock()
    if refresh or not fish_cache or fish_cache.pawn ~= ctx.pawn_id or fish_cache.token ~= ctx.token
        or now >= fish_cache.expires then
        fish_cache = { pawn = ctx.pawn_id, token = ctx.token, expires = now + 1,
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

local function report_fishing(ctx, shadows, barrels, report)
    local fishing = fishing_component(ctx, equipment_owner(ctx.pc, ctx.pawn))
    local rod = fishing and safe(function() return fishing:GetFishingRodModule() end)
    local native = is_valid(rod) and safe(function() return rod:GetTargetFishShadow() end)
    report("Fishing aim: shadows=%d barrels=%d component=%s module=%s native=%s", #shadows, #barrels,
        tostring(fishing ~= nil), tostring(is_valid(rod)), tostring(is_valid(native) and native:GetAddress() or "none"))
end

local function fishing_target(ctx, player, origin, lib, ray, report, ignore)
    local surface = hit_actor(ray, hit_object(ray.Component))
    local class = class_name_of(surface)
    local direct_barrel = class:match("^BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank%d+_C$") ~= nil
    local over_water = class == "BP_SimpleWater_C"
    local shadows, barrels
    if direct_barrel then
        shadows, barrels = {}, { surface }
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
        local offset = resource.reticle_distance(pos.ScreenPosition or pos, width, height)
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
    local function inspect(actor, kind)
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
    for _, actor in ipairs(barrels) do inspect(actor, "salvage") end
    for _, actor in ipairs(shadows) do inspect(actor, "rod") end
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
        local sight, component = reachability(lib, pawn, player, item)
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
                item.actor_class or "-", component or "-")
        end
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

function adapter.resource_target(ctx, report, pressed, aim, tracker)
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
        local fishing = fishing_target(ctx, player, origin, lib, hit, report, ignore)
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
    local controller = ue.address(ctx.pc)
    if not controller or not pawn or not ctx.token then return end
    return { controller = controller, pawn = pawn, token = ctx.token, player = ctx.player, world = ctx.world }
end

local function same_recall_owner(ctx, ticket)
    return ctx and ctx.token == ticket.token and ctx.world == ticket.world and ctx.player == ticket.player
        and ue.address(ctx.pc) == ticket.controller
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
    local kind = 68 -- EPalActionType::ReturnOtomoPal in Palworld 1.0.5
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
        return true
    end
    return play, function() pending = nil end
end

local function ensure_dismounted(ctx)
    local riding = is_player_riding(ctx)
    if not riding then return riding == false end
    local rider = ctx.rider_comp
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
    if not is_valid(otomo_actor(ctx, index)) then
        pcall(function() holder:SpawnOtomo(index) end)
    end
    local ok = pcall(function()
        pc:SetOtomoSlot(index)
        if holder:GetSelectedOtomoID() ~= index then error("Selection refused") end
        pc:ActivateCurrentOtomoNearThePlayer()
    end)
    pcall(function() pc:SetOtomoSlot(restore) end)
    return ok
end

function adapter.try_ride(ctx, index, id)
    if not is_valid(ctx.rider_comp) or is_player_riding(ctx) ~= false
        or not adapter.same_deployed_pal(ctx, index, id) then return end
    local actor = otomo_actor(ctx, index)
    local marker = component(actor, "PalRideMarkerComponent")
    if is_valid(marker) then pcall(function() ctx.rider_comp:Ride(marker, false) end) end
end

local input_keys = {}
local function key_down(pc, name)
    if not input_keys[name] then input_keys[name] = { KeyName = FName(name) } end
    return pc:IsInputKeyDown(input_keys[name])
end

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

function adapter.start_grapple_aim(ctx, id)
    local ok, result = pcall(function()
        assert(is_valid(ctx.pawn), "missing player")
        local shooter = ctx.pawn.ShooterComponent
        assert(is_valid(shooter), "missing shooter")
        local weapon = shooter:GetHasWeapon()
        assert(is_valid(weapon) and item_identity(weapon:GetItemId()) == id, "grapple changed")
        assert(shooter:IsRequestAiming() == false and shooter:IsAiming() == false, "aim already active")
        local aim = { shooter = shooter, weapon = weapon, pawn = ctx.pawn,
            module = grapple_module(ctx.pawn, weapon) }
        shooter:StartAim()
        return aim
    end)
    if ok then return result end
    return nil, result
end

function adapter.end_grapple_aim(aim, log)
    if not aim or not is_valid(aim.shooter) then return end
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

local function pressed(pc, name)
    if type(name) ~= "string" then return false end
    return safe(function() return key_down(pc, name) end)
        or safe(function() return pc:WasInputKeyJustPressed(input_keys[name]) end)
end

function adapter.grapple_activity(aim, pc)
    local left = is_valid(pc) and pressed(pc, "LeftMouseButton") == true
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

function adapter.held(pc, name)
    if is_valid(pc) then return safe(function() return key_down(pc, name) end) end
end

function adapter.master_input(pc, master, keys, tracking)
    local down = adapter.held(pc, master)
    if down == nil or (not down and not tracking) then return down end
    for _, name in ipairs(reserved) do
        if name ~= master and pressed(pc, name) then return down, true end
    end
    for action, name in pairs(keys) do
        if pressed(pc, name) then return down, action end
    end
    for _, name in ipairs({ "One", "Two", "Three", "Four", "Five", "Six", "Seven" }) do
        if name ~= master and pressed(pc, name) then return down, true end
    end
    return down, false
end

-- Reserve Pal Orders before the digit reaches the native wheel.
local orders_owner, orders_warning, reserve_orders
function adapter.guard_orders(pc, log)
    local enable = pc ~= nil
    if enable and (orders_owner or reserve_orders == false) then return end
    local owner = pc or orders_owner
    if not owner then return end
    if not is_valid(owner) then orders_owner = nil return end
    local ok, err = pcall(function() owner:SetDisablePartnerInstructionsFlag(FName("SmartUtility"), enable) end)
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
    local options = safe(function() return FindFirstOf("PalOptionSubsystem") end)
    if not is_valid(options) then return end
    local orders
    local function record(name, label)
        bindings[name] = bindings[name] or {}
        bindings[name][label] = true
        if label == "PartnerPalInstructions" then orders = orders or watched[name] == true end
    end
    local function inspect(action, value)
        local label, mapping = to_text(unwrap(action)), unwrap(value)
        for _, field in ipairs({ "MainKey", "SecondaryKey" }) do
            local key = unwrap(mapping[field])
            local name = to_text(key and unwrap(key.KeyName))
            if name ~= "" and name ~= "None" then
                record(name, label)
                -- French AZERTY maps the physical Four key to Apostrophe.
                if label == "PartnerPalInstructions" and name == "Apostrophe" then record("Four", label) end
            end
        end
    end
    local ok, err = pcall(function()
        local settings = unwrap(options:GetKeyConfigSettings())
        local mappings = unwrap(settings.MouseAndKeyboardActionMappings)
        if type(mappings) == "table" and not mappings.ForEach then
            for action, value in pairs(mappings) do inspect(action, value) end
        else
            mappings:ForEach(inspect)
        end
    end)
    if not ok then log("Unable to read native bindings: %s", tostring(err)) return end
    if orders ~= nil then reserve_orders = orders end
    return bindings
end

function adapter.left_mouse(pc)
    if not is_valid(pc) then return end
    local down = safe(function() return key_down(pc, "LeftMouseButton") end)
    if down == false then
        return false, safe(function() return pc:WasInputKeyJustReleased(input_keys.LeftMouseButton) end)
    end
    return down
end

function adapter.cancelled_drag(pc)
    return not is_valid(pc) or pressed(pc, "Escape") or pressed(pc, "RightMouseButton")
end

function adapter.right_click(pc)
    return is_valid(pc) and pressed(pc, "RightMouseButton")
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

function adapter.cursor_menu_open(ctx)
    return not is_valid(ctx.pc) or safe(function() return ctx.pc.bShowMouseCursor end)
        or safe(function() return ctx.pc.isOpenConstructionMenu end)
end

local function native_menu_open(ctx)
    if adapter.cursor_menu_open(ctx) then return true end
    local service = safe(function() return FindFirstOf("PalHUDService") end)
    if is_valid(service) and (safe(function() return service:IsAnyOverlayUIActive() end)
        or safe(function() return service:IsAnyFadeWidgetActive() end)) then return true end
    local hud = safe(function() return ctx.pc.MyHUD end)
    if is_valid(hud) and safe(function() return hud:IsAnyOverlayUIActive() end) then return true end
    for _, name in ipairs({ "EditableTextBox", "EditableText", "MultiLineEditableTextBox" }) do
        for _, widget in ipairs(safe(function() return FindAllOf(name) end) or {}) do
            if is_valid(widget) and (safe(function() return widget:HasKeyboardFocus() end)
                or safe(function() return widget:HasFocusedDescendants() end)) then return true end
        end
    end
    return false
end

function adapter.menu_open(ctx)
    return menu_stash ~= nil or native_menu_open(ctx)
end

function adapter.culture()
    local lib = safe(function() return StaticFindObject("/Script/Engine.Default__KismetInternationalizationLibrary") end)
    return is_valid(lib) and to_text(safe(function() return lib:GetCurrentCulture() end)) or "en"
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
        local report_error = error_log or log_fn
        if report_error then report_error("Menu guard stash error: %s", tostring(err)) end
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

    local function bind_status()
        if status_hooked then return end
        status_hooked = pcall(RegisterHook, STATUS .. "Setup", on_status_setup)
        if status_hooked then
            pcall(RegisterHook, STATUS .. "Destruct", function(param)
                local id = ue.address(unwrap(param))
                if pending_status and pending_status.owner == id then pending_status = nil end
                if close_team then close_team(id) end
            end)
        end
        if not status_hooked then error_log("Party status Setup hook unavailable") end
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
        if tool_rollback and not adapter.recover_tools(adapter.get_context(), error_log) and tool_rollback then
            error_log("Leaving map with an incomplete loadout. Restore the save backup before playing.")
            clear_tool_refs()
        end
        clear_tool_pins()
        if leave then
            local ok, err = pcall(leave)
            if not ok then error_log("Map cleanup failed: %s", tostring(err)) end
        end
        adapter.guard_orders(nil, log_fn or error_log)
        adapter.restore_utility_slots_after_ui(base, log_fn, true, error_log)
        -- A setting reduced for the previous save can survive a trip to the title screen.
        local target = base + #slots.list
        update_size(target, target)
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
    if adapter.in_transition(ctx) or native_menu_open(ctx)
        or (is_valid(stash.widget) and safe(function() return stash.widget:IsActivated() end)) then
        stash.quiet_polls = 0
        return false
    end
    stash.quiet_polls = stash.quiet_polls + 1
    if stash.quiet_polls < 2 then return false end
    return adapter.restore_utility_slots_after_ui(base, nil, false, stash.quiet_polls == 2 and log_fn or nil)
end

function adapter.party_size(ctx)
    return safe(function() return ctx.otomo_container:Num() end) or 0
end

function adapter.combat_size(ctx)
    return safe(function() return ctx.holder:GetMaxOtomoNum() end)
end

local sphere_cycling = false
local sphere_rate_probe
local sphere_bonuses_cache
local sphere_inv_cache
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
    local s = guid_to_string(guid)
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
                if to_text(unwrap(action)) ~= "SphereChange" then return end
                local mapping = unwrap(value)
                for _, field in ipairs({ "MainKey", "SecondaryKey" }) do
                    local key = unwrap(mapping[field])
                    local name = to_text(key and unwrap(key.KeyName))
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
    local owner = equipment_owner(ctx.pc, ctx.pawn)
    local selector = loadout_selector(ctx.pc, owner)
    if not is_valid(selector) then return nil end
    return spheres.normalize_id(to_text(safe(function() return selector.NowEquipBallItemID end))),
        selector, ue.address(selector)
end

function adapter.sphere_inventory(ctx, refresh)
    if not ctx or not is_valid(ctx.pc) or not is_valid(ctx.inv_data) then return nil end
    local current, selector, selector_id = adapter.current_sphere(ctx)
    if not selector then return nil end
    local now = os.clock()
    if not refresh and sphere_inv_cache and sphere_inv_cache.token == ctx.token
        and sphere_inv_cache.loadout_id == selector_id and now < sphere_inv_cache.expires then
        return {
            loadout = selector, loadout_id = selector_id, current = current,
            counts = sphere_inv_cache.counts, owned = sphere_inv_cache.owned,
        }
    end
    local counts, owned = {}, {}
    for _, def in ipairs(spheres.list) do
        local count = tonumber(safe(function() return ctx.inv_data:CountItemNum(FName(def.id)) end)) or 0
        if count > 0 then
            count = math.floor(count)
            counts[def.id] = count
            owned[#owned + 1] = def.id
        end
    end
    sphere_inv_cache = {
        token = ctx.token, loadout_id = selector_id, expires = now + 0.5,
        counts = counts, owned = owned,
    }
    return {
        loadout = selector, loadout_id = selector_id,
        current = current, counts = counts, owned = owned,
    }
end

function adapter.step_sphere(loadout, direction)
    if not is_valid(loadout) then return false end
    sphere_cycling = true
    local ok = pcall(function()
        if direction == "previous" then
            loadout:ChangePrevBallLoadout()
        else
            loadout:ChangeNextBallLoadout()
        end
    end)
    sphere_cycling = false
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
    local owner_pawn = equipment_owner(ctx.pc, ctx.pawn)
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
    local species_id = to_text(safe(function() return save_param.CharacterID end))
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
        trace_color, trace_color, 0)
    if blocked ~= true then return true end
    local obstacle = hit_actor(sight, hit_object(sight.Component))
    if ue.address(obstacle) == pal.id then return true end
    local hit_dist = sight.ImpactPoint and resource.distance(origin, sight.ImpactPoint) or 0
    return hit_dist >= cam_dist - 120, class_name_of(obstacle)
end

local function sweep_pal_target(ctx, lib, player, origin, finish, ignore, report)
    local hits = {}
    local ok, contacted = pcall(function()
        return lib:SphereTraceMultiForObjects(ctx.pawn, origin, finish, 150, sphere_sweep_objects, false,
            ignore, 0, hits, true, trace_color, trace_color, 0)
    end)
    if not ok or type(contacted) ~= "boolean" then return nil, false, 0 end
    if not contacted then return nil, true, 0 end
    local layout = get_layout_lib()
    local width, height
    if layout then width, height = ue.viewport(layout, ctx.pc) end
    local best, seen, hit_count = nil, {}, 0
    each_ue_array(hits, function(h)
        hit_count = hit_count + 1
        local comp = hit_object(h.Component)
        local actor = hit_actor(h, comp)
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
    local owner_id = ue.address(equipment_owner(ctx.pc, ctx.pawn))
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
        local rider = equipment_owner(ctx.pc, ctx.pawn)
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

return adapter
