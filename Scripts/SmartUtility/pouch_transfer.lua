local spheres = require("SmartUtility.sphere_selector")
local transfer = {}
transfer.__index = transfer

local function positive(n)
    return math.type(n) == "integer" and n > 0 and n <= 0x7fffffff
end

function transfer.counts(view)
    if not view or not view.scope or not positive(view.bag_size) or view.bag_size > 1024 then return end
    local totals = {}
    local function scan(slots, size, restricted)
        if not slots or #slots ~= size then return false end
        for i = 1, size do
            local s = slots[i]
            if not s then return false end
            if s.count == 0 then
                if s.id ~= nil then return false end
            else
                if not s.id or not positive(s.count) then return false end
                local def = spheres.by_id[s.id]
                if restricted and (not def or def.tier ~= i) then return false end
                if def then
                    if not positive(s.limit) or s.count > s.limit then return false end
                    totals[s.id] = (totals[s.id] or 0) + s.count
                end
            end
        end
        return true
    end
    if scan(view.bag, view.bag_size, false) and scan(view.child, #spheres.list, true) then return totals end
end

local function destination(view, area, item, index)
    if area == "bag" then
        local expected = spheres.by_id[item.id].tier - 1
        if index == nil or index == expected then return "child", expected end
    elseif index ~= nil then
        return "bag", index
    else
        local empty
        for i, stack in ipairs(view.bag) do
            if stack.id == item.id and stack.count < stack.limit then return "bag", i - 1 end
            if not empty and stack.count == 0 then empty = i - 1 end
        end
        return "bag", empty
    end
end

local function endpoint(area, index, s)
    return { area = area, index = index, id = s.id, count = s.count, limit = s.limit, address = s.address,
        key = s.key, contents = s.contents }
end

local function unchanged(view, e, delta, id)
    local s = view[e.area][e.index + 1]
    local n = e.count + delta
    return s and s.restricted ~= false and s.address == e.address and s.count == n and s.id == (n > 0 and id or nil)
        and (delta ~= 0 or s.limit == e.limit)
end

function transfer.new(read)
    return setmetatable({ read = read }, transfer)
end

local function parent(s)
    if not s or not s.address then return false end
    if s.count == 0 then return not s.id and not s.key and not s.contents end
    return s.count == 1 and s.id == "SmartUtility_SpherePouch" and s.key and s.contents
end

-- A bag index is the source when equipping, or the exact drop target when unequipping.
function transfer:equip(area, index)
    if self.pending or self.uncertain or (area ~= "bag" and area ~= "equipment") then return end
    local ok, view = pcall(self.read)
    if not ok or not view or not view.owner or not parent(view.equipment) or not view.bag
        or not positive(view.bag_size) or #view.bag ~= view.bag_size then return end
    if area == "equipment" and index == nil then
        for i, s in ipairs(view.bag) do
            if s.count == 0 then index = i - 1 break end
        end
    end
    if math.type(index) ~= "integer" or index < 0 or index >= view.bag_size then return end
    local bag, eq = view.bag[index + 1], view.equipment
    if not parent(bag) or bag.address == eq.address or bag.key == eq.key then return end
    local from, to = endpoint("bag", index, bag), endpoint("equipment", 0, eq)
    if area == "equipment" then from, to = to, from end
    if not from.key then return end
    self.pending = { ticket = {}, owner = view.owner, from = from, to = to, swap = to.key ~= nil }
    return self.pending.ticket
end

local function placed(view, position, item)
    local actual
    if position.area == "bag" then actual = view.bag and view.bag[position.index + 1]
    else actual = view.equipment end
    return parent(actual) and actual.address == position.address and actual.count == item.count
        and actual.key == item.key and actual.contents == item.contents
end

local function commit_equipment(self, p, view, send)
    if not view or view.owner ~= p.owner or not send
        or not placed(view, p.from, p.from) or not placed(view, p.to, p.to) then return end
    self.uncertain = true
    pcall(send, p.from, p.to, 1, p.swap)
    local ok, after = pcall(self.read)
    if not ok or not after or after.owner ~= p.owner
        or not placed(after, p.from, p.to) or not placed(after, p.to, p.from) then
        return nil, "uncertain"
    end
    self.uncertain = false
    return 1
end

function transfer:prepare(area, index, amount, target)
    if self.pending or self.uncertain or (area ~= "bag" and area ~= "child")
        or math.type(index) ~= "integer" or not positive(amount)
        or (target ~= nil and math.type(target) ~= "integer") then return end
    local ok, view = pcall(self.read)
    local totals = ok and transfer.counts(view)
    if not totals then return end
    local source = view[area][index + 1]
    if not source or not spheres.by_id[source.id] or source.count < amount then return end
    local dest, slot = destination(view, area, source, target)
    local other = slot and view[dest][slot + 1]
    if not other or other.restricted == false or source.restricted == false
        or (other.id and other.id ~= source.id) then return end
    local n = math.min(amount, (other.limit or source.limit) - other.count)
    if n <= 0 then return end
    self.pending = {
        ticket = {}, scope = view.scope, total = totals[source.id], n = n,
        from = endpoint(area, index, source), to = endpoint(dest, slot, other),
    }
    return self.pending.ticket
end

function transfer:cancel(ticket)
    if self.pending and self.pending.ticket == ticket then
        self.pending = nil
        return true
    end
end

function transfer:commit(ticket)
    local p = self.pending
    if not p or p.ticket ~= ticket or self.uncertain then return end
    self.pending = nil
    local ok, view, send = pcall(self.read)
    if p.owner then return commit_equipment(self, p, ok and view, send) end
    local totals = ok and transfer.counts(view)
    local id = p.from.id
    if not totals or totals[id] ~= p.total or view.scope ~= p.scope or not send
        or not unchanged(view, p.from, 0, id) or not unchanged(view, p.to, 0, id) then return end
    -- A native callback can fail after moving the stack. Only fresh slot reads decide the outcome.
    self.uncertain = true
    pcall(send, p.from, p.to, p.n)
    ok, view = pcall(self.read)
    totals = ok and transfer.counts(view)
    if not totals or view.scope ~= p.scope or totals[id] ~= p.total
        or not unchanged(view, p.from, -p.n, id) or not unchanged(view, p.to, p.n, id) then
        return nil, "uncertain"
    end
    self.uncertain = false
    return p.n
end

return transfer
