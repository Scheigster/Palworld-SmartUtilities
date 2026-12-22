local slots = {
    list = {
        { key = "grapple", home = 6, icon = "GrapplingGun" },
        { key = "pickaxe", home = 7, icon = "Pickaxe_Tier_03" },
        { key = "axe", home = 8, icon = "Axe_Tier_03" },
        { key = "rod", home = 9, icon = "FishingRod_2" },
    },
    by_key = {},
}
for _, role in ipairs(slots.list) do slots.by_key[role.key] = role end

function slots.kind(name)
    local id = name:lower()
    if id:find("test") or id:find("recipe") or id:find("blueprint") or id:find("schematic") then return end
    if id == "laserminingtool" then return "multicutter" end
    if id:match("^grapplinggun%d*$") or id:match("^grapplinggun_%d+$") then return "grapple" end
    if id:match("^pickaxe_[%w_]+$") then return "pickaxe" end
    if id:match("^axe_[%w_]+$") then return "axe" end
    if id:match("^fishingrod_[%d_]+$") then return "rod" end
end

function slots.is_tool(name)
    return slots.kind(name) ~= nil
end

function slots.covers(name, capability)
    local kind = slots.kind(name)
    return kind ~= nil and (kind == capability
        or (kind == "multicutter" and (capability == "pickaxe" or capability == "axe")))
end

function slots.accepts(key, name)
    return slots.by_key[key] ~= nil and slots.covers(name, key)
end

local cutting_roles = { slots.by_key.pickaxe, slots.by_key.axe }

local function stored_multicutter(state, borrowed_home)
    for _, role in ipairs(cutting_roles) do
        local item = state.items[role.home]
        if role.home ~= borrowed_home and item and item.id and slots.kind(item.name) == "multicutter" then
            return role
        end
    end
end

function slots.quick_target(state, name)
    local kind = slots.kind(name)
    if kind ~= "multicutter" then return slots.by_key[kind] end
    local existing = stored_multicutter(state)
    if existing then return existing end
    for _, role in ipairs(cutting_roles) do
        local item = state.items[role.home]
        if not item then return end
        if not item.id then return role end
    end
    return slots.by_key.pickaxe
end

function slots.resolve_context(state, capability, borrowed_home)
    local role = slots.by_key[capability]
    if not role or state.size ~= 10 then return end
    if capability == "pickaxe" or capability == "axe" then
        local cutter = stored_multicutter(state, borrowed_home)
        if cutter then return { role = cutter, kind = "multicutter" } end
    end
    local item = state.items[role.home]
    if role.home ~= borrowed_home and item and item.id and slots.kind(item.name) == capability then
        return { role = role, kind = capability }
    end
end

function slots.activity_blocked(s, action, allow_rod_aim)
    if s.riding and action ~= "tool_auto_stow" and action ~= "tool_rod" then return "tool_riding" end
    if s.grappling then return "tool_grappling" end
    if s.fishing and not (allow_rod_aim and s.rod_aim) then return "tool_fishing" end
end

function slots.unarmed(s)
    if s.selected or s.held or s.hand_actor ~= "none" then return false end
    return s.index == -1 or (s.index >= 0 and s.index < s.unlocked and s.items[s.index] and not s.items[s.index].id)
end

local function idle_hand(s)
    return s.size == 10 and s.riding == false and s.fishing == false and s.grappling == false
end

function slots.server_hand(s, now)
    if not idle_hand(s) or s.index < 0 or s.index >= s.unlocked or s.index >= 6
        or not s.held or s.held ~= s.selected or s.items[s.index].id ~= s.held
        or s.items[s.index].stack then return end
    local empty = 0
    for i = 6, 9 do
        if not s.items[i].id then empty = empty | (1 << i) end
    end
    return {loadout=s.id, index=s.index, item=s.held, empty=empty, time=now}
end

-- A reconnect may retain the selector index of a tool absent from the save.
function slots.restore_index(s, hand, now)
    if not idle_hand(s) or s.index < 6 or s.index > 9 or s.items[s.index].id or s.selected or s.held
        or (s.hand_actor ~= "none" and not tostring(s.hand_actor):match("^BP_ThrowWeapon_Dummy_C "))
        or type(hand) ~= "table" or hand.loadout ~= s.id or math.type(hand.time) ~= "integer"
        or hand.time > now or hand.time < now - 1 or math.type(hand.empty) ~= "integer"
        or hand.empty & (1 << s.index) == 0 or math.type(hand.index) ~= "integer"
        or hand.index < 0 or hand.index >= s.unlocked or hand.index >= 6
        or not hand.item or s.items[hand.index].id ~= hand.item or s.items[hand.index].stack then return end
    return hand.index
