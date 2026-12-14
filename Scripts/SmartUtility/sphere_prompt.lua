local widgets = require("SmartUtility.widgets")
local ue = require("SmartUtility.ue4ss_read")
local srgb = require("SmartUtility.slot_manager").srgb_to_linear
local t = require("SmartUtility.i18n").t
local valid = widgets.valid
local prompt = {}
local ui, retry, warned
local width, height = 122, 28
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
        pcall(function() blur:SetBlurStrength(5) end)
        widgets.add(row, blur, 0, 0, width, height, 0)
    end
    rect(srgb(24, 34, 48, 0.62), 0, 0, width, height, 1)
    local white, teal = srgb(229, 251, 255), srgb(9, 130, 148)
    rect(white, 0, 0, 2, height, 2)
    local accents = { rect(teal, 34, 0, 2, height, 2) }
    for _, y in ipairs({ 0, height - 2 }) do
        accents[#accents + 1] = rect(teal, 2, y, 4, 2, 2)
        accents[#accents + 1] = rect(teal, 30, y, 4, 2, 2)
        rect(white, 34, y, 2, 2, 3)
    end
    rect(srgb(217, 247, 255), 6, 5, 22, 18, 2)
    local key = widgets.text(tree, caption, 10, srgb(57, 65, 66), true)
    local icon = widgets.construct(tree, "/Script/UMG.Image")
    local label = widgets.text(tree, "", 12, srgb(248, 251, 255), true)
    if not key or not label then return end
    pcall(function() key:SetJustification(1) end)
    pcall(function() label:SetShadowOffset({ X = 1, Y = 1 }) end)
    if not valid(widgets.add(row, key, 6, 6, 22, 18, 3)) then return end
    local icon_slot
    if valid(icon) then
        pcall(function() icon:SetVisibility(collapsed) end)
        icon_slot = widgets.add(row, icon, 40, 3, 22, 22, 3)
    end
    local label_slot = widgets.add(row, label, 66, 5, width - 70, 20, 3)
    if not valid(label_slot) then return end
    root:SetVisibility(collapsed)
    root:AddToViewport(15)
    return {
        root = root, slot = slot, label = label, label_slot = label_slot,
        key = key, icon = icon_slot and icon or nil, layout = layout, accents = accents,
    }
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

function prompt.show(pc, target, choice, lang, log, caption, load_texture)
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
        -- Anchor centered just beneath the Pal so its name, HP bar and IV block stay unobstructed.
        local x = math.max(0, math.min(w - width, pos.X - width / 2))
        local y = math.max(0, math.min(h - height, pos.Y + 6))
        ui.slot:SetPosition({ X = x, Y = y })
        if ui.sphere_id ~= choice.id then
            ui.sphere_id = choice.id
            ui.has_icon = false
            if ui.icon and valid(ui.icon) and type(load_texture) == "function" then
                ui.has_icon = load_texture(ui.icon, choice.id) == true
                pcall(function() ui.icon:SetVisibility(ui.has_icon and passive or collapsed) end)
            end
            if valid(ui.label_slot) then
                pcall(function()
                    if ui.has_icon then
                        ui.label_slot:SetPosition({ X = 66, Y = 5 })
                        ui.label_slot:SetSize({ X = width - 70, Y = 20 })
                    else
                        ui.label_slot:SetPosition({ X = 42, Y = 5 })
                        ui.label_slot:SetSize({ X = width - 46, Y = 20 })
                    end
                end)
            end
        end
        local pct = math.max(1, math.min(100, math.floor((choice.rate or 0) * 100 + 0.5)))
        local key_text = caption or "2"
        local text = ui.has_icon and t(lang, "sphere_rate", pct)
            or t(lang, "sphere_prompt", t(lang, choice.key), pct)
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
