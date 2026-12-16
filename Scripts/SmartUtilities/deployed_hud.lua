local adapter = require("SmartUtilities.ue4ss_adapter")
local slots = require("SmartUtilities.slot_definitions")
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
        or adapter.movement(ctx).riding ~= false then return end
    return adapter.deployed_mount(ctx, base)
end

function hud.reset()
    if current and valid(current.panel) then pcall(function() current.panel:RemoveFromParent() end) end
    current, skip = nil, 0
end

local function keycap(ui, caption)
    if not caption then return end
    local suffix = ({ Ctrl = "Ctrl", Shift = "Shift", Alt = "Alt" })[caption]
        or caption:match("^[A-Z0-9]$")
    if suffix then
        local asset = "T_KeyGuide_Keyboard_" .. suffix
        local texture = safe(function()
            return StaticFindObject("/Game/Pal/Texture/UI/KeyGuide/keyboard/" .. asset .. "." .. asset)
        end)
        if valid(texture) then
            local image = widgets.construct(ui.tree, "/Script/UMG.Image")
            if valid(image) and pcall(function() image:SetBrushFromTexture(texture, false) end)
                and valid(add(ui.panel, image, 14, -34, 32, 32, 3)) then return end
        end
    end
    local width = math.max(36, #caption * 9 + 8)
    style.rect(ui, rgb(220, 244, 249), 30 - width / 2, -30, width, 22, 3)
    style.label(ui, caption, 30, -19, 0, 0, 12, rgb(57, 65, 66))
end

local function build(ctx, pal, gauge, caption)
    local tree = safe(function() return gauge.WidgetTree end)
    local parent = valid(tree) and safe(function() return tree.RootWidget end)
    if not valid(parent) then return end
    local panel = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    if not valid(panel) then return end
    local ui = { pc = ctx.pc, tree = tree, panel = panel, gauge = gauge, id = pal.stable_id,
        index = pal.slot_index, caption = caption, token = ctx.token }
    panel:SetVisibility(3)
    style.portrait(ui, pal, 0, 0, 60)
    status.ring(ui, gauge, 0, 0, 60)
    ui.hp = status.bar(ui, gauge.ProgressBar_HPGauge, 0, 68, 60, 5)
    keycap(ui, caption)
    -- The right cycle key ends at x=288 in the native gauge's local canvas.
    if not valid(add(parent, panel, 308, 30, 60, 74, 3)) then return end
    -- Activation can leave the mount portrait on top of the selected combat Pal's name.
    pcall(function() gauge["Update Otomo List"]() end)
    return ui
end

function hud.sample(pc, cfg)
    local holder = valid(pc) and safe(function() return pc.BP_OtomoPalHolderComponent end)
    local index = adapter.spawned_slot(holder)
    if not slots.mount_at(index, cfg.base_party_size) or safe(function() return pc.bShowMouseCursor or pc:IsRiding() end) then
        return hud.reset()
    end
    if current and (current.index ~= index or not valid(current.gauge) or not valid(current.panel)
        or not valid(safe(function() return current.gauge:GetParent() end))) then hud.reset() end
    if skip > 0 then skip = skip - 1 return end
    skip = 9
    local ctx = adapter.get_context()
    local pal = hud.target(ctx, cfg.base_party_size)
    if not pal or ctx.controller_id ~= widgets.address(pc) then
        if current then hud.reset() end
        return
    end
    local caption = cfg.gestures and cfg.caption or cfg.hints.smart
    if current and (current.id ~= pal.stable_id or current.token ~= ctx.token or current.caption ~= caption) then
        hud.reset()
    end
    if not current then
        local gauge = status.gauge(pc)
        if not gauge then return end
        current = build(ctx, pal, gauge, caption)
    end
    if current then status.update(current.hp, adapter.vitals(pal).hp) end
end

return hud
