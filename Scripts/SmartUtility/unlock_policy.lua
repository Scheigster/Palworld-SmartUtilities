local policy = {}

function policy.mode(mode, state)
    if mode == "auto" then return state.pack and "palschema" or "milestones" end
    return mode
end

function policy.unlocked(role, mode, state)
    mode = policy.mode(mode, state)
    if mode == "free" then return true end
    if mode == "palschema" then return (state.owned or {})[role.item] == true end
    return mode == "milestones" and (state.towers or 0) >= role.towers
end

return policy
