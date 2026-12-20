local ue = require("SLib.ue4ss_read")
local shortcuts = require("SLib.shortcuts")
local adapter = require("SmartUtilities.ue4ss_adapter")
local hold = require("SmartUtilities.grapple_hold")
local ui = require("SmartUtilities.gamepad_ui")
local hud = require("SLib.hud")
local sessions = require("SLib.session")
local direct = require("SmartUtilities.direct_tools")
local log = require("SmartUtilities.log").write
local input = require("SLib.input")
local gestures = require("SLib.gestures")
local pad = {}
pad.__index = pad
local limits = {tap=180, click=300, gap=300, hold=350}

function pad.open()
    return setmetatable({tag=FName("SmartUtilitiesGamepad"), scroll_tag=FName("SmartUtilitiesScroll"),
        ls={KeyName=FName("Gamepad_LeftThumbstick")},
        scroll_up={KeyName=FName("MouseScrollUp")}, scroll_down={KeyName=FName("MouseScrollDown")}}, pad)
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
    if ue.valid(press.shooter) then
        pcall(function() press.shooter:SetDisableChangeWeaponFlag(self.tag, false) end)
    end
    if ue.valid(press.pc) then
        pcall(function() press.pc:SetDisableAimInputFlag(self.tag, false) end)
        pcall(function() press.pc:SetDisableSelectingBulletFlag(self.tag, false) end)
    end
end

function pad:stop_scroll()
    local scroll = self.scroll
    self.scroll = nil
    if scroll and ue.valid(scroll.shooter) then
        pcall(function() scroll.shooter:SetDisableChangeWeaponFlag(self.scroll_tag, false) end)
    end
end

-- Wheel notches last one frame. Route each one to the interactive page
-- while V is held, otherwise to direct selection while the master key is held.
function pad:watch_scroll(pc)
    if self.scroll_tick then return end
    local function tick()
        if self.scroll_tick ~= tick then return end
        local press = self.press
        local target = self.scroll
        if press and press.keyboard then
            target = press.page.rows and hud.owned(press.page.panel, pc) and press.page
        elseif target and not shortcuts.held(pc, target.master) then
            target = nil
        end
        if not target then self.scroll_tick = nil return end
        if pc:WasInputKeyJustPressed(self.scroll_up) then target.delta = target.delta - 1 end
        if pc:WasInputKeyJustPressed(self.scroll_down) then target.delta = target.delta + 1 end
        ExecuteInGameThreadWithDelay(1, tick)
    end
    self.scroll_tick = tick
    ExecuteInGameThreadWithDelay(1, tick)
end

function pad:start_scroll(ctx, state, master)
    if self.press or not state or state.riding ~= false or not ui.page(state) then return end
    local shooter = ctx.pawn.ShooterComponent
    if not ue.valid(shooter) or not pcall(function() shooter:SetDisableChangeWeaponFlag(self.scroll_tag, true) end) then return end
    self.scroll = {shooter=shooter, scope=sessions.capture(ctx), address=state.address, master=master, delta=0}
    self:watch_scroll(ctx.pc)
end

function pad:scroll_choice(ctx)
    local scroll = self.scroll
    local delta = scroll.delta
    scroll.delta = 0
    if not scroll.scope:matches(ctx) then return self:stop_scroll() end
    local state = adapter.tool_snapshot(ctx)
    local page = ui.page(state)
    if not page or page.address ~= scroll.address or state.riding ~= false then return self:stop_scroll() end
    return page:choice(state, delta)
end

function pad:close_preview()
    if self.preview then pcall(self.preview.close, self.preview) end
    self.preview, self.preview_until = nil, nil
end

function pad:sample_preview(pc, selection)
    if selection ~= self.selection then
        self:close_preview()
        self.selection = selection
        if selection then self.preview_until = os.clock() + 0.6 end
    end
    if self.preview then
        if not self.preview:bound(pc) or not self.preview.panel:IsActivated()
            or adapter.selected_weapon_index(pc) ~= selection.index then self:close_preview() end
    elseif self.preview_until then
        if os.clock() > self.preview_until then return self:close_preview() end
        self.panel = hud.weapons(pc, self.panel, selection.address)
        if not self.panel or not self.panel:IsActivated() then return end
        local ctx = adapter.get_context()
        local state = ctx and adapter.tool_snapshot(ctx)
        if not state or state.address ~= selection.address or state.index ~= selection.index
            or state.selected ~= selection.id then return end
        local page = ui.page(state)
        if not page or not page.start_tools then return end
        page.panel, page.keyboard = self.panel, true
        self.preview = page
        local ok, err = pcall(page.tools, page, pc, state)
        if not ok then
            self:close_preview()
            log("Tool preview unavailable: %s", tostring(err))
        end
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
    if self.scroll then self.scroll.delta = 0 end
    self:close_preview()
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
    if choice then return "tool_" .. choice, press end
    if press.target then return "tool", press end
