local sessions = require("SLib.session")
local shortcuts = require("SLib.shortcuts")
local slots = require("SmartUtilities.slot_definitions")
local manager = require("SmartUtilities.slot_manager")
local logging = require("SmartUtilities.log")
local log, trace = logging.write, logging.debug
local mounts = {}

function mounts.new(adapter, cfg, base, port)
    local pending
    local controller = {}
    local notify, later, delayed = port.notify, port.later, port.delayed
    local sync_orders, recall, set_operation = port.sync_orders, port.recall, port.set_operation
    local play_mount_recall, clear_mount_recall
    if cfg.utility_pals then
        play_mount_recall, clear_mount_recall = adapter.mount_recall(base, later, log)
    end

    local function same_mounts(ctx, switch)
        local source = adapter.mount_candidate(ctx, switch.from, base)
        local target = adapter.mount_candidate(ctx, switch.to, base)
        return source
            and source.stable_id == switch.source
            and target
            and target.stable_id == switch.target
            and not target.dead
    end

    local function watch_mount(ticket, attempts, step)
        later(50, function()
            if not port.owns(ticket) then
                return
            end
            set_operation(nil)
            local fresh = adapter.get_context()
            if port.context_block(fresh, false, ticket) then
                return
            end
            if ticket.switch and not same_mounts(fresh, ticket.switch) then
                return
            end
            if step(fresh, attempts) ~= "wait" then
                return
            end
            if attempts <= 1 then
                return notify("failed")
            end
            watch_mount(ticket, attempts - 1, step)
        end)
        set_operation(ticket)
    end

    local function mount_target(ctx, key, expected)
        local started = logging.clock()
        local state, pal = adapter.mount_state(ctx, key, cfg)
        logging.mount_time("party", started)
        if not state then
            return notify("invalid")
        end
        local reason = manager.validate(key, pal, cfg, state, true)
        if reason or not pal then
            return notify(reason or "empty")
        end
        if expected and pal.stable_id ~= expected then
            return notify("failed")
        end
        return pal.stable_id, state
    end

    local function summon_mount(ctx, index, id, ticket)
        sync_orders(ctx, true)
        local summoned = adapter.summon(ctx, index, base)
        sync_orders(ctx, summoned)
        if not summoned then
            return notify("summon_failed")
        end
        if not ticket then
            if not cfg.auto_mount then
                return
            end
            local scope = sessions.capture(ctx, "holder_id")
            if not scope then
                return
            end
            ticket = { scope = scope }
        end
        watch_mount(ticket, 30, function(fresh)
            return adapter.try_ride(fresh, index, id, cfg.auto_mount)
        end)
    end

    local function wait_for_return(ticket, index)
        local switch = ticket.switch
        watch_mount(ticket, 60, function(fresh)
            local now = adapter.movement(fresh)
            if now.riding ~= false or (now.spawned ~= index and now.spawned ~= -1) then
                return
            end
            -- The end-of-action hook and the empty deployed slot can arrive in either order.
            if not ticket.returned or now.spawned ~= -1 then
                return "wait"
            end
            local id = mount_target(fresh, switch.to, switch.target)
            if id then
                summon_mount(fresh, slots.index(switch.to, base), id, ticket)
            end
        end)
    end

    local function recall_mount(ctx, movement, switch)
        local index = movement.spawned
        local function fallback(fresh)
            if switch then
                return notify("failed")
            end
            recall(fresh, true)
        end
        if not play_mount_recall or not slots.mount_at(index, base) then
            return fallback(ctx)
        end
        local function play(fresh)
            local next_step = { dismount = movement.riding, switch = switch }
            local started, gesture = play_mount_recall(fresh, index, function()
                next_step.returned = true
            end)
            if started and switch then
                if not gesture then
                    notify("failed")
                    return true
                end
                -- ClientRestart can arrive after the player pawn is already back in control.
                next_step.scope, next_step.pawn = gesture.scope, gesture.pawn
                wait_for_return(next_step, index)
            end
            return started
        end
        if not movement.riding then
            if not play(ctx) then
                fallback(ctx)
            end
            return
        end

        -- Dismount can transfer possession from the Pal to the original player pawn.
        local dismount = adapter.dismount_for_recall(ctx, index)
        if not dismount then
            return fallback(ctx)
        end
        local ticket = { scope = dismount.scope, pawn = dismount.pawn, dismount = true, switch = switch }
        watch_mount(ticket, 30, function(fresh, attempts)
            local ready = adapter.recall_ready(fresh, dismount)
            if ready == nil or (ready and play(fresh)) then
                return
            end
            if ready and attempts == 1 then
                return fallback(fresh)
            end
            return "wait"
        end)
    end

    local function mount(ctx, key, switching, expected)
        local movement = adapter.movement(ctx)
        if movement.spawned == nil or movement.riding == nil then
            return notify("failed")
        end
        local index = key ~= "recall" and slots.index(key, base)
        if key == "recall" or (not switching and movement.spawned == index) then
            if expected and not adapter.same_deployed_pal(ctx, index, expected) then
                return
            end
            return recall_mount(ctx, movement)
        end
        local id, state = mount_target(ctx, key, expected)
        if not id then
            return
        end
        if movement.riding or movement.spawned >= base then
            if switching then
                return notify("failed")
            end
            local role = slots.mount_at(movement.spawned, base)
            if role then
                local source = manager.find(state.party, movement.spawned)
                if not source then
                    return notify("failed")
                end
                return recall_mount(ctx, movement, {
                    from = role.key,
                    source = source.stable_id,
                    to = key,
                    target = id,
                })
            end
            recall(ctx, true)
            delayed(400, function(fresh)
                mount(fresh, key, true, id)
            end)
            return
        end
        summon_mount(ctx, index, id)
    end

    function controller.smart(ctx, previous, resolved)
        local movement = adapter.movement(ctx)
        previous = previous or pending
        pending = nil
        if movement.spawned == nil or movement.riding == nil then
            return notify("failed")
        end
        if
            previous
            and (
                movement.spawned ~= previous.spawned
                or (previous.recall and not adapter.same_deployed_pal(ctx, previous.spawned, previous.id))
            )
        then
            return
        end
        local key = manager.smart(movement, resolved == "air" or previous ~= nil, base)
        local role = slots.mount_at(movement.spawned, base)
        if key == "recall" and (resolved or previous or not role) then
            return recall_mount(ctx, movement)
        end
        if resolved or previous then
            return mount(ctx, key)
        end
        -- Resolve a single tap through the same-slot shortcut, which rechecks the deployed ID.
        local single = role and role.key or key
        local pal = adapter.mount_candidate(ctx, single, base)
        if role and (not pal or not pal.stable_id) then
            return notify("invalid")
        end
        -- Even an empty or knocked-out slot must leave the second tap available for flight.
        local ticket = { id = pal and pal.stable_id, spawned = movement.spawned, recall = role ~= nil }
        pending = ticket
        shortcuts.defer_tap(ticket, cfg.double_tap_ms, later, function(expected)
            if pending ~= expected then
                return false
            end
            pending = nil
            return true
        end, function()
            local fresh = adapter.get_context()
            local reason = port.shortcut_block(fresh)
            if reason then
                return trace("Smart Mount cancelled: %s", reason)
            end
            if adapter.movement(fresh).spawned ~= ticket.spawned then
                return
            end
            if not ticket.id then
                return notify("empty")
            end
            mount(fresh, single, false, ticket.id)
        end)
    end

    function controller.take_tap()
        local tap = pending
        pending = nil
        return tap
    end

    function controller.cancel_tap()
        pending = nil
    end

    function controller.leave()
        pending = nil
        if clear_mount_recall then
            clear_mount_recall()
        end
    end

    function controller.matches(ticket, ctx)
        return ticket.scope:matches(ctx, ticket.pawn)
    end

    function controller.continues(ticket, ctx)
        return ticket and ticket.dismount and controller.matches(ticket, ctx)
    end

    controller.mount = mount
    return controller
end

return mounts
