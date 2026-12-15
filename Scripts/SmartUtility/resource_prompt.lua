local widgets = require("SLib.widgets")
local resource = require("SmartUtility.resource_target")
local ue = require("SLib.ue4ss_read")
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
        widgets.add(row, widgets.border(tree, color, true), x, y, w, h, z)
    end
    local blur = widgets.construct(tree, "/Script/UMG.BackgroundBlur")
    if blur then
        pcall(function() blur:SetBlurStrength(6) end)
        widgets.add(row, blur, 0, 0, width, height, 0)
    end
    rect(srgb(24, 34, 48, 0.58), 0, 0, width, height, 1)
    local white, teal = srgb(229, 251, 255), srgb(9, 130, 148)
    rect(white, 0, 0, 2, height, 2)
    rect(teal, 54, 0, 2, height, 2)
    for _, y in ipairs({ 0, height - 3 }) do
        rect(teal, 2, y, 6, 3, 2)
        rect(teal, 48, y, 6, 3, 2)
        rect(white, 54, y, 2, 3, 3)
    end
    rect(srgb(217, 247, 255), 10, 9, 36, 22, 2)
    local key = widgets.text(tree, caption, 12, srgb(57, 65, 66), true)
    local label = widgets.text(tree, "", 14, srgb(248, 251, 255), true)
    if not key or not label then return end
    pcall(function() key:SetJustification(1) end)
    pcall(function() label:SetShadowOffset({ X = 1, Y = 1 }) end)
    if not valid(widgets.add(row, key, 10, 10, 36, 22, 3))
        or not valid(widgets.add(row, label, 70, 8, width - 72, 28, 3)) then return end
    root:SetVisibility(collapsed)
    root:AddToViewport(15)
    return { root = root, slot = slot, label = label, key = key, layout = layout }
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

function prompt.show(pc, target, lang, log, caption)
    if retry and retry > 0 then
        retry = retry - 1
        return
    end
    local ok, shown = pcall(function()
        if not valid(pc) then return end
        if not ui or not valid(ui.root) then ui = build(pc, caption) end
        if not ui or not valid(ui.layout) or not valid(ui.slot) or not valid(ui.label) then
            error("UMG widget unavailable")
        end
        -- ProjectWorldLocationToWidgetPosition already removed DPI from the point.
        local w, h = ue.viewport(ui.layout, pc)
        if not w then return end
        -- Keep the first impact stable until it leaves the view while the same target is still hit.
        if ui.target ~= target or target.role == "rod" then ui.target, ui.point = target, target.point end
        local pos = ue.project(ui.layout, pc, ui.point, w, h)
        if not pos and ui.point ~= target.point then
            ui.point = target.point
            pos = ue.project(ui.layout, pc, ui.point, w, h)
        end
        if not pos then return end
        local x = pos.X + 44
        if x + width > w then x = pos.X - width - 44 end
        ui.slot:SetPosition({ X = math.max(0, x), Y = math.max(0, math.min(h - height, pos.Y - height / 2)) })
        local far = target.distance and target.role ~= "rod" and target.distance > resource.reach_cm
        local label = far and "aim_closer" or "draw_" .. (target.draw_kind or target.role)
        if ui.caption ~= label then
            ui.label:SetText(FText(t(lang, label)))
            if valid(ui.key) then ui.key:SetText(FText(far and "…" or caption)) end
            ui.caption = label
        end
        if not ui.visible then ui.root:SetVisibility(passive) end
        ui.visible = true
        return true
    end)
    if not ok then
        if not warned then log("Tool prompt unavailable: %s", tostring(shown)) end
        prompt.reset()
        retry, warned = 60, true
    elseif not shown then
        prompt.hide()
    end
end

return prompt
