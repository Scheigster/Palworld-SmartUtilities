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
local limits = { tap = 180, click = 300, gap = 300, hold = 350 }

function pad.open()
    return setmetatable({
        tag = FName("SmartUtilitiesGamepad"),
        scroll_tag = FName("SmartUtilitiesScroll"),
        ls = { KeyName = FName("Gamepad_LeftThumbstick") },
        scroll_up = { KeyName = FName("MouseScrollUp") },
        scroll_down = { KeyName = FName("MouseScrollDown") },
    }, pad)
end

function pad:release()
    local press = self.press
    self.press = nil
    if not press then
        return
    end
    press.allowed = false
    if press.page then
        pcall(press.page.close, press.page)
    end
    if ue.valid(press.shooter) then
        pcall(function()
            press.shooter:SetDisableChangeWeaponFlag(self.tag, false)
        end)
    end
    if ue.valid(press.pc) then
        pcall(function()
            press.pc:SetDisableAimInputFlag(self.tag, false)
        end)
        pcall(function()
            press.pc:SetDisableSelectingBulletFlag(self.tag, false)
        end)
    end
end

function pad:stop_scroll()
    local scroll = self.scroll
    self.scroll = nil
    if scroll and ue.valid(scroll.shooter) then
        pcall(function()
            scroll.shooter:SetDisableChangeWeaponFlag(self.scroll_tag, false)
        end)
    end
end

function pad:start_scroll(ctx, state, master)
    if self.press or not state or state.riding ~= false or not ui.page(state) then
        return
    end
    local shooter = ctx.pawn.ShooterComponent
    if
        not ue.valid(shooter)
        or not pcall(function()
            shooter:SetDisableChangeWeaponFlag(self.scroll_tag, true)
        end)
    then
        return
    end
    local pc = ctx.pc
    local scroll = { shooter = shooter, scope = sessions.capture(ctx), address = state.address, delta = 0 }
    self.scroll = scroll
    -- Wheel notches last only one frame.
    local function tick()
        if self.scroll ~= scroll or not shortcuts.held(pc, master) then
            return
        end
        if pc:WasInputKeyJustPressed(self.scroll_up) then
            scroll.delta = scroll.delta - 1
        end
        if pc:WasInputKeyJustPressed(self.scroll_down) then
            scroll.delta = scroll.delta + 1
        end
        ExecuteInGameThreadWithDelay(1, tick)
    end
    ExecuteInGameThreadWithDelay(1, tick)
end

function pad:scroll_choice(ctx)
    local scroll = self.scroll
    local delta = scroll.delta
    scroll.delta = 0
    if not scroll.scope:matches(ctx) then
        return self:stop_scroll()
    end
    local state = adapter.tool_snapshot(ctx)
    local page = ui.page(state)
    if not page or page.address ~= scroll.address or state.riding ~= false then
        return self:stop_scroll()
    end
    return page:choice(state, delta)
end

function pad:close_preview()
    if self.preview then
        pcall(self.preview.close, self.preview)
    end
    self.preview, self.preview_until = nil, nil
end

function pad:show_preview(pc, state, open)
    local page = ui.page(state)
    if not page or not (open or page.start_tools) then
        return
    end
    self:close_preview()
    page.panel, page.equipped = self.panel, state.index
    self.preview = page
    local ok, err = pcall(function()
        if open then
            local gauge = self.panel:GetOuter():GetOuter()
            if not self.panel:IsActivated() then
                gauge:EnableWeaponChangeList()
            end
            if not page:bound(pc) then
                return self:close_preview()
            end
            gauge:ResetDisableWeaponChangeTimer()
        end
        page:tools(pc, state, true)
    end)
    if not ok then
        self:close_preview()
        log("Tool preview unavailable: %s", tostring(err))
    end
end

function pad:preview_hold(ctx, state)
    local scroll = self.scroll
    if not scroll or not scroll.scope:matches(ctx) or scroll.address ~= state.address then
        return
    end
    -- Palworld binds the loadout only when the weapon list opens.
    self.panel = hud.find(ctx.pc, "WBP_Ingame_WeaponChange_C", function(panel)
        return ue.valid(panel:GetParent())
    end, self.panel)
    if self.panel then
        self:show_preview(ctx.pc, state, true)
    end
    return true
