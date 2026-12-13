local widgets = require("SmartUtility.widgets")
local classifier = require("SmartUtility.pal_classifier")
local rgb = require("SmartUtility.slot_manager").srgb_to_linear
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local line, cap = rgb(166, 189, 195, 0.38), rgb(204, 221, 226, 0.72)
local white = rgb(240, 246, 247)
local RECIPE = "/Game/Pal/Blueprint/UI/CovertItemMenu/WBP_PalConvertItemMenu_RecipeSlotButton"

local function label(ui, value, x, y, width, height, size, color, left)
    local text = widgets.text(ui.tree, value, size, color, true)
    if valid(text) then
        if valid(ui.font_source) then
            pcall(function()
                text:SetFont(ui.font_source.Font)
                local font = text.Font
                font.Size = size
                text:SetFont(font)
            end)
        end
        pcall(function() text:SetJustification(left and 0 or 1) end)
        pcall(function() text:SetClipping(1) end)
        pcall(function() text:SetTextOverflowPolicy(1) end)
        add(ui.panel, text, x, y, width, height, 4)
    end
end

local function round(widget, property)
    if not valid(widget) then return end
    pcall(function()
        local brush = widget[property]
        brush.DrawAs = 4 -- RoundedBox
        brush.OutlineSettings.RoundingType = 1 -- HalfHeightRadius
        widget:SetBrush(brush)
    end)
end

local function rect(ui, color, x, y, w, h, z, circular)
    local border = widgets.border(ui.tree, color, true)
    if circular then round(border, "Background") end
    add(ui.panel, border, x, y, w, h, z)
    return border
end

local function portrait(ui, pal, x, y, size)
    local id = classifier.species(pal)
    local name = "T_" .. id .. "_icon_normal"
    local path = "/Game/Pal/Texture/PalIcon/Normal/" .. name .. "." .. name
    local texture = safe(function() return StaticFindObject(path) end)
    if not valid(texture) then
        pcall(function() LoadAsset(path) end)
        texture = safe(function() return StaticFindObject(path) end)
    end
    if not valid(texture) then return false end
    local image = widgets.construct(ui.tree, "/Script/UMG.Image")
    if not valid(image) then return false end
    local ok = pcall(function()
        image:SetBrushFromTexture(texture, false)
        image:SetVisibility(3)
    end)
    if ok then
        round(image, "Brush")
        add(ui.panel, image, x, y, size, size, 3)
    end
    return ok
end

local function saddle(ui, gear, x, y, size)
    local path = RECIPE .. ".WBP_PalConvertItemMenu_RecipeSlotButton_C"
    if not valid(safe(function() return StaticFindObject(path) end)) then pcall(function() LoadAsset(path) end) end
    local badge = widgets.blueprint(ui.pc, RECIPE)
    if not valid(badge) then return end
    -- UpdateSufficient normally computes this style from the recipe's ingredients.
    -- Keep the native 96x96 layout and Pal inset without subscribing to recipe updates.
    local ok = pcall(function()
        local item = FName(gear)
        local icon = badge.WBP_PalInGameMenuItemIcon
        icon:Setup(item)
        badge:SetPalGearIcon(item)
        icon:SetColorAndOpacity({ R = 0.4, G = 0.24, B = 0.24, A = 1 })
        badge.Image_Disable:SetVisibility(3)
        badge.CanvasPanelRarety:SetVisibility(1)
        badge.CanvasPanel_Num:SetVisibility(1)
        badge:SetVisibility(3)
        badge:SetRenderTransformPivot({ X = 0, Y = 0 })
        badge:SetRenderScale({ X = size / 96, Y = size / 96 })
    end)
    if ok and valid(add(ui.panel, badge, x, y, 96, 96, 4)) then return badge end
end

local function hit_area(ui, title, tooltip, x, y, width, height, click)
    local button = widgets.button(ui, title, click)
    if not valid(button) then return end
    -- Keep CommonUI hit testing active without painting a second caption over the portrait.
    pcall(function() button:SetRenderOpacity(0.001) end)
    if tooltip then pcall(function() button:SetToolTipText(FText(tooltip)) end) end
    add(ui.panel, button, x, y, width, height, 5)
    return button
end

local function header(ui, title, width, height, title_width)
    rect(ui, rgb(56, 68, 70), 0, 0, width, 28, 0)
    rect(ui, line, 0, 0, width, 1, 1)
    rect(ui, line, 0, 27, width, 1, 1)
    for _, x in ipairs({ 0, width - 2 }) do
        rect(ui, cap, x, 0, 2, 2, 2)
        rect(ui, cap, x, 26, 2, 2, 2)
        rect(ui, line, x == 0 and 0 or width - 6, 34, 6, 3, 1)
        rect(ui, line, x == 0 and 0 or width - 6, height - 3, 6, 3, 1)
    end
    label(ui, title, 14, 2, title_width or width - 24, 26, 14, white, true)
end

return { label = label, rect = rect, portrait = portrait, hit_area = hit_area, header = header, saddle = saddle }
