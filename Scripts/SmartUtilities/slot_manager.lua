local slots = require("SmartUtilities.slot_definitions")
local classifier = require("SmartUtilities.pal_classifier")
local policy = require("SmartUtilities.unlock_policy")
local manager = {}

function manager.validate(key, pal, cfg, state, summon, moving_from)
    local role = slots.by_key[key]
    if state.arena and cfg.block_in_arena then return "arena" end
    if not role or not policy.unlocked(role, cfg.progression, state) then return "locked" end
    if not pal then return "empty" end
    if not pal.stable_id or pal.stable_id == "" then return "invalid" end
    if summon and pal.dead then return "ko" end
    if (summon and not role.mount) or not classifier.accepts(pal, key, cfg) then return "incompatible" end
    if role.mount and cfg.require_saddle and not classifier.saddled(pal, state.owned, cfg) then return "saddle" end
    local origin = summon and slots.index(key, cfg.base_party_size) or moving_from
    for _, other in ipairs(state.party or {}) do
        if other.stable_id == pal.stable_id and (origin == nil or other.slot_index ~= origin) then
            return "duplicate"
        end
    end
    if pal.expedition then return "expedition" end
    return nil
end

function manager.ambiguous_party(state)
    local seen = {}
    for _, pal in ipairs(state.party) do
        if seen[pal.stable_id] then return true end
        seen[pal.stable_id] = true
    end
    for _, pal in ipairs(state.box) do
        if seen[pal.stable_id] then return true end
    end
    return false
end

