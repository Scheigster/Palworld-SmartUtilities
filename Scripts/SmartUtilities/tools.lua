local moves = require("SLib.item_transfer")
local store = require("SmartUtilities.tool_store")
local logging = require("SmartUtilities.log")
local trace = logging.debug
local slots = require("SmartUtilities.tool_slots")
local t = require("SmartUtilities.i18n").t
local resource = require("SmartUtilities.resource_target")
local tools = {}
local delays = { 40, 60, 150 }
local hand_poll = { 250 }
local max_hand_polls = 10
local direct = require("SmartUtilities.direct_tools")
local equipped

local function hand(s, index, id)
    return s.index == index and s.selected == id and s.held == id and s.items[index].id == id
end

local function watch(s, swap)
    equipped = { swap = swap, address = s.address, unlocked = s.unlocked, skip = 0 }
end

function tools.stop_watching()
    direct.clear()
    equipped = nil
end

local function empty_record(rec)
    return not rec.legacy and not next(rec.slots) and not rec.edit and not rec.swap
end

-- A server can restart from the autosave before a confirmed withdrawal.
-- Reconcile only the exact old endpoint pair. Never send another move here.
local function recover_withdrawals(rec, path, state)
    if not rec or not rec.withdrawn or not state.remote or state.size ~= 10
        or state.id ~= rec.container or rec.swap or rec.last_swap or rec.edit then return true end
    local restored = {}
    for _, role in ipairs(slots.list) do
        local key = tostring(role.home)
        local item, edit = state.items[role.home], rec.withdrawn[key]
        if item.id ~= rec.slots[key] then
            if not edit or item.id ~= edit.id or not slots.accepts(role.key, item.name)
                or edit.bag ~= state.bag_id or not slots.is_free(state, edit.other) then return true end
            restored[key] = edit.id
        end
    end
    if not next(restored) then return true end
    for key, id in pairs(restored) do
        rec.slots[key], rec.withdrawn[key] = id, nil
    end
    return store.save(path, rec)
end

local reconcile

local function wait_for_replication(ctx, notify)
    local pair = ctx.pair
    if not pair then return false end
    local now = os.time()
    pair.recovery_until = pair.recovery_until or now + 8
    if now < pair.recovery_until then return false end
    notify("tool_recovery")
    return true
end

function tools.resume(root, ctx, adapter, notify)
    local rec, path, err = store.load(root, ctx)
    if err then
        logging.write("Tool journal unreadable: %s", tostring(err))
        notify("tool_failed")
        return true
    end
    if rec and rec.legacy then return true end
    local loan = rec and (rec.swap or rec.last_swap)
    local s = adapter.tool_snapshot(ctx, ctx.remote and rec and (rec.withdrawn ~= nil or rec.edit ~= nil))
    if not s then return false end
    if not recover_withdrawals(rec, path, s) then notify("tool_failed") return true end
    if ctx.remote and s.size == 6 then return false end
    if ctx.remote and s.size == 10 and not rec then
        rec = { version = 1, container = s.id, slots = {} }
        for _, role in ipairs(slots.list) do
            local item = s.items[role.home]
            if item.id and not slots.accepts(role.key, item.name) then notify("tool_layout") return true end
            rec.slots[tostring(role.home)] = item.id
        end
        if not store.save(path, rec) then notify("tool_failed") return true end
    end
    if not s.address or s.unlocked < 1 or s.unlocked > 6 or (rec and rec.container ~= s.id)
        or (s.size == 6 and rec and not empty_record(rec))
        or (s.size ~= 6 and (s.size ~= 10 or not rec)) then
        notify("tool_layout")
        return true
    end
    if s.size == 6 then
        if s.index < -1 or s.index >= s.unlocked or s.grappling or s.fishing then return false end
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
    if ctx.remote and rec.edit and not loan then
        -- The original pair can still be a stale replication frame. Only
        -- finish a pending edit automatically from its complete result.
        local edit = rec.edit
        local home, other = s.items[edit.home], s.items[edit.other]
        if not home or not other or home.id ~= edit.after or other.id ~= edit.before
            or (edit.bag and edit.bag ~= s.bag_id) then return wait_for_replication(ctx, notify) end
        local ok, issue = reconcile(rec, s, path)
        if not ok then
            if issue == "tool_failed" then notify(issue) return true end
            return wait_for_replication(ctx, notify)
        end
    end
    if s.direct and s.index >= 6 and not rec.swap and not rec.edit and slots.pair(s, loan) ~= "out" then
        if ctx.remote and ctx.pair and s.items[s.index] and not s.items[s.index].id and not loan
            and not rec.slots[tostring(s.index)] then
            local target = slots.restore_index(s, ctx.pair.weapon, os.time())
            if not target then return wait_for_replication(ctx, notify) end
            if not adapter.select_direct(s, target) then notify("tool_recovery") end
            return true
        end
        local ok, issue = direct.resume(s, rec, adapter)
        if not ok then
            logging.write("Cannot restore selected tool: %s", tostring(issue))
            notify("tool_recovery")
        end
        return true
    end
    if not loan or rec.edit then return true end
    -- ClientRestart can finish after the player has already scrolled. The
    -- loan identifies what to watch. Auto-stow still verifies the new hand.
    if slots.pair(s, loan) == "out" then
        watch(s, loan)
    end
    return true