end

function pad:sample_preview(pc, selection)
    if selection ~= self.selection then
        self:close_preview()
        self.selection = selection
        if selection then
            self.preview_until = os.clock() + 0.6
        end
    end
    if self.preview then
        if
            not self.preview:bound(pc)
            or not self.preview.panel:IsActivated()
            or adapter.selected_weapon_index(pc) ~= self.preview.equipped
        then
            self:close_preview()
        end
    elseif self.preview_until then
        if os.clock() > self.preview_until then
            return self:close_preview()
        end
        self.panel = hud.weapons(pc, self.panel, selection.address)
        if not self.panel or not self.panel:IsActivated() then
            return
        end
        local ctx = adapter.get_context()
        local state = ctx and adapter.tool_snapshot(ctx)
        if
            not state
            or state.address ~= selection.address
            or state.index ~= selection.index
            or state.selected ~= selection.id
        then
            return
        end
        self:show_preview(pc, state)
    end
end

function pad:commit(ctx)
    local press = self.press
    local page = press.page
    local choice, weapon, state
    if page and (page.rows or page.cursor) then
        state = adapter.tool_snapshot(ctx)
        local _
        choice, _, weapon = page:choice(state)
    end
    self:release()
    self.y_ready = true
    if weapon then
        adapter.select_tool(state, weapon)
    end
    if choice then
        return "tool_" .. choice, press
    end
    if press.target then
        return "tool", press
    end
end

function pad:navigate(ctx)
    local press = self.press
    local page = press.page
    local locked = page.rows ~= nil or page.cursor ~= nil
    local ok, live, stow = pcall(page.sample, page, ctx, adapter)
    if not ok then
        log("Tool palette unavailable: %s", tostring(live))
    end
    if not ok or not live then
        return self:reset()
    end
    if locked ~= (page.rows ~= nil or page.cursor ~= nil) then
        -- Keep CommonUI consuming directions so they cannot reach spheres or building.
        press.shooter:SetDisableChangeWeaponFlag(self.tag, not locked)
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
    self:close_preview()
    self:stop_scroll()
    self:end_restored_aim()
    self:release()
    ui.hide()
    self.panel, self.hint_at, self.selection = nil, nil, nil
    self.y_ready = false
    self:drop_stick()
end

function pad:drop_stick(neutral)
    self.stick, self.stick_ctx, self.down_at = nil, nil, nil
    self.neutral = neutral
end

-- A full context searches every Unreal object. Pay for it on each press only.
-- The caller reads another one before acting.
function pad:sample_stick(pc, context, unchanged)
    local ls = shortcuts.held(pc, "Gamepad_LeftThumbstick")
    if ls == nil then
        return self:reset()
    end
    local quick = (not ls or self.down_at ~= nil) and input.both_edges(pc, self.ls)
    if not self.stick and ls and not self.neutral then
        return
    end
    if not self.stick and not ls and not quick then
        self.neutral = true
        return
    end
    local now = input.frame_ms(pc)
    local ctx = self.stick_ctx
    if now and (not self.stick or quick or (ls and not self.down_at)) then
        ctx = context()
    elseif not now or not unchanged(pc, ctx) then
        ctx = nil
    end
    if not ctx then
        return self:drop_stick(false)
    end
    self.stick_ctx = ctx
    local mode = input.dash_hold()
    if not self.stick then
        if not self.neutral or mode == nil then
            self.stick_ctx = nil
            return
        end
        self.stick, self.mode, self.down_at = gestures.button(limits), mode, nil
        self.neutral = false
    elseif mode ~= self.mode then
        return self:drop_stick(not ls)
    end
    local gesture, tracking = self.stick(now, ls, quick)
    if not ls then
        self.down_at = nil
    elseif not self.down_at or quick then
        self.down_at = now
    end
    -- A sustained hold-to-sprint is no longer a candidate for either click.
    if not tracking or (ls and mode and now - self.down_at > limits.click) then
        self:drop_stick(not ls)
    end
    if gesture == "double" then
        return "air"
    end
    if gesture == (mode and "tap" or "hold") then
        return "mount"
    end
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
    if self.hint_at and now < self.hint_at then
        return
    end
    self.hint_at = now + 0.15
    local ctx = context()
    local plan = ctx and hold.plan(adapter.tool_snapshot(ctx), adapter.movement(ctx), true)
    if plan and plan.borrowed then
        return ui.hint(pc, lang, false)
    end
    ui.hide()