function manager.build_evacuation_plan(otomo_entries, palbox_occupied_set, palbox_capacity, base_party_size)
    local base = tonumber(base_party_size) or 5
    local cap = tonumber(palbox_capacity) or 0
    local occupied = palbox_occupied_set or {}

    local utility_entries = {}
    for _, entry in ipairs(otomo_entries or {}) do
        if entry and tonumber(entry.slot_index) and tonumber(entry.slot_index) >= base then
            utility_entries[#utility_entries + 1] = entry
        end
    end
    table.sort(utility_entries, function(a, b)
        return (tonumber(a.slot_index) or 0) < (tonumber(b.slot_index) or 0)
    end)

    local free_slots = {}
    for idx = 0, cap - 1 do
        if not occupied[idx] then
            free_slots[#free_slots + 1] = idx
            if #free_slots >= #utility_entries then
                break
            end
        end
    end

    local plan = {}
    local missing = 0
    for i, entry in ipairs(utility_entries) do
        local dest = free_slots[i]
        if dest ~= nil then
            plan[#plan + 1] = {
                from_otomo_slot = entry.slot_index,
                stable_id = entry.stable_id,
                to_palbox_slot = dest,
            }
        else
            missing = missing + 1
        end
    end

    return missing == 0 and plan or {}, missing
end

function manager.next_combat_slot(current_slot, direction, base_party_size)
    local base = math.max(1, math.floor(tonumber(base_party_size) or 5))
    local step = (tonumber(direction) or 1) >= 0 and 1 or -1
    local cur = math.floor(tonumber(current_slot) or 0)
    if cur < 0 or cur >= base then
        return step > 0 and 0 or (base - 1)
    end
    return (cur + step) % base
end

manager.srgb_to_linear = require("SLib.color").srgb_to_linear

function manager.find(entries, index)
    for _, pal in ipairs(entries) do
        if pal.slot_index == index then return pal end
    end
end

local function assignment_by_id(cfg, state, key, id, previous_id)
    local index = slots.index(key, cfg.base_party_size)
    local old = manager.find(state.party, index)
    if (old and old.stable_id) ~= previous_id then return nil, "failed" end
    local candidate
    for _, pal in ipairs(state.box) do
        if pal.stable_id == id then
            if candidate then return nil, "duplicate" end
            candidate = pal
        end
    end
    if not candidate then return nil, "failed" end
    local reason = manager.validate(key, candidate, cfg, state, false)
    if reason then return nil, reason end
    return { party = index, box = candidate.slot_index, incoming = candidate.stable_id, outgoing = previous_id }
end

function manager.assignment(cfg, state, key, chosen, previous_id)
    return assignment_by_id(cfg, state, key, chosen.stable_id, previous_id)
end

-- A drag pins the physical cell. The picker can follow an InstanceId across a sort.
function manager.drop(cfg, state, key, cell, previous_id)
    local index = math.tointeger(cell.slot_index)
    if not index or index < 0 then return end
    local party = slots.index(key, cfg.base_party_size)
    local old = manager.find(state.party, party)
    if cell.worker_container_id then
        if (old and old.stable_id) ~= previous_id then return end
        if cell.stable_id then
            if manager.validate(key, cell, cfg, state, false) then return end
            for _, pal in ipairs(state.box) do
                if pal.stable_id == cell.stable_id then return end
            end
        elseif not old then return end
        return { party = party, worker = index,
            worker_container_id = cell.worker_container_id, slot_address = cell.slot_address,
            incoming = cell.stable_id, outgoing = previous_id }
    end
    if index >= state.capacity then return end
    if cell.stable_id then
        local step = manager.assignment(cfg, state, key, cell, previous_id)
        if step and step.box == index then return step end
        return
    end
    if old and old.stable_id == previous_id and not state.occupied[index] then
        return { party = party, outgoing = previous_id, box = index }
    end
end

function manager.reorder(cfg, state, key, source, previous_id)
    local base, from = cfg.base_party_size, source.slot_index
    local role = slots.list[from - base + 1]
    if from < 0 or (from >= base and not role) or (role and role.key == key) then return end
    local index = slots.index(key, base)
    local incoming, old = manager.find(state.party, from), manager.find(state.party, index)
    if (incoming and incoming.stable_id) ~= source.stable_id or (old and old.stable_id) ~= previous_id then return end
    if not incoming and (role or not old) then return end
    if incoming and manager.validate(key, incoming, cfg, state, false, from) then return end
    if role and old and manager.validate(role.key, old, cfg, state, false, index) then return end
    return { party = index, other_party = from, incoming = source.stable_id, outgoing = previous_id }
end

function manager.assignments(cfg, party)
    local result = {}
    for _, pal in ipairs(party) do
        local role = slots.list[pal.slot_index - cfg.base_party_size + 1]
        if role then result[role.key] = pal.stable_id end
    end
    return result
end

function manager.recovery_needed(cfg, state, saved, log)
    for _, pal in ipairs(state.party) do
        if pal.slot_index >= cfg.base_party_size then
            local role = slots.list[pal.slot_index - cfg.base_party_size + 1]
            -- Gear gates assignment and summoning, not recognition of an existing occupant.
            local reason
            if not role then reason = "unknown slot"
            elseif saved[role.key] ~= pal.stable_id then reason = "identity mismatch"
            elseif not policy.unlocked(role, cfg.progression, state) then reason = "locked"
            elseif not classifier.accepts(pal, role.key, cfg) then reason = "incompatible species" end
            if reason then
                if log then log("Recovery: index=%d role=%s reason=%s", pal.slot_index, role and role.key or "?", reason) end
                return true
            end
        end
    end
    return false
end

function manager.restore(cfg, state, saved)
    if manager.ambiguous_party(state) then return {}, "duplicate" end
    local plan, used = {}, {}
    for _, role in ipairs(slots.list) do
        local id = saved[role.key]
        if id and not used[id] then
            local step, reason = assignment_by_id(cfg, state, role.key, id)
            if reason == "duplicate" then return {}, reason end
            if step then
                plan[#plan + 1] = step
                used[id] = true
            end
        end
    end
    return plan
end

function manager.smart(movement, double, base)
    if movement.riding or slots.mount_at(movement.spawned, base) then return "recall" end
    if double then return "flying_mount" end
    if movement.swimming then return "water_mount" end
    return "ground_mount"
end

function manager.layout_conflict(base, combat, size, record)
    if combat and combat > 0 and combat ~= base then return true end
    if size > base + #slots.list then return true end
    return record ~= nil and record.base ~= nil and record.base ~= base
        and not record.evacuated and next(record.slots) ~= nil
end
return manager
