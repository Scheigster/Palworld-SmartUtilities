local resource = require("SmartUtilities.resource_target")
local selector = {}

local function alignment(from, to, yaw, pitch)
    local x, y = to.X - from.X, to.Y - from.Y
    local z = pitch and to.Z - from.Z or 0
    local length = math.sqrt(x * x + y * y + z * z)
    if length < 1 then
        return 1
    end
    local forward = x * math.cos(yaw) + y * math.sin(yaw)
    if pitch then
        forward = forward * math.cos(pitch) + z * math.sin(pitch)
    end
    return forward / length
end

function selector.score(item, player, yaw, camera, rotation, current)
    local distance = resource.distance(player, item.point)
    local facing = alignment(player, item.point, math.rad(yaw))
    local half_angle = distance <= 200 and 120 or distance <= 350 and 90 or 60
    if current then
        half_angle = half_angle + 15
    end
    if
        distance > (current and resource.retain_cm or resource.reach_cm)
        or facing + 1e-6 < math.cos(math.rad(half_angle))
    then
        return
    end
    local view = alignment(camera, item.point, math.rad(rotation.Yaw), math.rad(rotation.Pitch))
    local score = 0.55 * (1 - distance / resource.scan_cm)
        + 0.25 * math.max(0, facing)
        + 0.10 * math.max(0, view)
        + (current and 0.10 or 0)
    return score, distance
end

return selector
