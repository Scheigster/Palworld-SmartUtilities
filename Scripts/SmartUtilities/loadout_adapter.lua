local ue = require("SLib.ue4ss_read")
local safe, is_valid = ue.safe, ue.valid
local sessions = require("SLib.session")
local context = require("SLib.context")
local inventory = require("SLib.inventory")
local slot_referencer = inventory.slot_referencer
local component, to_text, guid_to_string = context.component, context.to_text, context.guid

return function(adapter, same_slot, write_slots)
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
        if empty == true and count == 0 then
            return { name = "-" }
        end
        assert(empty == false and math.type(count) == "integer" and count > 0, "Unknown loadout contents")
        local item = slot:GetItemId()
        local name, identity = to_text(item.StaticId), dynamic_identity(item)
        if identity then
            assert(count == 1, "Unexpected dynamic item stack")
            return { name = name, id = identity }
        end
        assert(
            native_weapon
                and index >= 0
                and index < 6
                and name ~= ""
                and name ~= "None"
                and not tool_slots.is_tool(name),
            "Uninitialized item ID"
        )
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
        if not is_valid(bag) then
            return
        end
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
        local fishing = safe(function()
            return owner.FishingComponent
        end)
        if not is_valid(fishing) then
            fishing = component(owner, "PalFishingComponent")
        end
        if not is_valid(fishing) then
            fishing = component(ctx.pc, "PalFishingComponent")
        end
        if is_valid(fishing) then
            return fishing
        end
    end

    local function fishing_state(ctx, owner, state)
        local fishing = fishing_component(ctx, owner)
        if not fishing then
            return
        end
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
            if not is_valid(shooter) then
                return
            end
            local weapon = shooter:GetHasWeapon()
            if not is_valid(weapon) or item_identity(weapon:GetItemId()) ~= expected then
                return
            end
            shooter:EndAim(false)
            local state = adapter.tool_snapshot(ctx)
            return state and state.selected == expected and state.held == expected and state.fishing == false
        end)
    end

    local function equipment_owner(pc, pawn)
        -- Possessing a mount changes pc.Pawn, but the rider still owns the loadout.
        local player = safe(function()
            return pc:GetDefaultPlayerCharacter()
        end)
        if is_valid(player) then
            return player
        end
        return pawn
    end
    adapter.equipment_owner = equipment_owner

    local function loadout_selector(pc, owner)
        local selector = safe(function()
            return pc:GetLoadoutSelectorComponent()
        end)
        if not is_valid(selector) then
            owner = owner
                or equipment_owner(
                    pc,
                    safe(function()
                        return pc.Pawn
                    end)
                )
            if is_valid(owner) then
                selector = safe(function()
                    return owner.LoadoutSelectorComponent
                end)
            end
        end
        if is_valid(selector) then
            return selector
        end
    end

    function adapter.selected_weapon_index(pc)
        if not is_valid(pc) then
            return
        end
        return safe(function()
            local selector = loadout_selector(pc)
            if selector then
                return selector:GetNowSelectedIndex(weapon_kind)
            end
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
                id = id,
                address = assert(ue.address(container)),
                container = container,
                selector = selector,
                scope = assert(sessions.capture(ctx), "Missing loadout owner"),
                pawn = ctx.pawn_id,
                size = size,
                unlocked = assert(math.tointeger(inv:GetUnlockedWeaponSlotNum())),
                index = assert(math.tointeger(selector:GetNowSelectedIndex(weapon_kind))),
                items = {},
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
            if with_bag then
                inspect_bag(inv, state, seen)
            end
            local selected = selector:GetNowSelectedItemSlot(weapon_kind)
            if is_valid(selected) and state.index >= 0 and state.items[state.index] then
                state.selected = inspect_item(selected, state.index, id, true).id
            end
            state.riding = adapter.is_player_riding(ctx)
            fishing_state(ctx, owner, state)
            state.grappling = safe(function()
                local movement = owner.CharacterMovement
                if is_valid(movement) then
                    return movement:IsGrappling()
                end
            end)
            state.held = safe(function()
                local shooter = owner.ShooterComponent
                if not is_valid(shooter) then
                    return
                end
                local held = shooter:GetHasWeapon()
                if not is_valid(held) then
                    state.hand_actor = "none"
                    return
                end
                local identity = safe(function()
                    local item = held:GetItemId()
                    local entry = state.items[state.index]
                    local dynamic = dynamic_identity(item)
                    if dynamic then
                        return dynamic
                    end
                    if
                        entry
                        and entry.stack
                        and held:GetLoadoutSelectorIndex() == state.index
                        and to_text(item.StaticId) == entry.name
                    then
                        return entry.id
                    end
                end)
                if not identity then
                    state.hand_actor = safe(function()
                        return held:GetFullName()
                    end)
                end
                return identity
            end)
            return state
        end)
        if ok then
            return state
        end
        return nil, state
    end

    local tool_referencer, tool_slot_pins, tool_rollback

    local function clear_tool_refs()
        tool_rollback = nil
        if is_valid(tool_referencer) then
            tool_referencer.ReferencedObjects:Empty()
        end
    end

    local function clear_tool_pins()
        if is_valid(tool_slot_pins) then
            tool_slot_pins.ReferencedObjects:Empty()
        end
    end

    function adapter.recover_tools(ctx, log)
        local pending = tool_rollback
        if not pending then
            return true
        end
        if not pending.scope:matches(ctx) or not is_valid(pending.container) then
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
            for i = 1, count do
                assert(same_slot(c:Get(i - 1), refs[i]), "Loadout slot changed")
            end
            write_slots(c, c.ItemSlotArray, refs, pending.size, count + 1)
            if pending.size == 6 then
                clear_tool_pins()
            end
            clear_tool_refs()
        end)
        if ok then
            log("Original loadout restored after interrupted resize")
        elseif not pending.warned then
            log("Tool rollback pending. Do not save: %s", tostring(err))
            pending.warned = true
        end
        return ok
    end

    function adapter.resize_tools(state, size)
        if tool_rollback then
            return false, "Tool rollback pending"
        end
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
                    ---@cast slot SU.ItemSlot
                    slot.SlotIndex = i
                    for _, key in ipairs({ "A", "B", "C", "D" }) do
                        slot.ContainerId.ID[key] = id.ID[key]
                    end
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
                tool_rollback = {
                    container = c,
                    size = n,
                    id = state.id,
                    scope = state.scope,
                }
                write_slots(c, array, refs, n)
                tool_rollback = nil
                error("Could not resize loadout; original layout restored: " .. tostring(issue))
            end
            if size < n then
                clear_tool_pins()
            end
        end)
        if not tool_rollback then
            if not ok and size > state.size then
                clear_tool_pins()
            end
            clear_tool_refs()
        end
        return ok, err
    end

    local function tool_index(state, slot)
        local container, i = guid_to_string(slot.ContainerId), math.tointeger(slot.SlotIndex)
        if not container or not i or i < 0 then
            return
        end
        if container == state.bag_id then
            if i < state.bag_size then
                return -1 - i
            end
        elseif container == state.id and i < state.unlocked and i ~= state.index then
            return i
        end
    end

    local function widget_source(widget, state)
        local slot = adapter.inventory_slot(widget)
        if not is_valid(slot) or slot:IsEmpty() ~= false or slot:GetStackCount() ~= 1 then
            return
        end
        local index = tool_index(state, slot:GetSlotId())
        if index then
            return index, slot:GetItemId()
        end
    end

    local function matching_source(state, index, item)
        local entry = state.items[index]
        if entry and entry.id and entry.id == item_identity(item) then
            return index
        end
    end

    function adapter.drag_source(widget, state)
        return safe(function()
            return matching_source(state, widget_source(widget, state))
        end)
    end

    local function read_bag_tool(widget, state)
        local source, item = widget_source(widget, state)
        if not source or source >= 0 or not item then
            return
        end
        local name = to_text(item.StaticId)
        if tool_slots.is_tool(name) then
            return source, item_identity(item), name
        end
    end

    function adapter.bag_tool(widget, state)
        local ok, source, id, name = pcall(read_bag_tool, widget, state)
        if ok then
            return source, id, name
        end
    end

    function adapter.drop_destination(widget, state)
        local slot = adapter.inventory_slot(widget)
        return safe(function()
            if not is_valid(slot) then
                return
            end
            local id = slot:GetSlotId()
            local index = tool_index(state, id)
            local before = state.items[index]
            if not before or (not before.id and not tool_slots.is_free(state, index)) then
                return
            end
            local actual = inspect_item(slot, id.SlotIndex, index < 0 and state.bag_id or state.id)
            if actual.id == before.id then
                return index
            end
        end)
    end

    function adapter.tool_button(ui, index)
        if not is_valid(ui.state.container) then
            return
        end
        return adapter.inventory_button(ui, function()
            local slot = ui.state.container:Get(index)
            if inspect_item(slot, index, ui.state.id).id ~= ui.state.items[index].id then
                return
            end
            return slot
        end)
    end

    -- The HUD model also handles click-to-place without a Slate drag.
    -- nil means no lift, false means a lift we must leave alone.
    function adapter.tool_lift(pc, state)
        local model = inventory.lift_model(pc)
        if not is_valid(model) then
            return
        end
        local lifted = safe(function()
            return model:IsLift()
        end)
        if lifted == false then
            return nil, model
        end
        if lifted ~= true then
            return false, model
        end
        local home
        local source = safe(function()
            local slot, info = model.SourceItemSlotId, model.SourceLiftItemInfo
            if info.Num ~= 1 then
                return
            end
            local i = math.tointeger(slot.SlotIndex)
            if i and i >= 6 and i < state.size and guid_to_string(slot.ContainerId) == state.id then
                home = matching_source(state, i, info.ItemId)
                return
            end
            return matching_source(state, tool_index(state, slot), info.ItemId)
        end)
        return source or false, model, home
    end

    -- Returns the live slot only while the loadout, its item and the button binding match the captured state.
    function adapter.live_tool_slot(ctx, state, button, index)
        if not state.scope:matches(ctx) then
            return
        end
        local live = adapter.tool_snapshot(ctx)
        if
            not live
            or live.address ~= state.address
            or live.id ~= state.id
            or live.size ~= 10
            or live.items[index].id ~= state.items[index].id
        then
            return
        end
        local slot = live.container:Get(index)
        local bound = ue.address(inventory.inventory_slot(button))
        if bound and bound == ue.address(slot) then
            return slot
        end
    end

    function adapter.click_stored_tool(state, button, index, model, cancel)
        return safe(function()
            local slot = adapter.live_tool_slot(adapter.get_context(), state, button, index)
            if not slot then
                return
            end
            if cancel then
                model:ResetLiftItem()
            else
                inventory.lift_slot(model, slot)
            end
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
            local from, to = inventory.checked_pair(
                ctx,
                { slot = a, index = ai, container = aid, id = assert(state.items[source].id), count = 1 },
                { slot = b, index = bi, container = bid, id = displaced, count = displaced and 1 or 0 },
                item_identity,
                log,
                lifted and clear_lift
            )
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
            if index >= #actors then
                return false
            end
            local actor = actors[index + 1]
            return is_valid(actor)
                and actor:GetLoadoutSelectorIndex() == index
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
                for i = 7, 10 do
                    actors[i] = empty
                end
                assert(#actors == 10)
            end
            state.selector:OnUpdateWeaponLoadoutSlot(slot)
        end)
    end

    function adapter.select_direct(state, index)
        return pcall(function()
            direct_slot(state, index)
            assert(
                (index >= 0 and index < state.unlocked)
                    or (tool_slots.list[index - 5] and adapter.tool_actor_ready(state, index))
            )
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

    local function static_details(ctx, item, info, decorate)
        local manager = safe(function()
            return FindFirstOf("PalItemIDManager")
        end)
        if is_valid(manager) then
            local data = safe(function()
                return manager:GetStaticItemData(item.StaticId)
            end)
            if is_valid(data) then
                if decorate then
                    info.weight = safe(function()
                        return data:GetWorldScaledWeight(ctx.pc)
                    end) or safe(function()
                        return data.Weight
                    end)
                    info.rarity = safe(function()
                        return data.Rarity
                    end)
                end
                info.max = safe(function()
                    return data.Durability
                end)
            end
        end
    end

    local function details(ctx, state, index, decorate)
        local container = index < 0 and state.bag or state.container
        if not is_valid(container) or not is_valid(ctx.pc) then
            return {}
        end
        local slot = safe(function()
            return container:Get(index < 0 and -index - 1 or index)
        end)
        if not slot or not is_valid(slot) then
            return {}
        end
        local item = safe(function()
            return slot:GetItemId()
        end)
        if not item then
            return {}
        end
        local info = {}
        if decorate then
            static_details(ctx, item, info, true)
        end
        local dynamic = safe(function()
            local out = {}
            local found = slot:TryGetDynamicItemData(out)
            if found == true then
                return out.OutDynamicItemData
            end
            return found
        end)
        if not is_valid(dynamic) then
            dynamic = safe(function()
                return slot.DynamicItemData
            end)
        end
        if is_valid(dynamic) then
            info.durability = safe(function()
                return dynamic:GetDurability()
            end) or safe(function()
                return dynamic.Durability
            end)
            local max = safe(function()
                return dynamic:GetMaxDurability()
            end) or safe(function()
                return dynamic.MaxDurability
            end)
            if max and max > 0 then
                info.max = max
            end
        end
        if not decorate and not info.max then
            static_details(ctx, item, info, false)
        end
        return info
    end

    function adapter.tool_details(ctx, state, index)
        return details(ctx, state, index, true)
    end

    function adapter.tool_durability(ctx, state, index)
        return details(ctx, state, index, false)
    end

    function adapter.tool_texture(image, name)
        if not is_valid(image) then
            return
        end
        local manager = safe(function()
            return FindFirstOf("PalItemIDManager")
        end)
        if not is_valid(manager) then
            return
        end
        local data = safe(function()
            return manager:GetStaticItemData(FName(name))
        end)
        if is_valid(data) then
            return pcall(function()
                image:SetBrushFromSoftTexture(data.IconTexture, false)
            end)
        end
    end

    local function leave(error_log)
        if tool_rollback and not adapter.recover_tools(adapter.get_context(), error_log) and tool_rollback then
            error_log("Leaving map with an incomplete loadout. Restore the save backup before playing.")
            clear_tool_refs()
        end
        clear_tool_pins()
    end

    return {
        item_identity = item_identity,
        fishing_component = fishing_component,
        selector = loadout_selector,
        leave = leave,
    }
end
