local storage = {}
local function shared(root)
    return root .. "/../shared"
end

local function directory_exists(root)
    local handle, _, code = io.open(shared(root) .. "/", "rb")
    if handle then
        handle:close()
        return true
    end
    -- The Windows CRT reports EACCES when opening a directory as a file.
    return package.config:sub(1, 1) == "\\" and code == 13
end

local function exists(path)
    local file, _, code = io.open(path, "rb")
    if not file then
        if code == 2 then
            return false
        end
        return nil, code
    end
    file:close()
    return true
end

function storage.path(root, name)
    return shared(root) .. "/SmartUtilities_" .. name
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
    if new_ok or new_bak_ok then
        return new
    end

    -- A missing UE4SS directory is not an empty journal that we can rebuild.
    if not directory_exists(root) then
        return nil, "Check UE4SS Mods/shared before loading this world"
    end

    local old_ok, old_err = exists(old)
    local old_bak_ok, old_bak_err = exists(old .. ".bak")
    if old_ok == nil or old_bak_ok == nil then
        return nil, "Cannot inspect legacy journal: " .. tostring(old_err or old_bak_err)
    end
    if not old_ok and not old_bak_ok then
        return new
    end

    if old_ok then
        local moved, err = os.rename(old, new)
        if not moved then
            return nil, "Cannot migrate " .. name .. ": " .. tostring(err)
        end
    end
    if old_bak_ok then
        local moved, err = os.rename(old .. ".bak", new .. ".bak")
        if not moved then
            if old_ok then
                os.rename(new, old)
            end
            return nil, "Cannot migrate " .. name .. ".bak: " .. tostring(err)
        end
    end
    return new
end

return storage
