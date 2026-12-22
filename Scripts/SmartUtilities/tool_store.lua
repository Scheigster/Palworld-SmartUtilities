local journal = require("SLib.journal")
local store = {}

local function identity(id)
    return type(id) == "string" and id ~= ""
end

local function index(value, low, high)
    return math.type(value) == "integer" and value >= low and value <= high
end

local function validate(record)
    assert(record.version == 1 and identity(record.container) and type(record.slots) == "table"
        and record.legacy == nil, "Invalid tool journal")
    local seen = {}
    for key, id in pairs(record.slots) do
        assert(type(key) == "string" and key:match("^[6-9]$") and identity(id) and not seen[id], "Invalid tool slot")
        seen[id] = true
    end
    if record.withdrawn ~= nil then
        assert(type(record.withdrawn) == "table", "Invalid withdrawal history")
        for key, edit in pairs(record.withdrawn) do
            assert(type(key) == "string" and key:match("^[6-9]$") and not record.slots[key]
                and type(edit) == "table" and identity(edit.id) and not seen[edit.id]
                and identity(edit.bag) and index(edit.other, -1024, 5), "Invalid withdrawal")
            seen[edit.id] = true
        end
    end
    for _, key in ipairs({ "swap", "last_swap" }) do
        local loan = record[key]
        if loan ~= nil then
            assert(type(loan) == "table" and index(loan.home, 6, 9) and index(loan.index, 0, 5)
                and identity(loan.tool) and loan.tool == record.slots[tostring(loan.home)]
                and identity(loan.previous) and (loan.displaced == nil or identity(loan.displaced)), "Invalid tool loan")
        end
    end
    local previous = record.return_to
    if previous ~= nil then
        assert(type(previous) == "table" and index(previous.index, 0, 5)
            and (previous.id == nil or identity(previous.id)), "Invalid tool return slot")
    end
    local edit = record.edit
    if edit ~= nil then
        assert(type(edit) == "table" and index(edit.home, 6, 9) and index(edit.other, -1024, 5)
            and (edit.other >= 0 or identity(edit.bag)) and edit.before == record.slots[tostring(edit.home)]
            and edit.before ~= edit.after and (edit.after == nil or identity(edit.after)), "Invalid tool edit")
    end
    return true
end

local function load(root, ctx)
    assert(ctx.world and ctx.player, "Missing owner")
    local suffix = ctx.world .. "-" .. ctx.player .. ".json"
    local path = root .. "/tools-" .. suffix
    local legacy = root .. "/pickaxe-" .. suffix
    local mark, swap = journal.read(legacy), journal.read(legacy .. ".swap")
    local record = journal.load(path, validate)
    if mark or swap then
        assert(not record and mark and identity(mark.container) and identity(mark.pick), "Conflicting pickaxe markers")
        local old = { legacy = true, container = mark.container, slots = {}, pick = mark.pick }
        if swap then
            assert(swap.container == mark.container and swap.pick == mark.pick and type(swap.displaced) == "string")
            old.swap = { home = 6, index = swap.origin, tool = mark.pick,
                previous = swap.previous, displaced = swap.displaced }
        end
        return old, legacy
    end
    return record, path
end

function store.load(root, ctx)
    local ok, record, path = pcall(load, root, ctx)
    if not ok then return nil, nil, record end
    return record, path
end

function store.save(path, record)
    return journal.save(path, record, validate)
end

function store.clear(path)
    local ok, _, code = os.remove(path .. ".bak")
    if not ok and code ~= 2 then return false end
    return os.remove(path)
end

return store
