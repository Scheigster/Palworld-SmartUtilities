local json = require("SmartUtility.json")
local store = {}

local function read(path)
    local file, _, code = io.open(path, "rb")
    if not file then
        if code ~= 2 then return nil end
        file, _, code = io.open(path .. ".bak", "rb")
        if not file then return code == 2 and {} or nil end
    end
    local ok, data = pcall(json.decode, file:read("*a"))
    file:close()
    if not ok or type(data) ~= "table" then return nil end
    for world, players in pairs(data) do
        if type(world) ~= "string" or type(players) ~= "table" then return nil end
        for uid, record in pairs(players) do
            if type(uid) ~= "string" or type(record) ~= "table" or type(record.slots) ~= "table"
                or not math.tointeger(record.base) or record.base < 1 then return nil end
            for key, id in pairs(record.slots) do
                if type(key) ~= "string" or type(id) ~= "string" then return nil end
            end
        end
    end
    return data
end

function store.load(path, world, player)
    if not world or not player then return nil end
    local data = read(path)
    if data then return (data[world] or {})[player] or { slots = {} } end
end

function store.save(path, world, player, base, slots, evacuated)
    if not world or not player then return false end
    local data = read(path)
    if not data then return false end
    data[world] = data[world] or {}
    data[world][player] = { base = base, slots = slots, evacuated = evacuated == true }
    local tmp, backup = path .. ".tmp", path .. ".bak"
    local file = io.open(tmp, "wb")
    if not file then return false end
    local wrote = file:write(json.encode(data))
    if not file:close() or not wrote then return false end
    -- Windows rename cannot replace a file. Recover the backup if interrupted between renames.
    local previous = io.open(path, "rb")
    if previous then
        previous:close()
        os.remove(backup)
        if not os.rename(path, backup) then return false end
    end
    if os.rename(tmp, path) then return true end
    os.rename(backup, path)
    return false
end

return store
