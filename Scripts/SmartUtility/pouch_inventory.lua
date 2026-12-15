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
        s.key, s.local_id = identity(slot)
        assert(not seen[s.key])
        seen[s.key] = true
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
    local network = ctx.pc.Transmitter:GetItem()
    local view = {
        owner = table.concat({ ctx.world, ctx.player, ctx.token, ctx.controller_id, ctx.pawn_id, ctx.box_id,
            address(manager), address(network), address(eq), address(equipped), address(bag), bag_id, size, page }, ":"),
        world = ctx.world, common = bag_id, bag_size = size, bag = {},
    }
    local containers, seen = { bag = bag, equipment = eq }, {}
    local refs = { equipment = equipped, bag = bag, slots = {} }
    local function inspect(slot, identities, active)
        local item = stack(slot, identities)
        if not item.key then return item end
        assert(guid(item.local_id) ~= bag_id)
        local child = reserved(manager, item.local_id, #spheres.list)
        local contents, entries = { address(child) }, {}
        for i, sphere in ipairs(spheres.list) do
            local source = resolve(manager, child, i - 1)
            local entry = stack(source, identities)
            assert(entry.count == 0 or (entry.id == sphere.id and entry.limit >= entry.count))
            local allowed = source.Permission.PermissionItemStaticIds
            entry.restricted = #allowed == 1 and allowed[1]:ToString() == sphere.id
            contents[#contents + 1] = entry.count
            entries[i] = entry
            if active then refs.slots[i] = { slot = source, empty = entry.count == 0 } end
        end
        item.contents = table.concat(contents, ",")
        item.piles = entries
        if active then
            view.child, containers.child = entries, child
            refs.contents, refs.child = item.contents, child
        end
        return item
    end
    view.equipment = inspect(equipped, seen, true)
    assert(view.equipment.count == 0 or view.equipment.key)
    for i = 1, size do view.bag[i] = inspect(resolve(manager, bag, i - 1), seen) end
    view.scope = table.concat({ view.owner, view.equipment.key or "-", refs.child and address(refs.child) or "-" }, ":")
    refs.scope = view.scope
    local function send(from, to, n, swap)
        local function check(e)
            local slot = resolve(manager, containers[e.area], e.index)
            local current = inspect(slot, {})
            assert(current.address == e.address and current.count == e.count
                and current.id == e.id and current.limit == e.limit
                and current.key == e.key and current.contents == e.contents)
            if e.area == "child" then
                local allowed = slot.Permission.PermissionItemStaticIds
                assert(#allowed == 1 and allowed[1]:ToString() == from.id)
            end
            return slot:GetSlotId()
        end
        local a, b = check(from), check(to)
        assert(authorize(ctx) == page and ctx.pc:HasAuthority() == true)
        assert(address(adapter.item_channel(ctx, swap)) == address(network))
        adapter.invalidate_sphere_stock()
        adapter.request_item_move(network, a, b, n, swap)
    end
    return view, send, refs
end

function inventory.new(adapter, authorize)
    return transfer.new(function() return inventory.read(adapter, authorize) end)
end

-- Empty slots can lose their individual permissions on reload. Only initialize
-- missing entries on a verified child. Never overwrite another restriction.
function inventory.configure(adapter, authorize)
    local view, _, refs = inventory.read(adapter, authorize)
    if not view.equipment.key then return false end
    local missing = {}
    for i, ref in ipairs(refs.slots) do
        local permission = ref.slot.Permission
        assert(#permission.PermissionTypeA == 0 and #permission.PermissionTypeB == 0)
        if not view.child[i].restricted then
            assert(ref.empty and #permission.PermissionItemStaticIds == 0)
            missing[#missing + 1] = i
        end
    end
    for _, i in ipairs(missing) do
        local fresh, _, now = inventory.read(adapter, authorize)
        assert(fresh.scope == view.scope and fresh.equipment.contents == view.equipment.contents)
        local slot = now.slots[i].slot
        local permission = slot.Permission
        assert(address(slot) == view.child[i].address and now.slots[i].empty and #permission.PermissionTypeA == 0
            and #permission.PermissionTypeB == 0 and #permission.PermissionItemStaticIds == 0)
        local name = spheres.list[i].id
        permission.PermissionItemStaticIds[1] = FName(name)
        local actual = slot.Permission.PermissionItemStaticIds
        assert(#actual == 1 and actual[1]:ToString() == name)
    end
    return true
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
