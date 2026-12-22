local selector = require("SmartUtilities.resource_selector")
local resource = require("SmartUtilities.resource_target")
local targets = require("SLib.targets")
local tracker = {}

local policy = {
    same = resource.same,
    grace = 0.4,
    delay = 0.2,
    challenge = function(current, best)
        return current.distance > resource.reach_cm or best.score > current.score * 1.25
    end,
}

function tracker:update(now, player, yaw, camera, rotation, items, invalid)
    return self:select(now, items, invalid, function(item, same)
        local score, distance = selector.score(item, player, yaw, camera, rotation, same)
        if score then
            return {
                id = item.id,
                key = item.key,
                role = item.role,
                point = item.point,
                kind = item.kind,
                distance = distance,
                score = score,
                actionable = distance <= resource.reach_cm,
            }
        end
    end)
end

function tracker.new()
    local instance = targets.new(policy)
    instance.update = tracker.update
    return instance
end

return tracker
