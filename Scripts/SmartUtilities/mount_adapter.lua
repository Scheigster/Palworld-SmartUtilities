local ue = require("SLib.ue4ss_read")
local safe, is_valid, unwrap = ue.safe, ue.valid, ue.unwrap
local component = require("SLib.context").component
local inspect = require("SLib.pals").inspect
local sessions = require("SLib.session")
local logging = require("SmartUtilities.log")
local combat = require("SmartUtilities.combat")

return function(engine)
    local adapter = {}
    local matches, spawned_slot = engine.matches, engine.spawned_slot
    local deployed_at, is_player_riding = engine.deployed_at, engine.is_player_riding
    function adapter.same_deployed_pal(ctx, index, id)
        return spawned_slot(ctx.holder) == index and matches(ctx.otomo_container, index, id)
    end

    local function otomo_actor(ctx, index)
        return safe(function()
            return ctx.holder:TryGetOtomoActorBySlotIndex(index)
        end)
    end

    local function selected_slot(holder)
        local index = safe(function()
            return holder:GetSelectedOtomoID()
        end)
        if type(index) == "number" then
            return math.tointeger(index)
        end
    end

    local function recall_ticket(ctx, pawn)
        local scope = sessions.capture(ctx, "holder_id")
        if not scope or not pawn or ue.address(ctx.pc) ~= ctx.controller_id then
            return
        end
        return { controller = ctx.controller_id, pawn = pawn, scope = scope }
    end

    local function same_recall_owner(ctx, ticket)
        return ticket.scope:matches(ctx, ticket.pawn) and ue.address(ctx.pc) == ticket.controller
    end

    function adapter.dismount_for_recall(ctx, index)
        local player = safe(function()
            return ctx.pc:GetDefaultPlayerCharacter()
        end)
        local rider = component(player, "PalRiderComponent")
        if
            not player
            or not rider
            or not is_valid(rider)
            or not is_valid(safe(function()
                return player:GetActionComponent()
            end))
        then
            return
        end
        local _, pal = inspect(ctx.otomo_container, index)
        local actor = ue.address(otomo_actor(ctx, index))
        local ticket = recall_ticket(ctx, ue.address(player))
        if not pal or not actor or not ticket or (ctx.pawn_id ~= actor and ctx.pawn_id ~= ticket.pawn) then
            return
        end
        ticket.index, ticket.id, ticket.actor = index, pal.stable_id, actor
        if safe(function()
            return rider:GetOff(false, false)
        end) then
            return ticket
        end
    end

    function adapter.recall_ready(ctx, ticket)
        if
            not same_recall_owner(ctx, ticket)
            or (ctx.pawn_id ~= ticket.pawn and ctx.pawn_id ~= ticket.actor)
            or ue.address(safe(function()
                return ctx.pc:GetDefaultPlayerCharacter()
            end)) ~= ticket.pawn
            or not adapter.same_deployed_pal(ctx, ticket.index, ticket.id)
            or ue.address(otomo_actor(ctx, ticket.index)) ~= ticket.actor
        then
            return nil
        end
        local riding = is_player_riding(ctx)
        if riding == nil then
            return nil
        end
        return ctx.pawn_id == ticket.pawn and not riding
    end

    function adapter.mount_recall(base, later, log)
        local kind = 68 -- EPalActionType::ReturnOtomoPal
        local pending
        -- OnEndAction calls ThrowPalByOutSide, which summons the selection if it differs
        -- from PreHandle. Match that argument only for our recall, leaving E and the HUD alone.
        local installed, err = pcall(
            RegisterHook,
            "/Script/Pal.PalPlayerController:ThrowPalByOutSide",
            function(self, _, previous)
                if
                    not pending
                    or ue.address(unwrap(self)) ~= pending.controller
                    or ue.address(unwrap(previous)) ~= pending.handle
                then
                    return
                end
                local ticket = pending
                pending = nil
                local ctx = safe(engine.get_context)
                if not ctx or not same_recall_owner(ctx, ticket) or ctx.pawn_id ~= ticket.pawn then
                    return
                end
                if ticket.returned then
                    ticket.returned()
                end
                local selected = selected_slot(ctx.holder)
                if not selected or selected < 0 or selected >= base then
                    return
                end
                local handle = safe(function()
                    return ctx.holder:GetOtomoIndividualHandle(selected)
                end)
                if not is_valid(handle) then
                    return
                end
                local ok, issue = pcall(function()
                    previous:set(handle)
                end)
                if not ok then
                    log("Cannot suppress summon after mount recall: %s", tostring(issue))
                end
            end
        )
        if not installed then
            log("Animated mount recall unavailable: %s", tostring(err))
            return
        end

        local function play(ctx, index, returned)
            local actor = otomo_actor(ctx, index)
            local actions = safe(function()
                return ctx.pawn:GetActionComponent()
            end)
            if not actions or not is_valid(actor) or not is_valid(actions) then
                return false
            end
            local function active_or_queued()
                return actions:IsActiveActionType(kind, true)
            end
            if safe(active_or_queued) then
                return true
            end
            local ticket = recall_ticket(ctx, ctx.pawn_id)
            if not ticket then
                return false
            end
            ticket.handle = ue.address(safe(function()
                return ctx.holder:GetOtomoIndividualHandle(index)
            end))
            if not ticket.handle then
                return false
            end
            local action = safe(function()
                return actions:PlayActionByType(actor, kind)
            end)
            if not is_valid(action) and not (is_valid(actions) and safe(active_or_queued)) then
                return false
            end
            ticket.returned = returned
            pending = ticket
            later(3000, function()
                if pending == ticket then
                    pending = nil
                end
            end)
            return true, ticket
        end
        return play, function()
            pending = nil
        end
    end

    local function ensure_dismounted(ctx)
        local riding = is_player_riding(ctx)
        if not riding then
            return riding == false
        end
        local rider = ctx.rider_comp
        if not rider or not is_valid(rider) then
            rider = component(
                safe(function()
                    return ctx.pc:GetDefaultPlayerCharacter()
                end),
                "PalRiderComponent"
            )
        end
        if not rider or not is_valid(rider) then
            return false
        end
        pcall(function()
            rider:GetOff(true, false)
        end)
        riding = is_player_riding(ctx)
        if riding and rider and is_valid(rider) then
            pcall(function()
                rider:DettachRiderNoAnimation()
            end)
            riding = is_player_riding(ctx)
        end
        return riding == false
    end

    function adapter.recall(ctx, base, dismount, spawned, recall_combat)
        local holder = ctx.holder
        spawned = spawned or spawned_slot(holder)
        local utility = spawned ~= nil and spawned >= base
        if (dismount or utility or recall_combat) and not ensure_dismounted(ctx) then
            return
        end
        local function recall_slot(i)
            local _, pal = inspect(ctx.otomo_container, i)
            if pal and is_valid(pal.handle) then
                local actor = otomo_actor(ctx, i)
                if not is_valid(actor) then
                    actor = safe(function()
                        return pal.handle:TryGetIndividualActor()
                    end)
                end
                pcall(function()
                    holder["Inactivate Otomo By Handle"](holder, pal.handle, false, {})
                end)
                if is_valid(actor) then
                    pcall(function()
                        holder:InactiveActor(actor, false, {})
                    end)
                end
            end
        end
        if recall_combat then
            recall_slot(spawned)
        end
        for i = base, (safe(function()
            return ctx.otomo_container:Num()
        end) or 0) - 1 do
            recall_slot(i)
        end
        if utility or recall_combat then
            pcall(function()
                holder:SetActivateOtomoID_ToALL(-1)
            end)
        end
        if (selected_slot(holder) or 0) >= base then
            pcall(function()
                ctx.pc:SetOtomoSlot(0)
            end)
        end
    end

    function adapter.summon(ctx, index, base, chest)
        local started = logging.clock()
        local holder, pc = ctx.holder, ctx.pc
        local restore = selected_slot(holder)
        if not restore or restore < 0 or restore >= base then
            if chest then
                return false
            end
            restore = 0
        end
        if not is_valid(otomo_actor(ctx, index)) then
            pcall(function()
                holder:SpawnOtomo(index)
            end)
        end
        local activating, activated
        local ok = pcall(function()
            if chest then
                local active = spawned_slot(holder)
                if not active or not is_valid(chest) then
                    error("Lost chest or active slot")
                end
                if active == index then
                    holder:InactivateCurrentOtomo()
                    if spawned_slot(holder) ~= -1 then
                        error("Recall refused")
                    end
                end
            end
            pc:SetOtomoSlot(index)
            if holder:GetSelectedOtomoID() ~= index then
                error("Selection refused")
            end
            activating = logging.clock()
            if chest then
                -- Aim above the lid so the Pal does not start inside the chest.
                local transform = chest:GetTransform()
                transform.Translation.Z = transform.Translation.Z + 100
                holder:ActivateCurrentOtomoFromBallNative(transform, chest)
                if spawned_slot(holder) ~= index then
                    error("Chest summon refused")
                end
                if index >= base then
                    combat.assign_chest(holder, chest)
                end
            else
                pc:ActivateCurrentOtomoNearThePlayer()
            end
            activated = logging.clock()
        end)
        -- The native party HUD follows the selected slot when a chest worker is deployed.
        if not ok or not chest or index >= base then
            pcall(function()
                pc:SetOtomoSlot(restore)
            end)
        end
        if activated then
            logging.mount_time("summon", started)
            logging.mount_time("activate", activating, activated)
        end
        return ok
    end

    function adapter.try_ride(ctx, index, id, auto_mount)
        if is_player_riding(ctx) ~= false then
            return
        end
        local spawned = spawned_slot(ctx.holder)
        if spawned == -1 then
            return "wait"
        end
        if spawned ~= index then
            return
        end
        local pal, actor = deployed_at(ctx, index)
        if not pal then
            return "wait"
        end
        if pal.stable_id ~= id or not auto_mount then
            return
        end
        if not is_valid(ctx.rider_comp) then
            return "wait"
        end
        local marker = component(actor, "PalRideMarkerComponent")
        if not is_valid(marker) then
            return "wait"
        end
        local started = logging.clock()
        pcall(function()
            ctx.rider_comp:Ride(marker, false)
        end)
        logging.mount_time("ride", started)
    end

    return adapter
end
