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
function hold.update(state, left, active, later)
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

return hold
