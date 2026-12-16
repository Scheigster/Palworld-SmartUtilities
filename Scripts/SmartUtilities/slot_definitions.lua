local slots = {
    list = {
        { key = "ground_mount", mount = true, item = "SmartUtility_Ground", towers = 1, coins = 50 },
        { key = "water_mount", mount = true, item = "SmartUtility_Water", towers = 3, coins = 100 },
        { key = "flying_mount", mount = true, item = "SmartUtility_Air", towers = 4, coins = 150 },
        { key = "glider", item = "SmartUtility_Glider", towers = 2, coins = 75 },
    },
    by_key = {},
}
for i, role in ipairs(slots.list) do
    role.offset = i - 1
    slots.by_key[role.key] = role
end

function slots.index(key, base)
    return base + slots.by_key[key].offset
end

function slots.mount_at(index, base)
    local role = index and slots.list[index - base + 1]
    return role and role.mount and role or nil
end

return slots
