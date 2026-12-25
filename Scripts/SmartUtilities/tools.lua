local moves = require("SLib.item_transfer")
local store = require("SmartUtilities.tool_store")
local logging = require("SmartUtilities.log")
local trace = logging.debug
local slots = require("SmartUtilities.tool_slots")
local t = require("SmartUtilities.i18n").t
local resource = require("SmartUtilities.resource_target")
local delays = { 40, 60, 150 }
local hand_poll = { 250 }
local max_hand_polls = 10
local selection = require("SmartUtilities.direct_tools")

local function hand(s, index, id)
    return s.index == index and s.selected == id and s.held == id and s.items[index].id == id
end

local function empty_record(rec)
    return not rec.legacy and not next(rec.slots) and not rec.edit and not rec.swap
end

local function valid_layout(s)
    return math.type(s.address) == "integer"
        and s.address > 0
        and type(s.id) == "string"
        and s.id ~= ""
        and math.type(s.unlocked) == "integer"
        and s.unlocked >= 1
        and s.unlocked <= 6
end

local function rebuild_missing(path, s)
    if s.size ~= 10 or s.direct ~= true or not valid_layout(s) then
        return
    end
    local rebuilt, seen = {}, {}
    for _, role in ipairs(slots.list) do
        local item = s.items[role.home]
        if not item then
            return
        end
        if item.id ~= nil then
            if
                type(item.id) ~= "string"
                or item.id == ""
                or seen[item.id]
                or type(item.name) ~= "string"
                or not slots.accepts(role.key, item.name)
            then
                return
            end
            seen[item.id] = true
            rebuilt[tostring(role.home)] = item.id
        elseif item.name ~= "-" then
            return
        end
    end
    local record = { version = 1, container = s.id, slots = rebuilt }
    if not store.save(path, record) then
        logging.write("Cannot save rebuilt tool journal")
        return
    end
    logging.write("Rebuilt missing tool journal from verified 10-slot loadout")
    return record
end

local function matches(rec, s, vacant)
    for _, role in ipairs(slots.list) do
        local item = s.items[role.home]
        local expected = rec.slots[tostring(role.home)]
        if rec.swap and rec.swap.home == role.home then
            if rec.swap.tool ~= expected then
                return false
            end
            if vacant then
                expected = nil
            else
                item = s.items[rec.swap.index]
            end
        end
        if (item and item.id) ~= expected or (expected and not slots.accepts(role.key, item.name)) then
            return false
        end
    end
    return true
end

local function assign(rec, home, id)
    rec.slots[tostring(home)] = id
    if rec.last_swap and rec.last_swap.home == home then
        rec.last_swap = nil
    end
end

-- Palworld can unequip a borrowed tool directly to the bag. Only a loan
-- into an empty slot can end this way without owing another item a return.
local function bag_return(rec, s)
    if
        rec.edit
        or rec.legacy
        or rec.container ~= s.id
        or s.size ~= 10
        or not s.bag_size
        or s.held == rec.swap.tool
        or not matches(rec, s, true)
    then
        return
    end
    for i = 1, s.bag_size do
        local item = s.items[-i]
        if item.id == rec.swap.tool then
            if slots.accepts(slots.list[rec.swap.home - 5].key, item.name) then
                return -i
            end
            return
        end
    end
    return nil, "tool_missing"
end

-- Death can leave an original in a chest indefinitely. A verified empty home
-- releases its assignment unless the snapshot contradicts the recorded identity.
-- Only a validated edit or successful removal commits the staged changes.
local function stage_withdrawals(rec, s)
    if not s.direct or not s.bag_size or rec.legacy or rec.edit or rec.swap or rec.last_swap then
        return
    end
    for _, role in ipairs(slots.list) do
        local id = rec.slots[tostring(role.home)]
        local home = s.items[role.home]
        if id and not home.id and home.name == "-" then
            if s.held == id and s.selected ~= id then
                return
            end
            for i = -s.bag_size, s.size - 1 do
                local item = s.items[i]
                if item.id == id and (i >= s.unlocked or not slots.accepts(role.key, item.name)) then
                    return
                end
            end
            assign(rec, role.home, nil)
        end
    end
end

