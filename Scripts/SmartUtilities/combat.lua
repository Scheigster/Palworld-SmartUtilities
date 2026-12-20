local combat = {}

local function load_export(root, name)
    return package.loadlib(root .. "/Scripts/SmartUtilities/Combat.dll", "su_" .. name)
end

function combat.enable_palette(root)
    local start = load_export(root, "palette")
    return start and start(true)
end

local function connect(root, cfg)
    local function export(name)
        return assert(load_export(root, name))
    end
    local start, slot = export("start"), export("combat_slot")
    local exclude = export("exclude_bonuses")
    local block, allow = export("block_attacks"), export("allow_attacks")
    local peace, fight = export("force_peace"), export("allow_combat")
    local block_work, allow_work = export("block_work"), export("allow_work")
    local refresh_work = export("refresh_work")
    assert(start(true), "unsupported Palworld build or native hook conflict")
    for _ = 1, cfg.base_party_size do slot() end
    if cfg.exclude_utility_bonuses then exclude() end
    local applied_attacks, applied_orders, applied_work
    local function update()
        local attacks = cfg.block_utility_mount_attacks and block or allow
        local orders = cfg.force_utility_peaceful_order and peace or fight
        local work = cfg.block_utility_work and block_work or allow_work
        if attacks ~= applied_attacks then attacks() end
        if orders ~= applied_orders then orders() end
        if work ~= applied_work then
            work()
            if applied_work then refresh_work() end
        end
        applied_attacks, applied_orders, applied_work = attacks, orders, work
    end
    update()
    return update
end

function combat.open(root, cfg)
    local ok, update = pcall(connect, root, cfg)
    if ok then return update end
    return nil, tostring(update)
end

return combat
