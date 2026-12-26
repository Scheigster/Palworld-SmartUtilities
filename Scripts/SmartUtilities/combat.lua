local combat = {}
local begin_chest, end_chest

local function export(root, name)
    return assert(package.loadlib(root .. "/Scripts/SmartUtilities/Combat.dll", "su_" .. name))
end

local function enable(root, name)
    local ok, ready = pcall(function()
        return export(root, name)(true)
    end)
    return ok and ready
end

function combat.enable_palette(root)
    return enable(root, "palette")
end

local function connect(root, cfg)
    assert(export(root, "start")(true), "native initialization failed")
    local slot = export(root, "combat_slot")
    for _ = 1, cfg.base_party_size do
        slot()
    end

    local missing, updates = {}, {}
    local function register(name, option, on, off, refresh)
        local ok, apply, clear, replay = pcall(function()
            local block = export(root, on)
            local allow = off and export(root, off)
            local sync = refresh and export(root, refresh)
            assert(enable(root, name))
            return block, allow, sync
        end)
        if not ok then
            missing[#missing + 1] = name
            return false
        end
        if not clear then
            if cfg[option] then
                apply()
            end
            return true
        end
        local previous
        updates[#updates + 1] = function()
            local action = cfg[option] and apply or clear
            if previous == action then
                return
            end
            action()
            if replay and previous then
                replay()
            end
            previous = action
        end
        return true
    end

    if not enable(root, "presets") then
        missing[#missing + 1] = "presets"
    end
    register("bonuses", "exclude_utility_bonuses", "exclude_bonuses")
    local attacks = register("attacks", "block_utility_mount_attacks", "block_attacks", "allow_attacks")
    register("orders", "force_utility_peaceful_order", "force_peace", "allow_combat")
    register("work", "block_utility_work", "block_work", "allow_work", "refresh_work")
    local function update()
        for _, apply in ipairs(updates) do
            apply()
        end
    end
    update()
    return update, #missing > 0 and table.concat(missing, ", ") or nil, attacks
end

function combat.assign_chest(holder, target)
    local armed = begin_chest and begin_chest(true)
    local ok, err = pcall(function()
        holder:TryFixAssignNearestWorkSelectedOtomo(target)
    end)
    if armed then
        end_chest()
    end
    if not ok then
        error(err, 0)
    end
end

function combat.open(root, cfg)
    local supported, begin, finish = pcall(function()
        return export(root, "begin_chest"), export(root, "end_chest")
    end)
    begin_chest, end_chest = supported and begin, finish
    local ok, update, missing, attacks = pcall(connect, root, cfg)
    if ok then
        return update, missing, attacks
    end
    return nil, tostring(update)
end

return combat
