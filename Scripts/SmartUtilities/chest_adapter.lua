local ue = require("SLib.ue4ss_read")
local hud = require("SLib.hud")
local pals = require("SLib.pals")
local context = require("SLib.context")
local adapter = require("SmartUtilities.ue4ss_adapter")
local chest = require("SmartUtilities.chest_suggestion")
local slots = require("SmartUtilities.slot_definitions")
local prompt = require("SmartUtilities.resource_prompt")
local log = require("SmartUtilities.log").write
local valid, safe = ue.valid, ue.safe
local listener, current
local retry, refresh = 0, 0
local api = {}

local function focused(pc)
    if not hud.owned(listener, pc) then
        if retry > 0 then
            retry = retry - 1
            return
        end
        listener = hud.find(pc, "WBP_PalHUD_InGame_InputListener_C")
        if not listener then
            retry = 60
            return
        end
    end
    local canvas = listener.WBP_PalInteractiveObjectIndicatorCanvas
    if not valid(canvas) or not canvas:IsVisible() then
        return
    end
    local object = canvas["Interactive Object"]
    if not valid(object) then
        return
    end
    local actor = object:GetOwner()
    if not valid(actor) or not context.class_name(actor):match("^BP_MapObject_TreasureBox_ElementalLock_") then
        return
    end
    ---@cast actor SU.Chest
    local box = canvas.IndicatorVerticalBox
    if not valid(box) or not box:IsVisible() then
        return
    end
    local row = box:GetChildAt(0)
    if not valid(row) then
        return
    end
    ---@cast row SU.InteractionRow
    if not row:IsVisible() or row.CachedActionInfo.bValid ~= false then
        return
    end
    if actor.IsUnlockedElement ~= false or actor:IsExistsAssignedAnyWorker() or actor:IsExistsWorkingAnyWorker() then
        return
    end
    local lock = actor.TreasureBoxLock
    local key = valid(lock) and context.to_text(lock.UnlockWorkAssignDefineId)
    local id = ue.address(actor)
    if id and chest.supports(key) then
        return { id = id, lock = key, actor = actor }
    end
end

local function worker(container, index, skill)
    local _, pal = pals.inspect(container, index)
    if not pal or pal.expedition then
        return
    end
    local rank = pals.details(pal, function(parameter)
        return parameter:GetWorkSuitabilityRankWithCharacterRank(skill)
    end)
    return {
        index = index,
        id = pal.stable_id,
        rank = rank,
        dead = pal.dead,
        name = pal.display_name,
        species = pal.species_id,
    }
end

local function candidate(ctx, base, lock)
    local container = ctx.otomo_container
    local count = valid(container) and safe(function()
        return container:Num()
    end)
    if not count or count < base or count > base + #slots.list or adapter.is_player_riding(ctx) ~= false then
        return
    end
    return chest.choose(lock, count, function(index, skill)
        return worker(container, index, skill)
    end)
end

local function display_name(pal)
    if pal.name == pal.species then
        if current and current.pal == pal.id and current.name then
            return current.name
        end
        local name = safe(function()
            local db = FindFirstOf("PalDatabaseCharacterParameter")
            if valid(db) then
                ---@cast db SU.CharacterDatabase
                local out = {}
                db:GetLocalizedCharacterName(FName(pal.species), out)
                return context.to_text(out.OutText)
            end
        end)
        if name and name ~= "" then
            return name
        end
    end
    return pal.name
end

function api.reset()
    listener, current, retry, refresh = nil, nil, 0, 0
end

function api.sample(ctx, base, lang, caption, blocked)
    local target = ctx and safe(function()
        return focused(ctx.pc)
    end)
    if not target then
        if current then
            prompt.hide()
            current = nil
        end
        return false
    end
    if not current or target.id ~= current.id or target.lock ~= current.lock or refresh <= 0 then
        if blocked(ctx) then
            prompt.hide()
            current = nil
            return true
        end
        local pal = candidate(ctx, base, target.lock)
        current = {
            id = target.id,
            lock = target.lock,
            index = pal and pal.index,
            pal = pal and pal.id,
            name = pal and display_name(pal),
        }
        refresh = 12
    end
    refresh = refresh - 1
    current.visible = prompt.show(ctx.pc, current, lang, log, caption)
    return true
end

function api.press()
    return current and current.visible and current or nil
end

function api.release(ctx, base, pressed, sync_orders)
    if not pressed.pal then
        return
    end
    local target = safe(function()
        return focused(ctx.pc)
    end)
    if not target or target.id ~= pressed.id or target.lock ~= pressed.lock then
        return
    end
    local pal = candidate(ctx, base, target.lock)
    if not pal or pal.index ~= pressed.index or pal.id ~= pressed.pal then
        return
    end
    sync_orders(ctx, pal.index >= base)
    local ok = adapter.summon(ctx, pal.index, base, target.actor)
    sync_orders(ctx, ok and pal.index >= base)
    if not ok then
        log("Chest summon refused")
    elseif pal.index < base then
        -- SetOtomoSlot skips the cycling animation that updates status and portraits separately.
        local gauge = hud.party(ctx.pc)
        if gauge then
            pcall(function()
                gauge["On Update Otomo Index"]()
            end)
            pcall(function()
                gauge["Update Otomo List"]()
            end)
        end
    end
end

return api
