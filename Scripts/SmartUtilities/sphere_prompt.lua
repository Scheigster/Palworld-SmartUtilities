local input = require("SLib.input")
local controls = require("SLib.pal_controls")
local widgets = require("SLib.widgets")
local anchors = require("SLib.hud")
local ue = require("SLib.ue4ss_read")
local srgb = require("SLib.color").srgb_to_linear
local t = require("SmartUtilities.i18n").t
local valid = widgets.valid
local prompt = {}
local ui, retry, warned
local collapsed, passive = 1, 3

-- EnemyGauge local coordinates. The level starts at x=30 and the IVs at x=140.
local left, top, width, height = 30, 38, 100, 27

-- UE4SS needs plain components when nesting a linear color inside a SlateColor.
local function tint(image)
    local c = image.ColorAndOpacity
    return { R = c.R, G = c.G, B = c.B, A = c.A }
end

local function build(gauge, boss_bar)
    local tree = gauge.WidgetTree
    if not valid(tree) or not valid(tree.RootWidget) then
        return
    end
    local panel, base, outline = tree.RootWidget, gauge.Image_Base, gauge.Image_Frame
    if boss_bar then
        local stats = gauge.Overlay_Potencial
        panel = stats:GetParent()
        for i = 0, stats:GetChildrenCount() - 1 do
            local child = stats:GetChildAt(i)
            local name = child:GetFName():ToString()
            if name == "Image_Base" then
                base = child
            end
            if name == "Image_Frame" then
                outline = child
            end
        end
    end
    if not valid(base) or not valid(outline) then
        return
    end
    local row = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    if not row then
        return
    end
    row:SetVisibility(collapsed)
    local function add(child, x, y, w, h, z)
        return assert(widgets.add(row, child, x, y, w, h, z))
    end
    local function image(source, x, y, w, h, z)
        local widget = assert(widgets.construct(tree, "/Script/UMG.Image"))
        if source then
            widget:SetBrush(source.Brush)
            widget:SetColorAndOpacity(tint(source))
            widget:SetRenderOpacity(source.RenderOpacity)
        end
        add(widget, x, y, w, h, z)
        return widget
    end
    local function text(source, x, w)
        local label = assert(widgets.text(tree, "", 12, srgb(255, 255, 255), true))
        label:SetFont(source.Font)
        label:SetJustification(1)
        local slot = add(label, x, height / 2, w, height, 3)
        slot:SetAlignment({ X = 0.5, Y = 0.5 })
        slot:SetAutoSize(true)
        return label
    end
    local blur = widgets.construct(tree, "/Script/UMG.BackgroundBlur")
    if blur then
        blur:SetBlurStrength(2)
        add(blur, 1, 1, width - 2, height - 2, 0)
    end
    image(base, 1, 1, width - 2, height - 2, 1)
    local frame = image(outline, 0, 0, width, height, 2)
    local plate = widgets.border(tree, srgb(218, 248, 255), true)
    add(plate, 6, 5, 20, 17, 2)
    local key = text(gauge.BPPalTextBlock_HP, 16, 20)
    local font = key.Font
    font.Size = 10
    key:SetFont(font)
    key:SetColorAndOpacity({ SpecifiedColor = srgb(33, 50, 59), ColorUseRule = 0 })
    local check =
        controls.image_for({ tree = tree }, "/Game/Pal/Texture/UI/IngameMenu/T_prt_mission_check", srgb(80, 255, 125))
    if check then
        add(check, 5, 5, 22, 16, 3)
        check:SetVisibility(collapsed)
    end
    local icon = image(nil, 30, 2, 23, 23, 3)
    local label = text(gauge.BPPalTextBlock_HP, 75, 44)
    local slot = widgets.add(panel, row, left, top, width, height, 1)
    if not valid(slot) then
        return
    end
    if boss_bar then
        slot:SetAnchors({ Minimum = { X = 0, Y = 0.5 }, Maximum = { X = 0, Y = 0.5 } })
        slot:SetPosition({ X = 4, Y = -3 })
    end
    return {
        root = row,
        slot = slot,
        gauge = gauge,
        plate = plate,
        key = key,
        icon = icon,
        label = label,
        check = check,
        frame = frame,
        color = tint(outline),
    }
end

