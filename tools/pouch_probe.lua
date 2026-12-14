local probe = {}
local zero = string.rep("0", 32)
local inventories = { "Common", "DropSlot", "Essential", "WeaponLoadOut", "PlayerEquipArmor", "FoodEquip" }

local function guid(id)
    return string.format("%08X%08X%08X%08X", id.A & 0xffffffff, id.B & 0xffffffff,
        id.C & 0xffffffff, id.D & 0xffffffff)
end

local function dynamic_item(obj)
    local id = obj:GetId()
    return { static = obj:GetStaticId():ToString(), created = guid(id.CreatedWorldId),
        ["local"] = guid(id.LocalIdInCreatedWorld) }
end

function probe.read_slot(slot, index, container)
    assert(slot:IsValid(), "Invalid slot")
    local id = slot:GetSlotId()
    assert(id.SlotIndex == index and guid(id.ContainerId.ID) == container, "Wrong inventory slot")
    local empty, count = slot:IsEmpty(), math.tointeger(slot:GetStackCount())
    if empty == true and count == 0 then return end
    assert(empty == false and count and count > 0, "Unreadable slot")
    local item = slot:GetItemId()
    local name = item.StaticId:ToString()
    local created, key = guid(item.DynamicId.CreatedWorldId), guid(item.DynamicId.LocalIdInCreatedWorld)
    local out = {}
    local resolved = slot:TryGetDynamicItemData(out)
    if key == zero then
        assert(created == zero and resolved == false, "Incomplete identity")
    else
        assert(resolved == true and count == 1, "Unresolved dynamic item")
        local obj = dynamic_item(out.OutDynamicItemData)
        assert(obj.static == name and obj.created == created and obj["local"] == key, "Dynamic item mismatch")
    end
    return { slot = index, static = name, count = count, created = created, ["local"] = key }
end

