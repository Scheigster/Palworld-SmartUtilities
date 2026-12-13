local ue = {}

function ue.safe(fn)
    local ok, value = pcall(fn)
    if ok then return value end
    return nil
end

function ue.valid(obj)
    if not obj then return false end
    return ue.safe(function() return obj:IsValid() end) == true
end

function ue.address(obj)
    if not ue.valid(obj) then return nil end
    return ue.safe(function() return obj:GetAddress() end)
end

function ue.unwrap(param)
    if param == nil then return nil end
    local inner = ue.safe(function() return param:get() end)
    if inner ~= nil then return inner end
    return param
end

function ue.viewport(layout, pc)
    local size, dpi = layout:GetViewportSize(pc), layout:GetViewportScale(pc)
    if not dpi or dpi <= 0 then return end
    return size.X / dpi, size.Y / dpi
end

function ue.project(layout, pc, point, width, height)
    local pos = {}
    if not layout:ProjectWorldLocationToWidgetPosition(pc, point, pos, true) then return end
    pos = pos.ScreenPosition or pos
    if pos.X >= 0 and pos.Y >= 0 and pos.X <= width and pos.Y <= height then return pos end
end

return ue