-- An edit may have reached the server immediately before a quit. Accept only
-- one of its two complete endpoint pairs, including the original bag identity.
local function reconcile(rec, s, path, choice)
    local edit, dirty = rec.edit, rec.edit ~= nil
    local returned, issue
    if edit then
        local a, b = s.items[edit.home], s.items[edit.other]
        if not a or not b or b.occupied or (edit.other < 0 and edit.bag ~= s.bag_id) then
            return false
        end
        if a.id == edit.after and b.id == edit.before then
            assign(rec, edit.home, edit.after)
        elseif a.id ~= edit.before or b.id ~= edit.after then
            return false
        end
        rec.edit = nil
    elseif choice then
        stage_withdrawals(rec, s)
    end
    if rec.swap then
        local where = slots.pair(s, rec.swap)
        if not where then
            return false
        end
        if where == "vacant" then
            returned, issue = bag_return(rec, s)
            if not returned then
                return false, issue
            end
            assign(rec, rec.swap.home, nil)
            rec.swap, dirty = nil, true
        elseif where == "home" or where == "reused" then
            -- After a missed confirmation, check uniqueness across the bag and
            -- loadout before accepting a new occupant in the former loan slot.
            if where == "reused" and (rec.legacy or not s.bag_size or s.held == rec.swap.tool) then
                return false
            end
            rec.last_swap, rec.swap = rec.swap, nil
            if rec.legacy then
                if not os.remove(path .. ".swap") then
                    return false
                end
            else
                dirty = true
            end
        end
    end
    if rec.legacy then
        if s.size > 7 then
            return false
        end
        if rec.swap then
            return true
        end
        if s.items[6] and s.items[6].id then
            return s.items[6].id == rec.pick
        end
        return slots.native(s, rec.pick)
    end
    -- A native autosave can predate our most recent confirmed return.
    if not rec.swap and rec.last_swap and slots.pair(s, rec.last_swap) == "out" then
        rec.swap = rec.last_swap
    end
    if not matches(rec, s) then
        return false
    end
    if dirty and not store.save(path, rec) then
        return false, "tool_failed"
    end
    return true, returned
end

