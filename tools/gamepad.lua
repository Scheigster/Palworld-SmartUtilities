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


return function()
    local weapon, stick = weapon_button(), require("SmartUtilities.gamepad").stick_button()
    return function(frame)
        local action = weapon(frame)
        local mount = stick(frame)
        return action or mount
    end
end
