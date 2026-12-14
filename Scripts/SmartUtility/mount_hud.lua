local ue = require("SmartUtility.ue4ss_read")
local adapter = require("SmartUtility.ue4ss_adapter")
local guide_class = "/Game/Pal/Blueprint/UI/UserInterface/InGame/PalGauge/WBP_PalSkill_KeyGuide.WBP_PalSkill_KeyGuide_C"
local hud = {}

local function owned(guide, pc)
    if not ue.valid(guide) then return false end
    local owner = ue.address(ue.safe(function() return guide:GetOwningPlayer() end))
    return owner and owner == ue.address(pc)
end

local function find_guide(pc)
    for _, guide in ipairs(ue.safe(function() return FindAllOf("WBP_PalSkill_KeyGuide_C") end) or {}) do
        if owned(guide, pc) then return guide end
    end
end

function hud.install(cfg, log)
    local current, saved = nil, {}
    local reported
    local function restore()
        for _, entry in pairs(saved) do
            if ue.valid(entry.row) then
                pcall(function()
                    if entry.row.RenderOpacity == 0 then entry.row:SetRenderOpacity(entry.opacity) end
                end)
            end
        end
        current, saved, reported = nil, {}, nil
    end
    -- Vanilla controls visibility as skills change. Override only the opacity of attack rows.
    local function hide_row(i)
        local row = current["WBP_PalSkillEntry_" .. i]
        if not ue.valid(row) then return false end
        local opacity = row.RenderOpacity
        if opacity == 0 then return true end
        if type(opacity) ~= "number" then return false end
        row:SetRenderOpacity(0)
        saved[i] = { row = row, opacity = opacity }
        return row.RenderOpacity == 0
    end
    local function sync(ctx, guide)
        if not ctx or not cfg.block_utility_mount_attacks or not adapter.on_utility_mount(ctx, cfg.base_party_size) then
            if current or reported then restore() end
            return
        end
        if guide then
            if not owned(guide, ctx.pc) then return end
            if current and ue.address(current) ~= ue.address(guide) then restore() end
        elseif current and not owned(current, ctx.pc) then
            restore()
        end
        current = guide or current or find_guide(ctx.pc)
        if not current then
            if not reported then log("Mount HUD: waiting for the local skill guide") end
            reported = "waiting"
            return
        end
        local hidden = 0
        for i = 1, 3 do
            local ok, invisible = pcall(hide_row, i)
            if ok and invisible then hidden = hidden + 1 end
        end
        if reported ~= hidden and (cfg.debug or hidden < 3) then log("Mount HUD: %d/3 attack rows hidden", hidden) end
        reported = hidden
    end
    local mounted, dismounted
    local function register()
        if not mounted then
            mounted = pcall(RegisterHook, guide_class .. ":OnRide", function(self)
                sync(adapter.get_context(), ue.unwrap(self))
            end)
        end
        if not dismounted then
            dismounted = pcall(RegisterHook, guide_class .. ":OnGetoff", function(self)
                if current and ue.address(current) == ue.address(ue.unwrap(self)) then restore() end
            end)
        end
        return mounted and dismounted
    end
    if not register() then pcall(NotifyOnNewObject, guide_class, register) end
    return sync
end

return hud
