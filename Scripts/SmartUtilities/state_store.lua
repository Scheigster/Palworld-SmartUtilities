local journal = require("SLib.journal")
local roles = require("SmartUtilities.slot_definitions").by_key
local store = {}

local function validate(data)
    for world, players in pairs(data) do
        if type(world) ~= "string" or type(players) ~= "table" then
            return nil
        end
        for uid, record in pairs(players) do
            if
                type(uid) ~= "string"
                or type(record) ~= "table"
                or type(record.slots) ~= "table"
                or math.type(record.base) ~= "integer"
                or record.base < 1
            then
                return nil
            end
            local seen = {}
            for key, id in pairs(record.slots) do
                if not roles[key] or type(id) ~= "string" or id == "" or seen[id] then
                    return nil
                end
                seen[id] = true
            end
        end
    end
    return true
end

local function read(path)
    local ok, data = pcall(journal.load, path, validate)
    if ok then
        return data or {}, data == nil
    end
end

local function can_add_owner(path, data)
    if not next(data) then
        return false
    end
    for _, players in pairs(data) do
        if not next(players) then
            return false
        end
    end

    -- Saving rotates the primary over the backup. Never discard an owner found only there.
    local ok, backup = pcall(journal.read, path .. ".bak")
    if not ok then
        return false
    end
    if not backup then
        return true
    end
    if not validate(backup) then
        return false
    end
    for world, players in pairs(backup) do
        for player in pairs(players) do
            if not data[world] or not data[world][player] then
                return false
            end
        end
    end
    return true
end

function store.load_with_status(path, world, player)
    if not world or not player then
        return nil
    end
    local data, missing = read(path)
    if not data then
        return nil
    end
    local record = data[world] and data[world][player]
    if record then
        return record, false
    end
    return { slots = {} }, missing or can_add_owner(path, data)
end

function store.load(path, world, player)
    local record = store.load_with_status(path, world, player)
    return record
end

function store.save(path, world, player, base, slots)
    if not world or not player then
        return false
    end
    local data = read(path)
    if not data then
        return false
    end
    data[world] = data[world] or {}
    data[world][player] = { base = base, slots = slots }
    return journal.save(path, data, validate, true)
end

return store
