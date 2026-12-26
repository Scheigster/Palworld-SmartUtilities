local chest = {}

-- EPalWorkSuitability, keyed by the lock component's work assignment.
local work = { UnlockTreasureBoxFire = 1, UnlockTreasureBoxWater = 2, UnlockTreasureBoxElectric = 4 }

function chest.supports(lock)
    return work[lock] ~= nil
end

function chest.choose(lock, count, read)
    local skill = work[lock]
    if not skill then
        return
    end
    for index = 0, count - 1 do
        local pal = read(index, skill)
        if pal and not pal.dead and pal.rank and pal.rank > 0 then
            return pal
        end
    end
end

return chest
