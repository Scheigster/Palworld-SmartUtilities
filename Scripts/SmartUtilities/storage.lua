local storage = {}

local function exists(path)
    local file, _, code = io.open(path, "rb")
    if not file then
        if code == 2 then return false end
        return nil, code
    end
    file:close()
    return true
end

function storage.path(root, name)
    return root .. "/../shared/SmartUtilities_" .. name
end

-- Move a legacy file (and its .bak) from root/name to Mods/shared/SmartUtilities_name
-- only when neither target file exists. Never overwrite the target or delete unreadable files.
function storage.migrate(root, name)
    local old = root .. "/" .. name
    local new = storage.path(root, name)
    local new_ok, new_err = exists(new)
    local new_bak_ok, new_bak_err = exists(new .. ".bak")
    if new_ok == nil or new_bak_ok == nil then
        return nil, "Cannot inspect target journal: " .. tostring(new_err or new_bak_err)
    end
    if new_ok or new_bak_ok then return new end

    local old_ok, old_err = exists(old)
    local old_bak_ok, old_bak_err = exists(old .. ".bak")
    if old_ok == nil or old_bak_ok == nil then
        return nil, "Cannot inspect legacy journal: " .. tostring(old_err or old_bak_err)
    end
    if not old_ok and not old_bak_ok then return new end

    if old_ok then
        local moved, err = os.rename(old, new)
        if not moved then return nil, "Cannot migrate " .. name .. ": " .. tostring(err) end
    end
    if old_bak_ok then
        local moved, err = os.rename(old .. ".bak", new .. ".bak")
        if not moved then
            if old_ok then os.rename(new, old) end
            return nil, "Cannot migrate " .. name .. ".bak: " .. tostring(err)
        end
    end
    return new
end

return storage