end

function tools.selection_changed(pc, adapter)
    direct.sample(pc, adapter)
    if not equipped then return false end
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

local function matches(rec, s, vacant)
    for _, role in ipairs(slots.list) do
        local item = s.items[role.home]
        local expected = rec.slots[tostring(role.home)]
        if rec.swap and rec.swap.home == role.home then
            if rec.swap.tool ~= expected then return false end
            if vacant then expected = nil else item = s.items[rec.swap.index] end
        end
        if (item and item.id) ~= expected or (expected and not slots.accepts(role.key, item.name)) then return false end
    end
    return true
end

local function assign(rec, home, id)
    if rec.withdrawn then
        rec.withdrawn[tostring(home)] = nil
        for key, edit in pairs(rec.withdrawn) do
            if edit.id == id then rec.withdrawn[key] = nil end
        end
    end
    rec.slots[tostring(home)] = id
    if rec.last_swap and rec.last_swap.home == home then rec.last_swap = nil end
end

-- Palworld can unequip a borrowed tool directly to the bag. Only a loan
-- into an empty slot can end this way without owing another item a return.
local function bag_return(rec, s)
    if rec.edit or rec.legacy or rec.container ~= s.id or s.size ~= 10 or not s.bag_size
        or s.held == rec.swap.tool or not matches(rec, s, true) then return end
    for i = 1, s.bag_size do
        local item = s.items[-i]
        if item.id == rec.swap.tool then
            if slots.accepts(slots.list[rec.swap.home - 5].key, item.name) then return -i end
            return
        end
    end
    return nil, "tool_missing"
end

-- The server may retire the empty extension before the last move replicates.
-- Only the original destination can then prove that a withdrawal completed.
local function retired_withdrawal(rec, s)
    local edit = rec.edit
    if not s.remote or s.size ~= 6 or s.id ~= rec.container or not edit or edit.after
        or not edit.before or rec.swap or rec.last_swap or rec.legacy then return false end
    if edit.other < 0 and edit.bag ~= s.bag_id then return false end
    local item = s.items[edit.other]
    return item and item.id == edit.before and slots.accepts(slots.list[edit.home - 5].key, item.name)
end

