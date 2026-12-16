local journal = require("SmartUtilities.journal")
local roles = require("SmartUtilities.slot_definitions").by_key
local store = {}

local function read(path)
    local ok, data = pcall(function() return journal.read(path) or journal.read(path .. ".bak") or {} end)
    if not ok then return nil end
    for world, players in pairs(data) do
        if type(world) ~= "string" or type(players) ~= "table" then return nil end
        for uid, record in pairs(players) do
            if type(uid) ~= "string" or type(record) ~= "table" or type(record.slots) ~= "table"
                or math.type(record.base) ~= "integer" or record.base < 1
                or (record.evacuated ~= nil and type(record.evacuated) ~= "boolean") then return nil end
            local seen = {}
            for key, id in pairs(record.slots) do
                if not roles[key] or type(id) ~= "string" or id == "" or seen[id] then return nil end
                seen[id] = true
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
    return journal.write(path, data, true)
end

return store