local function new(root, adapter, notify, log, delayed)
    local tools = {}
    local equipped
    local function fail(reason)
        log("Tools: %s", tostring(reason))
        notify("tool_failed")
    end
    local direct = selection.new(adapter, notify, fail)
    tools.current_selection = direct.current

    local function watch(s, swap)
        equipped = { swap = swap, address = s.address, unlocked = s.unlocked, skip = 0 }
    end

    function tools.stop_watching()
        direct.clear()
        equipped = nil
    end

    function tools.resume(ctx)
        local rec, path, err = store.load(root, ctx)
        if err then
            logging.write("Tool journal unreadable: %s", tostring(err))
            notify("tool_failed")
            return true
        end
        if rec and rec.legacy then
            return true
        end
        local loan = rec and (rec.swap or rec.last_swap)
        local s = adapter.tool_snapshot(ctx)
        if not s then
            return false
        end
        -- A new loadout can be readable before weapon unlocks are ready.
        if not rec and s.size == 6 and s.unlocked == 0 then
            return false
        end
        if not rec and s.size == 10 then
            rec = rebuild_missing(path, s)
        end
        if
            not valid_layout(s)
            or (rec and rec.container ~= s.id)
            or (s.size == 6 and rec and not empty_record(rec))
            or (s.size ~= 6 and (s.size ~= 10 or not rec))
        then
            notify("tool_layout")
            return true
        end
        if s.size == 6 then
            if s.index < -1 or s.index >= s.unlocked or s.grappling or s.fishing then
                return false
            end
            if not rec and not store.save(path, { version = 1, container = s.id, slots = {} }) then
                notify("tool_failed")
                return true
            end
            local ok, issue = adapter.resize_tools(s, 10)
            if not ok then
                logging.write("Tool expansion failed: %s", tostring(issue))
                notify("tool_failed")
            end
            return true
        end
        if s.direct and s.index >= 6 and not rec.swap and not rec.edit and slots.pair(s, loan) ~= "out" then
            local ok, issue = direct.resume(s, rec)
            if not ok then
                logging.write("Cannot restore selected tool: %s", tostring(issue))
                notify("tool_recovery")
            end
            return true
        end
        if not loan or rec.edit then
            return true
        end
        -- ClientRestart can finish after the player has already scrolled. The
        -- loan identifies what to watch. Auto-stow still verifies the new hand.
        if slots.pair(s, loan) == "out" then
            watch(s, loan)
        end
        return true
    end

    function tools.selection_changed(pc)
        direct.sample(pc)
        if not equipped then
            return false
        end
        if equipped.skip > 0 then
            equipped.skip = equipped.skip - 1
            return false
        end
        local index = adapter.selected_weapon_index(pc)
        local changed = index and index >= 0 and index ~= equipped.swap.index
        -- Sample only the selector during a loan. Allow the held actor to catch
        -- up before another full read if the switch is still in progress.
        equipped.skip = changed and 7 or 2
        return changed
    end

    function tools.disable(ctx)
        local rec, path, err = store.load(root, ctx)
        if err or (rec and rec.legacy) then
            return true, "remove_failed"
        end
        local s = adapter.tool_snapshot(ctx, rec and (rec.edit ~= nil or next(rec.slots) ~= nil))
        if not s then
            return true, "remove_failed"
        end
        if not rec and s.size == 6 then
            return false
        end
        if not rec then
            rec = rebuild_missing(path, s)
        end
        if not rec or s.id ~= rec.container or not valid_layout(s) then
            return true, "remove_failed"
        end
        if s.size == 10 then
            stage_withdrawals(rec, s)
            if not reconcile(rec, s, path) then
                return true, "remove_failed"
            end
            if slots.activity_blocked(s, "tool_edit") then
                return true
            end
            if s.direct and s.index >= 6 then
                local prev = rec.return_to
                local target = prev and prev.index < s.unlocked and s.items[prev.index].id == prev.id and prev.index
                    or 0
                if not adapter.select_direct(s, target) then
                    return true, "remove_failed"
                end
                return true
            end
            if not empty_record(rec) then
                return true
            end
            if require("SLib.inventory").resize_blocked(ctx) then
                return true, "inventory_locked"
            end
            if not adapter.resize_tools(s, 6) then
                return true, "remove_failed"
            end
        elseif s.size ~= 6 or not empty_record(rec) then
            return true, "remove_failed"
        end
        if not store.clear(path) then
            return true, "remove_failed"
        end
        return false
    end

    local decimal = require("SLib.i18n").decimal

    function tools.can_draw(state, capability)
        local loan = equipped and equipped.swap
        -- A full loadout parks a native item in the borrowed tool's home until stow.
        local borrowed = state and loan and state.address == equipped.address and slots.pair(state, loan) == "out"
        return resource.can_draw(state, capability, borrowed and loan.home)
    end

    local function aim_summary(lang, s, aim, target, caption)
        if not target and not aim.kind then
            return t(lang, aim.reason or "aim_none")
        end
        local role = target and target.role
        local meters = decimal(lang, ((target and target.distance) or aim.distance) / 100)
        local label = t(lang, "aim_" .. (target and target.kind or aim.kind)) .. " · " .. meters .. " m\n"
        if not target and aim.reason == "aim_water_hint" then
            return label .. t(lang, aim.reason, resource.water_reach_cm / 100)
        end
        if not target then
            return label .. t(lang, aim.reason)
        end
        if aim.age and role ~= "rod" then
            label = label .. t(lang, "aim_tracking", aim.count, decimal(lang, aim.age)) .. "\n"
            if not target.actionable then
                return label .. t(lang, target.distance > resource.reach_cm and "aim_far" or "aim_lost")
            end
        end
        local ready, reason, resolved = tools.can_draw(s, role)
        if not ready then
            local kind = reason == "aim_held" and slots.kind(s.items[s.index].name) or role
            return label .. t(lang, reason, t(lang, kind))
        end
        return label .. caption .. " · " .. t(lang, "draw_" .. resolved.kind)
    end

    local function report(s, rec, pair, err, choice)
        local pending = rec and rec.swap
        local lang = choice.lang
        local names = {}
        if err then
            log("Tool journal: %s", tostring(err))
        end
        for i = 0, s.size - 1 do
            log("Tools slot %d: %s %s", i, s.items[i].name, tostring(s.items[i].id))
            local role = i >= 6 and slots.kind(s.items[i].name)
            if role then
                names[#names + 1] = t(lang, role)
            end
        end

        log(
            "Tools: selected=%s held=%s pending=%s",
            tostring(s.selected),
            tostring(s.held),
            tostring(rec and (rec.swap or rec.edit) ~= nil)
        )
        if type(pending) == "table" then
            local returned, issue
            if pair == "vacant" then
                returned, issue = bag_return(rec, s)
            end
            log(
                "Tools borrow: home=%s index=%s tool=%s displaced=%s pair=%s bag=%s",
                tostring(pending.home),
                tostring(pending.index),
                tostring(pending.tool),
                tostring(pending.displaced),
                tostring(pair),
                tostring(returned)
            )
            if returned then
                return notify("tool_bag_return", -returned)
            end
            if issue then
                return notify(issue, pending.index + 1)
            end
        end
        local summary = aim_summary(lang, s, choice.aim, choice.target, choice.caption)
        local stored = #names > 0 and table.concat(names, " · ") or t(lang, "tool_no_stored")
        return notify("tool_status", summary, s.size, s.unlocked, s.index + 1, stored)
    end

    local function transfers(s, rec, action, with_bag, choice, defer)
        local editing = action == "tool_edit"
        local automatic = action == "tool_auto_stow"
        local size, unlocked, address, bag = s.size, s.unlocked, s.address, s.bag_address
        local function confirm(test, done, timeout, schedule)
            return moves.observe(
                defer,
                schedule or delays,
                function(owner)
                    local after, issue = adapter.tool_snapshot(owner, with_bag)
                    if
                        not after
                        or not s.scope:matches(owner)
                        or after.address ~= address
                        or after.id ~= rec.container
                        or after.size ~= size
                        or after.unlocked ~= unlocked
                        or after.bag_address ~= bag
                        or after.bag_id ~= s.bag_id
                    then
                        fail(issue or "Inventory changed")
                        return
                    end
                    local activity = slots.activity_blocked(after, action)
                    if activity then
                        notify(activity)
                        return
                    end
                    return after
                end,
                test,
                function(after, owner, attempt, confirmed)
                    trace(
                        "Tools readback: index=%d selected=%s held=%s attempt=%d",
                        after.index,
                        tostring(after.selected),
                        tostring(after.held),
                        attempt
                    )
                    local block = slots.blocked(after, action)
                    if block then
                        return notify(block)
                    end
                    if confirmed then
                        return done(after, owner)
                    end
                    return timeout(after, owner)
                end
            )
        end
        local function transfer(state, owner, source, target, done)
            local a, b = state.items[source].id, state.items[target].id
            local selected, index = state.selected, state.index
            local current_id = index >= 0 and state.items[index].id
            -- The inventory preview can hide the held actor. Editing only touches
            -- inactive endpoints and never selects a weapon.
            local function unchanged(snapshot)
                if not editing then
                    return hand(snapshot, index, selected)
                end
                return snapshot.index == index and (index < 0 or snapshot.items[index].id == current_id)
            end
            local function active(id)
                return id and (id == state.held or id == selected)
            end
            if
                not a
                or (index >= 0 and (source == index or target == index))
                or active(a)
                or active(b)
                or not unchanged(state)
            then
                return fail("Unsafe transfer")
            end
            local ok, issue = adapter.move_tool(owner, state, source, target, trace, editing and choice.lifted)
            if not ok then
                return fail(issue)
            end
            return confirm(
                function(after)
                    return after.items[source].id == b
                        and after.items[target].id == a
                        and (automatic or unchanged(after))
                end,
                done,
                function(after)
                    fail(
                        string.format(
                            "Unconfirmed transfer: action=%s from=%d to=%d before=%s/%s after=%s/%s index=%d selected=%s held=%s",
                            action,
                            source,
                            target,
                            tostring(a),
                            tostring(b),
                            tostring(after.items[source].id),
                            tostring(after.items[target].id),
                            after.index,
                            tostring(after.selected),
                            tostring(after.held)
                        )
                    )
                end
            )
        end
        return confirm, transfer
    end

    local function edit_loadout(ctx, s, rec, path, choice, transfer)
        local swap = rec.swap
        local use_direct = s.direct and not swap
        local function edit(state, owner, home, other, incoming, done)
            rec.edit =
                { home = home, other = other, before = state.items[home].id, after = incoming, bag = state.bag_id }
            if not store.save(path, rec) then
                return fail("Cannot journal assignment")
            end
            return transfer(state, owner, incoming and other or home, incoming and home or other, function(after, fresh)
                if not reconcile(rec, after, path) then
                    return notify("tool_recovery")
                end
                done(after, fresh)
            end)
        end
        if choice and choice.invalid_drop then
            return notify("tool_invalid_drop")
        end
        if not choice or not choice.home then
            return notify("tool_recovery")
        end
        local home, source = choice.home, choice.source
        if (use_direct and home == s.index) or slots.reserved(swap, home, source or choice.target, choice.id) then
            return notify("tool_stow_first")
        end
        local role = slots.list[home - 5]
        if
            not role
            or choice.container ~= s.id
            or choice.address ~= s.address
            or choice.bag ~= s.bag_id
            or choice.bag_address ~= s.bag_address
            or choice.expected ~= s.items[home].id
        then
            return notify("tool_recovery")
        end
        if source then
            local item = s.items[source]
            if
                not item
                or not item.id
                or item.id ~= choice.id
                or source >= s.unlocked
                or (source >= 0 and source == s.index)
                or not slots.accepts(role.key, item.name)
            then
                return notify("tool_recovery")
            end
        else
            if not choice.expected then
                return notify("tool_empty")
            end
            if choice.target and not slots.is_free(s, choice.target) then
                return notify("tool_invalid_drop")
            end
            source = choice.target or slots.free(s)[1]
            if not source then
                return notify("tool_full", 1)
            end
        end
        if s.held and (choice.id == s.held or choice.expected == s.held) then
            return notify("tool_no_selection")
        end
        return edit(s, ctx, home, source, choice.id, function()
            notify("updated")
        end)
    end

    local function equip(ctx, s, rec, path, request, confirm, transfer)
        local action, hold = request.action, request.grapple
        local automatic = action == "tool_auto_stow"
        local returning = action == "tool_return_grapple"
        local swap = rec.swap
        local use_direct = s.direct and not swap
        local role = slots.by_key[action:sub(6)]
        local function select_item(state, target, expected, done, timeout)
            local ok, issue = adapter.select_tool(state, target)
            if not ok then
                return fail(issue)
            end
            -- The transfer is confirmed. A scroll can supersede selection
            -- before the first readback or interrupt it by opening a menu.
            if expected == swap.tool then
                watch(state, swap)
            end
            local polls = 0
            local function selected(after)
                local ready = hand(after, target, expected) and slots.pair(after, swap) == "out"
                if ready and polls > 0 then
                    log("Tools: hand confirmed after %d extra reads, action=%s index=%d", polls, action, target)
                end
                return ready
            end
            local function unconfirmed(after)
                local after_pair = slots.pair(after, swap)
                -- The selector can already point at the previous item while the
                -- old actor is still in hand. Only poll this specific transition.
                local waiting = after_pair == "out"
                    and after.index == target
                    and after.selected == expected
                    and after.items[target].id == expected
                    and (after.held == swap.tool or after.hand_actor == "none")
                if returning and waiting and polls < max_hand_polls then
                    polls = polls + 1
                    return confirm(selected, done, unconfirmed, hand_poll)
                end
                local scrolled = after.index ~= target and after.index ~= swap.index
                if returning and after_pair == "out" and (waiting or scrolled) then
                    watch(after, swap)
                    -- Auto-stow respects a manual selection but cannot reborrow a previous utility.
                    if scrolled or hold.previous == expected then
                        return log("Tools: grapple return deferred to auto-stow, index=%d", after.index)
                    end
                end
                if after_pair == "out" and hand(after, swap.index, swap.tool) then
                    watch(after, swap)
                end
                fail(
                    string.format(
                        "Unconfirmed selection: action=%s target=%d expected=%s index=%d selected=%s held=%s pair=%s",
                        action,
                        target,
                        expected,
                        after.index,
                        tostring(after.selected),
                        tostring(after.held or after.hand_actor),
                        tostring(after_pair)
                    )
                )
            end
            return confirm(selected, done, timeout or unconfirmed)
        end
        local function stow(state, owner, done)
            if slots.pair(state, swap) ~= "out" then
                return notify("tool_recovery")
            end
            equipped = nil
            if state.selected == swap.tool then
                local previous = slots.native(state, swap.previous)
                if not previous then
                    return notify("tool_no_previous")
                end
                return select_item(state, previous, swap.previous, function(back, fresh)
                    stow(back, fresh, done)
                end)
            end
            return transfer(state, owner, swap.index, swap.home, function(after, fresh)
                if not reconcile(rec, after, path) or rec.swap then
                    return notify("tool_recovery")
                end
                done(after, fresh)
            end)
        end
        local function borrow(state, owner)
            local home = role.home
            local item = state.items[home]
            if hold and item.id ~= (returning and hold.previous or hold.id) then
                return notify("tool_recovery")
            end
            local target = slots.borrow(state)
            if not target then
                return notify("tool_borrow_full")
            end
            swap = {
                home = home,
                tool = item.id,
                previous = state.selected,
                index = target,
                displaced = state.items[target].id,
            }
            rec.swap = swap
            if not store.save(path, rec) then
                return fail("Cannot journal borrow")
            end
            transfer(state, owner, home, target, function(after)
                select_item(after, target, swap.tool, function(selected)
                    if not hold then
                        notify("tool_selected", selected.items[target].name, target + 1)
                    elseif not returning then
                        request.ready()
                    end
                end, function(failed, fresh)
                    if failed.index ~= target and slots.pair(failed, swap) == "out" then
                        return
                    end
                    if failed.index == target and failed.selected == swap.tool and not failed.held then
                        return stow(failed, fresh, function()
                            notify("tool_reverted")
                        end)
                    end
                    notify("tool_recovery")
                end)
            end)
        end
        if automatic then
            if swap then
                return stow(s, ctx, function()
                    trace("Tools auto-stowed after weapon switch")
                end)
            end
            return
        end
        if returning and use_direct then
            local target = hold.previous_index
            if target and target >= 0 and s.items[target].id ~= hold.previous then
                return notify("tool_recovery")
            end
            return direct.select(s, target, confirm, function()
                trace("Grapple returned")
            end)
        end
        if returning then
            -- A previous utility tool went home before the grapple borrowed its slot.
            local previous = slots.find_home(s, hold.previous)
            if s.selected == hold.id and previous then
                role = previous
                return stow(s, ctx, borrow)
            end
            return stow(s, ctx, function()
                trace("Grapple returned")
            end)
        end
        if not role then
            return
        end
        if hold and (s.selected ~= hold.previous or s.items[role.home].id ~= hold.id) then
            return notify("tool_recovery")
        end
        if request.draw_only then
            local capability = request.capability or role.key
            local ready, reason, resolved = resource.can_draw(s, capability, swap and swap.home)
            if reason == "aim_missing" then
                return notify("tool_empty")
            end
            if not ready then
                return
            end
            role = resolved.role
        end
        if swap and role.home == swap.home then
            return stow(s, ctx, function()
                notify("tool_stowed")
            end)
        end
        if not s.items[role.home].id then
            return notify("tool_empty")
        end
        if use_direct then
            local stowing = s.index == role.home
            local target = not stowing and role.home or nil
            return direct.select(s, target, confirm, function(after)
                if hold then
                    request.ready()
                elseif stowing then
                    notify("tool_stowed")
                else
                    notify("tool_selected", after.items[target].name, target + 1)
                end
            end, function(previous)
                if rec.return_to and rec.return_to.index == previous.index and rec.return_to.id == previous.id then
                    return true
                end
                rec.return_to = previous
                return store.save(path, rec)
            end)
        end
        if swap then
            return stow(s, ctx, borrow)
        end
        borrow(s, ctx)
    end

    local function execute(ctx, request)
        local action, choice = request.action, request.edit
        local automatic = action == "tool_auto_stow"
        local rec, path, err = store.load(root, ctx)
        if automatic and (not equipped or not rec or rec.legacy or rec.edit) then
            equipped = nil
            if err then
                return fail(err)
            end
            return
        end
        if err and action ~= "tool_report" then
            return fail(err)
        end
        local with_bag = action == "tool_edit" or (action ~= "tool_report" and rec and rec.edit ~= nil)
        local s, why = adapter.tool_snapshot(ctx, with_bag)
        if automatic then
            local reason = s and slots.blocked(s, action) or why
            if not s or reason or s.held ~= s.selected then
                if not equipped.wait_logged then
                    equipped.wait_logged = true
                    log("Auto-stow deferred: %s", reason or "hand not confirmed")
                end
                return
            end
            local observed, loan = equipped, equipped.swap
            if s.index == loan.index then
                return
            end
            equipped = nil
            local saved = rec.swap or rec.last_swap
            if
                s.address ~= observed.address
                or s.unlocked ~= observed.unlocked
                or s.size ~= 10
                or rec.container ~= s.id
                or slots.pair(s, saved) ~= "out"
                or saved.tool ~= loan.tool
                or saved.home ~= loan.home
                or saved.index ~= loan.index
                or saved.displaced ~= loan.displaced
            then
                return
            end
        end
        if not s then
            return fail(why)
        end
        local returning = action == "tool_return_grapple"
        local hold = request.grapple
        if hold and (s.address ~= hold.address or s.id ~= hold.container or s.size ~= 10) then
            return notify("tool_recovery")
        end
        local pending = rec and rec.swap
        local pair = slots.pair(s, pending)
        if not with_bag and (pair == "vacant" or pair == "reused") then
            with_bag = true
            s, why = adapter.tool_snapshot(ctx, true)
            if not s then
                return fail(why)
            end
            pair = slots.pair(s, pending)
        end
        if request.report then
            return report(s, rec, pair, err, request.report)
        end
        if not rec then
            rec = rebuild_missing(path, s)
        end
        if
            not valid_layout(s)
            or s.size < 6
            or s.size > 10
            or not rec
            or rec.container ~= s.id
            or (s.size ~= 10 and not rec.legacy)
        then
            return notify("tool_layout")
        end
        local editing = action == "tool_edit"
        local block_reason = slots.blocked(s, action)
        if block_reason then
            log(
                "Tools %s blocked: %s index=%d selected=%s held=%s",
                action,
                block_reason,
                s.index,
                tostring(s.selected),
                tostring(s.held or s.hand_actor)
            )
            return notify(block_reason)
        end
        local reconciled, result = reconcile(rec, s, path, editing and choice)
        if not reconciled then
            if result == "tool_missing" and pending then
                return notify(result, pending.index + 1)
            end
            if result == "tool_failed" then
                return fail("Cannot update tool journal")
            end
            return notify("tool_recovery")
        end
        if result and pending then
            log(
                "Tools manual return: home=%d index=%d bag=%d tool=%s",
                pending.home,
                pending.index,
                result,
                pending.tool
            )
        end
        if rec.legacy then
            return notify("tool_legacy")
        end
        local swap = rec.swap
        local use_direct = s.direct and not swap
        if returning and use_direct and (not hold or s.index ~= slots.by_key.grapple.home or s.selected ~= hold.id) then
            return
        end
        if
            returning
            and not use_direct
            and (
                not hold
                or not swap
                or swap.tool ~= hold.id
                or swap.home ~= slots.by_key.grapple.home
                or slots.pair(s, swap) ~= "out"
            )
        then
            return
        end
        if not swap then
            equipped = nil
        end
        if not editing and s.held ~= s.selected and not (swap and s.selected == swap.tool and not s.held) then
            return notify("tool_no_selection")
        end

        local confirm, transfer = transfers(s, rec, action, with_bag, choice, request.defer or delayed)
        if editing then
            return edit_loadout(ctx, s, rec, path, choice, transfer)
        end
        return equip(ctx, s, rec, path, request, confirm, transfer)
    end

    function tools.toggle(ctx, role)
        return execute(ctx, { action = "tool_" .. role })
    end

    function tools.draw(ctx, capability)
        return execute(ctx, { action = "tool_" .. capability, draw_only = true, capability = capability })
    end

    function tools.draw_grapple(ctx, request, ready)
        return execute(ctx, { action = "tool_grapple", draw_only = true, grapple = request, ready = ready })
    end

    function tools.return_grapple(ctx, request)
        return execute(ctx, { action = "tool_return_grapple", grapple = request })
    end

    function tools.edit(ctx, choice, defer)
        return execute(ctx, { action = "tool_edit", edit = choice, defer = defer })
    end

    function tools.report(ctx, details)
        return execute(ctx, { action = "tool_report", report = details })
    end

    function tools.auto_stow(ctx)
        return execute(ctx, { action = "tool_auto_stow" })
    end

    return tools
end

return { new = new }
