local ue = require("SLib.ue4ss_read")
local shortcuts = require("SLib.shortcuts")
local adapter = require("SmartUtilities.ue4ss_adapter")
local hold = require("SmartUtilities.grapple_hold")
local ui = require("SmartUtilities.gamepad_ui")
local hud = require("SLib.hud")
local sessions = require("SLib.session")
local slots = require("SmartUtilities.tool_slots")
local log = require("SmartUtilities.log").write
local input = require("SLib.input")
local gestures = require("SLib.gestures")
local pad = {}
pad.__index = pad
local limits = {tap=180, click=300, gap=300, hold=350}

function pad.open()
    return setmetatable({tag=FName("SmartUtilitiesGamepad"), ls={KeyName=FName("Gamepad_LeftThumbstick")}}, pad)
end

function pad:configure(cfg, key)
    if not cfg.utility_tools or key == false then return end
    key = key or "V"
    if type(key) ~= "string" then return log("Invalid palette_key") end
    key = key:upper()
    local binding = shortcuts.resolve({master_key=cfg.master_key, custom_master=cfg.custom_master,
        mode_palette="master", key_palette=key}, {{id="palette", linked="palette"}})
    if not binding then return log("Invalid palette_key") end
    for action, name in pairs(cfg.linked) do
        if name == binding.linked.palette then return log("Palette key already used by %s", action) end
    end
    cfg.linked.palette, cfg.physical.palette = binding.linked.palette, key
end

local function options(menu)
    return menu:IsVisible() and menu.CurrentTabType == 7 and ue.valid(menu.CurrentContentWidget)
        and menu.CurrentContentWidget:GetClass():GetFName():ToString() == "WBP_MenuESC_C"
end

function pad:release()
    local press = self.press
    self.press = nil
    if not press then return end
    press.allowed = false
    if press.page then pcall(press.page.close, press.page) end
    if press.keyboard and hud.owned(self.panel, press.pc) then
        pcall(function() self.panel:GetOuter():GetOuter():DisableWeaponChangeList() end)
    end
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

function pad:open_keyboard(ctx, key)
    if self.press or not key or not shortcuts.held(ctx.pc, key) then return end
    local state = adapter.tool_snapshot(ctx)
    if not state or state.riding ~= false then return end
    local page = ui.page(state)
    if not page then return end
    self.panel = hud.find(ctx.pc, "WBP_Ingame_WeaponChange_C", nil, self.panel)
    if not self.panel then return end
    local shooter = ctx.pawn.ShooterComponent
    if not ue.valid(shooter) then return end
    page.panel, page.keyboard, page.start_tools = self.panel, true, true
    self.dismiss = nil
    self.press = {keyboard=key, page=page, pc=ctx.pc, shooter=shooter, scope=assert(sessions.capture(ctx))}
    shooter:SetDisableChangeWeaponFlag(self.tag, true)
    if not self.panel:IsActivated() then self.panel:GetOuter():GetOuter():EnableWeaponChangeList() end
end

function pad:sample_keyboard(pc, context)
    local press = self.press
    local ctx = context(true)
    local down = shortcuts.held(pc, press.keyboard)
    local escape = press.cancelled or require("SLib.inventory").pressed(pc, "Escape")
    if escape then
        self:reset()
        self.escape = press.scope
        return
    end
    if not press.scope:matches(ctx) or down == nil or not hud.owned(self.panel, pc)
        or not self.panel:IsActivated() then return self:reset() end
    self.wheel = true
    if not down then return self:commit(ctx) end
    return self:navigate(ctx)
end

function pad:commit(ctx)
    local press = self.press
    local page = press.page
    local choice = page and page.rows and page:choice(adapter.tool_snapshot(ctx))
    self:release()
    self.y_ready = true
    if choice then
        if press.keyboard then
            self.dismiss = {scope=press.scope, index=slots.by_key[choice].home, until_time=os.clock()+0.6}
        end
        return "tool_" .. choice, press
    end
    if press.target then return "tool", press end
end

function pad:navigate(ctx)
    local press = self.press
    local page = press.page
    local tools_open = page.rows ~= nil
    local ok, live, stow = pcall(page.sample, page, ctx, adapter)
    if not ok then log("Tool palette unavailable: %s", tostring(live)) end
    if not ok or not live then return self:reset() end
    -- Keep CommonUI consuming directions so they cannot reach spheres or building.
    if not press.keyboard and tools_open ~= (page.rows ~= nil) then
        press.shooter:SetDisableChangeWeaponFlag(self.tag, not tools_open)
    end
    if stow then
        press.stowing = true
        return "tool_" .. stow, press
    end
end

function pad:reset()
    self:release()
    ui.hide()
    self.panel, self.hint_at, self.dismiss, self.escape = nil, nil, nil, nil
    self.y_ready = false
    self.stick, self.neutral, self.down_at = nil, nil, nil
end

