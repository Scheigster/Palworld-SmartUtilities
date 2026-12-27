local widgets = require("SLib.widgets")
local resource = require("SmartUtilities.resource_target")
local ue = require("SLib.ue4ss_read")
local srgb = require("SLib.color").srgb_to_linear
local t = require("SmartUtilities.i18n").t
local valid = widgets.valid
local prompt = {}
local ui, retry, warned
local width, height = 256, 40
local collapsed, passive = 1, 3
local unavailable = srgb(202, 71, 71)

local INTERACT = "/Game/Pal/Blueprint/UI/UserInterface/InGame/Interact/WBP_Ingame_Interact"
local input = require("SLib.input")
local hud = require("SLib.hud")
local interaction = hud.interactions()

-- Only the visual Blueprint is passive. The outer IndicatorUI would bind another action.
local function native_row(pc, layout, parent, attached)
    local row = widgets.blueprint(pc, INTERACT)
    if not valid(row) or not valid(row.CanvasPanel_btn) or not valid(row.BP_PalTextBlock_C_101) then
        return
    end
    local key = widgets.text(row.WidgetTree, "", 12, srgb(57, 65, 66), true)
    local base = widgets.border(row.WidgetTree, srgb(217, 247, 255), true)
    if not valid(key) or not valid(base) then
        return
    end
    if valid(row.KeyGuide) then
        row.KeyGuide:SetVisibility(collapsed)
    end
    pcall(function()
        key:SetJustification(1)
    end)
    local key_base = widgets.add(row.CanvasPanel_btn, base, 7, 9, 34, 22, 4)
    if not valid(key_base) or not valid(widgets.add(row.CanvasPanel_btn, key, 5, 9, 38, 22, 5)) then
        return
    end
    row:SetVisibility(collapsed)
    local slot
    if attached then
        slot = parent:AddChildToVerticalBox(row)
    else
        slot = widgets.add(parent, row, 0, 0, width, 48, 1)
        if valid(slot) then
            slot:SetAutoSize(true)
        end
    end
    if not valid(slot) then
        return
    end
    -- Designer defaults contain an opaque long-press flash and a blocked key.
    pcall(function()
        row:AnmEvent_Reset_ForOpen()
    end)
    pcall(function()
        row:SetVisibilityLongPushParts(2)
    end)
    pcall(function()
        row:SetInteractable(true)
    end)
    pcall(function()
        row:SetIsValidInteract(true)
    end)
    pcall(function()
        row:AnmEvent_Open()
    end)
    return {
        root = row,
        slot = slot,
        key = key,
        plate = base,
        key_base = key_base,
        panel = row.CanvasPanel_btn,
        label = row.BP_PalTextBlock_C_101,
        layout = layout,
        native = true,
        attached = attached,
    }
end

local function build(pc, caption, parent, attached, native_only)
    local layout = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
    if valid(parent) then
        local row = native_row(pc, layout, parent, attached)
        if row then
            return row
        end
    end
    if native_only then
        return
    end
    local lib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
    local class = StaticFindObject("/Script/UMG.UserWidget")
    if not valid(lib) or not valid(class) or not valid(layout) then
        return
    end
    ---@cast lib SU.WidgetFactory
    local root = lib:Create(pc, class, pc)
    if not valid(root) or not valid(root.WidgetTree) then
        return
    end
    local tree = root.WidgetTree
    local canvas = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    local row = widgets.construct(tree, "/Script/UMG.CanvasPanel")
    if not canvas or not row then
        return
    end
    tree.RootWidget = canvas
    local slot = widgets.add(canvas, row, 0, 0, width, height)
    if not valid(slot) then
        return
    end
    local function rect(color, x, y, w, h, z)
        widgets.add(row, widgets.border(tree, color, true), x, y, w, h, z)
    end
    local blur = widgets.construct(tree, "/Script/UMG.BackgroundBlur")
    if blur then
        pcall(function()
            blur:SetBlurStrength(6)
        end)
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
    local plate = widgets.border(tree, srgb(217, 247, 255), true)
    widgets.add(row, plate, 10, 9, 36, 22, 2)
    local key = widgets.text(tree, caption, 12, srgb(57, 65, 66), true)
    local label = widgets.text(tree, "", 14, srgb(248, 251, 255), true)
    if not key or not label then
        return
    end
    pcall(function()
        key:SetJustification(1)
    end)
    pcall(function()
        label:SetShadowOffset({ X = 1, Y = 1 })
    end)
    if
        not valid(widgets.add(row, key, 10, 10, 36, 22, 3))
        or not valid(widgets.add(row, label, 70, 8, width - 72, 28, 3))
    then
        return
    end
    root:SetVisibility(collapsed)
    root:AddToViewport(15)
    return { root = root, slot = slot, label = label, key = key, layout = layout, panel = row, plate = plate }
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
    interaction = hud.interactions()
end

