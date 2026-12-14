local widgets = require("SmartUtility.widgets")
local ue = require("SmartUtility.ue4ss_read")
local srgb = require("SmartUtility.slot_manager").srgb_to_linear
local t = require("SmartUtility.i18n").t
local valid = widgets.valid
local prompt = {}
local ui, retry, warned
local width, height = 256, 40
local collapsed, passive = 1, 3

local function build(pc, caption)
    local lib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
    local class = StaticFindObject("/Script/UMG.UserWidget")
    local layout = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
    if not valid(lib) or not valid(class) or not valid(layout) then return end
    local root = lib:Create(pc, class, pc)
    if not valid(root) or not valid(root.WidgetTree) then return end
    local tree = root.WidgetTree
    local canvas = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    local row = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    if not canvas or not row then return end
    tree.RootWidget = canvas
    local slot = widgets.add(canvas, row, 0, 0, width, height)
    if not valid(slot) then return end
    local function rect(color, x, y, w, h, z)
        local b = widgets.border(tree, color, true)
        widgets.add(row, b, x, y, w, h, z)
        return b
    end
    local blur = widgets.construct(tree, "/Script/UMG.BackgroundBlur")
    if blur then
        pcall(function() blur:SetBlurStrength(6) end)
        widgets.add(row, blur, 0, 0, width, height, 0)
    end
    rect(srgb(24, 34, 48, 0.62), 0, 0, width, height, 1)
    local white, teal = srgb(229, 251, 255), srgb(9, 130, 148)
    rect(white, 0, 0, 2, height, 2)
    local accents = { rect(teal, 54, 0, 2, height, 2) }
    for _, y in ipairs({ 0, height - 3 }) do
        accents[#accents + 1] = rect(teal, 2, y, 6, 3, 2)
        accents[#accents + 1] = rect(teal, 48, y, 6, 3, 2)
        rect(white, 54, y, 2, 3, 3)
    end
    rect(srgb(217, 247, 255), 10, 9, 36, 22, 2)
    local key = widgets.text(tree, caption, 12, srgb(57, 65, 66), true)
    local label = widgets.text(tree, "", 14, srgb(248, 251, 255), true)
    if not key or not label then return end
    pcall(function() key:SetJustification(1) end)
    pcall(function() label:SetShadowOffset({ X = 1, Y = 1 }) end)
    if not valid(widgets.add(row, key, 10, 10, 36, 22, 3))
        or not valid(widgets.add(row, label, 66, 8, width - 70, 28, 3)) then return end
    root:SetVisibility(collapsed)
    root:AddToViewport(15)
    return { root = root, slot = slot, label = label, key = key, layout = layout, accents = accents }
end

local function set_accent(ui_state, low)
    if ui_state.low == low then return end
    local color = low and srgb(214, 149, 44) or srgb(9, 130, 148)
    for _, border in ipairs(ui_state.accents or {}) do
        if valid(border) then pcall(function() border:SetBrushColor(color) end) end
    end
    ui_state.low = low
end

function prompt.hide()
    if ui and ui.visible and valid(ui.root) then
        pcall(function() ui.root:SetVisibility(collapsed) end)
        ui.visible = false
    end
end

function prompt.reset()
    if ui and valid(ui.root) then pcall(function() ui.root:RemoveFromParent() end) end
    ui, retry, warned = nil, nil, nil
end

function prompt.show(pc, target, choice, lang, log, caption)
    if retry and retry > 0 then
        retry = retry - 1
        return
    end
    local ok, shown = pcall(function()
        if not valid(pc) or not target or not target.point or not choice then return end
        if not ui or not valid(ui.root) then ui = build(pc, caption or "2") end
        if not ui or not valid(ui.layout) or not valid(ui.slot) or not valid(ui.label) then
            error("UMG widget unavailable")
        end
        local w, h = ue.viewport(ui.layout, pc)
        if not w then return end
        local pos = ue.project(ui.layout, pc, target.point, w, h)
        if not pos then return end
        local x = pos.X + 44
        if x + width > w then x = pos.X - width - 44 end
        ui.slot:SetPosition({ X = math.max(0, x), Y = math.max(0, math.min(h - height, pos.Y - height / 2)) })
        local pct = math.max(1, math.min(100, math.floor((choice.rate or 0) * 100 + 0.5)))
        local key_text = caption or "2"
        local text = t(lang, "sphere_prompt", t(lang, choice.key), choice.count or 0, pct)
        if ui.text ~= text then
            ui.label:SetText(FText(text))
            ui.text = text
        end
        if ui.key_text ~= key_text and valid(ui.key) then
            ui.key:SetText(FText(key_text))
            ui.key_text = key_text
        end
        set_accent(ui, choice.below_target == true)
        if not ui.visible then ui.root:SetVisibility(passive) end
        ui.visible = true
        return true
    end)
    if not ok then
        if not warned then log("Sphere prompt unavailable: %s", tostring(shown)) end
        prompt.reset()
        retry, warned = 60, true
    elseif not shown then
        prompt.hide()
    end
end

return prompt
