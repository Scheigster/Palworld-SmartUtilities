local ue = require("SLib.ue4ss_read")
local safe, is_valid = ue.safe, ue.valid
local pressed = require("SLib.inventory").pressed

return function(item_identity)
    local adapter = {}
    local function grapple_module(pawn, weapon)
        local player_id, weapon_id = ue.address(pawn), ue.address(weapon)
        if not player_id or not weapon_id then
            return
        end
        local owned
        for _, module in
            ipairs(safe(function()
                return FindAllOf("PalGrapplingGunModule")
            end) or {})
        do
            if is_valid(module) then
                if
                    ue.address(safe(function()
                        return module:GetOuter()
                    end)) == weapon_id
                then
                    return module
                end
                if
                    ue.address(safe(function()
                        return module.ActionCharacter
                    end)) == player_id
                then
                    owned = module
                end
            end
        end
        return owned
    end

    function adapter.start_grapple_aim(ctx, id, take_over)
        local requested, aiming
        local ok, result = pcall(function()
            assert(is_valid(ctx.pawn), "missing player")
            local shooter = ctx.pawn.ShooterComponent
            assert(is_valid(shooter), "missing shooter")
            local weapon = shooter:GetHasWeapon()
            assert(is_valid(weapon) and item_identity(weapon:GetItemId()) == id, "grapple changed")
            requested, aiming = shooter:IsRequestAiming(), shooter:IsAiming()
            assert(type(requested) == "boolean" and type(aiming) == "boolean", "aim state unavailable")
            -- A borrowed tool or an LT chord owns the aim until it is returned.
            -- Alt over an already aimed, manually equipped grapple leaves native aim alone.
            local aim = {
                shooter = shooter,
                weapon = weapon,
                pawn = ctx.pawn,
                module = grapple_module(ctx.pawn, weapon),
                owned = take_over or not aiming,
                requested = requested,
                already_aiming = aiming,
            }
            if not aiming then
                shooter:StartAim()
            end
            return aim
        end)
        if ok then
            return result
        end
        return nil, ("%s (requested=%s aiming=%s)"):format(result, tostring(requested), tostring(aiming))
    end

    function adapter.end_grapple_aim(aim, log)
        if not aim or not aim.owned or not is_valid(aim.shooter) then
            return
        end
        local ok, issue = pcall(function()
            aim.shooter:EndAim(false)
        end)
        if not ok then
            log("Grapple EndAim failed: %s", tostring(issue))
        end
    end

    function adapter.same_grapple(aim, pc)
        return safe(function()
            if not is_valid(pc) or not is_valid(pc.Pawn) or ue.address(pc.Pawn) ~= ue.address(aim.pawn) then
                return false
            end
            if not is_valid(aim.shooter) or ue.address(pc.Pawn.ShooterComponent) ~= ue.address(aim.shooter) then
                return false
            end
            return is_valid(aim.weapon) and ue.address(aim.shooter:GetHasWeapon()) == ue.address(aim.weapon)
        end) == true
    end

    function adapter.grapple_activity(aim, pc, gamepad)
        local left = is_valid(pc) and pressed(pc, gamepad and "Gamepad_RightTrigger" or "LeftMouseButton") == true
        local movement = is_valid(aim.pawn)
            and safe(function()
                return aim.pawn.CharacterMovement
            end)
        local pulling
        if movement and is_valid(movement) then
            pulling = safe(function()
                return movement:IsGrappling()
            end)
        end
        local module = aim.module
        if is_valid(module) then
            local state = safe(function()
                return module.GrapplingGunState
            end)
            if
                (type(state) == "number" and state ~= 0)
                or safe(function()
                    return module:IsGrapplingAction()
                end)
            then
                return left, true
            end
        end
        return left, pulling
    end

    return adapter
end
