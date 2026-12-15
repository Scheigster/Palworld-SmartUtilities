local spheres = require("SmartUtility.sphere_selector")
local transfer = require("SmartUtility.pouch_transfer")
local inventory = {}
local item_id = "SmartUtility_SpherePouch"
local zero = string.rep("0", 32)
local equipment = { A = 0x5355504F, B = 0x55434845, C = 0x51554950, D = 1 }

local function guid(id)
    return string.format("%08X%08X%08X%08X", id.A & 0xffffffff, id.B & 0xffffffff,
        id.C & 0xffffffff, id.D & 0xffffffff)
end

local function address(obj)
    assert(obj:IsValid())
    return tostring(assert(obj:GetAddress()))
end

local function reserved(manager, key, size)
    local container = manager:GetContainer({ ID = key })
    assert(container:IsValid() and guid(container:GetId().ID) == guid(key) and container:Num() == size)
    assert(guid(container.OwnerMapObjectInstanceId) == zero and guid(container.BelongInfo.GroupId) == zero)
    local p = container.Permission
    assert(#p.PermissionTypeA == 0 and #p.PermissionTypeB == 0 and #p.PermissionItemStaticIds == size)
    for i = 1, size do
        assert(p.PermissionItemStaticIds[i]:ToString() == (size == 1 and item_id or spheres.list[i].id))
    end
    return container
end

local function resolve(manager, container, index)
    local slot = container:Get(index)
    assert(slot:IsValid())
    local id, out = slot:GetSlotId(), {}
    assert(id.SlotIndex == index and guid(id.ContainerId.ID) == guid(container:GetId().ID))
    assert(manager:TryGetSlot(id, out) == true and address(out.Slot) == address(slot))
    return slot
end

local function identity(slot)
    local data, out = slot:GetItemId(), {}
    assert(data.StaticId:ToString() == item_id and slot:GetStackCount() == 1 and slot:IsEmpty() == false)
    local id = data.DynamicId
    local created, key = guid(id.CreatedWorldId), guid(id.LocalIdInCreatedWorld)
    assert(created == zero and key ~= zero and key ~= guid(equipment))
    assert(slot:TryGetDynamicItemData(out) == true)
    local obj = out.OutDynamicItemData
    assert(obj:IsValid() and obj:GetStaticId():ToString() == item_id)
    local other = obj:GetId()
    assert(guid(other.CreatedWorldId) == created and guid(other.LocalIdInCreatedWorld) == key)
    local local_id = id.LocalIdInCreatedWorld
    return created .. key, { A = local_id.A, B = local_id.B, C = local_id.C, D = local_id.D }
end

local function stack(slot, seen)
    local empty, count = slot:IsEmpty(), math.tointeger(slot:GetStackCount())
    local s = { count = count, address = address(slot) }
    if empty == true and count == 0 then return s end
    assert(empty == false and count and count > 0)
    local data = slot:GetItemId()
    s.id = data.StaticId:ToString()
    assert(s.id ~= "" and s.id ~= "None")
    if s.id == item_id then
        local key = identity(slot)
        assert(not seen[key])
        seen[key] = true
    elseif spheres.by_id[s.id] then
        assert(guid(data.DynamicId.CreatedWorldId) == zero and guid(data.DynamicId.LocalIdInCreatedWorld) == zero
            and slot:TryGetDynamicItemData({}) == false)
        s.limit = math.tointeger(slot:GetMaxStack())
    end
    return s
end

-- authorize verifies solo native support and returns the current page/cursor generation.
function inventory.read(adapter, authorize)
    local ctx = assert(adapter.get_context())
    assert(ctx.player == "0-0-0-1" and ctx.pc:HasAuthority() == true)
    local page = assert(authorize(ctx))
    local manager = StaticFindObject("/Script/Pal.Default__PalUtility"):GetItemContainerManager(ctx.pc)
    local out = {}
    assert(manager:IsValid() and ctx.inv_data:TryGetContainerFromInventoryType(0, out) == true)
    local bag = out.OutContainer
    local size = math.tointeger(bag:Num())
    local bag_id = guid(bag:GetId().ID)
    assert(size and size > 0 and size <= 1024 and bag_id ~= zero and bag_id ~= guid(equipment)
        and address(manager:GetContainer(bag:GetId())) == address(bag))
    local eq = reserved(manager, equipment, 1)
    local equipped = resolve(manager, eq, 0)
    local key, local_id = identity(equipped)
    assert(guid(local_id) ~= bag_id)
    local child = reserved(manager, local_id, #spheres.list)
    local network = ctx.pc.Transmitter:GetItem()
    local view = {
        scope = table.concat({ ctx.world, ctx.player, ctx.token, ctx.controller_id, ctx.pawn_id, ctx.box_id,
            address(manager), address(network), address(eq), address(equipped), key,
            address(bag), bag_id, size, address(child), page }, ":"),
        bag_size = size, bag = {}, child = {},
    }
    local containers, seen = { bag = bag, child = child }, { [key] = true }
    for area, container in pairs(containers) do
        for i = 0, container:Num() - 1 do
            local slot = resolve(manager, container, i)
            local item = stack(slot, seen)
            if area == "child" then
                local allowed = slot.Permission.PermissionItemStaticIds
                item.restricted = #allowed == 1 and allowed[1]:ToString() == spheres.list[i + 1].id
            end
            view[area][i + 1] = item
        end
    end
    local function send(from, to, n)
        local function check(e)
            local slot = resolve(manager, containers[e.area], e.index)
            local current = stack(slot, {})
            assert(current.address == e.address and current.count == e.count
                and current.id == e.id and current.limit == e.limit)
            if e.area == "child" then
                local allowed = slot.Permission.PermissionItemStaticIds
                assert(#allowed == 1 and allowed[1]:ToString() == from.id)
            end
            return slot:GetSlotId()
        end
        local a, b = check(from), check(to)
        assert(authorize(ctx) == page and ctx.pc:HasAuthority() == true)
        local function part() return math.random(-2147483648, 2147483647) end
        local request = { A = part(), B = part(), C = part(), D = part() }
        adapter.invalidate_sphere_stock()
        network:RequestMove_ToServer(request, b, { { SlotId = a, Num = n } })
    end
    local contents = {}
    for i, stack in ipairs(view.child) do contents[i] = stack.count end
    return view, send, { scope = view.scope, contents = table.concat(contents, ","),
        equipment = equipped, child = child, bag = bag }
end

function inventory.new(adapter, authorize)
    return transfer.new(function() return inventory.read(adapter, authorize) end)
end

function inventory.stock_reader(adapter, authorize)
    return function(owner)
        local view = inventory.read(adapter, function(ctx)
            assert(ctx.world == owner.world and ctx.player == owner.player and ctx.token == owner.token
                and ctx.pawn_id == owner.pawn_id and ctx.controller_id == owner.controller_id and ctx.box_id == owner.box_id)
            return authorize(ctx)
        end)
        return transfer.counts(view)
    end
end

return inventory
