local slots = {
    list = {
        { key = "ground_mount", mount = true, towers = 1 },
        { key = "water_mount", mount = true, towers = 3 },
        { key = "flying_mount", mount = true, towers = 4 },
        { key = "glider", towers = 2 },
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