-- An edit may have reached the server immediately before a quit. Accept only
-- one of its two complete endpoint pairs, including the original bag identity.
function reconcile(rec, s, path, choice)
    local edit, dirty = rec.edit, rec.edit ~= nil
    local returned, issue
    if retired_withdrawal(rec, s) then
        assign(rec, edit.home, nil)
        rec.edit = nil
    elseif edit then
        local a, b = s.items[edit.home], s.items[edit.other]
        if not a or not b or b.occupied or (edit.other < 0 and edit.bag ~= s.bag_id) then return false end
        if a.id == edit.after and b.id == edit.before then
            assign(rec, edit.home, edit.after)
            if s.remote and not edit.after and edit.before and edit.bag then
                rec.withdrawn = rec.withdrawn or {}
                rec.withdrawn[tostring(edit.home)] = {id=edit.before, other=edit.other, bag=edit.bag}
            end
        elseif a.id ~= edit.before or b.id ~= edit.after then return false end
        rec.edit = nil
    elseif choice and choice.id and s.direct and not rec.legacy and not rec.swap and not rec.last_swap then
        -- Native removal can leave the journal pointing at an empty slot.
        -- Stage the exact tool's return until the edit validates both endpoints.
        local home, source = s.items[choice.home], s.items[choice.source]
        if home and not home.id and source and source.id == choice.id
            and rec.slots[tostring(choice.home)] == choice.id then
            assign(rec, choice.home, nil)
        end
    end
    if rec.swap then
        local where = slots.pair(s, rec.swap)
        if not where then return false end
        if where == "vacant" then
            returned, issue = bag_return(rec, s)
            if not returned then return false, issue end
            assign(rec, rec.swap.home, nil)
            rec.swap, dirty = nil, true
        elseif where == "home" or where == "reused" then
            -- After a missed confirmation, check uniqueness across the bag and
            -- loadout before accepting a new occupant in the former loan slot.
            if where == "reused" and (rec.legacy or not s.bag_size or s.held == rec.swap.tool) then return false end
            rec.last_swap, rec.swap = rec.swap, nil
            if rec.legacy then
                if not os.remove(path .. ".swap") then return false end
            else
                dirty = true
            end
        end
    end
    if rec.legacy then
        if s.size > 7 then return false end
        if rec.swap then return true end
        if s.items[6] and s.items[6].id then return s.items[6].id == rec.pick end
        return slots.native(s, rec.pick)
    end
    -- A native autosave can predate our most recent confirmed return.
    if not rec.swap and rec.last_swap and slots.pair(s, rec.last_swap) == "out" then
        rec.swap = rec.last_swap
    end
    if not matches(rec, s) then return false end
    if dirty and not store.save(path, rec) then return false, "tool_failed" end
    return true, returned
end

local function returned_tools(rec, state)
    if not state.bag_size or rec.legacy or rec.swap or rec.last_swap or rec.edit then return end
    local returned = {}
    for _, role in ipairs(slots.list) do
        local expected = rec.slots[tostring(role.home)]
        local stored = state.items[role.home]
        if (stored and stored.id) ~= expected then
            if (stored and stored.id) or not expected or state.held == expected or state.selected == expected then return end
            local source
            for i = 1, state.bag_size do
                local item = state.items[-i]
                if item.id == expected and slots.accepts(role.key, item.name) then source = -i break end
            end
            if not source then return end
            returned[#returned + 1] = { home = role.home, other = source, loadout = state.id,
                bag = state.bag_id, incoming = expected }
        end
    end
    return returned
end

-- A server restart can return a stored tool to the bag. Re-equip only the
-- exact journalled instance after both peers confirm an empty destination.
function tools.restore_remote(root, ctx, adapter, log, later, recovery)
    if not ctx.remote or not ctx.pair then return true end
    recovery = recovery or {}
    if recovery.stopped then return true end
    local rec = store.load(root, ctx)
    if not rec or rec.legacy or rec.swap or rec.last_swap or rec.edit or not next(rec.slots) then return true end
    local state = adapter.tool_snapshot(ctx, true)
    if not state or not state.direct or state.id ~= rec.container then return false end
    if matches(rec, state) then return true end
    local returned = returned_tools(rec, state)
    local request = returned and returned[1]
    if not request or not slots.can_restore(state, request) then return false end
    local address, bag = state.address, state.bag_address
    local function same(s)
        return s and s.id == request.loadout and s.address == address and s.bag_id == request.bag
            and s.bag_address == bag and s.direct
    end
    adapter.preflight(ctx, request, later, function(owner, allowed, scope)
        if not allowed then recovery.stopped = true return end
        local fresh = adapter.tool_snapshot(owner, true)
        if not same(fresh) or not slots.can_restore(fresh, request) then return end
        -- A lost callback or timeout cannot prove the server rejected the move.
        recovery.stopped = true
        local ok, issue = adapter.move_tool(owner, fresh, request.other, request.home, trace)
        if not ok then return log("Tool restoration failed: %s", tostring(issue)) end
        moves.observe(later, { 50, 100, 150, 300, 500, 1000 }, function(current)
            if not scope:matches(current) then return end
            local after = adapter.tool_snapshot(current, true)
            if same(after) then return after end
        end, function(after)
            return after.items[request.home].id == request.incoming and after.items[request.other].empty
        end, function(_, _, _, confirmed)
            if confirmed then recovery.stopped = false
            else log("Unconfirmed tool restoration at slot %d", request.home) end
        end)
    end)
    return false
