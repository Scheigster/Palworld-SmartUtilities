local widgets = require("SLib.widgets")
local ue = require("SLib.ue4ss_read")
local adapter = require("SmartUtilities.ue4ss_adapter")
local slots = require("SmartUtilities.slot_definitions")
local manager = require("SmartUtilities.slot_manager")
local valid, safe, address, unwrap = widgets.valid, widgets.safe, widgets.address, widgets.unwrap
local input = {}
local TEAM = "/Game/Pal/Blueprint/UI/UserInterface/IngameMenu/PalBox/WBP_IngameMenu_PalBox_PalList"
local TEAM_FN = TEAM .. ".WBP_IngameMenu_PalBox_PalList_C:"
local BOX_FN = "/Game/Pal/Blueprint/UI/Thumbnails/Character/Base/WBP_PalCharacterSlotButtonBase."
    .. "WBP_PalCharacterSlotButtonBase_C:"
local installed = {}

local function defer(ui, cell, action)
    ExecuteInGameThread(function()
        if not ui.current(ui) or ui.busy or ui.cells[address(cell.button)] ~= cell then
            return
        end
        local ok, err = pcall(action)
        if not ok then
            print("[SmartUtilities] Palbox action failed: " .. tostring(err) .. "\n")
        end
    end)
end

local function release(ui)
    local cell = ui.pressed
    ui.pressed = nil
    if cell and valid(cell.button) then
        pcall(function()
            cell.button:SetEnableDragDrop(false)
        end)
    end
    return cell
end

local function press(ui, widget, event)
    release(ui)
    local cell = ui.cells[address(widget)]
    if not cell then
        return
    end
    if ui.drag and not ui.drag.released then
        ui.drag = nil
        return
    end
    ui.drag = nil
    local key = adapter.pointer_button(event)
    if key == "RightMouseButton" and cell.row.pal and not ui.party_hover then
        defer(ui, cell, function()
            ui.submit("return", cell.row)
        end)
    elseif key == "LeftMouseButton" then
        ui.pressed = cell
        -- PalList always calls DetectDragIfPressed. Arm only the source until OnDragDetected.
        -- Leaving this enabled on a receiver would let vanilla select both Pals before our hook.
        if cell.row.pal then
            widget:SetEnableDragDrop(true)
        end
    end
end

local function payload(operation)
    if valid(operation) then
        return safe(function()
            return address(operation.Payload)
        end)
    end
end

local function matches_visual(operation, button)
    local visual = safe(function()
        return operation.DefaultDragVisual
    end)
    if not valid(visual) or payload(operation) ~= address(visual) then
        return false
    end
    local icon = safe(function()
        return visual.WBP_PalCommonCharacterSlot
    end)
    if not valid(icon) or not valid(button) then
        return false
    end
    local slot = safe(function()
        return address(icon.TargetSlot)
    end)
    return slot and slot == safe(function()
        return address(button.TargetSlot)
    end)
end

local function bind(ui, drag, operation)
    if not valid(operation) then
        return
    end
    if drag.outgoing then
        if not valid(ui.panel) then
            return
        end
        -- OnDrop in the box casts Payload to a slot button to trigger two native clicks.
        -- Preserve DefaultDragVisual but reserve the exchange for the validated swap.
        operation.Payload = ui.panel
        if payload(operation) ~= address(ui.panel) then
            return
        end
    elseif payload(operation) ~= address(drag.source) then
        if not drag.combat or not matches_visual(operation, drag.source) then
            return
        end
    end
    drag.payload = payload(operation)
    drag.id = address(operation)
end

local function start(ui, widget, _, operation, combat)
    local pressed = release(ui)
    local cell = ui.cells[address(widget)]
    ui.drag = nil
    if cell and cell == pressed and cell.row.pal then
        ui.drag = { outgoing = cell }
    elseif not cell then
        local pal = adapter.palbox_cell(ui.ctx, widget, combat, ui.cfg.base_party_size)
        if pal and pal.stable_id then
            ui.drag = { source = widget, pal = pal, combat = combat }
        end
    end
    if ui.drag then
        bind(ui, ui.drag, operation)
    end
end

-- UE4SS can expose the out parameter only after Slate has started the operation.
local function bind_pending(ui, drag, operation)
    if not valid(operation) then
        return
    end
    if drag.outgoing and not matches_visual(operation, drag.outgoing.button) then
        return
    end
    bind(ui, drag, operation)
