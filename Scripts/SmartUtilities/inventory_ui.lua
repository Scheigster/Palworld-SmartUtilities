local adapter = require("SmartUtilities.ue4ss_adapter")
local trace = require("SmartUtilities.log").debug
local slots = require("SmartUtilities.tool_slots")
local store = require("SmartUtilities.tool_store")
local layout = require("SLib.inventory_layout")
local widgets = require("SLib.widgets")
local pal = require("SLib.pal_ui")
local t = require("SmartUtilities.i18n").t
local rgb = require("SmartUtilities.slot_manager").srgb_to_linear
local valid, safe, address, add = widgets.valid, widgets.safe, widgets.address, widgets.add
local inventory, active = {}, nil
local white, cyan = rgb(219, 239, 242), rgb(0, 194, 248)
local heading = rgb(160, 237, 250)
local dark, edge = rgb(7, 17, 25, 0.94), rgb(158, 177, 180, 0.34)
local rarity = { rgb(76, 158, 59), rgb(0, 169, 236), rgb(184, 70, 235), rgb(247, 158, 36) }

local function restore_equip(ui)
    local press = ui.quick
    ui.quick = nil
    if press and valid(press.button) and layout.equipment_visible(ui.page) then
        pcall(function() press.button.IsEnableQuickEquip = true end)
    end
    return press
end

local function reset_input(ui)
    restore_equip(ui)
    ui.drag, ui.dragging, ui.receiving, ui.cancel_drag = nil, false, false, true
end

local function clear(ui)
    widgets.release(ui)
    for _, cell in ipairs(ui.cells) do
        if valid(cell.panel) then pcall(function() cell.panel:RemoveFromParent() end) end
    end
    ui.cells, ui.signature = {}, nil
end

function inventory.close()
    if active then
        reset_input(active)
        clear(active)
        if valid(active.host) then pcall(function() active.host:RemoveFromParent() end) end
    end
    active = nil
end

function inventory.current(ui)
    return ui and active == ui and not ui.suspended and layout.visible(ui.page) and layout.equipment_visible(ui.page)
end

local function suspend_if_hidden(ui)
    if layout.equipment_visible(ui.page) then return false end
    if not ui.suspended then
        ui.suspended = true
        reset_input(ui)
        clear(ui)
        trace("Inventory tools hidden: equipment panel inactive")
    end
    return true
end

function inventory.active_page()
    return active
end

function inventory.active()
    return active ~= nil
end

local function rect(ui, panel, color, x, y, w, h, z)
    local border = widgets.border(ui.tree, color, true)
    add(panel, border, x, y, w, h, z)
    return border
end

local function text(ui, panel, value, x, y, w, h, size, color, align)
    local label = widgets.text(ui.tree, value, size, color, true)
    if not valid(label) then return end
    pcall(function() label:SetJustification(align or 1) end)
    pcall(function() label:SetClipping(1) end)
    add(panel, label, x, y, w, h, 5)
    return label
end

local function drop_button(ui, panel, title, hint, fn)
    local btn = widgets.button(ui, title, function()
        if inventory.current(ui) and not ui.busy then fn() end
    end)
    if not valid(btn) then return end
    pcall(function() btn:SetRenderOpacity(0.001) end)
    if hint then
        pcall(function() btn:SetToolTipText(FText(hint)) end)
        local inner = safe(function() return btn.WBP_PalInvisibleButton end)
        if valid(inner) then pcall(function() inner:SetToolTipText(FText(hint)) end) end
    end
    return btn, add(panel, btn, 0, 0, 92, 92, 10)
end

local function icon(ui, panel, role, item)
    local image = widgets.construct(ui.tree, "/Script/UMG.Image")
    if not valid(image) then return end
    local suffix = slots.kind(item.name) == "multicutter" and "LaserMiningTool" or role.icon
    local n = item.name:match("^FishingRod_0?([1-6])")
    if n then suffix = "FishingRod_" .. n end
    if item.name:lower():find("stone") then suffix = suffix:gsub("_03$", "_00") end
    local asset = "T_itemicon_Weapon_" .. suffix
    local path = "/Game/Others/InventoryItemIcon/Texture/" .. asset .. "." .. asset
    local texture = safe(function() return StaticFindObject(path) end)
    if not valid(texture) then
        pcall(function() LoadAsset(path) end)
        texture = safe(function() return StaticFindObject(path) end)
    end
    if valid(texture) then pcall(function() image:SetBrushFromTexture(texture, false) end) end
    adapter.tool_texture(image, item.name)
    pcall(function() image:SetVisibility(3) end)
    add(panel, image, 3, 3, 86, 86, 3)
