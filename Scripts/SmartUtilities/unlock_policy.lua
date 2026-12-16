local policy = {}

function policy.unlocked(role, mode, state)
    return mode == "free" or (mode == "milestones" and (state.towers or 0) >= role.towers)
end

return policy