end

local function accepts(ui, cell, pal)
    return pal and not manager.validate(cell.row.role.key, pal, ui.cfg, ui.state, false)
end

local function accepts_drag(ui, cell, drag)
    if ui.cfg.utility_pals == false then
        return false
    end
    if not drag or not drag.id or drag.cancelled or drag.released then
        return false
    end
    if drag.outgoing or drag.combat then
        local row = cell.row
        return manager.reorder(
            ui.cfg,
            ui.state,
            row.role.key,
            drag.pal or drag.outgoing.row.pal,
            row.pal and row.pal.stable_id
        ) ~= nil
    end
    return accepts(ui, cell, drag.pal)
end

local function drop(ui, widget, _, operation, combat)
    local drag = ui.drag
    if not drag or drag.released or drag.cancelled then
        return
    end
    if drag.source and not drag.id then
        bind(ui, drag, operation)
    end
    if not drag.id or drag.id ~= address(operation) then
        return
    end
    if adapter.cancelled_drag(ui.pc) then
        return
    end
    local receiver = ui.cells[address(widget)]
    local cell = drag.outgoing or receiver
    local source = drag.source or widget
    if not cell or not drag.payload or payload(operation) ~= drag.payload then
        return
    end
    local allowed = not receiver or accepts_drag(ui, receiver, drag)
    drag.released = true
    if not allowed then
        return
    end
    if receiver and drag.outgoing then
        return defer(ui, receiver, function()
            if not drag.cancelled and not adapter.cancelled_drag(ui.pc) then
                ui.submit("reorder", receiver.row, cell.row.pal)
            end
        end)
    end
    local party = drag.combat or (drag.outgoing and combat)
    local target = drag.pal or adapter.palbox_cell(ui.ctx, source, party, ui.cfg.base_party_size)
    if not target then
        return
    end
    if ui.cfg.utility_pals == false and (party or target.stable_id or target.worker_container_id) then
        return
    end
    if drag.outgoing and target.stable_id and not party and not accepts(ui, cell, target) then
        return
    end
    defer(ui, cell, function()
        if drag.cancelled or adapter.cancelled_drag(ui.pc) then
            return
        end
        local current = adapter.palbox_cell(ui.ctx, source, party, ui.cfg.base_party_size)
        if
            current
            and current.slot_address == target.slot_address
            and current.worker_container_id == target.worker_container_id
            and current.slot_index == target.slot_index
            and current.stable_id == target.stable_id
        then
            ui.submit(party and "reorder" or "drop", cell.row, current)
        end
    end)
end

local function platform_mouse(ui)
    local lib, slate = ui.layout_lib, ui.slate
    return valid(lib)
        and valid(slate)
        and safe(function()
            return ue.point(lib:GetMousePositionOnPlatform())
        end)
end

local function panel_mouse(ui)
    local mouse, origin = ue.viewport_mouse(ui.layout_lib, ui.pc)
    local pos = ue.canvas_point(ui.layout_lib, ui.pc, ui.slate, ui.canvas, mouse)
    local bounds = ui.bounds
    if not bounds then
        return
    end
    if pos then
        origin = "canvas"
    elseif bounds.source == "viewport" or bounds.source == "team" then
        pos = mouse
    end
    if pos then
        return (pos.X - bounds.x) / bounds.scale, (pos.Y - bounds.y) / bounds.scale, origin
    end
end

function input.over_badge(ui, badge, left, top, size)
    local point = platform_mouse(ui)
    if point then
        local hit = safe(function()
            return ui.slate:IsUnderLocation(badge:GetCachedGeometry(), point)
        end)
        if hit ~= nil then
            return hit
        end
    end
    local x, y = panel_mouse(ui)
    return x ~= nil and x >= left and x < left + size and y >= top and y < top + size
end

local function drag_target(ui)
    local point = platform_mouse(ui)
    if point then
        for _, cell in pairs(ui.cells) do
            if
                valid(cell.button)
                and safe(function()
                    return ui.slate:IsUnderLocation(cell.button:GetCachedGeometry(), point)
                end)
            then
                return cell, "platform"
            end
        end
    end

    -- Slate capture can suppress hover and leave the button geometry unusable.
    local x, y, origin = panel_mouse(ui)
    if x then
        for _, cell in pairs(ui.cells) do
            if valid(cell.button) and x >= cell.x and x < cell.x + cell.w and y >= cell.y and y < cell.y + cell.h then
                return cell, origin, x, y
            end
        end
        return nil, origin, x, y
    end
    for _, cell in pairs(ui.cells) do
        if widgets.hovered(cell.button) then
            return cell, "hover"
        end
    end
    return nil, "unavailable"
