local journal = require("SLib.journal")
local roles = require("SmartUtilities.slot_definitions").by_key
local store = {}

local function validate(data)
    for world, players in pairs(data) do
        if type(world) ~= "string" or type(players) ~= "table" then return nil end
        for uid, record in pairs(players) do
            if type(uid) ~= "string" or type(record) ~= "table" or type(record.slots) ~= "table"
                or math.type(record.base) ~= "integer" or record.base < 1 then return nil end
            local seen = {}
            for key, id in pairs(record.slots) do
                if not roles[key] or type(id) ~= "string" or id == "" or seen[id] then return nil end
                seen[id] = true
            end
        end
    end
    return true
end

local function read(path)
    local ok, data = pcall(journal.load, path, validate)
    if ok then return data or {}, data == nil end
end

function store.load_with_status(path, world, player)
    if not world or not player then return nil end
    local data, missing = read(path)
    if data then return (data[world] or {})[player] or { slots = {} }, missing end
end

function store.load(path, world, player)
    local record = store.load_with_status(path, world, player)
    return record
end

function store.save(path, world, player, base, slots)
    if not world or not player then return false end
    local data = read(path)
    if not data then return false end
    data[world] = data[world] or {}
    data[world][player] = { base = base, slots = slots }
    return journal.save(path, data, validate, true)
end

return store
