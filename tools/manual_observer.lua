-- Loaded in a separate UE4SS state for a single reserved world.
local world, mode, on_thread = ...
assert(world and (mode == "inventory" or mode == "exotic"))
local adapter = require("SmartUtilities.ue4ss_adapter")
local ue = require("SLib.ue4ss_read")
local sessions = require("SLib.session")
local layout = require("SLib.inventory_layout")
local scope, channel, last, watching

local function log(line)
    print("[SU-Observe] " .. line .. "\n")
end

local function leave()
    if scope then
        log("session=end")
    end
    scope, channel, last, watching = nil, nil, nil, nil
end

local function inventory(ctx)
    if not ctx.pc.bShowMouseCursor then
        return "menu=closed"
    end
    local state = assert(adapter.tool_snapshot(ctx, true))
    assert(state.bag_id, "bag unavailable")
    local _, model, home = adapter.tool_lift(ctx.pc, state)
    local page = layout.find_page(ctx.pc)
    local button = page and page.CurrentSlot
    local quick
    if ue.valid(button) then
        quick = button.IsEnableQuickEquip
    end
    local fields = {
        "bag=" .. state.bag_id,
        "gear=" .. state.id,
        "size=" .. state.size,
        "lift=" .. tostring(home or (model and model:IsLift())),
        "hover=" .. tostring(ue.address(button)),
        "quick=" .. tostring(quick),
    }
    for i = -state.bag_size, state.size - 1 do
        local item = state.items[i]
        if item and item.id then
            local slot = i < 0 and ("bag[%d]"):format(-1 - i) or ("gear[%d]"):format(i)
            fields[#fields + 1] = slot .. "=" .. item.name .. "/" .. item.id
        end
    end
    return table.concat(fields, " ")
end

local exotic = "PalSphere_Exotic"
local function shot(ctx)
    local selected = assert(adapter.current_sphere(ctx))
    if selected == exotic then
        watching = 12
    end
    if not watching then
        return "selected=" .. selected
    end
    -- Keep reading the original type when the game selects the next sphere.
    watching = watching > 1 and watching - 1 or nil
    local shooter = ctx.pawn.ShooterComponent
    local held = shooter:GetHasWeapon()
    local name = ue.valid(held) and held:GetFullName() or "-"
    assert(require("SLib.sphere_stock").reader(ctx), "stock provider unavailable")
    local pouch = assert(require("SpherePouch.stock")(ctx))
    local smart = assert(adapter.sphere_inventory(ctx, true))
    local shots = {}
    for _, actor in ipairs(FindAllOf("BP_PalSphere_ThrowObject_Exotic_C") or {}) do
        shots[#shots + 1] = tostring(assert(ue.address(actor)))
    end
    table.sort(shots)
    return ("selected=%s aim=%s held=%s pouch=%d smart=%d shots=%s"):format(
        selected,
        tostring(shooter:IsAiming()),
        name,
        pouch[exotic] or 0,
        smart.counts[exotic] or 0,
        table.concat(shots, ",")
    )
end

local function sample()
    local ctx = adapter.get_context()
    if not ctx or ctx.world:upper() ~= world then
        return leave()
    end
    if not scope or not scope:matches(ctx) then
        leave()
        scope = assert(sessions.capture(ctx, "box_id"))
        log("session=start mode=" .. mode)
    end
    if not channel then
        channel = assert(ue.address(adapter.item_channel(ctx, true)))
    end
    if mode == "exotic" and not ctx.pc.bShowMouseCursor then
        return shot(ctx)
    end
    return inventory(ctx)
end

local function tick()
    if on_thread and not on_thread(true) then
        ExecuteInGameThreadWithDelay(100, tick)
        return
    end
    local ok, line = pcall(sample)
    if not ok then
        channel = nil
        line = "unavailable=" .. tostring(line)
    end
    if line and last ~= line then
        log(line)
    end
    last = line
    ExecuteInGameThreadWithDelay(watching and 60 or 250, tick)
end

RegisterLoadMapPreHook(leave)
for _, method in ipairs({ "RequestSwap_ToServer", "RequestMove_ToServer" }) do
    RegisterHook("/Script/Pal.PalNetworkItemComponent:" .. method, function(self)
        if channel and ue.address(ue.unwrap(self)) == channel then
            log("rpc=" .. method)
        end
    end)
end
ExecuteInGameThreadWithDelay(200, tick)
