local scripts, lib, request = ...
package.path = scripts .. "/?.lua;" .. lib .. "/?.lua;" .. package.path
local directory = debug.getinfo(1, "S").source:gsub("^@", ""):gsub(string.char(92), "/"):match("^(.+)/[^/]+$")
local autosave = assert(loadfile(directory .. "/party_autosave.lua"))()
local adapter = require("SmartUtilities.ue4ss_adapter")
local ue = require("SLib.ue4ss_read")
local safe, valid, address = ue.safe, ue.valid, ue.address

local function owned(widget, ctx)
    return valid(widget)
        and address(safe(function()
            return widget:GetOwningPlayer()
        end)) == ctx.controller_id
end

local function party(ctx)
    local snapshot = adapter.snapshot(ctx, false)
    if not snapshot or snapshot.size ~= #snapshot.party then
        return
    end
    local ids = {}
    for i, pal in ipairs(snapshot.party) do
        if pal.slot_index ~= i - 1 then
            return
        end
        ids[i] = pal.stable_id
    end
    return ids
end

local function menu(ctx)
    local hud = safe(function()
        return ctx.pc.MyHUD
    end)
    local stack = valid(hud) and safe(function()
        return hud.StackableUIWidgets
    end)
    if not stack then
        return
    end
    local wrapper
    stack:ForEach(function(key, value)
        local widget = ue.unwrap(value or key)
        if type(widget) == "number" then
            widget = ue.unwrap(safe(function()
                return stack:Get(widget)
            end))
        end
        if valid(widget) and adapter.class_name(widget) == "WBP_InGameMainMenu_C" then
            wrapper = widget
        end
    end)
    if not wrapper then
        return
    end
    local panel
    for _, status in ipairs(FindAllOf("WBP_PalStatus_C") or {}) do
        if owned(status, ctx) and status:IsVisible() and not status.IsOnePalModel then
            local candidate = safe(function()
                return status.WBP_MainMenu_Pal_00
            end)
            if valid(candidate) and candidate:IsVisible() and candidate.isShowStatusWithList == false then
                if panel then
                    error("More than one party panel is visible")
                end
                panel = candidate
            end
        end
    end
    return {
        menu = address(wrapper),
        party = address(panel),
        wrapper = wrapper,
        inner = safe(function()
            return wrapper.WBP_MainMenu
        end),
    }
end

local function open(ctx)
    if adapter.menu_open(ctx) then
        return false
    end
    local listener
    for _, candidate in ipairs(FindAllOf("WBP_PalHUD_InGame_InputListener_C") or {}) do
        if owned(candidate, ctx) then
            if listener then
                return false
            end
            listener = candidate
        end
    end
    if not listener then
        return false
    end
    local trigger = safe(function()
        return listener["On Trigger Open Inventory Menu"]
    end)
    return trigger ~= nil and pcall(trigger)
end

local function start()
    local events, finished, acknowledge = {}, false, false
    local function report(state, data)
        events[#events + 1] = { state = state, data = data, time = os.time() }
    end
    local tick = autosave.new(request, {
        context = adapter.get_context,
        party = party,
        menu = menu,
        open = open,
        select_party = function(current)
            return valid(current.inner)
                and pcall(function()
                    current.inner:SelectByMainMenuType(2)
                end)
        end,
        close = function(current)
            return pcall(function()
                current.wrapper:Close()
            end)
        end,
        report = report,
    })
    local function next_tick()
        local ok, done = pcall(tick, os.time(), acknowledge)
        if not ok then
            report("failed", tostring(done))
        end
        finished = not ok or done == true
        if not finished then
            ExecuteInGameThreadWithDelay(150, next_tick)
        end
    end
    ExecuteInGameThreadWithDelay(1, next_tick)
    return function(finish)
        if finish then
            acknowledge = true
        end
        return { events = events, finished = finished }
    end
end

assert(type(ExecuteInGameThreadWithDelay) == "function", "UE4SS GameThread delay is missing")
assert(type(request.world) == "string" and #request.world == 32 and request.world:match("^%x+$"), "Invalid copy")
return start()