local function read_container(manager, c, child, minimum)
    assert(c:IsValid() and guid(c:GetId().ID) == child and child ~= zero, "Wrong container")
    local resolved = manager:GetContainer(c:GetId())
    assert(resolved:IsValid() and resolved:GetAddress() == c:GetAddress(), "Unresolved container")
    local size, items = math.tointeger(c:Num()), {}
    assert(size and size >= minimum and size <= 1024, "Invalid container size")
    for i = 0, size - 1 do
        local item = probe.read_slot(c:Get(i), i, child)
        if item then items[#items + 1] = item end
    end
    return size, items
end

local function words(model_id)
    local id = {}
    for i, key in ipairs({ "A", "B", "C", "D" }) do
        local word = tonumber(model_id:sub(8 * i - 7, 8 * i), 16)
        id[key] = word >= 0x80000000 and word - 0x100000000 or word
    end
    return id
end

function probe.absent(ctx, world, player, ids)
    assert(ctx and ctx.world == world and ctx.player == player and ctx.pc:HasAuthority(), "Unexpected host")
    local manager = StaticFindObject("/Script/Pal.Default__PalUtility"):GetItemContainerManager(ctx.pc)
    assert(manager:IsValid() and #ids == 2, "Missing manager or children")
    for _, value in ipairs(ids) do
        local key = { ID = words(value) }
        assert(manager:GetContainer(key):IsValid() == false
            and manager:TryGetContainer(key, {}) == false, "Foreign child resolved")
    end
    return ids
end

local function read_pair(manager, common)
    local children = {}
    for _, item in ipairs(common.items) do
        if item.static == "SmartUtility_SpherePouch" then
            local id = item["local"]
            assert(item.created == zero and id ~= zero and not children[id], "Invalid pouch identity")
            local c = manager:GetContainer({ ID = words(id) })
            local size, items = read_container(manager, c, id, 10)
            assert(size == 10 and guid(c.OwnerMapObjectInstanceId) == zero
                and guid(c.BelongInfo.GroupId) == zero, "Unexpected child owner or size")
            local permission, names = c.Permission, {}
            assert(#permission.PermissionTypeA == 0 and #permission.PermissionTypeB == 0
                and #permission.PermissionItemStaticIds == 10, "Invalid child permission")
            for i = 1, 10 do names[i] = permission.PermissionItemStaticIds[i]:ToString() end
            children[id] = { slot = item.slot, address = tostring(c:GetAddress()), items = items, permissions = names }
        end
    end
    return children
end

local function chest(ctx, manager, model_id)
    local maps = StaticFindObject("/Script/Pal.Default__PalUtility"):GetMapObjectManager(ctx.pc)
    local model = maps:FindModel(words(model_id))
    assert(model:IsValid() and guid(model.InstanceId) == model_id, "Missing map object")
    local concrete = maps:FindConcreteModel(model.ConcreteModelInstanceId)
    assert(concrete:IsValid() and concrete.bDisposed == false
        and model.ConcreteModel:GetAddress() == concrete:GetAddress()
        and guid(concrete:GetModelInstanceId()) == model_id, "Wrong concrete model")
    local module = concrete:GetItemContainerModule()
    local c = module:GetContainer()
    local child = guid(module:GetContainerId().ID)
    local size, items = read_container(manager, c, child, 1)
    return { model = model_id, concrete = guid(concrete:GetInstanceId()), child = child,
        static = model.MapObjectMasterDataId:ToString(), builder = guid(model.BuildPlayerUId),
        owner = guid(c.OwnerMapObjectInstanceId), capacity = size, items = items,
        address = tostring(c:GetAddress()), group = guid(c.BelongInfo.GroupId) }
end

local function reflected(name)
    local class = StaticFindObject("/Script/Pal." .. name)
    assert(class:IsValid(), "Missing class " .. name)
    local fields, functions = {}, {}
    class:ForEachProperty(function(p) fields[#fields + 1] = p:GetFName():ToString() end)
    class:ForEachFunction(function(f) functions[#functions + 1] = f:GetFName():ToString() end)
    return { fields = fields, functions = functions }
end

function probe.observe(request, ctx)
    assert(ctx and ctx.world == request.world and ctx.player == request.player, "Unexpected world or player")
    local manager = StaticFindObject("/Script/Pal.Default__PalUtility"):GetItemContainerManager(ctx.pc)
    assert(ctx.inv_data:IsValid() and manager:IsValid(), "Inventory unavailable")
    local inventory, addresses = {}, {}
    for kind, name in ipairs(inventories) do
        local out = {}
        local result = ctx.inv_data:TryGetContainerFromInventoryType(kind - 1, out)
        local c = result == true and out.OutContainer or result
        assert(c and c:IsValid(), "Missing " .. name)
        local id = guid(c:GetId().ID)
        local size, items = read_container(manager, c, id, 0)
        addresses[name] = tostring(c:GetAddress())
        inventory[name] = { id = id, capacity = size, items = items }
    end
    local eggs, classes = {}, {}
    for _, obj in ipairs(FindAllOf("PalDynamicPalEggItemDataBase") or {}) do
        assert(obj:IsValid(), "Unreadable dynamic egg")
        eggs[#eggs + 1] = dynamic_item(obj)
    end
    for _, name in ipairs({ "PalItemContainerManager", "PalDynamicItemWorldSubsystem",
        "PalDynamicItemDataBase", "PalDynamicPalEggItemDataBase" }) do
        classes[name] = reflected(name)
    end
    return { inventory = inventory, eggs = eggs, classes = classes, time = os.time(),
        pair = request.pair and read_pair(manager, inventory.Common) or nil,
        chest = request.chest and chest(ctx, manager, request.chest),
        session = { world = ctx.world, player = ctx.player, pawn = tostring(assert(ctx.pawn_id)),
            controller = tostring(assert(ctx.controller_id)), containers = addresses } }
end

return probe