end

local function choice(ui, role, other, lifted, snapshot)
    local state = snapshot or ui.state
    local id = other and state.items[other].id
    local payload = { home = role.home, lifted = lifted, id = id,
        expected = state.items[role.home] and state.items[role.home].id, address = state.address,
        container = state.id, bag = state.bag_id, bag_address = state.bag_address }
    if id then payload.source = other else payload.target = other end
    return function()
        ui.drag, ui.busy = nil, true
        ui.submit(ui, "tool_edit", payload)
    end
end

local function native_cell(ui, widget)
    local id = address(widget)
    if not id then return end
    for _, c in ipairs(ui.cells) do
        if c.native and c.button_id == id then return c end
    end
end

-- The native OnDrop clicks both endpoints if Payload is a slot button.
-- Keep Slate's drag visual but leave the transfer to the journalled edit.
local function capture_outgoing(c, operation)
    if not valid(operation) or not valid(c.panel) then return end
    return safe(function()
        if address(operation.Payload) ~= c.button_id then return end
        operation.Payload = c.panel
        if address(operation.Payload) == address(c.panel) then return address(operation) end
    end)
end

local function begin_drag(ui, widget, operation)
    if not ui or not ui.state or ui.busy or ui.state.size ~= 10 then return end
    local c = native_cell(ui, widget)
    if c then
        local op = capture_outgoing(c, operation)
        if not op or not c.can_drag or adapter.tool_lift(ui.pc, ui.state) ~= nil then return end
        ui.drag = { outgoing = c, sender = c.button_id, operation = op, snapshot = ui.state }
        return
    end
    local source = adapter.drag_source(widget, ui.state) or adapter.tool_lift(ui.pc, ui.state)
    if not source then
        return
    end
    local item = ui.state.items[source]
    if not item or not item.id or not slots.is_tool(item.name) then return end
    -- Freeze every potential destination at pickup. The release picks the physical slot.
    ui.drag = { source = source, id = item.id, name = item.name, sender = address(widget), snapshot = ui.state }
    trace("Inventory drag: source=%d item=%s", source, item.name)
end

local function drag_target(ui, drag)
    if not drag then return layout.target(ui) end
    local role = slots.by_key[slots.kind(drag.name)]
    -- Older SLib versions compare by identity and simply omit padding for a predicate.
    return layout.target(ui, role or function(candidate) return slots.accepts(candidate.key, drag.name) end)
end

local function drop(ui, role, drag)
    local state = ui.state
    local source, _, home = adapter.tool_lift(ui.pc, state)
    if home then return end
    if drag then
        trace("Inventory release: role=%s source=%d cursor=%s", role.key, drag.source, tostring(source))
        local entry = state.items[drag.source]
        if not slots.accepts(role.key, drag.name) or not entry or entry.id ~= drag.id
            or (source ~= nil and source ~= drag.source) then
            ui.submit(ui, "tool_edit", { invalid_drop = true })
        else
            choice(ui, role, drag.source, "drag", drag.snapshot)()
        end
        return true
    end
    if source == nil then return end
    trace("Inventory drop: role=%s source=%s", role.key, tostring(source))
    if not source or not slots.accepts(role.key, state.items[source].name) or state.size ~= 10 then
        ui.submit(ui, "tool_edit", { invalid_drop = true })
    else
        choice(ui, role, source, true)()
    end
    return true
end

