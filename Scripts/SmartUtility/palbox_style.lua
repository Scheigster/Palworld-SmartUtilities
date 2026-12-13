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

local function child_named(parent, name)
    if not valid(parent) then return end
    local count = safe(function() return parent:GetChildrenCount() end) or 0
    for i = 0, count - 1 do
        local child = safe(function() return parent:GetChildAt(i) end)
        if valid(child) and safe(function() return child:GetFName():ToString() end) == name then
            return child
        end
    end
end

-- These designer widgets are not all exposed as Blueprint properties.
local function party_head(ui)
    local root = safe(function() return ui.screen.WidgetTree.RootWidget end)
    if ui.team then return child_named(root, "TextHead") end
    local list = child_named(root, "PalList")
    return child_named(child_named(list, "CanvasPanel_2"), "PalListHead")
end

local function party_title(ui, title, source, width, height)
    local size, inset = ui.team and 14 or 12, ui.team and 12 or 14
    local tint = ui.team and rgb(166, 240, 255) or rgb(248, 255, 255)
    local text = widgets.text(ui.tree, title, size, tint, true)
    if not valid(text) then return end
    -- The native font material supplies the color. Tinting it again darkens the title.
    local copied = valid(source) and pcall(function()
        text:SetFont(source.Font)
        text:SetColorAndOpacity(source.ColorAndOpacity)
    end)
    if not copied then
        pcall(function()
            local font = text.Font
            if valid(ui.font_source) then font.FontObject = ui.font_source.Font.FontObject end
            font.TypefaceFontName = FName("Medium")
            font.LetterSpacing = 120
            text:SetFont(font)
        end)
    end
    local slot = add(ui.panel, text, inset, height / 2, width - inset * 2, height, 4)
    if valid(slot) then
        pcall(function() slot:SetAlignment({ X = 0, Y = 0.5 }) end)
        pcall(function() slot:SetAutoSize(true) end)
    end
end

local function party_header(ui, title)
    local width, height = ui.design.width, ui.design.height
    local head = ui.head
    local h = ui.team and 32 or 28
    local base = ui.team and rgb(35, 58, 61) or rgb(57, 68, 69)
    local corner = ui.team and rgb(248, 245, 239) or rgb(243, 242, 240, 0.5)
    rect(ui, base, 0, 0, width, h, 0)
    local frame = child_named(head, ui.team and "ListHeadBase_1" or "HeadFrame")
    local border = valid(frame) and rect(ui, rgb(255, 255, 255, 0), 0, 0, width, h, 1)
    if not valid(border) or not pcall(function()
        border:SetBrush(frame.Brush)
        border:SetBrushColor(frame.ColorAndOpacity)
    end) then
        local edge = ui.team and rgb(116, 131, 133) or rgb(83, 92, 93)
        rect(ui, edge, 0, 0, width, 1, 1)
        rect(ui, edge, 0, h - 1, width, 1, 1)
        rect(ui, edge, 0, 1, 1, h - 2, 1)
        rect(ui, edge, width - 1, 1, 1, h - 2, 1)
    end
    local inset, thickness = ui.team and 10 or 2, ui.team and 2 or 3
    local dash = ui.team and rgb(255, 255, 255) or rgb(242, 242, 241, 0.3)
    for _, x in ipairs({ 0, width - 2 }) do
        rect(ui, corner, x, 0, 2, 2, 2)
        rect(ui, corner, x, h - 2, 2, 2, 2)
        local dx = x == 0 and inset or width - inset - 6
        -- The party menu already draws ListDot_2 and ListDot_3 below this header.
        if not ui.team then rect(ui, dash, dx, 34, 6, thickness, 1) end
        rect(ui, dash, dx, height - thickness, 6, thickness, 1)
    end
    party_title(ui, title, child_named(head, ui.team and "Text_OtomoPalTitle" or "BP_PalTextBlock_C_115"), width, h)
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

return { label = label, rect = rect, portrait = portrait, hit_area = hit_area, header = header,
    party_head = party_head, party_header = party_header, saddle = saddle }
