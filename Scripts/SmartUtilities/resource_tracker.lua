local selector = require("SmartUtilities.resource_selector")
local resource = require("SmartUtilities.resource_target")
local tracker = {}
tracker.__index = tracker

function tracker.new()
    return setmetatable({}, tracker)
end

function tracker:reset()
    self.current, self.challenger = nil, nil
end

function tracker:update(now, player, yaw, camera, rotation, items, invalid)
    local old = self.current
    local best, current, observed
    for _, item in ipairs(items) do
        if old and old.id == item.id then observed = true end
        local same = resource.same(old, item)
        local score, distance = selector.score(item, player, yaw, camera, rotation, same)
        if score then
            local candidate = { id = item.id, key = item.key, role = item.role, point = item.point, kind = item.kind,
                distance = distance, score = score, since = same and old.since or now,
                seen = now, actionable = distance <= resource.reach_cm }
            if same then
                current = candidate
            elseif not best or score > best.score or (score == best.score and tostring(item.id) < tostring(best.id)) then
                best = candidate
            end
        end
    end
    if old and not observed and not (invalid and invalid[old.id]) and now - old.seen <= 0.4 then
        local score, distance = selector.score(old, player, yaw, camera, rotation, true)
        if score then
            old.score, old.distance, old.actionable = score, distance, false
            current = old
        end
    end
    if current and best and (current.distance > resource.reach_cm or best.score > current.score * 1.25) then
        if not resource.same(self.challenger, best) then self.challenger, self.started = best, now end
        if now - self.started >= 0.2 then current, self.challenger = nil, nil end
    else
        self.challenger = nil
    end
    self.current = current or best
    return self.current
end

return tracker