end

function tools.disable(root, ctx, adapter)
    local rec, path, err = store.load(root, ctx)
    if err or (rec and rec.legacy) then return true, "remove_failed" end
    if not rec and ctx.remote then
        local state = adapter.tool_snapshot(ctx)
        if not state then return true, "remove_failed" end
        if state.size == 6 then return false end
        if state.size ~= 10 then return true, "remove_failed" end
        local issue
        tools.resume(root, ctx, adapter, function() issue = "remove_failed" end)
        return true, issue
    end
    if not rec then return false end
    local s = adapter.tool_snapshot(ctx, rec.edit ~= nil or (ctx.remote and (next(rec.slots) ~= nil or rec.withdrawn ~= nil)))
    if not s or s.id ~= rec.container or not s.address or s.unlocked < 1 or s.unlocked > 6 then
        return true, "remove_failed"
    end
    if not recover_withdrawals(rec, path, s) then return true, "remove_failed" end
    if s.size == 6 and ctx.remote and rec.edit then
        if not retired_withdrawal(rec, s) or not reconcile(rec, s, path) then return true, "remove_failed" end
    end
    -- A native save may already contain the withdrawal. During retirement
    -- keep the item in the bag and reconcile only its verified identity.
    if ctx.remote and (s.size == 6 or s.size == 10) and not matches(rec, s) then
        local returned = returned_tools(rec, s)
        if returned and #returned > 0 then
            for _, item in ipairs(returned) do assign(rec, item.home, nil) end
            if not matches(rec, s) or not store.save(path, rec) then return true, "remove_failed" end
        end
    end
    if s.size == 10 then
        if not reconcile(rec, s, path) then return true, "remove_failed" end
        if slots.activity_blocked(s, "tool_edit") then return true end
        if s.direct and s.index >= 6 then
            local prev = rec.return_to
            local target = prev and prev.index < s.unlocked and s.items[prev.index].id == prev.id and prev.index or 0
            if not adapter.select_direct(s, target) then return true, "remove_failed" end
            return true
        end
        if not empty_record(rec) or ctx.remote then return true end
        if require("SLib.inventory").resize_blocked(ctx) then return true, "inventory_locked" end
        if not adapter.resize_tools(s, 6) then return true, "remove_failed" end
    elseif s.size ~= 6 or not empty_record(rec) then
        return true, "remove_failed"
    end
    if not store.clear(path) then return true, "remove_failed" end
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
    if not target and not aim.kind then return t(lang, aim.reason or "aim_none") end
    local role = target and target.role
    local meters = decimal(lang, ((target and target.distance) or aim.distance) / 100)
    local label = t(lang, "aim_" .. (target and target.kind or aim.kind)) .. " · " .. meters .. " m\n"
    if not target and aim.reason == "aim_water_hint" then
        return label .. t(lang, aim.reason, resource.water_reach_cm / 100)
    end
    if not target then return label .. t(lang, aim.reason) end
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

