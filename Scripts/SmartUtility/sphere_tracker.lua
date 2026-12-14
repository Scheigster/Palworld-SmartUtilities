local tracker = {}
tracker.__index = tracker

tracker.grace_s = 0.25
tracker.suppress_s = 4.0

function tracker.new()
    return setmetatable({}, tracker)
end

function tracker:reset()
    self.current = nil
    self.suppressed_id = nil
    self.suppressed_until = nil
end

function tracker:suppress(target_id, now, duration)
    if not target_id then return end
    self.suppressed_id = target_id
    self.suppressed_until = (now or 0) + (duration or tracker.suppress_s)
end

function tracker:is_suppressed(target_id, now)
    if not target_id or self.suppressed_id ~= target_id or not self.suppressed_until then
        return false
    end
    if (now or 0) >= self.suppressed_until then
        self.suppressed_id, self.suppressed_until = nil, nil
        return false
    end
    return true
end

function tracker:update(now, hit)
    now = now or 0
    if hit and hit.id then
        local same = self.current and self.current.id == hit.id
        local entry = {}
        for k, v in pairs(hit) do entry[k] = v end
        entry.since = same and self.current.since or now
        entry.seen = now
        if self.suppressed_id and self.suppressed_id ~= hit.id then
            self.suppressed_id, self.suppressed_until = nil, nil
        end
        self.current = entry
        return self.current
    end
    if self.current and now - (self.current.seen or 0) <= tracker.grace_s then
        return self.current
    end
    self.current = nil
    return nil
end

return tracker
