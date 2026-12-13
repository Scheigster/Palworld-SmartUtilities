local json = require("SmartUtility.json")
local store = {}

local function read(path)
    local file, err, code = io.open(path, "rb")
    if not file then
        if code == 2 then return end
        error(err)
    end
    local data = file:read("*a")
    file:close()
    local value = json.decode(data)
    assert(type(value) == "table" and type(value.container) == "string", "Invalid tool journal")
    return value
end

local function load(root, ctx)
    assert(ctx.world and ctx.player, "Missing owner")
    local suffix = ctx.world .. "-" .. ctx.player .. ".json"
    local path = root .. "/tools-" .. suffix
    local legacy = root .. "/pickaxe-" .. suffix
    local mark, swap = read(legacy), read(legacy .. ".swap")
    local record = read(path)
    if not record and read(path .. ".bak") then
        assert(os.rename(path .. ".bak", path))
        record = read(path)
    end
    if mark or swap then
        assert(not record and mark and type(mark.pick) == "string", "Conflicting pickaxe markers")
        local old = { legacy = true, container = mark.container, slots = {}, pick = mark.pick }
        if swap then
            assert(swap.container == mark.container and swap.pick == mark.pick and type(swap.displaced) == "string")
            old.swap = { home = 6, index = swap.origin, tool = mark.pick,
                previous = swap.previous, displaced = swap.displaced }
        end
        return old, legacy
    end
    if record then assert(record.version == 1 and type(record.slots) == "table", "Invalid tool journal") end
    return record, path
end

function store.load(root, ctx)
    local ok, record, path = pcall(load, root, ctx)
    if not ok then return nil, nil, record end
    return record, path
end

function store.save(path, record)
    local tmp, backup = path .. ".tmp", path .. ".bak"
    local file = io.open(tmp, "wb")
    if not file then return false end
    local wrote = file:write(json.encode(record))
    if not file:close() or not wrote then return false end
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
    if previous then os.remove(backup) end
    return true
end

function store.clear(path)
    local ok, _, code = os.remove(path .. ".bak")
    if not ok and code ~= 2 then return false end
    return os.remove(path)
end

return store
