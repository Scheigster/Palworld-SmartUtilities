local ue = require("SLib.ue4ss_read")
local shortcuts = require("SLib.shortcuts")
local adapter = require("SmartUtilities.ue4ss_adapter")
local hold = require("SmartUtilities.grapple_hold")
local ui = require("SmartUtilities.gamepad_ui")
local hud = require("SLib.hud")
local log = require("SmartUtilities.log").write
local pad = {}
pad.__index = pad

function pad.stick_button()
    local started, deadline, double, mode, last_tap
    local ignored = true
    return function(frame)
        local now = frame.ms
        local quick = frame.ls_tap and not last_tap
        last_tap = frame.ls_tap
        if frame.blocked or frame.wheel or frame.y or frame.lb or frame.rb or frame.lt
            or type(frame.dash_hold) ~= "boolean" or frame.dash_hold ~= mode then
            started, deadline, double, mode = nil, nil, nil, frame.dash_hold
            ignored = true
        end
        if ignored then
            ignored = frame.ls
            return
        end
        if deadline and now > deadline then
            deadline = nil
            if mode then
                if frame.ls then started, double = now, false
                elseif quick then deadline = now + 300 end
                return "mount"
            end
        end
        if frame.ls then
            if not started then
                started, double, deadline = now, deadline ~= nil, nil
            elseif not mode and now - started >= 350 then
                ignored, started = true, nil
                return "mount"
            end
        elseif started or quick then
            local elapsed = started and now - started or 0
            local second = started and double or deadline ~= nil
            started = nil
            if elapsed <= 180 then
                if second then deadline = nil return "air" end
                deadline = now + 300
            end
        end
    end
end

function pad.open(root)
    local marker = io.open(root .. "/gamepad-poc.enabled", "r")
    if not marker then return end
    marker:close()
    return setmetatable({tag=FName("SmartUtilitiesGamepad"), ls={KeyName=FName("Gamepad_LeftThumbstick")}}, pad)
end

function pad:release()
    local press = self.press
    self.press = nil
    if not press then return end
    press.allowed = false
    if press.page then pcall(press.page.close, press.page) end
    if press.weapon_aim and adapter.same_grapple(press.weapon_aim, press.pc) then
        adapter.end_grapple_aim(press.weapon_aim, log)
    end
    if ue.valid(press.shooter) then
        pcall(function() press.shooter:SetDisableChangeWeaponFlag(self.tag, false) end)
    end
    if ue.valid(press.pc) then
        pcall(function() press.pc:SetDisableAimInputFlag(self.tag, false) end)
        pcall(function() press.pc:SetDisableSelectingBulletFlag(self.tag, false) end)
    end
end

function pad:reset()
    self:release()
    ui.hide()
    self.panel, self.hint_at = nil, nil
    self.y_ready = false
    self.tracking, self.neutral, self.down_at = nil, nil, nil
end

function pad:sample_stick(pc, context)
    local ls = shortcuts.held(pc, "Gamepad_LeftThumbstick")
    if ls == nil then return self:reset() end
    local quick = not ls and ue.safe(function()
        return pc:WasInputKeyJustPressed(self.ls) and pc:WasInputKeyJustReleased(self.ls)
    end)
    local now = os.clock() * 1000
    if not self.tracking or now > self.tracking then
        if not ls and not quick then
            self.neutral = true
            return
        end
        if not self.neutral then return end
        self.stick, self.down_at = pad.stick_button(), nil
    end
    if not context() then
        self.tracking, self.neutral = nil, not ls
        return
    end
    local mode = ue.safe(function() return FindFirstOf("PalOptionSubsystem"):GetPadSettings().bIsDashHold end)
    if self.neutral then
        self.stick({ms=now, ls=false, dash_hold=mode})
        self.neutral = false
    end
    if ls or quick then self.tracking = now + 500 end
    local action = self.stick({ms=now, ls=ls, ls_tap=quick, dash_hold=mode})
    -- Stop polling the world and settings once a sustained sprint is unambiguous.
    if not ls then self.down_at = nil
    elseif not self.down_at then self.down_at = now end
    if action or (ls and mode and now - self.down_at > 180) then
        self.tracking, self.neutral, self.down_at = nil, not ls, nil
    end
    return action
end

function pad:browsing()
    return self.press and self.press.page and self.press.page.rows ~= nil
end