function tools.run(action, ctx, root, adapter, notify, log, delayed, choice)
    local function fail(reason)
        log("Tools: %s", tostring(reason))
        notify("tool_failed")
    end
    local automatic = action == "tool_auto_stow"
    local rec, path, err = store.load(root, ctx)
    if automatic and (not equipped or not rec or rec.legacy or rec.edit) then
        equipped = nil
        if err then return fail(err) end
        return
    end
    if err and action ~= "tool_report" then return fail(err) end
    local with_bag = action == "tool_edit"
        or (action ~= "tool_report" and rec and rec.edit ~= nil)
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
        if s.index == loan.index then return end
        equipped = nil
        local saved = rec.swap or rec.last_swap
        if s.address ~= observed.address or s.unlocked ~= observed.unlocked or s.size ~= 10
            or rec.container ~= s.id or slots.pair(s, saved) ~= "out" or saved.tool ~= loan.tool
            or saved.home ~= loan.home or saved.index ~= loan.index or saved.displaced ~= loan.displaced then return end
    end
    if not s then return fail(why) end
    local returning = action == "tool_return_grapple"
    local hold = choice and choice.grapple
    if hold and (s.address ~= hold.address or s.id ~= hold.container or s.size ~= 10) then
        return notify("tool_recovery")
    end
    local pending = rec and rec.swap
    local pair = slots.pair(s, pending)
    if not with_bag and (pair == "vacant" or pair == "reused") then
        with_bag = true
        s, why = adapter.tool_snapshot(ctx, true)
        if not s then return fail(why) end
        pair = slots.pair(s, pending)
    end
    if action == "tool_report" then
        local lang = choice.lang
        local names = {}
        if err then log("Tool journal: %s", tostring(err)) end
        for i = 0, s.size - 1 do
            log("Tools slot %d: %s %s", i, s.items[i].name, tostring(s.items[i].id))
            local role = i >= 6 and slots.kind(s.items[i].name)
            if role then names[#names + 1] = t(lang, role) end
        end

        log("Tools: selected=%s held=%s pending=%s", tostring(s.selected), tostring(s.held),
            tostring(rec and (rec.swap or rec.edit) ~= nil))
        if type(pending) == "table" then
            local returned, issue
            if pair == "vacant" then returned, issue = bag_return(rec, s) end
            log("Tools borrow: home=%s index=%s tool=%s displaced=%s pair=%s bag=%s",
                tostring(pending.home), tostring(pending.index), tostring(pending.tool), tostring(pending.displaced),
                tostring(pair), tostring(returned))
            if returned then return notify("tool_bag_return", -returned) end
            if issue then return notify(issue, pending.index + 1) end
        end
        local summary = aim_summary(lang, s, choice.aim, choice.target, choice.caption)
        local stored = #names > 0 and table.concat(names, " · ") or t(lang, "tool_no_stored")
        return notify("tool_status", summary, s.size, s.unlocked, s.index + 1, stored)
    end
    if not s.address or s.unlocked < 1 or s.unlocked > 6 or s.size < 6 or s.size > 10
        or not rec or rec.container ~= s.id or (s.size ~= 10 and not rec.legacy) then
        return notify("tool_layout")
    end
    local editing = action == "tool_edit"
    local block_reason = slots.blocked(s, action)
    if block_reason then
        log("Tools %s blocked: %s index=%d selected=%s held=%s", action, block_reason, s.index,
            tostring(s.selected), tostring(s.held or s.hand_actor))
        return notify(block_reason)
    end
    local reconciled, result = reconcile(rec, s, path, editing and choice)
    if not reconciled then
        if result == "tool_missing" then return notify(result, pending.index + 1) end
        if result == "tool_failed" then return fail("Cannot update tool journal") end
        return notify("tool_recovery")
    end
    if result then
        log("Tools manual return: home=%d index=%d bag=%d tool=%s", pending.home, pending.index, result, pending.tool)
    end
    if rec.legacy then return notify("tool_legacy") end
    local swap = rec.swap
    local use_direct = s.direct and not swap
    if returning and use_direct and (not hold or s.index ~= slots.by_key.grapple.home or s.selected ~= hold.id) then return end
    if returning and not use_direct and (not hold or not swap or swap.tool ~= hold.id or swap.home ~= slots.by_key.grapple.home
        or slots.pair(s, swap) ~= "out") then return end
    if not swap then equipped = nil end
    if not editing and s.held ~= s.selected
        and not (swap and s.selected == swap.tool and not s.held) then
        return notify("tool_no_selection")
    end
    local size, unlocked, address, bag = s.size, s.unlocked, s.address, s.bag_address
    local function confirm(test, done, timeout, schedule)
        return moves.observe(delayed, ctx.remote and { 50, 100, 150, 300, 500, 1000 } or schedule or delays, function(owner)
            local after, issue = adapter.tool_snapshot(owner, with_bag)
            if not after or after.pawn ~= s.pawn or after.controller ~= s.controller or after.token ~= s.token
                or after.address ~= address or after.id ~= rec.container
                or (after.size ~= size and not (editing and retired_withdrawal(rec, after)))
                or after.unlocked ~= unlocked or after.bag_address ~= bag or after.bag_id ~= s.bag_id then
                fail(issue or "Inventory changed")
                return
            end
            local activity = slots.activity_blocked(after, action)
            if activity then notify(activity) return end
            return after
        end, test, function(after, owner, attempt, confirmed)
            trace("Tools readback: index=%d selected=%s held=%s attempt=%d", after.index,
                tostring(after.selected), tostring(after.held), attempt)
            local block = slots.blocked(after, action)
            if block then return notify(block) end
            if confirmed then
                if owner.remote and owner.pair and s.index >= 6 and s.selected and slots.unarmed(after) then
                    owner.pair:stowed(after.id, after.index, s.selected)
                end
                return done(after, owner)
            end
            return timeout(after, owner)
        end)
    end
    local function transfer(state, owner, source, target, done)
        local a, b = state.items[source].id, state.items[target].id
        local selected, index = state.selected, state.index
        local current_id = index >= 0 and state.items[index].id
        -- The inventory preview can hide the held actor. Editing only touches
        -- inactive endpoints and never selects a weapon.
        local function unchanged(snapshot)
            if not editing then return hand(snapshot, index, selected) end
            return snapshot.index == index and (index < 0 or snapshot.items[index].id == current_id)
        end
        local function active(id)
            return id and (id == state.held or id == selected)
        end
        if not a or (index >= 0 and (source == index or target == index)) or active(a) or active(b)
            or not unchanged(state) then return fail("Unsafe transfer") end
        local ok, issue = adapter.move_tool(owner, state, source, target, trace, editing and choice.lifted)
        if not ok then return fail(issue) end
        return confirm(function(after)
            if editing and after.size == 6 then return retired_withdrawal(rec, after) end
            return after.items[source].id == b and after.items[target].id == a and (automatic or unchanged(after))
        end, done, function(after)
            fail(string.format("Unconfirmed transfer: action=%s from=%d to=%d before=%s/%s after=%s/%s index=%d selected=%s held=%s",
                action, source, target, tostring(a), tostring(b), tostring(after.items[source].id),
                tostring(after.items[target].id), after.index, tostring(after.selected), tostring(after.held)))
        end)
    end
    local function edit(state, owner, home, other, incoming, done)
        rec.edit = { home = home, other = other, before = state.items[home].id, after = incoming, bag = state.bag_id }
        if not store.save(path, rec) then return fail("Cannot journal assignment") end
        return transfer(state, owner, incoming and other or home, incoming and home or other, function(after, fresh)
            if not reconcile(rec, after, path) then return notify("tool_recovery") end
            done(after, fresh)
        end)
    end
    if editing then
        if choice and choice.invalid_drop then return notify("tool_invalid_drop") end
        if not choice or not choice.home then return notify("tool_recovery") end
        local home, source = choice.home, choice.source
        if (use_direct and home == s.index) or slots.reserved(swap, home, source or choice.target, choice.id) then return notify("tool_stow_first") end
        local role = slots.list[home - 5]
        if not role or choice.container ~= s.id or choice.address ~= address or choice.bag ~= s.bag_id or choice.bag_address ~= bag
            or choice.expected ~= s.items[home].id then return notify("tool_recovery") end
        if source then
            local item = s.items[source]
            if not item or not item.id or item.id ~= choice.id or source >= unlocked or (source >= 0 and source == s.index)
                or not slots.accepts(role.key, item.name) then return notify("tool_recovery") end
        else
            if not choice.expected then return notify("tool_empty") end
            if choice.target and not slots.is_free(s, choice.target) then return notify("tool_invalid_drop") end
            source = choice.target or slots.free(s)[1]
            if not source then return notify("tool_full", 1) end
        end
        if s.held and (choice.id == s.held or choice.expected == s.held) then return notify("tool_no_selection") end
        local function assign(state, owner)
            return edit(state, owner, home, source, choice.id, function() notify("updated") end)
        end
        if not ctx.remote then return assign(s, ctx) end
        local request = { home = home, other = source, loadout = s.id, bag = s.bag_id,
            incoming = choice.id, outgoing = choice.expected }
        return adapter.preflight(ctx, request, delayed, function(owner, allowed)
            if not allowed then return notify("tool_failed") end
            local fresh = adapter.tool_snapshot(owner, true)
            if not slots.can_edit(fresh, request, true) or fresh.address ~= address or fresh.bag_address ~= bag
                or fresh.index ~= s.index or fresh.unlocked ~= unlocked then return notify("tool_recovery") end
            return assign(fresh, owner)
        end)
    end

    local role = slots.by_key[action:sub(6)]
    local function select_item(state, target, expected, done, timeout)
        local ok, issue = adapter.select_tool(state, target)
        if not ok then return fail(issue) end
        -- The transfer is confirmed. A scroll can supersede selection
        -- before the first readback or interrupt it by opening a menu.
        if expected == swap.tool then watch(state, swap) end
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
                and after.index == target and after.selected == expected and after.items[target].id == expected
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
            if after_pair == "out" and hand(after, swap.index, swap.tool) then watch(after, swap) end
            fail(string.format("Unconfirmed selection: action=%s target=%d expected=%s index=%d selected=%s held=%s pair=%s",
                action, target, expected, after.index, tostring(after.selected), tostring(after.held or after.hand_actor),
                tostring(after_pair)))
        end
        return confirm(selected, done, timeout or unconfirmed)
    end
    local function stow(state, owner, done)
        if slots.pair(state, swap) ~= "out" then return notify("tool_recovery") end
        equipped = nil
        if state.selected == swap.tool then
            local previous = slots.native(state, swap.previous)
            if not previous then return notify("tool_no_previous") end
            return select_item(state, previous, swap.previous, function(back, fresh) stow(back, fresh, done) end)
        end
        return transfer(state, owner, swap.index, swap.home, function(after, fresh)
            if not reconcile(rec, after, path) or rec.swap then return notify("tool_recovery") end
            done(after, fresh)
        end)
    end
    local function borrow(state, owner)
        local home = role.home
        local item = state.items[home]
        if hold and item.id ~= (returning and hold.previous or hold.id) then return notify("tool_recovery") end
        local target = slots.borrow(state)
        if not target then return notify("tool_borrow_full") end
        swap = { home = home, tool = item.id, previous = state.selected,
            index = target, displaced = state.items[target].id }
        rec.swap = swap
        if not store.save(path, rec) then return fail("Cannot journal borrow") end
        transfer(state, owner, home, target, function(after)
            select_item(after, target, swap.tool, function(selected)
                if hold then hold.ready = true
                else notify("tool_selected", selected.items[target].name, target + 1) end
            end, function(failed, fresh)
                if failed.index ~= target and slots.pair(failed, swap) == "out" then return end
                if failed.index == target and failed.selected == swap.tool and not failed.held then
                    return stow(failed, fresh, function() notify("tool_reverted") end)
                end
                notify("tool_recovery")
            end)
        end)
    end
    if automatic then
        if swap then return stow(s, ctx, function() trace("Tools auto-stowed after weapon switch") end) end
        return
    end
    if returning and use_direct then
        local target = hold.previous_index
        if target and target >= 0 and s.items[target].id ~= hold.previous then return notify("tool_recovery") end
        return direct.select(s, target, adapter, confirm, notify, fail, function() trace("Grapple returned") end)
    end
    if returning then
        -- A previous utility tool went home before the grapple borrowed its slot.
        local previous = slots.find_home(s, hold.previous)
        if s.selected == hold.id and previous then
            role = previous
            return stow(s, ctx, borrow)
        end
        return stow(s, ctx, function() trace("Grapple returned") end)
    end
    if not role then return end
    if hold and (s.selected ~= hold.previous or s.items[role.home].id ~= hold.id) then return notify("tool_recovery") end
    if choice and choice.draw_only then
        local capability = choice.capability or role.key
        local ready, reason, resolved = resource.can_draw(s, capability, swap and swap.home)
        if reason == "aim_missing" then return notify("tool_empty") end
        if not ready then return end
        role = resolved.role
    end
    if swap and role.home == swap.home then return stow(s, ctx, function() notify("tool_stowed") end) end
    if not s.items[role.home].id then return notify("tool_empty") end
    if use_direct then
        local stowing = s.index == role.home
        local target = not stowing and role.home or nil
        return direct.select(s, target, adapter, confirm, notify, fail, function(after)
            if hold then hold.ready = true
            elseif stowing then notify("tool_stowed")
            else notify("tool_selected", after.items[target].name, target + 1) end
        end, function(previous)
            if rec.return_to and rec.return_to.index == previous.index and rec.return_to.id == previous.id then return true end
            rec.return_to = previous
            return store.save(path, rec)
        end)
    end
    if swap then return stow(s, ctx, borrow) end
    borrow(s, ctx)
end

return tools
