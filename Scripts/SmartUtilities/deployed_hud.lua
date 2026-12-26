local ue = require("SLib.ue4ss_read")
local input = require("SLib.input")
local t = require("SmartUtilities.i18n").t
local adapter = require("SmartUtilities.ue4ss_adapter")
local manager = require("SmartUtilities.slot_manager")
local status = require("SLib.pal_status")
local anchors = require("SLib.hud")
local controls = require("SLib.pal_controls")
local widgets = require("SLib.widgets")
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local hud = {}
local current, skip = nil, 0

local function flight_target(ctx, cfg)
    local key = "flying_mount"
    local pal = adapter.mount_candidate(ctx, key, cfg.base_party_size)
    if not pal or pal.dead or not pal.stable_id then
        return
    end
    -- The session poll replaces ctx. Avoid a full party and saddle scan on every HUD update.
    if ctx.flight_candidate ~= pal.stable_id then
        local state, target = adapter.mount_state(ctx, key, cfg)
        ctx.flight_available = target
            and target.stable_id == pal.stable_id
            and not (cfg.block_in_arena and adapter.is_in_arena())
            and not manager.validate(key, target, cfg, state, true)
        ctx.flight_candidate = pal.stable_id
    end
    if ctx.flight_available then
        return pal
    end
end

function hud.target(ctx, cfg)
    local base = cfg.base_party_size
    if
        not ctx
        or adapter.cursor_menu_open(ctx)
        or adapter.menu_stashed(ctx)
        or adapter.in_transition(ctx)
        or safe(function()
            return ctx.pc.MyHUD:IsAnyOverlayUIActive()
        end)
        or not adapter.layout_matches(ctx, base)
    then
        return
    end
    local motion = adapter.movement(ctx)
    if motion.riding == nil or motion.spawned == nil then
        return
    end
    local key = manager.smart(motion, false, base)
    if key == "recall" then
        local pal = adapter.deployed_mount(ctx, base)
        if pal then
            local flight = manager.smart(motion, true, base) == "flying_mount"
            return { primary = pal, deployed = true, double = flight and flight_target(ctx, cfg) or nil }
        end
        return
    end
    local primary = adapter.mount_candidate(ctx, key, base)
    local double = adapter.mount_candidate(ctx, manager.smart(motion, true, base), base)
    if primary or double then
        return { primary = primary, double = double }
    end
end

function hud.reset()
    if current then
        current.claim:release()
    end
    if current and valid(current.panel) then
        pcall(function()
            current.panel:RemoveFromParent()
        end)
    end
    current, skip = nil, 0
end

local size = 32
local function portrait(ui, pal, center, double)
    if not pal then
        return
    end
    local x, y = ui.portrait_x, center - size / 2
    local slot = controls.portrait(ui, pal, x, y, size)
    if not valid(slot) then
        return
    end
    -- SetupByCharacterID already applied rarity marks before returning the slot.
    for _, field in ipairs({ "Image_Strong", "Image_Rare", "Image_Mutant" }) do
        pcall(function()
            slot[field]:SetVisibility(1)
        end)
    end
    if pal.dead then
        pcall(function()
            slot.Image_PalDying:SetVisibility(3)
        end)
    elseif ui.deployed and not double then
        status.ring(ui, ui.gauge, x, y, size)
    end
    if ui.caption then
        controls.keycap(ui, x - 8 - ui.key_width, center)
        if double then
            controls.keycap(ui, 0, center)
        elseif ui.gesture then
            controls.label(
                ui,
                ui.gesture,
                x - 8 - ui.key_width / 2,
                center + 17,
                0,
                0,
                10,
                { R = 1, G = 1, B = 1, A = 1 }
            )
        end
    end
    return status.bar(ui, ui.gauge.ProgressBar_HPGauge, x + 1, y + size + 4, size - 2, 2.5)
end

local function identity(pal)
    return pal and pal.stable_id .. tostring(pal.dead)
end

local function build(ctx, target, gauge, caption, gesture, texture)
    local tree = safe(function()
        return gauge.WidgetTree
    end)
    local parent = valid(tree) and safe(function()
        return tree.RootWidget
    end)
    if not valid(parent) then
        return
    end
    local panel = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    if not valid(panel) then
        return
    end
    local ui = {
        pc = ctx.pc,
        tree = tree,
        panel = panel,
        gauge = gauge,
        token = ctx.token,
        owner = ctx.controller_id,
        caption = caption,
        deployed = target.deployed,
        primary = identity(target.primary),
        double = identity(target.double),
    }
    panel:SetVisibility(3)
    ui.gesture, ui.texture = gesture, texture or controls.key_texture(caption)
    ui.key_width = valid(ui.texture) and 25 or math.max(25, #(caption or "") * 7 + 7)
    ui.portrait_x = caption and (8 + ui.key_width + (target.double and ui.key_width + 2 or 0)) or 0
    local paired = target.primary and target.double
    ui.hp = portrait(ui, target.primary, paired and 16 or 40, false)
    ui.air_hp = portrait(ui, target.double, paired and 64 or 40, true)
    -- The right cycle key ends at x=288 in the native gauge's local canvas.
    if not valid(add(parent, panel, 300, 20, ui.portrait_x + size, 87, 3)) then
        return
    end
    ui.claim = anchors.claim(gauge, "party")
    if not ui.claim then
        pcall(function()
            panel:RemoveFromParent()
        end)
        return
    end
    -- Activation can leave the mount portrait on top of the selected combat Pal's name.
    if target.deployed then
        pcall(function()
            gauge["Update Otomo List"]()
        end)
    end
    return ui
end

function hud.sample(ctx, cfg, controller, lang)
    if not ctx or not valid(ctx.pawn) or not valid(ctx.holder) or adapter.cursor_menu_open(ctx) then
        return hud.reset()
    end
    if not current and skip > 0 then
        skip = skip - 1
        return
    end
    local index = adapter.spawned_slot(ctx.holder)
    local swimming = adapter.swimming(ctx)
    if
        current
        and (
            current.token ~= ctx.token
            or current.owner ~= ctx.controller_id
            or not valid(current.panel)
            or not anchors.owned(current.gauge, ctx.pc)
            or not status.visible_gauge(current.gauge)
        )
    then
        hud.reset()
    end
    if
        current
        and skip > 0
        and current.controller == controller
        and current.index == index
        and current.swimming == swimming
    then
        skip = skip - 1
        return
    end
    local target = hud.target(ctx, cfg)
    local caption = cfg.gestures and cfg.caption or cfg.hints.smart
    local gesture, texture
    if controller and target then
        caption = "L3"
        gesture = t(lang, input.dash_hold() and "stick_tap" or "stick_hold")
        texture = input.stick_texture(ctx.pc)
    end
    if
        current
        and (
            not target
            or current.primary ~= identity(target.primary)
            or current.double ~= identity(target.double)
            or current.deployed ~= target.deployed
            or current.caption ~= caption
            or current.gesture ~= gesture
            or (controller and ue.address(current.texture) ~= ue.address(texture))
        )
    then
        hud.reset()
    end
    skip = 9
    if not target then
        return
    end
    if not current then
        local gauge = status.gauge(ctx.pc)
        if not gauge then
            return
        end
        current = build(ctx, target, gauge, caption, gesture, texture)
    end
    if not current then
        return
    end
    current.controller = controller
    current.index, current.swimming = index, swimming
    if target.primary then
        status.update(current.hp, adapter.vitals(target.primary).hp)
    end
    if target.double then
        status.update(current.air_hp, adapter.vitals(target.double).hp)
    end
end

return hud