function pad:guide(pc, cfg, context, grapple, lang)
    if not cfg.utility_tools or not cfg.grapple_hold_ms or not self.lt or self.wheel then
        self.hint_at = nil
        return ui.hide()
    end
    local previous = grapple and grapple.press == self.press and grapple.borrowed and not grapple.fired
    if previous then
        self.hint_at = nil
        return ui.hint(pc, lang, true)
    end
    local now = os.clock()
    if self.hint_at and now < self.hint_at then return end
    self.hint_at = now + 0.15
    local ctx = context()
    local plan = ctx and hold.plan(adapter.tool_snapshot(ctx), adapter.movement(ctx))
    if plan and plan.borrowed then return ui.hint(pc, lang, false) end
    ui.hide()
end

function pad:sample(pc, cfg, context, target)
    local y = shortcuts.held(pc, "Gamepad_FaceButton_Top")
    self.lt = shortcuts.held(pc, "Gamepad_LeftTrigger")
    self.wheel = false
    if y == nil then return self:reset() end
    if cfg.utility_tools and (y or self.press) then
        self.tracking, self.neutral = nil, false
        local press = self.press
        local lt = self.lt
        if not press and not self.y_ready then return end
        self.y_ready = false
        if press and press.used then
            local tap = y and not press.y
            press.y = y
            if not lt then press.allowed = false end
            if not lt and not y then self:release() self.y_ready = true end
            if press.allowed and tap then return "toggle", press end
            if press.allowed and press.restore then return "resume", press end
            return
        end
        local ctx = context()
        if not ctx or lt == nil
            or shortcuts.held(pc, "Gamepad_RightShoulder") ~= false
            or shortcuts.held(pc, "Gamepad_LeftShoulder") ~= false then return self:reset() end
        self.panel = hud.find(pc, "WBP_Ingame_WeaponChange_C", nil, self.panel)
        local wheel = self.panel and self.panel:IsActivated()
        if wheel == nil or (wheel and not press) then return self:reset() end
        self.wheel = wheel
        if not press then
            local hit = not lt and target(ctx)
            local owner = adapter.equipment_owner(pc, ctx.pawn)
            if not ue.valid(owner) or not ue.valid(owner.ShooterComponent) then return end
            local on_foot = ue.address(owner) == ctx.pawn_id
            local grapple = cfg.grapple_hold_ms and on_foot and hold.plan(adapter.tool_snapshot(ctx), adapter.movement(ctx))
            if lt and not grapple then return end
            press = {pc=pc, shooter=owner.ShooterComponent, target=hit, allowed=true, gamepad=true,
                grapple=grapple, on_foot=on_foot}
            self.press = press
            if hit then press.shooter:SetDisableChangeWeaponFlag(self.tag, true) end
            if grapple then pc:SetDisableAimInputFlag(self.tag, true) end
        elseif wheel and press.target then
            press.target = nil
            press.shooter:SetDisableChangeWeaponFlag(self.tag, false)
        end
        if wheel and y and press.on_foot and not lt and not press.no_page then
            if not press.page then
                press.page = ui.page(adapter.tool_snapshot(ctx))
                if press.page then
                    press.page.panel = self.panel
                    pc:SetDisableSelectingBulletFlag(self.tag, true)
                else press.no_page = true end
            end
            if press.page then
                local tools_open = press.page.rows ~= nil
                local ok, live = pcall(press.page.sample, press.page, ctx, adapter)
                if not ok then log("Gamepad palette unavailable: %s", tostring(live)) end
                if not ok or not live then return self:reset() end
                -- Keep vanilla consuming D-pad events so they don't reach spheres or building.
                if tools_open ~= (press.page.rows ~= nil) then
                    press.shooter:SetDisableChangeWeaponFlag(self.tag, not tools_open)
                end
            end
        elseif press.page and y and not wheel then
            return self:reset()
        end
        -- LT can already be down on the first Y sample, or arrive as Y is released.
        if lt and press.grapple then
            if press.page then press.page:close() press.page = nil end
            press.used, press.y = true, y
            press.shooter:SetDisableChangeWeaponFlag(self.tag, true)
            pc:SetDisableSelectingBulletFlag(self.tag, true)
            return "grapple", press
        elseif not y then
            local choice = press.page and press.page.rows and press.page:choice(adapter.tool_snapshot(ctx))
            self:release()
            self.y_ready = true
            if choice then return "tool_" .. choice, press end
            if press.target then return "tool", press end
        end
        return
    end
    self.y_ready = not y
    if cfg.utility_pals then return self:sample_stick(pc, context) end
end

return pad
