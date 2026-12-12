local json = require("UtilitySlots.json")
local poc = {}
local created = {}
local previous = {}

local function marker_path(root, ctx)
    if ctx.world and ctx.player then return root .. "/pickaxe-" .. ctx.world .. "-" .. ctx.player .. ".json" end
end

local function read_marker(path)
    local file, err, code = io.open(path, "rb")
    if not file then
        if code == 2 then return nil end
        return nil, err
    end
    local data = file:read("*a")
    file:close()
    local ok, mark = pcall(json.decode, data)
    if ok and type(mark) == "table" and type(mark.pick) == "string"
        and math.type(mark.origin) == "integer" and mark.origin >= 0 and mark.origin < 6 then
        return mark
    end
    return nil, "Invalid pickaxe marker"
end

local function write_marker(path, state, origin)
    local mark = { container = state.id, origin = origin, pick = state.items[origin].id }
    local file, err = io.open(path, "wb")
    if not file then return nil, err end
    local wrote = file:write(json.encode(mark))
    if not file:close() or not wrote then return nil, "Could not save pickaxe marker" end
    return true
end

function poc.active(root, ctx)
    local path = marker_path(root, ctx)
    if not path then return false end
    local mark, issue = read_marker(path)
    return mark ~= nil or issue ~= nil
end

-- The native grid reserves all six positions even before the last unlock.
local function native_count(state)
    return math.min(6, state.unlocked)
end

local function find_pickaxe(state)
    local origin
    for i = 0, native_count(state) - 1 do
        if state.items[i].name:lower():match("^pickaxe_") then
            if origin then return nil end
            origin = i
        end
    end
    return origin
end