end

function pad:navigate(ctx)
    local press = self.press
    local page = press.page
    local tools_open = page.rows ~= nil
    local ok, live, stow = pcall(page.sample, page, ctx, adapter)
    if not ok then log("Tool palette unavailable: %s", tostring(live)) end
    if not ok or not live then return self:reset() end
    if press.keyboard then
        if not tools_open and page.rows then self:watch_scroll(ctx.pc) end
    elseif tools_open ~= (page.rows ~= nil) then
        -- Keep CommonUI consuming directions so they cannot reach spheres or building.
        press.shooter:SetDisableChangeWeaponFlag(self.tag, not tools_open)
    end
    if stow then
        press.stowing = true
        return "tool_" .. stow, press
    end
end

function pad:end_restored_aim()
    if self.restored_aim and adapter.same_grapple(self.restored_aim, self.restored_pc) then
        adapter.end_grapple_aim(self.restored_aim, log)
    end
    self.restored_aim, self.restored_pc = nil, nil
end

function pad:reset()
    self.scroll_tick = nil
    self:close_preview()
    self:stop_scroll()
    self:end_restored_aim()
    self:release()
    ui.hide()
    self.panel, self.hint_at, self.selection, self.escape = nil, nil, nil, nil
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
    if not self.lt and self.restored_aim then self:end_restored_aim() end
    self.wheel = false
    -- SU cancels on key-down, but Palworld opens Options on key-up.
    if self.escape and shortcuts.held(pc, "Escape") ~= true then
        local scope = self.escape
        self.escape = nil
        local menu = hud.find(pc, "WBP_InGameMainMenu_C", options)
        if menu and scope:matches(adapter.get_context()) then menu:Close() end
    end
    self:sample_preview(pc, cfg.utility_tools and not y and not press and not self.controller and direct.current() or nil)
    if press and press.keyboard then return self:sample_keyboard(pc, context) end
    if y == nil then return self:reset() end
    if cfg.utility_tools and (y or press) then
        self.stick, self.neutral, self.down_at = nil, false, nil
        local lt = self.lt
        if not press and not self.y_ready then return end
        self.y_ready = false
        if press and press.used then
            if not lt then press.allowed = false end
            if not lt and not y then self:release() self.y_ready = true end
            -- Restore after Y-up so the same release cannot also cycle the weapon
            -- or get consumed by the fishing rod's bait picker.
            if press.allowed and not y then
                if press.restore then return "resume", press end
                if press.y then
                    press.y = false
                    if press.released then return "previous", press end
                    press.released = true
                end
            elseif y then
                press.y = true
            end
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
        local now
        if not press then
            local owner = adapter.equipment_owner(pc, ctx.pawn)
            if not ue.valid(owner) or not ue.valid(owner.ShooterComponent) then return end
            local on_foot = ue.address(owner) == ctx.pawn_id
            local state = on_foot and adapter.tool_snapshot(ctx)
            local holding_tool = state and state.direct and state.index >= 6
            local hit = not lt and not wheel and not holding_tool and target(ctx, state)
            local grapple = cfg.grapple_hold_ms and on_foot and hold.plan(state, adapter.movement(ctx), true) ~= nil
            if lt and not grapple then return end
            now = grapple and input.frame_ms(pc)
            press = {pc=pc, shooter=owner.ShooterComponent, target=hit, allowed=true, gamepad=true,
                grapple=grapple, on_foot=on_foot, down_at=now}
            self.press = press
            if hit then press.shooter:SetDisableChangeWeaponFlag(self.tag, true) end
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
        if lt and y and press.grapple and cfg.grapple_hold_ms then
            -- Reserve the long press only. Palworld handles a short Y on release.
            if not press.aiming then
                press.aiming, press.target = true, nil
                press.shooter:SetDisableChangeWeaponFlag(self.tag, false)
                pc:SetDisableSelectingBulletFlag(self.tag, true)
            end
            if not press.down_at then return end
            now = now or input.frame_ms(pc)
            if not now or now - press.down_at < cfg.grapple_hold_ms then return end
            if press.page then press.page:close() press.page = nil end
            press.used, press.y = true, y
            press.shooter:SetDisableChangeWeaponFlag(self.tag, true)
            pc:SetDisableAimInputFlag(self.tag, true)
            return "grapple", press
        elseif press.aiming then
            self:release()
            self.y_ready = not y
        elseif not y then
            return self:commit(ctx)
        end
        return
    end
    self.y_ready = not y
    if cfg.utility_pals then return self:sample_stick(pc, context) end
end

return pad
