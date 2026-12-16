local combat = {}

local function connect(root, cfg)
    local path = root .. "/Scripts/SmartUtilities/Combat.dll"
    local function export(name)
        return assert(package.loadlib(path, "su_" .. name))
    end
    local start, slot = export("start"), export("combat_slot")
    local exclude = export("exclude_bonuses")
    local block, allow = export("block_attacks"), export("allow_attacks")
    local peace, fight = export("force_peace"), export("allow_combat")
    assert(start(true), "unsupported Palworld build or native hook conflict")
    for _ = 1, cfg.base_party_size do slot() end
    if cfg.exclude_utility_bonuses then exclude() end
    local applied_attacks, applied_orders
    local function update()
        local attacks = cfg.block_utility_mount_attacks and block or allow
        local orders = cfg.force_utility_peaceful_order and peace or fight
        if attacks ~= applied_attacks then attacks() end
        if orders ~= applied_orders then orders() end
        applied_attacks, applied_orders = attacks, orders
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
