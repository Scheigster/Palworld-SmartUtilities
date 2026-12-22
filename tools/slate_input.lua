-- One GameThread request. Only the native Slate key and pointer handlers produce input.
local dll, world, action, original = ...
local a = require("SmartUtilities.ue4ss_adapter")
local ue = require("SLib.ue4ss_read")
local ctx = assert(a.get_context())
local pc = ctx.pc
assert(ctx.world == world and ctx.player == "0-0-0-1" and pc:HasAuthority())
assert(require("SpherePouch.ue4ss_adapter").pouch_solo(ctx))

local function event(key)
    local f = assert(package.loadlib(dll, key))
    return f(true) or false
end
assert(event("ready"), "Unsupported image, desktop, world or thread")
local page = require("SLib.inventory_layout").find_page(pc)
local s = assert(a.tool_snapshot(ctx, true))
local lib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
local session = table.concat({ ctx.token, ctx.controller_id, ctx.pawn_id, s.id, s.bag_id }, "|")
if action ~= "setup" then
    assert(session == original, "Player or containers changed")
end
if action == "setup" then
    assert(not a.menu_open(ctx) and not pc.bShowMouseCursor)
    assert(s.size == 10 and s.items[0].name == "Pickaxe_Steal" and s.items[7].name == "LaserMiningTool")
    assert(s.items[6].name == "GrapplingGun4" and s.items[-2].empty)
    if s.index == 0 then
        pc:OnPressedWeaponNextButtonKeyboard()
    end
    return session
elseif action == "open" then
    assert(not a.menu_open(ctx) and s.index == 1)
    local listener
    for _, o in ipairs(FindAllOf("WBP_PalHUD_InGame_InputListener_C") or {}) do
        if o:IsVisible() and ue.address(o:GetOwningPlayer()) == ctx.controller_id then
            assert(not listener)
            listener = o
        end
    end
    assert(listener)["On Trigger Open Inventory Menu"]()
    return true
end

if
    action == "stock"
    or action == "bindings"
    or action == "a_down"
    or action == "a_up"
    or action == "middle_down"
    or action == "middle_up"
then
    assert(not page and not a.menu_open(ctx) and not pc.bShowMouseCursor)
    if action == "bindings" then
        local bindings = {}
        for _, name in ipairs({ "SphereChange", "ThrowObject" }) do
            local entries = {}
            pc.PlayerInput:GetActionMappingByName(FName(name), entries)
            bindings[name] = entries
        end
        local pouch = require("SpherePouch.ue4ss_adapter")
        local v = require("SpherePouch.pouch_inventory").read(pouch, function(c)
            assert(c.world == world and pouch.pouch_solo(c))
            return "slate"
        end)
        for _, item in ipairs(v.bag) do
            assert(not require("SLib.spheres").by_id[item.id])
        end
        assert(v.child[8].id == "PalSphere_Exotic" and v.child[8].count == 1)
        return bindings
    end
    if action ~= "stock" then
        return event(action)
    end
    local shots = {}
    for _, actor in ipairs(FindAllOf("BP_PalSphere_ThrowObject_Exotic_C") or {}) do
        shots[#shots + 1] = tostring(assert(ue.address(actor)))
    end
    local shooter = ctx.pawn.ShooterComponent
    local held = shooter:GetHasWeapon()
    return {
        selected = a.current_sphere(ctx),
        aim = shooter:IsAiming(),
        held = ue.valid(held) and held:GetFName():ToString() or "-",
        pouch = assert(require("SpherePouch.stock")(ctx)),
        smart = assert(a.sphere_inventory(ctx, true)).counts,
        shots = shots,
        key = pc:IsInputKeyDown({ KeyName = FName("A") }),
        middle = pc:IsInputKeyDown({ KeyName = FName("MiddleMouseButton") }),
    }
end

assert(page and page:IsActivated() and s.index == 1 and s.size == 10)
local count = page.Canvas_EquipmentSlots:GetChildrenCount()
if action == "inspect" then
    local _, model, home = a.tool_lift(pc, s)
    local items = {}
    for i = -s.bag_size, s.size - 1 do
        local item = assert(s.items[i])
        if item.id then
            items[tostring(i)] = item.id
        elseif item.occupied then
            local slot = s.bag:Get(-i - 1)
            items[tostring(i)] = slot:GetItemId().StaticId:ToString() .. ":" .. slot:GetStackCount()
        else
            assert(item.empty or (i >= 0 and item.name == "-"))
        end
    end
    return {
        count = count,
        items = items,
        lift = assert(model):IsLift(),
        home = home,
        drag = lib:IsDragDropping(),
    }
end
if action == "release" then
    event("neutral")
    event("left_up")
    return true
end
assert(count == 16 and not lib:IsDragDropping())
if action == "lift" or action == "close" then
    event(action == "lift" and "grapple" or "close_menu")
    event("left_down")
    event("left_up")
elseif action == "hold" then
    event("grapple")
    event("left_down")
    event("away")
elseif action == "stow" then
    event("grapple")
    event("right_down")
    event("right_up")
elseif action == "cancel_right" or action == "equip" then
    event("bag")
    local b = page.CurrentSlot
    assert(a.drag_source(b, s) == -2 and b.IsEnableQuickEquip)
    event("right_down")
    local disabled = not b.IsEnableQuickEquip
    if action == "cancel_right" then
        event("neutral")
    end
    event("right_up")
    assert(disabled and b.IsEnableQuickEquip, "QuickEquip was not suspended and restored")
elseif action == "cancel_drag" or action == "swap" then
    event("weapon")
    event("left_down")
    event("start_drag")
    event("cross")
    event("pickaxe")
    local dragging = lib:IsDragDropping()
    if action == "cancel_drag" then
        event("neutral")
    end
    event("left_up")
    assert(dragging and not lib:IsDragDropping())
else
    error("Unknown input scenario")
end
return true