end

function pad:sample(pc, cfg, context, unchanged, target, lang)
    local press = self.press
    local y = shortcuts.held(pc, "Gamepad_FaceButton_Top")
    self.lt = shortcuts.held(pc, "Gamepad_LeftTrigger")
    if not self.lt and self.restored_aim then
        self:end_restored_aim()
    end
    self.wheel = false
    self:sample_preview(
        pc,
        cfg.utility_tools and not y and not press and not self.controller and direct.current() or nil
    )
    if y == nil then
        return self:reset()
    end
    if cfg.utility_tools and (y or press) then
        self:drop_stick(false)
        local lt = self.lt
        if not press and not self.y_ready then
            return
        end
        self.y_ready = false
        if press and press.used then
            if not lt then
                press.allowed = false
            end
            if not lt and not y then
                self:release()
                self.y_ready = true
            end
            -- Restore after Y-up so the same release cannot also cycle the weapon
            -- or get consumed by the fishing rod's bait picker.
            if press.allowed and not y then
                if press.restore then
                    return "resume", press
                end
                if press.y then
                    press.y = false
                    if press.released then
                        return "previous", press
                    end
                    press.released = true
                end
            elseif y then
                press.y = true
            end
            return
        end
        local ctx = context()
        if
            not ctx
            or lt == nil
            or shortcuts.held(pc, "Gamepad_RightShoulder") ~= false
            or shortcuts.held(pc, "Gamepad_LeftShoulder") ~= false
        then
            return self:reset()
        end
        self.panel = hud.find(pc, "WBP_Ingame_WeaponChange_C", nil, self.panel)
        local wheel = self.panel and self.panel:IsActivated()
        if wheel == nil then
            return self:reset()
        end
        -- A keyboard preview can stay visible for the entire Y tap.
        if wheel and not (press and press.page) and not pc:IsSelectingBullet() then
            wheel = false
        end
        self.wheel = wheel
        local now
        if not press then
            local owner = adapter.equipment_owner(pc, ctx.pawn)
            if not ue.valid(owner) or not ue.valid(owner.ShooterComponent) then
                return
            end
            local on_foot = ue.address(owner) == ctx.pawn_id
            local state = on_foot and adapter.tool_snapshot(ctx)
            local hit = not lt and not wheel and target(ctx, state)
            local grapple = cfg.grapple_hold_ms and on_foot and hold.plan(state, adapter.movement(ctx), true) ~= nil
            if lt and not grapple then
                return
            end
            now = grapple and input.frame_ms(pc)
            press = {
                pc = pc,
                shooter = owner.ShooterComponent,
                target = hit,
                allowed = true,
                gamepad = true,
                grapple = grapple,
                on_foot = on_foot,
                down_at = now,
            }
            self.press = press
            if hit then
                press.shooter:SetDisableChangeWeaponFlag(self.tag, true)
            end
        elseif wheel and press.target then
            press.target = nil
            press.shooter:SetDisableChangeWeaponFlag(self.tag, false)
        end
        if wheel and y and press.on_foot and not lt and not self.no_pages and not press.no_page then
            if not press.page then
                press.page = ui.page(adapter.tool_snapshot(ctx))
                if press.page then
                    press.page.panel, press.page.lang = self.panel, lang
                    pc:SetDisableSelectingBulletFlag(self.tag, true)
                else
                    press.no_page = true
                end
            end
            if press.page then
                return self:navigate(ctx)
            end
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
            if not press.down_at then
                return
            end
            now = now or input.frame_ms(pc)
            if not now or now - press.down_at < cfg.grapple_hold_ms then
                return
            end
            if press.page then
                press.page:close()
                press.page = nil
            end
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
    if cfg.utility_pals then
        return self:sample_stick(pc, context, unchanged)
    end
end

return pad
