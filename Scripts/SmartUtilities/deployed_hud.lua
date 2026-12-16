local adapter = require("SmartUtilities.ue4ss_adapter")
local manager = require("SmartUtilities.slot_manager")
local status = require("SmartUtilities.pal_status")
local style = require("SmartUtilities.palbox_style")
local widgets = require("SLib.widgets")
local rgb = require("SLib.color").srgb_to_linear
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local hud = {}
local current, skip = nil, 0

function hud.target(ctx, base)
    if not ctx or adapter.cursor_menu_open(ctx) or adapter.menu_stashed(ctx) or adapter.in_transition(ctx)
        or safe(function() return ctx.pc.MyHUD:IsAnyOverlayUIActive() end)
        or not adapter.layout_matches(ctx, base) then return end
    local motion = adapter.movement(ctx)
    if motion.riding == nil or motion.spawned == nil then return end
    local key = manager.smart(motion, false, base)
    if key == "recall" then
        local pal = adapter.deployed_mount(ctx, base)
        if pal then return { primary = pal, deployed = true } end
        return
    end
    local primary = adapter.mount_candidate(ctx, key, base)
    local double = adapter.mount_candidate(ctx, manager.smart(motion, true, base), base)
    if primary or double then return { primary = primary, double = double } end
end

function hud.reset()
    if current and valid(current.panel) then pcall(function() current.panel:RemoveFromParent() end) end
    current, skip = nil, 0
end

local function keycap(ui, caption, center, double)
    if not caption then return end
    local suffix = ({ Ctrl = "Ctrl", Shift = "Shift", Alt = "Alt" })[caption]
        or caption:match("^[A-Z0-9]$")
    local ink, paper = rgb(57, 65, 66), rgb(220, 244, 249)
    if suffix then
        local asset = "T_KeyGuide_Keyboard_" .. suffix
        local texture = safe(function()
            return StaticFindObject("/Game/Pal/Texture/UI/KeyGuide/keyboard/" .. asset .. "." .. asset)
        end)
        if valid(texture) then
            local image = widgets.construct(ui.tree, "/Script/UMG.Image")
            local x = center - (double and 28 or 16)
            if valid(image) and pcall(function() image:SetBrushFromTexture(texture, false) end)
                and valid(add(ui.panel, image, x, -34, 32, 32, 3)) then
                if double then
                    style.rect(ui, paper, center + 5, -27, 21, 18, 3)
                    style.label(ui, "×2", center + 15, -19, 0, 0, 11, ink)
                end
                return
            end
        end
    end
    local text = caption .. (double and " ×2" or "")
    local width = math.max(36, #text * 9 + 8)
    style.rect(ui, paper, center - width / 2, -30, width, 22, 3)
    style.label(ui, text, center, -19, 0, 0, 12, ink)
end

local function portrait(ui, pal, center, size, double)
    if not pal then return end
    local x, y = center - size / 2, 32 - size / 2
    local slot = style.portrait(ui, pal, x, y, size)
    if pal.dead or ui.deployed then
        status.decorate(ui, ui.gauge, slot, x, y, size, pal.dead)
    end
    keycap(ui, ui.caption, center, double)
    return status.bar(ui, ui.gauge.ProgressBar_HPGauge, x, y + size + 7, size, 5)
end

local function identity(pal)
    return pal and pal.stable_id .. tostring(pal.dead)
end

local function build(ctx, target, gauge, caption)
    local tree = safe(function() return gauge.WidgetTree end)
    local parent = valid(tree) and safe(function() return tree.RootWidget end)
    if not valid(parent) then return end
    local panel = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    if not valid(panel) then return end
    local ui = { pc = ctx.pc, tree = tree, panel = panel, gauge = gauge, token = ctx.token, owner = ctx.controller_id,
        caption = caption, deployed = target.deployed, primary = identity(target.primary), double = identity(target.double) }
    panel:SetVisibility(3)
    ui.hp = portrait(ui, target.primary, 32, 64, false)
    ui.air_hp = portrait(ui, target.double, target.primary and 110 or 32, 46, true)
    -- The right cycle key ends at x=288 in the native gauge's local canvas.
    if not valid(add(parent, panel, 308, 28, 134, 76, 3)) then return end
    -- Activation can leave the mount portrait on top of the selected combat Pal's name.
    if target.deployed then pcall(function() gauge["Update Otomo List"]() end) end
    return ui
end

function hud.sample(ctx, cfg)
    if not ctx or not valid(ctx.pawn) or not valid(ctx.holder) or adapter.cursor_menu_open(ctx) then
        return hud.reset()
    end
    local index = adapter.spawned_slot(ctx.holder)
    local swimming = adapter.swimming(ctx)
    if current and (current.token ~= ctx.token or current.owner ~= ctx.controller_id
        or not valid(current.gauge) or not valid(current.panel)
        or not valid(safe(function() return current.gauge:GetParent() end))) then hud.reset() end
    if skip > 0 and (not current or (current.index == index and current.swimming == swimming)) then
        skip = skip - 1
        return
    end
    local target = hud.target(ctx, cfg.base_party_size)
    local caption = cfg.gestures and cfg.caption or cfg.hints.smart
    if current and (not target or current.primary ~= identity(target.primary) or current.double ~= identity(target.double)
        or current.deployed ~= target.deployed or current.caption ~= caption) then
        hud.reset()
    end
    skip = 9
    if not target then return end
    if not current then
        local gauge = status.gauge(ctx.pc)
        if not gauge then return end
        current = build(ctx, target, gauge, caption)
    end
    if not current then return end
    current.index, current.swimming = index, swimming
    if target.primary then status.update(current.hp, adapter.vitals(target.primary).hp) end
    if target.double then status.update(current.air_hp, adapter.vitals(target.double).hp) end
end

return hud
