local json = require("SmartUtilities.json")
local journal = {}

function journal.read(path)
    local file, err, code = io.open(path, "rb")
    if not file then
        if code == 2 then return nil end
        error(err)
    end
    local data, issue = file:read(1024 * 1024 + 1)
    file:close()
    assert(data and #data <= 1024 * 1024, issue or "Empty or oversized journal")
    local value = json.decode(data)
    assert(type(value) == "table", "Invalid journal")
    return value
end

function journal.write(path, record, keep_backup)
    local ok, data = pcall(json.encode, record)
    if not ok or #data > 1024 * 1024 then return false end
    local tmp, backup = path .. ".tmp", path .. ".bak"
    local file = io.open(tmp, "wb")
    if not file then return false end
    local wrote = file:write(data)
    if not file:close() or not wrote then return false end
    -- Windows rename cannot replace a file. Preserve the old copy across both renames.
    local previous, _, code = io.open(path, "rb")
    if previous then
        previous:close()
        os.remove(backup)
        if not os.rename(path, backup) then return false end
    elseif code ~= 2 then return false end
    if not os.rename(tmp, path) then
        if previous then os.rename(backup, path) end
        return false
    end
    if previous and not keep_backup then os.remove(backup) end
    return true
end

return journal
