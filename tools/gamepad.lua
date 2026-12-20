-- Diagnostic only. Return intentions without summoning Pals or changing equipment.
local function weapon_button()
    local state = "idle"
    return function(frame)
        local chord = frame.lb or frame.rb or frame.lt
        local conflict = frame.blocked or frame.wheel or frame.rb or (frame.lt and frame.lb)
        if not frame.y and not chord then
            local previous = state
            state = "idle"
            if previous == "ignored" then return end
            if previous == "idle" then
                if frame.tap then return "missed" end
                return
            end
            if previous == "used" or conflict then return "release" end
            return previous == "mount" and "mount" or "tool"
        end
        if state == "idle" then
            if conflict or chord then state = "ignored" return end
            state = "armed"
            return "reserve"
        end
        if state == "used" or state == "ignored" then return end
        if conflict or (state == "armed" and not frame.y) or (state == "mount" and frame.lt) then
            state = "used"
            return "cancel"
        end
        if frame.lt then
            state = "used"
            return "grapple"
        end
        if frame.lb then
            state = "mount"
            if frame.lb_ms >= 350 then
                state = "used"
                return "air"
            end
        end
    end
end

local function stick_button()
    local started, deadline, double, mode, last_tap
    local ignored = true
    return function(frame)
        local now = frame.ms
        local quick = frame.ls_tap and not last_tap
        last_tap = frame.ls_tap
        if frame.blocked or frame.wheel or frame.y or frame.lb or frame.rb or frame.lt
            or type(frame.dash_hold) ~= "boolean" or frame.dash_hold ~= mode then
            started, deadline, double, mode = nil, nil, nil, frame.dash_hold
            ignored = true
        end
        if ignored then
            ignored = frame.ls
            return
        end
        if deadline and now > deadline then
            deadline = nil
            if mode then
                if frame.ls then started, double = now, false
                elseif quick then deadline = now + 300 end
                return "mount"
            end
        end
        if frame.ls then
            if not started then
                started, double, deadline = now, deadline ~= nil, nil
            elseif not mode and now - started >= 350 then
                ignored, started = true, nil
                return "mount"
            end
        elseif started or quick then
            local elapsed = started and now - started or 0
            local second = started and double or deadline ~= nil
            started = nil
            if elapsed <= 180 then
                if second then deadline = nil return "air" end
                deadline = now + 300
            end
        end
    end
end

return function()
    local weapon, stick = weapon_button(), stick_button()
    return function(frame)
        local action = weapon(frame)
        local mount = stick(frame)
        return action or mount
    end
end