function prompt.show(pc, target, lang, log, caption, controller, box)
    if retry and retry > 0 then
        retry = retry - 1
        return
    end
    local ok, shown = pcall(function()
        if not valid(pc) then
            return
        end
        local parent, attached, other
        if target.lock then
            if not valid(box) then
                return
            end
            parent, attached = box, true
        else
            parent, attached, other = interaction:anchor(pc, target)
        end
        local id = ue.address(parent)
        if ui and (ui.parent ~= id or ui.player ~= ue.address(pc) or not valid(ui.slot) or not valid(ui.root)) then
            prompt.hide()
            if valid(ui.root) then
                ui.root:RemoveFromParent()
            end
            ui = nil
        end
        if not ui or not valid(ui.root) then
            ui = assert(build(pc, caption, parent, attached, target.lock), "UMG widget unavailable")
            ui.parent, ui.player = id, ue.address(pc)
            if not ui.native and not warned then
                log("Native interaction row unavailable, using the tool overlay")
                warned = true
            end
        end
        if not valid(ui.layout) or not valid(ui.slot) or not valid(ui.label) or not valid(ui.key) then
            error("UMG widget unavailable")
        end
        if not ui.attached and not ui.claim then
            ui.claim = hud.claim(valid(parent) and parent or pc, "reticle")
            if not ui.claim then
                return
            end
        end
        local far = target.distance and target.role ~= "rod" and target.distance > resource.reach_cm
        local label
        if target.lock then
            label = target.pal and t(lang, "chest_summon", target.name) or t(lang, "chest_unavailable")
        else
            label = t(lang, far and "aim_closer" or "draw_" .. (target.draw_kind or target.role))
        end
        local disabled = target.lock ~= nil and not target.pal
        if ui.native and (disabled or ui.disabled) and ui.disabled ~= disabled then
            ui.root:SetIsValidInteract(not disabled)
            ui.plate:SetBrushColor(disabled and unavailable or srgb(217, 247, 255))
            ui.disabled = disabled
        end
        local gamepad = controller and not far
        local key = far and "…" or gamepad and "Y" or caption
        if ui.caption ~= label or ui.binding ~= key or ui.gamepad ~= gamepad then
            ui.icon = input.keycap(
                pc,
                ui.panel,
                ui.key,
                ui.plate,
                ui.icon,
                gamepad and "ChangeWeaponNext_GamePad",
                ui.native and 9 or 13,
                5,
                30
            )
            if gamepad and target.lock and valid(ui.icon) then
                pcall(function()
                    ui.icon:SetColorAndOpacity(disabled and unavailable or srgb(255, 255, 255))
                end)
            end
            ui.gamepad = gamepad
            if ui.native then
                ui.root:SetInteractText(FText(label))
            else
                ui.label:SetText(FText(label))
            end
            ui.key:SetText(FText(key))
            ui.caption, ui.binding = label, key
            if ui.native then
                ui.root:SetVisibility(passive)
                ui.visible = true
                ui.width = ue.safe(function()
                    ui.root:ForceLayoutPrepass()
                    local key_width = ui.key:GetDesiredSize().X
                    local plate = math.max(22, math.min(40, key_width + 8))
                    ui.key_base:SetSize({ X = plate, Y = 22 })
                    ui.key_base:SetPosition({ X = 24 - plate / 2, Y = 9 })
                    local scale = math.min(1, (plate - 4) / math.max(1, key_width))
                    ui.key:SetRenderScale({ X = scale, Y = scale })
                    return ui.root:GetDesiredSize().X
                end)
            end
        end
        if ui.attached then
            if not ui.visible then
                ui.root:SetVisibility(passive)
            end
            ui.visible = true
            return true
        end
        -- ProjectWorldLocationToWidgetPosition already removed DPI from the point.
        local w, h = ue.viewport(ui.layout, pc)
        if not w then
            return
        end
        -- Keep the first impact stable until it leaves the view while the same target is still hit.
        if ui.target ~= target or target.role == "rod" then
            ui.target, ui.point = target, target.point
        end
        local pos = ue.project(ui.layout, pc, ui.point, w, h)
        if not pos and ui.point ~= target.point then
            ui.point = target.point
            pos = ue.project(ui.layout, pc, ui.point, w, h)
        end
        if not pos then
            return
        end
        local x = pos.X + 44
        local size = ui.width and ui.width > 0 and ui.width or width
        local line = ui.native and 48 or height
        if x + size > w then
            x = pos.X - size - 44
        end
        x = math.max(0, x)
        local y = math.max(0, math.min(h - line, pos.Y - line / 2))
        y = hud.avoid_interaction(other, x, y, size, line, h)
        if y < 0 or y + line > h then
            return
        end
        ui.slot:SetPosition({ X = x, Y = y })
        if not ui.visible then
            ui.root:SetVisibility(passive)
        end
        ui.visible = true
        return true
    end)
    if not ok then
        if not warned then
            log("Tool prompt unavailable: %s", tostring(shown))
        end
        prompt.reset()
        retry, warned = 60, true
    elseif not shown then
        prompt.hide()
    end
    return ok and shown
end

return prompt
