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

return ue