function prompt.hide()
    if ui and ui.claim then
        ui.claim:release()
        ui.claim = nil
    end
    if ui and ui.visible and valid(ui.root) then
        pcall(function()
            ui.root:SetVisibility(collapsed)
        end)
        ui.visible = false
    end
end

function prompt.reset()
    prompt.hide()
    if ui and valid(ui.root) then
        pcall(function()
            ui.root:RemoveFromParent()
        end)
    end
    ui, retry, warned = nil, nil, nil
end

local function fit(label, limit)
    label:ForceLayoutPrepass()
    local size = label:GetDesiredSize()
    local scale = math.min(1, limit / math.max(1, size.X))
    label:SetRenderScale({ X = scale, Y = scale })
end

function prompt.rate_text(lang, rate, exact)
    local number = rate > 0 and rate < 0.01 and "< 1" or tostring(math.floor(rate * 100 + 0.5))
    return (exact and "" or "≈ ") .. t(lang, "sphere_rate", number)
end

local function update(target, choice, lang, caption, load_texture, controller)
    local gauge = target.gauge
    if not valid(gauge) then
        return
    end
    if ui and (not valid(ui.root) or not valid(ui.slot) or ue.address(ui.gauge) ~= ue.address(gauge)) then
        prompt.reset()
    end
    if not ui then
        ui = assert(build(gauge, target.boss_bar), "EnemyGauge unavailable")
    end
    if not ui.claim then
        ui.claim = anchors.claim(gauge, "gauge")
        if not ui.claim then
            return
        end
    end
    if not target.boss_bar then
        local state = gauge.WBP_MainMenu_Pal_State
        local y = valid(state) and state:IsVisible() and 73 or top
        if ui.y ~= y then
            ui.slot:SetPosition({ X = left, Y = y })
            ui.y = y
        end
    end
    if ui.sphere_id ~= choice.id then
        ui.has_icon = load_texture(ui.icon, choice.id) == true
        ui.icon:SetVisibility(ui.has_icon and passive or collapsed)
        ui.sphere_id = choice.id
    end
    local rate = prompt.rate_text(lang, choice.rate, choice.exact)
    local text = ui.has_icon and rate or t(lang, "sphere_prompt", t(lang, choice.key), rate)
    if ui.text ~= text then
        ui.label:SetText(FText(text))
        ui.label.Slot:SetPosition({ X = ui.has_icon and 75 or 64, Y = height / 2 })
        fit(ui.label, ui.has_icon and 44 or 68)
        ui.text = text
    end
    local mode = choice.already_selected and "selected"
        or choice.manual and "hidden"
        or controller and "gamepad"
        or "keyboard"
    if ui.mode ~= mode then
        ui.guide = input.keycap(
            gauge:GetOwningPlayer(),
            ui.root,
            ui.key,
            ui.plate,
            ui.guide,
            mode == "gamepad" and "SphereChange",
            4,
            1,
            24
        )
        if mode == "selected" or mode == "hidden" then
            ui.key:SetVisibility(collapsed)
            ui.plate:SetVisibility(collapsed)
        end
        if ui.check then
            ui.check:SetVisibility(mode == "selected" and passive or collapsed)
        end
        ui.mode = mode
    end
    if ui.caption ~= caption then
        ui.key:SetText(FText(caption))
        fit(ui.key, 18)
        ui.caption = caption
    end
    local low = choice.below_target == true
    if ui.low ~= low then
        local color = low and srgb(255, 194, 80) or ui.color
        ui.frame:SetColorAndOpacity(color)
        ui.label:SetColorAndOpacity({ SpecifiedColor = color, ColorUseRule = 0 })
        ui.low = low
    end
    if not ui.visible then
        ui.root:SetVisibility(passive)
    end
    ui.visible = true
    return true
end

function prompt.show(target, choice, lang, log, caption, load_texture, controller)
    if retry and os.clock() < retry then
        return false
    end
    local ok, shown = pcall(update, target, choice, lang, caption or "2", load_texture, controller)
    if not ok then
        if not warned then
            log("Sphere prompt unavailable: %s", tostring(shown))
        end
        prompt.reset()
        retry, warned = os.clock() + 1, true
    elseif not shown then
        prompt.hide()
    end
    return ok and shown == true
end

return prompt