end

function input.hover(ui)
    local lib, drag = ui.widget_lib, ui.drag
    if not drag or not valid(lib) then
        return
    end
    local dragging = safe(function()
        return lib:IsDragDropping()
    end)
    local operation = safe(function()
        return lib:GetDragDroppingContent()
    end)
    local id = address(operation)
    if (dragging == false and not id) or (id and drag.id and id ~= drag.id) then
        ui.drag = nil
        return
    end
    if drag.cancelled or drag.released or not (dragging or id) then
        return
    end
    if not drag.id then
        bind_pending(ui, drag, operation)
    end
    local cell, origin, x, y = drag_target(ui)
    local status = cell and (accepts_drag(ui, cell, drag) and "allow" or "deny")
    if ui.cfg.debug then
        local state = ("%s bound=%s flag=%s %s %s"):format(
            origin,
            tostring(drag.id ~= nil),
            tostring(dragging),
            cell and cell.row.role.key or "-",
            status or "-"
        )
        if drag.trace ~= state then
            drag.trace = state
            local pos = x and (" local=%.1f,%.1f"):format(x, y) or ""
            print("[SmartUtilities] Palbox drag " .. state .. pos .. "\n")
        end
    end
    return cell, status
end

local function click(ui, widget)
    local cell = ui.cells[address(widget)]
    if not cell or cell ~= ui.pressed then
        return
    end
    release(ui)
    if cell.row.unlocked then
        defer(ui, cell, function()
            ui.open(cell.row)
        end)
    end
end

function input.install(current)
    local function hook(path, handler, combat)
        if installed[path] then
            return true
        end
        local ok, err = pcall(RegisterHook, path, function(self, _, event, operation)
            local ui = current()
            if not ui or ui.busy or ui.build or not ui.panel or not ui.current(ui) then
                return
            end
            local success, issue = pcall(handler, ui, unwrap(self), event, unwrap(operation), combat)
            if not success then
                print("[SmartUtilities] Palbox input failed: " .. tostring(issue) .. "\n")
            end
        end)
        if not ok then
            print("[SmartUtilities] Palbox input hook failed: " .. tostring(err) .. "\n")
        end
        installed[path] = ok
        return ok
    end
    return hook(TEAM_FN .. "OnPreviewMouseButtonDown", press)
        and hook(BOX_FN .. "OnDragDetected", start)
        and hook(TEAM_FN .. "OnDragDetected", start, true)
        and hook(TEAM_FN .. "OnDrop", drop, true)
        and hook(BOX_FN .. "OnDrop", drop)
        and hook(TEAM_FN .. "OnMouseButtonUp", click)
        and hook(
            TEAM_FN
                .. "BndEvt__WBP_IngameMenu_PalBox_PalList_WBP_PalInvisibleButton_"
                .. "K2Node_ComponentBoundEvent_3_CommonButtonBaseClicked__DelegateSignature",
            click
        )
end

function input.button(ui, row, x, y, w, h)
    local party = ui.ctx.otomo_container
    if not valid(party) then
        return
    end
    local slot = safe(function()
        return party:Get(slots.index(row.role.key, ui.cfg.base_party_size))
    end)
    if not valid(slot) then
        return
    end
    local button = widgets.blueprint(ui.pc, TEAM)
    if not valid(button) then
        return
    end
    pcall(function()
        button:SetVisibility(0)
    end)
    pcall(function()
        button:SetClipping(1)
    end)
    -- Bind just the input target. Setup would also subscribe a second party HUD to this Pal.
    local ok = pcall(function()
        button.TargetSlot = slot
        button:SetEnableDragDrop(false)
        button:SetRenderOpacity(0.001)
    end)
    local id = ok and address(button)
    if not id then
        return
    end
    widgets.add(ui.panel, button, x, y, w, h, 5)
    ui.cells[id] = { button = button, row = row, x = x, y = y, w = w, h = h }
    return button
end

return input
