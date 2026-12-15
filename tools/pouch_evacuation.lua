local spheres = require("SmartUtility.sphere_selector")
local transfer = require("SmartUtility.pouch_transfer")
local evacuation = {}

-- A saved audit supplies identities and totals only. Every endpoint comes from the current session.
function evacuation.plan(view, saved)
    assert(view.owner and view.world == saved.world and view.common == saved.common)
    assert(view.bag_size == #view.bag and view.bag_size > 0 and view.bag_size <= 1024)
    local moves, seen, totals, bag = {}, {}, {}, {}
    for i = 1, view.bag_size do
        local s = assert(view.bag[i])
        assert(s.count > 0 and s.id or s.count == 0 and not s.id and not s.key)
        assert((s.id == "SmartUtility_SpherePouch") == (s.key ~= nil))
        bag[i] = { id = s.id, count = s.count, limit = s.limit, key = s.key }
        if spheres.by_id[s.id] then
            assert(s.count > 0 and s.count <= s.limit)
            totals[s.id] = (totals[s.id] or 0) + s.count
        end
    end
    local function empty()
        for i, s in ipairs(bag) do if s.count == 0 then return i end end
        error("No room to evacuate all pouches")
    end
    local function withdraw(index, pile)
        assert(pile.id == spheres.list[index].id and pile.restricted and pile.count <= pile.limit)
        local left = pile.count
        local function fill(i)
            local s = bag[i]
            local n = math.min(left, (s.limit or pile.limit) - s.count)
            assert(n > 0)
            moves[#moves + 1] = { area = "child", index = index - 1, amount = n, target = i - 1 }
            s.id, s.limit, s.count = pile.id, s.limit or pile.limit, s.count + n
            left = left - n
        end
        for i, s in ipairs(bag) do
            if left > 0 and s.id == pile.id and s.count < s.limit then fill(i) end
        end
        if left > 0 then fill(empty()) end
        assert(left == 0)
        totals[pile.id] = (totals[pile.id] or 0) + pile.count
    end
    local function visit(parent, position)
        assert(parent.count == 1 and parent.id == "SmartUtility_SpherePouch")
        local id = parent.key:sub(33)
        assert(parent.key:sub(1, 32) == string.rep("0", 32) and saved.children[id] and not seen[id])
        seen[id] = true
        local first = #moves + 1
        for i = 1, #spheres.list do
            local pile = assert(parent.piles[i])
            if pile.count > 0 then withdraw(i, pile)
            else assert(pile.count == 0 and not pile.id) end
        end
        for i = first, #moves do moves[i].key = parent.key end
        if position and #moves >= first then
            table.insert(moves, first, { area = "bag", index = position - 1, key = parent.key })
            if not view.equipment.key then
                moves[#moves + 1] = { area = "equipment", index = position - 1, key = parent.key }
            end
        end
    end
    if view.equipment.key then visit(view.equipment) else assert(view.equipment.count == 0) end
    for i, s in ipairs(view.bag) do if s.key then visit(s, i) end end
    if view.equipment.key then moves[#moves + 1] = { area = "equipment", index = empty() - 1 } end
    assert(next(seen))
    for id in pairs(saved.children) do assert(seen[id]) end
    for id, n in pairs(totals) do assert(saved.totals[id] == n) end
    for id, n in pairs(saved.totals) do assert(totals[id] == n) end
    return moves
end

function evacuation.drain(read, saved)
    local initial = read()
    local moves = evacuation.plan(initial, saved)
    local gate = transfer.new(function()
        local view, send = read()
        assert(view.owner == initial.owner)
        return view, send
    end)
    for _, step in ipairs(moves) do
        local ticket
        if step.area == "child" then
            ticket = gate:prepare(step.area, step.index, step.amount, step.target)
        else
            ticket = gate:equip(step.area, step.index)
        end
        local pending = assert(ticket and gate.pending)
        if step.area == "child" then
            assert(gate.read().equipment.key == step.key and pending.n == step.amount)
        else
            assert(not step.key or pending.from.key == step.key)
        end
        assert(gate:commit(ticket) == (step.amount or 1), "Stop and re-audit before continuing")
    end
    assert(#evacuation.plan(gate.read(), saved) == 0)
    return #moves
end

return evacuation