local function fallback_button(ui, c, title, item, index)
    local panel, role = c.art, c.role
    local ref = ui.equipment and ui.equipment[c.row]
    local art = { panel = panel, tree = ui.tree }
    local function copy(field, z)
        local source = valid(ref) and safe(function() return ref[field] end)
        return pal.image(art, source, 0, 0, 92, 92, z)
    end
    local base = copy("Base", 0)
    if not base then rect(ui, panel, dark, 1, 1, 90, 90, 0) end
    local body = valid(ref) and safe(function() return ref.Base:GetParent() end)
    local frame = pal.image(art, pal.child(body, "Frame"), 0, 0, 92, 92, 2)
    c.focus = copy("FocusFrame", 8)
    if not frame or not c.focus then c.edge = rect(ui, panel, edge, 0, 0, 92, 92, -1) end
    local hint
    if item then
        local info = adapter.tool_details(ui.ctx, ui.state, index)
        local shade = rarity[info.rarity] or edge
        local gradient = pal.child(pal.child(body, "CanvasPanelRarety"), "Image_RarityGrd_1")
        local tint = pal.image(art, gradient, 0, 1, 92, 91, 1)
        if valid(tint) then
            -- The native rarity animation dims the gradient independently of the bottom line.
            local gain = info.rarity == 4 and 0.7 or 0.5
            pcall(function()
                tint:SetColorAndOpacity({ R = shade.R * gain, G = shade.G * gain, B = shade.B * gain, A = 0.3 })
            end)
        end
        icon(ui, panel, role, item)
        rect(ui, panel, shade, 0, 88, 92, 4, 4)
        if info.weight then
            local plate = valid(ref) and safe(function() return ref.WeightnumBase end)
            pal.image(art, plate, 0, 0, 39, 17, 4)
            local weight = ("%.1f"):format(info.weight)
            if ui.lang == "fr" then weight = weight:gsub("%.", ",") end
            local label = text(ui, panel, weight, 3, -2, 50, 20, 11, white, 0)
            if valid(ref) and valid(label) then
                pcall(function()
                    label:SetFont(ref.Text_ItemWeight.Font)
                    local font = label.Font
                    font.Size = font.Size * 92 // 76
                    label:SetFont(font)
                    label:SetColorAndOpacity(ref.Text_ItemWeight.ColorAndOpacity)
                end)
            end
        end
        c.detail_index, c.durability, c.max = index, info.durability, info.max
        if info.durability and info.max and info.max > 0 then
            rect(ui, panel, white, 1, 83, 90 * math.min(1, math.max(0, info.durability / info.max)), 3, 4)
            if info.durability <= 0 then
                local repair = valid(ref) and safe(function() return ref.OverlayRepair end)
                local count = valid(repair) and safe(function() return repair:GetChildrenCount() end) or 0
                local painted
                for i = 0, count - 1 do
                    local source = safe(function() return repair:GetChildAt(i) end)
                    local size = safe(function()
                        if source.Slot.HorizontalAlignment == 2 then return source.Brush.ImageSize.X * 92 / 76 end
                    end) or 92
                    local inset = (92 - size) / 2
                    painted = pal.image(art, source, inset, inset, size, size, 6) or painted
                end
                if not painted then rect(ui, panel, rgb(255, 40, 35, 0.32), 0, 0, 92, 92, 6) end
            end
        end
    else
        local shortcut = ui.keys["tool_" .. role.key]
        hint = title .. (shortcut and ("  ·  " .. shortcut) or "")
            .. "\n" .. t(ui.lang, "tool_choose")
    end
    return drop_button(ui, c.outer, title, hint, c.click)
end

local function fallback_panel(ui, c, title)
    -- Palworld's animated focus frame reads the button's layout size, before
    -- render transforms. Keep the hit box unscaled and scale only the art.
    local outer = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    local panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    if not valid(add(outer, panel, 0, 0, 92, 92, 0)) then return end
    c.outer, c.art = outer, panel
    pcall(function() outer:SetVisibility(4) end)
    pcall(function() panel:SetRenderTransformPivot({ X = 0, Y = 0 }) end)
    pcall(function() panel:SetVisibility(4) end)
    pcall(function() panel:SetClipping(0) end)
    if not c.native and ui.equipment then
        local ref = ui.equipment[c.row]
        local row = layout.equipment_row(ui.page.Canvas_EquipmentSlots, ref)
        if row then
            c.panel = pal.equipment_section(ui, ref, title, outer)
            if c.panel then
                c.host, c.local_size = ui.page.Canvas_EquipmentSlots, row.w
                panel:SetRenderScale({ X = row.w / 92, Y = row.w / 92 })
                return outer
            end
        end
    end
    local slot = add(ui.canvas, outer, 0, 0, 92, 92, 50)
    if not valid(slot) then return end
    c.panel, c.slot = outer, slot
    local label = text(ui, panel, title, 1, -30, 100, 25, 13, heading, 0)
    pal.equipment_heading({ tree = ui.tree, panel = panel }, ui.page, label, 13)
    return outer
