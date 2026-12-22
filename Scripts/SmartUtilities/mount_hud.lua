local ue = require("SLib.ue4ss_read")
local adapter = require("SmartUtilities.ue4ss_adapter")
local guide_class = "/Game/Pal/Blueprint/UI/UserInterface/InGame/PalGauge/WBP_PalSkill_KeyGuide.WBP_PalSkill_KeyGuide_C"
local hud = {}

local anchors = require("SLib.hud")
local owned, find_guide = anchors.owned, anchors.mount

function hud.install(cfg, log)
    local current, saved = nil, {}
    local reported
    local function restore()
        for _, entry in pairs(saved) do
            entry:release()
        end
        current, saved, reported = nil, {}, nil
    end
    -- Vanilla controls visibility as skills change. Override only the opacity of attack rows.
    local function hide_row(i)
        local row = current["WBP_PalSkillEntry_" .. i]
        local request = saved[i]
        if request and ue.address(request.row) == ue.address(row) and ue.valid(row) then
            return request:refresh()
        end
        if request then
            request:release()
        end
        saved[i] = anchors.hide(row)
        return saved[i] ~= nil
    end
    local function sync(ctx, guide)
        if not ctx or not cfg.block_utility_mount_attacks or not adapter.on_utility_mount(ctx, cfg.base_party_size) then
            if current or reported then
                restore()
            end
            return
        end
        if guide then
            if not owned(guide, ctx.pc) then
                return
            end
            if current and ue.address(current) ~= ue.address(guide) then
                restore()
            end
        elseif current and not owned(current, ctx.pc) then
            restore()
        end
        current = guide or current or find_guide(ctx.pc)
        if not current then
            if not reported then
                log("Mount HUD: waiting for the local skill guide")
            end
            reported = "waiting"
            return
        end
        local hidden = 0
        for i = 1, 3 do
            local ok, invisible = pcall(hide_row, i)
            if ok and invisible then
                hidden = hidden + 1
            end
        end
        if reported ~= hidden and (cfg.debug or hidden < 3) then
            log("Mount HUD: %d/3 attack rows hidden", hidden)
        end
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
                if current and ue.address(current) == ue.address(ue.unwrap(self)) then
                    restore()
                end
            end)
        end
        return mounted and dismounted
    end
    if not register() then
        pcall(NotifyOnNewObject, guide_class, register)
    end
    return sync
end

return hud
