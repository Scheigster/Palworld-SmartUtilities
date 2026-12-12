local json = require("UtilitySlots.json")
local poc = {}
local created = {}
local previous = {}
local fallback = {}
local toggle_delays = { 40, 60, 150 }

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

local function write_marker(path, mark)
    local tmp = path .. ".tmp"
    local file, err = io.open(tmp, "wb")
    if not file then return nil, err end
    local wrote = file:write(json.encode(mark))
    if not file:close() or not wrote then return nil, "Could not save pickaxe marker" end
    return os.rename(tmp, path)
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

local function native_index(state, id)
    if not id then return end
    for i = 0, native_count(state) - 1 do
        if state.items[i].id == id then return i end
    end
end

local function empty_native_slot(state, origin)
    if origin < native_count(state) and not state.items[origin].id then return origin end
    for i = 0, native_count(state) - 1 do
        if not state.items[i].id then return i end
    end
end

local function inactive_slot(state, origin)
    if origin < native_count(state) and origin ~= state.index then return origin end
    for i = native_count(state) - 1, 0, -1 do
        if i ~= state.index then return i end
    end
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
    local swap_path = path .. ".swap"
    local swap, problem = read_marker(swap_path)
    if problem then return fail(problem) end
    if swap and (not mark or swap.container ~= state.id or swap.pick ~= mark.pick or state.size ~= 7
        or type(swap.displaced) ~= "string" or type(swap.previous) ~= "string") then
        return fail("Cannot verify pending pickaxe swap")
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
        created[path], previous[path], fallback[path] = nil, nil, nil
        log("Pickaxe: back to six slots")
        notify("tool_removed")
    end
    if state.size == 6 then
        if mark and action == "tool_remove" then
            if native_index(state, mark.pick) then return clear() end
            return fail("Original pickaxe missing")
        end
        if action == "tool_toggle" and not mark then return notify("tool_prepare_first") end
        if action ~= "tool_prepare" then return fail("No extra slot") end
        local origin = find_pickaxe(state)
        if not origin then return notify("tool_needed") end
        if mark then return fail("Seventh slot missing after reload") end
        local saved, why = write_marker(path, { container = state.id, origin = origin, pick = state.items[origin].id })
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
    local function confirm(check, ready, attempt)
        attempt = attempt or 1
        local fast = action == "tool_toggle"
        delayed(fast and toggle_delays[attempt] or 250, function(fresh)
            local after, why = adapter.tool_snapshot(fresh)
            if not after or after.address ~= address or after.id ~= id or after.size ~= 7 then
                return fail(why or "Loadout changed during action")
            end
            if adapter.movement(fresh).riding then return notify("tool_riding") end
            if after.grappling then return notify("tool_grappling") end
            if fast and attempt < #toggle_delays and not ready(after) then
                return confirm(check, ready, attempt + 1)
            end
            log("Pickaxe readback: index=%d selected=%s held=%s slot7=%s attempt=%d", after.index,
                tostring(after.selected), tostring(after.held), after.items[6].name, attempt)
            check(after, fresh)
        end)
    end
    local function transfer(snapshot, owner, source, target, done, displaced)
        if snapshot.items[source].id ~= mark.pick or snapshot.items[target].id ~= displaced
            or snapshot.index == source or snapshot.index == target or snapshot.held == mark.pick
            or (displaced and snapshot.held == displaced) then
            return fail("Unsafe pickaxe transfer")
        end
        local ok, why = adapter.move_tool(owner, snapshot, source, target, log)
        if not ok then return fail(why) end
        local function moved(after)
            return after.items[source].id == displaced and after.items[target].id == mark.pick
        end
        local function ready(after)
            if source == 6 and after.selected == previous[path] and not after.held then return false end
            return moved(after)
        end
        return confirm(function(after, fresh)
            if displaced and not moved(after) then
                log("Pickaxe swap unconfirmed: from=%s to=%s expected=%s/%s",
                    tostring(after.items[source].id), tostring(after.items[target].id), displaced, mark.pick)
                return notify("tool_swap_unconfirmed")
            end
            if not moved(after) then return fail("Transfer rejected") end
            done(after, fresh)
        end, ready)
    end
    local extra = state.items[6]
    if swap and extra.id == mark.pick then
        -- A rejected request or an interrupted cleanup left the pickaxe at home.
        if native_index(state, swap.displaced) ~= swap.origin then
            return fail("Displaced item not restored to its slot")
        end
        local removed, why = os.remove(swap_path)
        if not removed then return fail(why) end
        swap = nil
    end
    if swap then
        if extra.id ~= swap.displaced or native_index(state, mark.pick) ~= swap.origin then
            return fail("Borrowed slot changed")
        end
        if action ~= "tool_toggle" then return notify("tool_stow_first") end
        previous[path] = swap.previous
    end
    if action == "tool_remove" then
        if state.index == 6 or state.held == mark.pick then return notify("tool_in_hand") end
        local function shrink(snapshot)
            if not native_index(snapshot, mark.pick) then return fail("Original pickaxe missing") end
            if not snapshot.selected or snapshot.index == 6 or snapshot.items[6].id or snapshot.held == mark.pick then
                return fail("Slot is not clear")
            end
            local ok, why = adapter.remove_tool_slot(snapshot)
            if not ok then return fail(why) end
            clear()
        end
        if not extra.id then return shrink(state) end
        if extra.id ~= mark.pick then return fail("Unexpected item in slot 7") end
        local target = empty_native_slot(state, mark.origin)
        if not target then return notify("tool_full") end
        return transfer(state, ctx, 6, target, shrink)
    end
    local function in_hand(target, expected)
        return function(after)
            return after.index == target and after.selected == expected and after.held == expected
        end
    end
    local function restore(snapshot, done)
        local target = native_index(snapshot, previous[path])
        if not target then return notify("tool_no_previous") end
        local ok, why = adapter.select_tool(snapshot, target)
        if not ok then return fail(why) end
        local restored = in_hand(target, previous[path])
        return confirm(function(back, owner)
            if not restored(back) then return fail("Previous selection not confirmed") end
            done(back, owner)
        end, restored)
    end
    local function stow(snapshot, owner, message)
        local source = native_index(snapshot, mark.pick)
        if not source or not snapshot.selected or snapshot.selected ~= snapshot.held then
            return fail("Cannot confirm hand before stowing")
        end
        if swap and source ~= swap.origin then return fail("Borrowed slot changed") end
        return transfer(snapshot, owner, source, 6, function()
            if swap then os.remove(swap_path) end
            notify(message or "tool_ready")
        end, swap and swap.displaced)
    end
    if swap or not extra.id then
        if action == "tool_toggle" and (swap or fallback[path] == address) then
            if state.selected == mark.pick then return restore(state, stow) end
            return stow(state, ctx)
        end
        local source = find_pickaxe(state)
        if not source or state.items[source].id ~= mark.pick then return notify("tool_needed") end
        if action == "tool_toggle" then return notify("tool_transfer_first") end
        if action ~= "tool_prepare" then return end
        if state.index == source or state.held == mark.pick then return notify("tool_in_hand") end
        return transfer(state, ctx, source, 6, function() notify("tool_ready") end)
    end
    if extra.id ~= mark.pick then return fail("Expected pickaxe missing") end
    if action == "tool_prepare" then return notify("tool_ready") end
    if action ~= "tool_toggle" then return end
    if state.index == 6 then
        return restore(state, function(back)
            notify("tool_selected", back.items[back.index].name, back.index + 1)
        end)
    end
    previous[path] = state.selected
    local function equip(snapshot, target, on_empty)
        local ok, why = adapter.select_tool(snapshot, target)
        if not ok then return fail(why) end
        local retried = false
        local equipped = in_hand(target, mark.pick)
        local function check_selection(after)
            if after.index ~= target or after.selected ~= mark.pick then return fail("Selection changed") end
            if swap and after.items[6].id ~= swap.displaced then return fail("Displaced item changed") end
            if after.held == mark.pick then
                if swap then return notify("tool_swapped", target + 1) end
                if target ~= 6 then return notify("tool_borrowed", target + 1) end
                return notify("tool_selected", after.items[target].name, target + 1)
            end
            if after.held then return fail("Selection or held item mismatch") end
            if not retried then
                retried = true
                adapter.retry_tool_equip(after, log)
                return confirm(check_selection, equipped)
            end
            log("Pickaxe: Selection or held item mismatch")
            return restore(after, on_empty)
        end
        return confirm(check_selection, equipped)
    end
    local function borrow(snapshot, owner)
        if snapshot.selected ~= previous[path] or snapshot.held ~= previous[path] then
            return fail("Previous item not in hand")
        end
        fallback[path] = address
        local target = empty_native_slot(snapshot, mark.origin) or inactive_slot(snapshot, mark.origin)
        if not target then return notify("tool_borrow_full") end
        local displaced = snapshot.items[target].id
        if displaced then
            swap = { container = id, pick = mark.pick, origin = target, displaced = displaced, previous = snapshot.selected }
            local saved, why = write_marker(swap_path, swap)
            if not saved then return fail(why) end
        end
        return transfer(snapshot, owner, 6, target, function(moved)
            if moved.selected ~= previous[path] or moved.held ~= previous[path] or target >= native_count(moved) then
                return fail("Loadout changed while borrowing slot")
            end
            equip(moved, target, function(back, fresh) stow(back, fresh, "tool_reverted") end)
        end, displaced)
    end
    -- Selecting a slot without a spawned actor can equip the dummy throw item.
    if fallback[path] == address or not adapter.has_tool_actor(state, 6, log) then
        return borrow(state, ctx)
    end
    return equip(state, 6, borrow)
end

return poc
