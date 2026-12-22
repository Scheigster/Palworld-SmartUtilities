local autosave = {}
local identity = { "world", "player", "token", "pawn_id", "controller_id", "holder_id", "box_id" }

function autosave.new(request, game)
    local phase, origin, before, owned, panel = "start"
    local function fail(message)
        game.report("failed", message)
        return true
    end
    return function(now, finish)
        local ctx = game.context()
        if now >= request.expires then
            return fail("Request expired")
        end
        if not ctx and phase == "start" then
            return
        end
        if not ctx or ctx.world ~= request.world or ctx.player ~= request.player then
            return fail("Unexpected world or player")
        end
        if origin then
            for _, key in ipairs(identity) do
                if origin[key] ~= ctx[key] then
                    return fail("Player or container changed")
                end
            end
        end

        local menu = game.menu(ctx)
        if phase == "start" then
            if menu then
                return fail("Another menu is open")
            end
            before = game.party(ctx)
            if not before or #before ~= 9 then
                return fail("Expected nine occupied party slots")
            end
            if request.expected then
                for i, id in ipairs(before) do
                    if request.expected[i] ~= id then
                        return fail("Live party differs from the reference save")
                    end
                end
            end
            origin = ctx
            if not game.open(ctx) then
                return fail("Cannot open the native inventory")
            end
            phase = "inventory"
            game.report("opening")
        elseif phase == "inventory" and menu then
            owned = menu.menu
            if not game.select_party(menu) then
                return fail("Cannot select the native party tab")
            end
            phase = "party"
        elseif phase == "party" then
            if not menu or menu.menu ~= owned then
                return fail("Inventory changed before opening the party tab")
            end
            if menu.party then
                panel, phase = menu.party, "holding"
                game.report("open", before)
            end
        elseif phase == "holding" then
            if not menu or menu.menu ~= owned or menu.party ~= panel then
                return fail("Party menu closed before the autosave was verified")
            end
            if finish then
                if not game.close(menu) then
                    return fail("Cannot close the native party menu")
                end
                phase = "closing"
            end
        elseif phase == "closing" then
            if menu then
                if menu.menu ~= owned then
                    return fail("A different menu opened")
                end
                return
            end
            local after = game.party(ctx)
            if not after or #after ~= #before then
                return fail("Live party size changed")
            end
            for i, id in ipairs(before) do
                if after[i] ~= id then
                    return fail("Live party changed")
                end
            end
            game.report("complete", after)
            return true
        end
    end
end

return autosave