function pad:sample_stick(pc, context)
    local ls = shortcuts.held(pc, "Gamepad_LeftThumbstick")
    if ls == nil then return self:reset() end
    local quick = (not ls or self.down_at ~= nil) and input.both_edges(pc, self.ls)
    if not self.stick and ls and not self.neutral then return end
    if not self.stick and not ls and not quick then
        self.neutral = true
        return
    end
    local now = input.frame_ms(pc)
    if not now or not context() then
        self.stick, self.neutral, self.down_at = nil, false, nil
        return
    end
    local mode = input.dash_hold()
    if not self.stick then
        if not self.neutral or mode == nil then return end
        self.stick, self.mode, self.down_at = gestures.button(limits), mode, nil
        self.neutral = false
    elseif mode ~= self.mode then
        self.stick, self.neutral, self.down_at = nil, not ls, nil
        return
    end
    local gesture, tracking = self.stick(now, ls, quick)
    if not ls then self.down_at = nil
    elseif not self.down_at or quick then self.down_at = now end
    -- A sustained hold-to-sprint is no longer a candidate for either click.
    if not tracking or (ls and mode and now - self.down_at > limits.click) then
        self.stick, self.neutral, self.down_at = nil, not ls, nil
    end
    if gesture == "double" then return "air" end
    if gesture == (mode and "tap" or "hold") then return "mount" end
end

function pad:guide(pc, cfg, context, grapple, lang)
    if not self.controller or not cfg.utility_tools or not cfg.grapple_hold_ms or not self.lt or self.wheel then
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
    local plan = ctx and hold.plan(adapter.tool_snapshot(ctx), adapter.movement(ctx), true)
    if plan and plan.borrowed then return ui.hint(pc, lang, false) end
    ui.hide()
end

function pad:sample(pc, cfg, context, target)
    local press = self.press
    local y = shortcuts.held(pc, "Gamepad_FaceButton_Top")
    self.lt = shortcuts.held(pc, "Gamepad_LeftTrigger")
    self.wheel = false
    -- SU cancels on key-down, but Palworld opens Options on key-up.
    if self.escape and shortcuts.held(pc, "Escape") ~= true then
        local scope = self.escape
        self.escape = nil
        local menu = hud.find(pc, "WBP_InGameMainMenu_C", options)
        if menu and scope:matches(adapter.get_context()) then menu:Close() end
    end
    -- Keyboard equipment changes can immediately reopen the vanilla weapon list.
    local dismiss = self.dismiss
    if dismiss then
        if y or os.clock() > dismiss.until_time then self.dismiss = nil
        elseif hud.owned(self.panel, pc) and self.panel:IsActivated()
            and adapter.selected_weapon_index(pc) == dismiss.index and dismiss.scope:matches(adapter.get_context()) then
            self.dismiss = nil
            self.panel:GetOuter():GetOuter():DisableWeaponChangeList()
        end
    end
    if self.press and self.press.keyboard then return self:sample_keyboard(pc, context) end
    if y == nil then return self:reset() end
    if cfg.utility_tools and (y or self.press) then
        self.stick, self.neutral, self.down_at = nil, false, nil
        local lt = self.lt
        if not press and not self.y_ready then return end
        self.y_ready = false
        if press and press.used then
            local tap = y and not press.y
            press.y = y
            if not lt then press.allowed = false end
            if not lt and not y then self:release() self.y_ready = true end
            if press.allowed and (tap or (press.return_on_release and not y)) then
                press.return_on_release = nil
                return "toggle", press
            end
            if press.allowed and press.restore then return "resume", press end
            return
        end
        local ctx = context()
        if not ctx or lt == nil
            or shortcuts.held(pc, "Gamepad_RightShoulder") ~= false
            or shortcuts.held(pc, "Gamepad_LeftShoulder") ~= false then return self:reset() end
        self.panel = hud.find(pc, "WBP_Ingame_WeaponChange_C", nil, self.panel)
        local wheel = self.panel and self.panel:IsActivated()
        if wheel == nil then return self:reset() end
        if wheel and not press and not pc:IsSelectingBullet() then wheel = false end
        self.wheel = wheel
        if not press then
            local owner = adapter.equipment_owner(pc, ctx.pawn)
            if not ue.valid(owner) or not ue.valid(owner.ShooterComponent) then return end
            local on_foot = ue.address(owner) == ctx.pawn_id
            local state = on_foot and adapter.tool_snapshot(ctx)
            local holding_tool = state and state.direct and state.index >= 6
            local hit = not lt and not wheel and not holding_tool and target(ctx, state)
            local grapple = cfg.grapple_hold_ms and on_foot and hold.plan(state, adapter.movement(ctx), true) ~= nil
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
        if wheel and y and press.on_foot and not lt and not self.no_pages and not press.no_page then
            if not press.page then
                press.page = ui.page(adapter.tool_snapshot(ctx))
                if press.page then
                    press.page.panel = self.panel
                    pc:SetDisableSelectingBulletFlag(self.tag, true)
                else press.no_page = true end
            end
            if press.page then return self:navigate(ctx) end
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
            return self:commit(ctx)
        end
        return
    end
    self.y_ready = not y
    if cfg.utility_pals then return self:sample_stick(pc, context) end
end

return pad