end

function slots.blocked(s, action, allow_rod_aim)
    local reason = slots.activity_blocked(s, action, allow_rod_aim)
    if reason then return reason end
    if s.direct and slots.unarmed(s) then return end
    local editing = action == "tool_edit"
    if editing and s.index == -1 and not s.selected then return end
    local role = s.direct and slots.list[s.index - 5]
    local direct = role and s.items[s.index] and slots.accepts(role.key, s.items[s.index].name)
    if s.index < 0 or (s.index >= s.unlocked and not direct) or not s.items[s.index] or (not editing and not s.selected)
        or (s.selected and s.items[s.index].id ~= s.selected) then
        return "tool_no_selection"
    end
    local current = slots.kind(s.items[s.index].name)
    if current == "grapple" and s.grappling == nil then return "tool_grapple_unknown" end
    if current == "rod" and s.fishing == nil then return "tool_rod" end
end

function slots.can_edit(state, request, enabled)
    local home, other = request.home, request.other
    if not state or state.size ~= 10 or state.id ~= request.loadout or not state.bag_id
        or state.bag_id ~= request.bag or not state.bag_size or state.riding ~= false
        or math.type(home) ~= "integer" or math.type(other) ~= "integer"
        or other < -state.bag_size or other >= state.unlocked or other >= 6
        or home == state.index or other == state.index or slots.blocked(state, "tool_edit") then return false end
    local role = slots.list[home - 5]
    local stored, ordinary = state.items[home], state.items[other]
    if not role or not stored or not ordinary or stored.id ~= request.outgoing
        or ordinary.id ~= request.incoming or stored.stack or ordinary.stack then return false end
    local function active(id)
        return id and (id == state.held or id == state.selected)
    end
    if active(stored.id) or active(ordinary.id) then return false end
    if ordinary.id then
        return enabled == true and not stored.occupied and slots.accepts(role.key, ordinary.name)
    end
    return stored.id ~= nil and slots.is_free(state, other)
end

function slots.can_restore(state, request)
    return request.incoming ~= nil and request.outgoing == nil and math.type(request.other) == "integer"
        and request.other < 0 and slots.can_edit(state, request, true)
end

function slots.find_home(state, id)
    if not id then return end
    for _, role in ipairs(slots.list) do
        local item = state.items[role.home]
        if item and item.id == id and slots.accepts(role.key, item.name) then return role end
    end
end

function slots.native(s, id)
    if not id then return end
    for i = 0, s.unlocked - 1 do
        if s.items[i].id == id then return i end
    end
end

function slots.borrow(s)
    for i = 0, s.unlocked - 1 do
        if i ~= s.index and not s.items[i].id then return i end
    end
    for i = s.unlocked - 1, 0, -1 do
        if i ~= s.index and not s.items[i].stack then return i end
    end
end

function slots.is_free(s, index)
    local item = s.items[index]
    if not item then return false end
    if index < 0 then return item.empty == true end
    return index < s.unlocked and index ~= s.index and not item.id
end

function slots.free(s)
    local free = {}
    for i = 1, s.bag_size or 0 do
        if slots.is_free(s, -i) then free[#free + 1] = -i end
    end
    for i = 0, s.unlocked - 1 do
        if slots.is_free(s, i) then free[#free + 1] = i end
    end
    return free
end

function slots.reserved(swap, home, source, id)
    return swap and (home == swap.home or source == swap.index or id == swap.previous)
end

function slots.pair(s, swap)
    if type(swap) ~= "table" then return end
    local i, home = swap.index, swap.home
    if math.type(i) ~= "integer" or i < 0 or i >= s.unlocked or i >= 6 or not s.items[i]
        or math.type(home) ~= "integer" or not slots.list[home - 5] or not s.items[home]
        or type(swap.tool) ~= "string" or type(swap.previous) ~= "string" then return end
    local a, b = s.items[i].id, s.items[home].id
    if a == swap.tool and b == swap.displaced then return "out" end
    if b == swap.tool and a == swap.displaced then return "home" end
    if b == swap.tool and a and swap.displaced == nil then return "reused" end
    if not a and not b and swap.displaced == nil then return "vacant" end
end

return slots