end

local function cell(ui, role, row)
    local home, state = role.home, ui.state
    local borrowed = ui.swap and ui.swap.home == home
    local active = borrowed or (state.direct and state.index == home)
    local index = borrowed and ui.swap.index or home
    local item = state.items[index]
    if item and not item.id then item = nil end
    local title = t(ui.lang, role.key == "rod" and "rod_heading" or role.key)
    local c = { role = role, row = row }
    c.click = function()
        if state.size == 10 and not active then drop(ui, role) end
    end
    if state.size == 10 then c.native = adapter.tool_button(ui, index) end
    if c.native then
        c.can_drag = item ~= nil and not active and not ui.busy
        pcall(function() c.native.IsEnableDragDrop = c.can_drag and not ui.receiving end)
        if ui.equipment and pal.equipment_section then
            c.panel = pal.equipment_section(ui, ui.equipment[row], title, c.native)
            if c.panel then c.host, c.btn = ui.page.Canvas_EquipmentSlots, c.native end
        end
    end
    if not c.panel then
        if not fallback_panel(ui, c, title) then return end
        if c.native then
            c.btn, c.hit = c.native, add(c.panel, c.native, 0, 0, 92, 92, 10)
        else
            c.btn, c.hit = fallback_button(ui, c, t(ui.lang, role.key), item, index)
            if c.local_size and valid(c.hit) then c.hit:SetSize({ X = c.local_size, Y = c.local_size }) end
        end
    end
    ui.cells[#ui.cells + 1] = c
    c.button_id = address(c.btn)
    if valid(c.btn) then c.inner_id = address(safe(function() return c.btn.WBP_PalInvisibleButton end)) end
    if item then c.remove = choice(ui, role) end
end

local function highlight(c)
    local hover = valid(c.btn) and safe(function() return c.btn:IsHovered() end)
    local focus = valid(c.btn) and safe(function() return c.btn:HasKeyboardFocus() or c.btn:HasFocusedDescendants() end)
    local color = (focus or hover) and cyan or edge
    if c.color ~= color and valid(c.focus) then
        if pcall(function() c.focus:SetVisibility((focus or hover) and 3 or 1) end) then c.color = color end
    elseif c.color ~= color and valid(c.edge) then
        if pcall(function() c.edge:SetBrushColor(color) end) then c.color = color end
    end
    return hover
end

local function place(ui)
    local function align(c)
        if not valid(c.panel) then return end
        local r = ui.rows[c.row]
        local scale = r.w / 92
        local x = c.host and r.neighbour_x or r.x - 1.5 * r.w
        if x == c.x and r.y == c.y and scale == c.scale then return end
        c.x, c.y, c.scale = x, r.y, scale
        -- Native sections inherit the equipment canvas transform. Keep the
        -- viewport coordinates only for drag fallback when Slate reports NaN.
        if c.host or not valid(c.slot) then return end
        pcall(function()
            c.slot:SetPosition({ X = x, Y = r.y })
            c.slot:SetSize({ X = r.w, Y = r.w })
            if valid(c.hit) then c.hit:SetSize({ X = r.w, Y = r.w }) end
            c.art:SetRenderScale({ X = scale, Y = scale })
        end)
        local pos = safe(function() return c.slot:GetPosition() end)
        if pos then pcall(function() c.panel:SetRenderTranslation({ X = x - pos.X, Y = r.y - pos.Y }) end) end
    end
    for _, c in ipairs(ui.cells) do
        align(c)
        if not c.native then highlight(c) end
    end
end

local function draw(ui)
    local signature = ui.signature
    clear(ui)
    ui.signature = signature
    for i, role in ipairs(slots.list) do cell(ui, role, i) end
    place(ui)
end

local function receiving(ui, enabled)
    if ui.receiving == enabled then return end
    ui.receiving = enabled
    for _, c in ipairs(ui.cells) do
        if c.can_drag and valid(c.native) then
            pcall(function() c.native.IsEnableDragDrop = not enabled end)
        end
    end
end

local function start_native(widget, _, operation)
    local ui = active
    if not ui or not inventory.current(ui) then return end
    ui.drag, ui.cancel_drag = nil, false
    receiving(ui, true)
    begin_drag(ui, widget, operation)
end

-- Slate can cancel an unhandled operation and report the mouse release
-- before the queued game-thread edit runs. Freeze the first target only.
local function defer_drop(ui, drag, c, submit)
    if not c or ui.busy or ui.cancel_drag or adapter.cancelled_drag(ui.pc) or not inventory.current(ui) then
        ui.drag = nil
        return
    end
    drag.released = true
    ExecuteInGameThread(function()
        if ui.drag ~= drag then return end
        ui.drag = nil
        if not inventory.current(ui) or ui.cells[c.row] ~= c or ui.busy or ui.cancel_drag
            or adapter.cancelled_drag(ui.pc) then return end
        if submit then
            if adapter.tool_lift(ui.pc, ui.state) == nil then submit() end
        else
            drop(ui, c.role, drag)
        end
    end)
end

local function native_drop(widget, _, operation)
    local ui = active
    if not ui then return end
    receiving(ui, false)
    local drag = ui.drag
    if not drag or drag.released or not valid(operation) then return end
    local payload = safe(function() return address(operation.Payload) end)
    if not drag.outgoing then
        local target = native_cell(ui, widget)
        if target and payload and payload == drag.sender then defer_drop(ui, drag, target) end
        return
    end
    local c, state = drag.outgoing, drag.snapshot
    if drag.operation ~= address(operation) or not payload or payload ~= address(c.panel) then return end
    local other = adapter.drop_destination(widget, state)
    if not other then return end
    local item = state.items[other]
    if item.id and not slots.accepts(c.role.key, item.name) then return end
    defer_drop(ui, drag, c, choice(ui, c.role, other, nil, state))
end

-- Utility cells decline vanilla drops so the source receives cancellation
-- even when Slate consumes the controller's mouse release.
local function finish_native(widget)
    local ui = active
    if not ui then return end
    receiving(ui, false)
    if not ui.drag or ui.drag.sender ~= address(widget) or ui.drag.released then return end
    local drag = ui.drag
    if drag.outgoing then ui.drag = nil return end
    local c, hit = drag_target(ui, drag)
    trace("Inventory handoff: source=%d target=%s (%s)", drag.source, c and c.role.key or "-", hit)
    defer_drop(ui, drag, c)
end

function inventory.cancel_drag()
    if active then active.drag, active.cancel_drag = nil, true end
end

function inventory.right_click(ui, origin, cell)
    if not inventory.current(ui) or ui.busy or ui.quick or not ui.state or not valid(ui.pc) then return end
    if cell and ui.cells[cell.row] ~= cell then return end
    if ui.drag or ui.dragging then
        trace("Inventory right click: drag cancelled")
        return inventory.cancel_drag()
    end
    local c, hit = cell, "event"
    if not c then c, hit = layout.target(ui) end
    if not c and ui.miss_logged then return end
    if not c then ui.miss_logged = true end
    trace("Inventory right click: %s target=%s (%s)", origin or "controller", c and c.role.key or "-", hit)
    if c and c.remove and adapter.tool_lift(ui.pc, ui.state) == nil then c.remove() end
end

local function click_tool(widget)
    local ui = active
    if not ui or ui.busy or ui.drag or ui.dragging then return end
    local c = native_cell(ui, widget)
    if not c then return end
    local state = ui.state
    local source, model, home = adapter.tool_lift(ui.pc, state)
    local cursor_id = address(model)
    if not cursor_id then return end
    ExecuteInGameThread(function()
        if not inventory.current(ui) or ui.cells[c.row] ~= c or ui.busy or ui.drag or ui.dragging then return end
        local current, cursor, held = adapter.tool_lift(ui.pc, ui.state)
        if current ~= source or home ~= held or address(cursor) ~= cursor_id then return end
        if c.can_drag and adapter.lift_slot and (source == nil or home == c.role.home) then
            adapter.click_stored_tool(state, c.native, c.role.home, cursor, home ~= nil)
        elseif source then
            c.click()
        end
    end)
end

-- The vanilla button reads IsEnableQuickEquip in OnMouseButtonUp. Reserve
-- just this right press, before the game can send a competing equip request.
local function reserve_equip(ui, widget, id)
    if ui.drag or ui.dragging or not ui.signature or not ui.state or ui.state.size ~= 10 then return end
    if not inventory.current(ui) or address(safe(function() return ui.page.CurrentSlot end)) ~= id then return end
    if ui.quick and ui.quick.id == id then return end
    restore_equip(ui)
    if safe(function() return widget.IsEnableQuickEquip end) ~= true then return end
    -- Sorting can rebind a bag button between two display polls.
    local state = ui.state
    local source = adapter.drag_source(widget, state)
    if not source then
        state = adapter.tool_snapshot(ui.ctx, true)
        if not state or state.address ~= ui.state.address or state.bag_address ~= ui.state.bag_address
            or state.size ~= 10 then return end
        source = adapter.drag_source(widget, state)
    end
    if not source or source >= 0 or adapter.tool_lift(ui.pc, state) ~= nil then return end
    local role = slots.quick_target(state, state.items[source].name)
    if not role then return end
    local assign = choice(ui, role, source, nil, state)
    if pcall(function() widget.IsEnableQuickEquip = false end) then
        ui.quick = { id = id, button = widget, source = source, state = state, assign = assign }
    end
end

local function release_mouse(widget, event)
    local ui = active
    if not ui or not adapter.right_button_event(event) then return end
    if not ui.quick then return end
    local press = restore_equip(ui)
    if press.id ~= address(widget) or not inventory.current(ui) or ui.busy
        or adapter.drag_source(widget, press.state) ~= press.source then return end
    ExecuteInGameThread(function()
        if inventory.current(ui) and not ui.busy and not ui.drag and not ui.dragging
            and adapter.tool_lift(ui.pc, ui.state) == nil then
            press.assign()
        end
    end)
end

local function leave_button(widget)
    if active and active.quick and active.quick.id == address(widget) then restore_equip(active) end
end

local function preview_mouse(widget, event)
    local ui = active
    if not ui or ui.busy then return end
    local id = address(widget)
    if not id then return end
    for _, c in ipairs(ui.cells) do
        if id == c.button_id or id == c.inner_id then
            if adapter.right_button_event(event) then
                ExecuteInGameThread(function() inventory.right_click(ui, "UMG", c) end)
            end
            return
        end
    end
    if adapter.right_button_event(event) then
        reserve_equip(ui, widget, id)
    end
end

function inventory.sample(pc)
    local ui = active
    if not ui or ui.suspended then return end
    local down = adapter.right_click(pc)
    local left, released = adapter.left_mouse(pc)
    local dragging = valid(ui.widget_lib) and safe(function() return ui.widget_lib:IsDragDropping() end)
    local ended = ui.dragging and dragging == false
    if ended then receiving(ui, false) end
    if (dragging and not ui.dragging) or (left and not ui.left) then
        ui.cancel_drag = false
        if not ui.drag then
            local op = dragging and safe(function() return ui.widget_lib:GetDragDroppingContent() end)
            local payload = valid(op) and safe(function() return op.Payload end)
            begin_drag(ui, payload, op)
        end
    end
    if ui.drag and adapter.cancelled_drag(pc) then inventory.cancel_drag() end
    ui.dragging = dragging
    local dropping = ended or (left == false and (ui.left or (released and not ui.released)))
    ui.left, ui.released = left, released
    local clicked = down and not ui.right
    ui.right = down
    if not clicked and not dropping then return end
    local drag = ui.drag
    if dropping and drag and drag.released then return end
    if dropping then ui.drag = nil end
    if ui.busy or not inventory.current(ui) then return end
    if dropping then
        if drag and drag.outgoing then return end
        if ui.cancel_drag or adapter.cancelled_drag(pc) then return end
        local c = drag_target(ui, drag)
        if c then return drop(ui, c.role, drag) end
        return
    end
    inventory.right_click(ui)
end

-- Between normal session polls only refresh geometry, hover and focus.
-- A submitted command always bypasses the display cache.
function inventory.idle()
    local ui = active
    if not ui or ui.busy or not valid(ui.pc) or not layout.visible(ui.page)
        or safe(function() return ui.pc.bShowMouseCursor end) ~= true then return false end
    if ui.ticks >= 5 then return false end
    ui.ticks = ui.ticks + 1
    if suspend_if_hidden(ui) then return true end
    if ui.suspended then return false end
    if ui.signature then
        local rows = layout.find(ui)
        if not rows then return false end
        ui.rows = rows
        place(ui)
    end
    return true
end

local function hide(ui, reason)
    if ui.warning ~= reason then
        print("[SmartUtilities] Inventory tools hidden: " .. reason .. "\n")
        ui.warning = reason
    end
    reset_input(ui)
    clear(ui)
end

function inventory.watch(wake, setup)
    if layout.watch_page then layout.watch_page(wake, setup) end
end

function inventory.poll(ctx, root, lang, keys, submit, busy, refresh, candidate)
    if candidate then
        if not layout.find_page(ctx.pc, candidate) then return end
        if active and address(active.page) ~= address(candidate) then inventory.close() end
        if active and active.signature and address(active.pc) == address(ctx.pc) then return end
    end
    if active and (not layout.visible(active.page) or address(ctx.pc) ~= address(active.pc)) then inventory.close() end
    if not active then
        local page = candidate or layout.find_page(ctx.pc)
        if not page then return end
        active = { page = page, pc = ctx.pc, actions = {}, cells = {} }
        local function panel_changed(sender)
            local ui = active
            if not ui or not valid(sender) or address(sender) ~= address(ui.page) then return end
            ExecuteInGameThread(function()
                if active == ui then refresh() end
            end)
        end
        adapter.install_tool_input({ start = start_native, drop = native_drop, finish = finish_native,
            preview = preview_mouse, click = click_tool, release = release_mouse, leave = leave_button,
            panel_changed = panel_changed })
    end
    local ui = active
    ui.ticks, ui.busy = 0, busy
    if suspend_if_hidden(ui) then return end
    ui.suspended = nil
    if not valid(ui.canvas) or not valid(ui.tree) then
        if ui.attempts and ui.attempts >= 2 then return end
        local reason = layout.open(ui)
        if reason then
            if candidate then return "pending" end
            ui.attempts = (ui.attempts or 0) + 1
            return hide(ui, reason)
        end
        ui.attempts = nil
    end
    ui.ctx, ui.lang, ui.keys = ctx, lang, keys
    local rows, source = layout.find(ui)
    if candidate and not rows then return "pending" end
    if not rows then return hide(ui, "geometry unavailable on " .. ui.root_class) end
    if not widgets.install() then return hide(ui, "click hook unavailable") end
    local state, why = adapter.tool_snapshot(ctx, true)
    local rec, _, err = store.load(root, ctx)
    if not state or err or state.size ~= 10 or not rec or rec.legacy or rec.container ~= state.id then
        return hide(ui, tostring(why or err or "unrecognized layout"))
    end
    ui.warning = nil
    local swap = rec and (rec.swap or rec.last_swap)
    if swap and slots.pair(state, swap) ~= "out" then swap = nil end
    ui.rows, ui.submit = rows, submit
    ui.state, ui.busy, ui.swap = state, busy, swap
    local parts = { lang, tostring(address(ui.canvas)), tostring(state.address), tostring(state.index),
        tostring(state.unlocked), tostring(state.bag_address), tostring(swap and swap.tool), tostring(busy) }
    for i = -(state.bag_size or 0), state.size - 1 do parts[#parts + 1] = state.items[i].id or "-" end
    local signature = table.concat(parts, "|")
    for _, c in ipairs(ui.cells) do
        if not valid(c.panel) or address(safe(function() return c.panel:GetParent() end)) ~= address(c.host or ui.canvas) then
            ui.signature = nil
        elseif c.detail_index and ui.signature == signature then
            local info = adapter.tool_details(ctx, state, c.detail_index)
            if info.durability ~= c.durability or info.max ~= c.max then ui.signature = nil end
        end
    end
    if ui.signature ~= signature or #ui.cells ~= 4 then
        ui.signature = signature
        draw(ui)
    else place(ui) end
    local native = 0
    for _, c in ipairs(ui.cells) do
        if c.native then native = native + 1 end
    end
    if ui.attached ~= source or ui.native_count ~= native then
        local first = rows[1]
        trace("Inventory tools: source=%s root=%s cells=%d native=%d head=%.1f,%.1f size=%.1f slots=%d",
            source, ui.root_class, #ui.cells, native, first.x, first.y, first.w, state.size)
        ui.attached, ui.native_count = source, native
    end
end

return inventory
