local ue = require("SmartUtility.ue4ss_read")
local adapter = require("SmartUtility.ue4ss_adapter")
local guide_class = "/Game/Pal/Blueprint/UI/UserInterface/InGame/PalGauge/WBP_PalSkill_KeyGuide.WBP_PalSkill_KeyGuide_C"
local hud = {}

local function owned(guide, pc)
    if not ue.valid(guide) then return false end
    local owner = ue.address(ue.safe(function() return guide:GetOwningPlayer() end))
    return owner and owner == ue.address(pc)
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
    local function sync(ctx, guide)
        if not ctx or not cfg.block_utility_mount_attacks or not adapter.on_utility_mount(ctx, cfg.base_party_size) then
            if current or reported then restore() end
            return
        end
        if guide and not owned(guide, ctx.pc) then return end
        if not guide and owned(current, ctx.pc) then guide = current end
        if not guide then
            for _, candidate in ipairs(ue.safe(function() return FindAllOf("WBP_PalSkill_KeyGuide_C") end) or {}) do
                if owned(candidate, ctx.pc) then guide = candidate break end
            end
        end
        if not guide then
            if not reported then log("Mount HUD: waiting for the local skill guide") end
            reported = "waiting"
            return
        end
        if ue.address(current) ~= ue.address(guide) then restore() end
        current = guide
        -- Vanilla updates visibility on skill changes. Leave it in control of which rows are equipped.
        local hidden = 0
        for i = 1, 3 do
            local row = ue.safe(function() return guide["WBP_PalSkillEntry_" .. i] end)
            if ue.valid(row) then
                local opacity = ue.safe(function() return row.RenderOpacity end)
                if type(opacity) == "number" and opacity > 0 and pcall(function() row:SetRenderOpacity(0) end) then
                    saved[i] = { row = row, opacity = opacity }
                end
                if ue.safe(function() return row.RenderOpacity end) == 0 then hidden = hidden + 1 end
            end
        end
        if reported ~= hidden then log("Mount HUD: %d/3 attack rows hidden", hidden) end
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