function poc.run(action, ctx, root, adapter, notify, console, delayed)
    local function log(fmt, ...)
        local message = fmt:format(...)
        console("%s", message)
        local file = io.open(root .. "/pickaxe_poc.log", "ab")
        if file then
            file:write(os.date("%Y-%m-%d %H:%M:%S "), message, "\n")
            file:close()
        end
    end
    local function fail(reason)
        log("Pickaxe: %s", tostring(reason))
        notify("tool_failed")
    end
    local state, err = adapter.tool_snapshot(ctx)
    if not state then return fail(err) end
    local names = {}
    for i = 0, state.size - 1 do names[#names + 1] = state.items[i].name end
    local riding = adapter.movement(ctx).riding
    log("Pickaxe %s: size=%d unlocked=%d index=%d selected=%s held=%s riding=%s grappling=%s slots=[%s]",
        action, state.size, state.unlocked, state.index, tostring(state.selected), tostring(state.held),
        tostring(riding), tostring(state.grappling), table.concat(names, ", "))
    if action == "tool_report" then
        return notify("tool_status", state.size, state.unlocked, state.index + 1, names[7] or "-")
    end
    if not ctx.world or not ctx.player or not state.address then return fail("No stable player identity") end
    if (state.size ~= 6 and state.size ~= 7) or state.unlocked < 1 or state.unlocked > state.size then
        return notify("tool_layout")
    end
    local path = marker_path(root, ctx)
    local mark, issue = read_marker(path)
    if issue then return fail(issue) end
    if mark and mark.container ~= state.id then return fail("Loadout changed") end
    local function has_pick(snapshot)
        for i = 0, native_count(snapshot) - 1 do if snapshot.items[i].id == mark.pick then return true end end
        return false
    end
    local current = state.items[state.index]
    if riding then return notify("tool_riding") end
    if not current or (state.index ~= 6 and state.index >= native_count(state))
        or not state.selected or current.id ~= state.selected then
        return notify("tool_no_selection")
    end
    if state.grappling then return notify("tool_grappling") end
    if state.grappling == nil and current.name:lower():find("grapplinggun", 1, true) then
        return notify("tool_grapple_unknown")
    end
    if current.name:lower():match("^fishingrod_") then return notify("tool_rod") end
    local function clear()
        local ok, why = os.remove(path)
        if not ok then return fail(why) end
        created[path], previous[path] = nil, nil
        log("Pickaxe: back to six slots")
        notify("tool_removed")
    end
    if state.size == 6 then
        if mark and action == "tool_remove" then
            if has_pick(state) then return clear() end
            return fail("Original pickaxe missing")
        end
        if action == "tool_toggle" and not mark then return notify("tool_prepare_first") end
        if action ~= "tool_prepare" then return fail("No extra slot") end
        local origin = find_pickaxe(state)
        if not origin then return notify("tool_needed") end
        if mark then return fail("Seventh slot missing after reload") end
        local saved, why = write_marker(path, state, origin)
        if not saved then return fail(why) end
        created[path] = state.address
        local ok, reason = adapter.append_tool_slot(state)
        if not ok then return fail(reason) end
        log("Pickaxe: empty slot appended; waiting for reload")
        return notify("tool_reload")
    end
    if not mark then return fail("Unrecognized seventh slot") end
    if action ~= "tool_remove" and created[path] == state.address then return notify("tool_reload") end

    -- Retain only scalar identity across the game-thread delay.
    local address, id = state.address, state.id
    local function confirm(check)
        delayed(250, function(fresh)
            local after, why = adapter.tool_snapshot(fresh)
            if not after or after.address ~= address or after.id ~= id or after.size ~= 7 then
                return fail(why or "Loadout changed during action")
            end
            log("Pickaxe readback: index=%d selected=%s held=%s slot7=%s", after.index,
                tostring(after.selected), tostring(after.held), after.items[6].name)
            check(after)
        end)
    end
    local extra = state.items[6]
    if action == "tool_remove" then
        if state.index == 6 or state.held == mark.pick then return notify("tool_in_hand") end
        local function shrink(snapshot)
            if not has_pick(snapshot) then return fail("Original pickaxe missing") end
            if not snapshot.selected or snapshot.index == 6 or snapshot.items[6].id or snapshot.held == mark.pick then
                return fail("Slot is not clear")
            end
            local ok, why = adapter.remove_tool_slot(snapshot)
            if not ok then return fail(why) end
            clear()
        end
        if not extra.id then return shrink(state) end
        if extra.id ~= mark.pick then return fail("Unexpected item in slot 7") end
        local target = mark.origin
        if target >= native_count(state) or state.items[target].id then
            target = nil
            for i = 0, native_count(state) - 1 do if not state.items[i].id then target = i break end end
        end
        if not target then return notify("tool_full") end
        local ok, why = adapter.move_tool(ctx, state, 6, target, log)
        if not ok then return fail(why) end
        return confirm(function(after)
            if after.items[target].id ~= mark.pick then return fail("Return rejected") end
            shrink(after)
        end)
    end
    if not extra.id then
        local source = find_pickaxe(state)
        if not source or state.items[source].id ~= mark.pick then return notify("tool_needed") end
        if action == "tool_toggle" then return notify("tool_transfer_first") end
        if action ~= "tool_prepare" then return end
        if state.index == source or state.held == mark.pick then return notify("tool_in_hand") end
        local ok, why = adapter.move_tool(ctx, state, source, 6, log)
        if not ok then return fail(why) end
        return confirm(function(after)
            if after.items[source].id or after.items[6].id ~= mark.pick then return fail("Transfer rejected") end
            notify("tool_ready")
        end)
    end
    if extra.id ~= mark.pick then return fail("Expected pickaxe missing") end
    if action == "tool_prepare" then return notify("tool_ready") end
    if action == "tool_toggle" then
        local target = 6
        if state.index == 6 then
            target = nil
            for i = 0, native_count(state) - 1 do
                if state.items[i].id and state.items[i].id == previous[path] then target = i break end
            end
            if not target then return notify("tool_no_previous") end
        else
            previous[path] = state.selected
        end
        local expected = state.items[target].id
        local ok, why = adapter.select_tool(state, target)
        if not ok then return fail(why) end
        return confirm(function(after)
            if after.index ~= target or after.selected ~= expected or after.held ~= expected then
                return fail("Selection or held item mismatch")
            end
            notify("tool_selected", after.items[target].name, target + 1)
        end)
    end
end

return poc
