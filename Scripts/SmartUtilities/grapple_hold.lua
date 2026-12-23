local slots = require("SmartUtilities.tool_slots")
local hold = {}

function hold.plan(state, movement, gamepad)
    if
        not state
        or movement.swimming
        or state.riding ~= false
        or state.grappling ~= false
        or state.held ~= state.selected
    then
        return
    end
    local rod_aim = gamepad
        and state.rod_aim
        and state.items[state.index]
        and slots.kind(state.items[state.index].name) == "rod"
    if slots.blocked(state, "tool_grapple", rod_aim) then
        return
    end
    local current = state.selected and slots.kind(state.items[state.index].name)
    if current == "grapple" then
        return { id = state.held, ready = true }
    end
    local item = state.items[slots.by_key.grapple.home]
    if state.size ~= 10 or not item or not item.id or slots.kind(item.name) ~= "grapple" then
        return nil, "missing"
    end
    return {
        id = item.id,
        address = state.address,
        container = state.id,
        borrowed = true,
        rod_aim = rod_aim,
        previous = state.selected,
        previous_index = state.index,
    }
end

-- A click can precede both the cable actor and character movement. An
-- unconfirmed shot (miss or cooldown) must still allow release to cancel.
local function update(state, left, active, later)
    if active == nil then
        if not state.unreadable then
            local ticket = {}
            state.unreadable = ticket
            later(500, function()
                ticket.expired = true
            end)
        end
        if not state.unreadable.expired then
            return true
        end
        state.cancelled = true
        return false
    end
    state.unreadable = nil
    if left and not state.left and not state.fired then
        local ticket = {}
        state.launch = ticket
        later(500, function()
            if state.launch == ticket then
                state.launch = nil
            end
        end)
    end
    state.left = left
    if active then
        state.fired, state.launch = true, nil
    end
    return active or left or state.launch ~= nil
end

function hold.new(adapter, port)
    local current
    local log, later = port.log, port.later
    local controller = {}

    function controller.active()
        return current ~= nil
    end

    function controller.cancel()
        if current then
            adapter.end_grapple_aim(current.aim, log)
            current = nil
        end
    end

    function controller.begin(ctx, press, trigger)
        if current or not press.allowed then
            return
        end
        local snapshot = adapter.tool_snapshot(ctx)
        local state, issue = hold.plan(snapshot, adapter.movement(ctx), press.gamepad)
        if not press.gamepad and (issue == "missing" or (state and state.ready)) then
            local preview = port.preview(ctx, snapshot)
            if not state then
                return preview
            end
        end
        if not state then
            return
        end
        if state.rod_aim and not adapter.stop_rod_aim(ctx, state.previous) then
            return
        end
        state.input = trigger
        local fire_key = press.gamepad and "Gamepad_RightTrigger" or "LeftMouseButton"
        log(
            "Grapple hold: input=%s right_mouse=%s %s=%s borrowed=%s",
            trigger,
            tostring(adapter.held(ctx.pc, "RightMouseButton")),
            fire_key,
            tostring(adapter.held(ctx.pc, fire_key)),
            tostring(state.borrowed == true)
        )
        press.used, state.press = true, press
        if state.borrowed then
            state.request = {
                id = state.id,
                address = state.address,
                container = state.container,
                previous = state.previous,
                previous_index = state.previous_index,
            }
            if not port.draw(ctx, state.request, function()
                state.ready = true
            end) then
                log("Grapple draw unavailable: input=%s", state.input)
                return
            end
        end
        current = state
        return true
    end

    function controller.override(press, role)
        if current and current.press == press then
            current.override = role
        end
    end

    function controller.keep(press)
        if current and current.press == press then
            current.keep = true
        end
    end

    function controller.can_restore(press)
        return current and current.press == press and current.borrowed and not current.fired
    end

    function controller.previous(press)
        if controller.can_restore(press) and not current.launch then
            press.restore = current.previous
        end
    end

    function controller.sample(input_pc, master_press)
        local state = current
        if not state then
            return
        end
        if state.cancelled and not state.aim then
            state.skip = (state.skip + 1) % 8
            if state.skip ~= 0 then
                return
            end
        end
        local released = (not state.press.gamepad and state.press ~= master_press)
            or not state.press.allowed
            or state.override
            or state.keep
            or state.press.restore
        if state.aim then
            local left, active = adapter.grapple_activity(state.aim, input_pc, state.press.gamepad)
            if update(state, left, active, later) then
                return
            end
            if not adapter.same_grapple(state.aim, input_pc) then
                state.override, state.cancelled = nil, true
            end
            released = released or state.fired or state.cancelled
            if not released then
                state.skip = (state.skip + 1) % 8
                if state.skip ~= 0 then
                    return
                end
            end
        end
        local ctx = adapter.get_context()
        local reason = port.blocked(ctx)
        if reason then
            adapter.end_grapple_aim(state.aim, log)
            if not state.cancelled then
                log("Grapple aim cancelled: input=%s reason=%s", state.input, reason)
            end
            state.aim, state.cancelled, state.skip, state.override = nil, true, 0, nil
            return
        end
        if not released and not state.cancelled and state.ready and adapter.movement(ctx).riding == false then
            if state.aim then
                return
            end
            local aim, issue = adapter.start_grapple_aim(ctx, state.id, state.press.gamepad or state.borrowed)
            if aim then
                state.aim, state.skip = aim, 0
                log(
                    "Grapple aim: input=%s requested=%s aiming=%s owned=%s module=%s",
                    state.input,
                    tostring(aim.requested),
                    tostring(aim.already_aiming),
                    tostring(aim.owned == true),
                    tostring(aim.module ~= nil)
                )
                return
            end
            log("Grapple aim unavailable: input=%s reason=%s", state.input, tostring(issue))
        end
        adapter.end_grapple_aim(state.aim, log)
        current = nil
        if state.keep and state.ready and not state.cancelled then
            return
        end
        if state.override and state.ready then
            if state.borrowed and state.override == "grapple" then
                return
            end
            if port.equip(state.override) then
                return
            end
        end
        if state.borrowed then
            port.restore(ctx, state.request)
        end
    end

    return controller
end

return hold
