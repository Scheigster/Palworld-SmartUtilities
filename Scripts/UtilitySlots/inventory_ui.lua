local adapter = require("UtilitySlots.ue4ss_adapter")
local slots = require("UtilitySlots.tool_slots")
local store = require("UtilitySlots.tool_store")
local layout = require("UtilitySlots.inventory_layout")
local widgets = require("UtilitySlots.widgets")
local t = require("UtilitySlots.i18n").t
local rgb = require("UtilitySlots.slot_manager").srgb_to_linear
local valid, safe, address, add = widgets.valid, widgets.safe, widgets.address, widgets.add
local inventory, active = {}, nil
local white, cyan = rgb(219, 239, 242), rgb(0, 194, 248)
local heading = rgb(160, 237, 250)
local dark, edge = rgb(7, 17, 25, 0.94), rgb(158, 177, 180, 0.34)
local rarity = { rgb(76, 158, 59), rgb(0, 169, 236), rgb(184, 70, 235), rgb(247, 158, 36) }
local digits = { One = "1", Two = "2", Three = "3", Four = "4" }

local function clear(ui)
    widgets.release(ui)
    for _, cell in ipairs(ui.cells) do
        if valid(cell.panel) then pcall(function() cell.panel:RemoveFromParent() end) end
    end
    if ui.popup and valid(ui.popup.panel) then pcall(function() ui.popup.panel:RemoveFromParent() end) end
    ui.cells, ui.signature, ui.popup, ui.options = {}, nil, nil, {}
end

function inventory.close()
    if active then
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
        ui.suspended, ui.pick, ui.drag, ui.focus, ui.cancel_drag = true, nil, nil, nil, true
        clear(ui)
        print("[UtilitySlots] Inventory tools hidden: equipment panel inactive\n")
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

local function button(ui, panel, title, hint, x, y, w, h, fn)
    local btn = widgets.button(ui, title, function()
        if inventory.current(ui) and not ui.busy then fn() end
    end)
    if not valid(btn) then return end
    pcall(function() btn:SetRenderOpacity(0.001) end)
    pcall(function() btn:SetToolTipText(FText(hint)) end)
    local inner = safe(function() return btn.WBP_PalInvisibleButton end)
    if valid(inner) then pcall(function() inner:SetToolTipText(FText(hint)) end) end
    return btn, add(panel, btn, x, y, w, h, 10)
end

local function icon(ui, panel, role, item)
    local image = widgets.construct(ui.tree, "/Script/UMG.Image")
    if not valid(image) then return end
    local suffix = role.icon
    if item then
        local n = item.name:match("^FishingRod_0?([1-6])")
        if n then suffix = "FishingRod_" .. n end
        if item.name:lower():find("stone") then suffix = suffix:gsub("_03$", "_00") end
    end
    local asset = "T_itemicon_Weapon_" .. suffix
    local path = "/Game/Others/InventoryItemIcon/Texture/" .. asset .. "." .. asset
    local texture = safe(function() return StaticFindObject(path) end)
    if not valid(texture) then
        pcall(function() LoadAsset(path) end)
        texture = safe(function() return StaticFindObject(path) end)
    end
    if valid(texture) then pcall(function() image:SetBrushFromTexture(texture, false) end) end
    if item then adapter.tool_texture(image, item.name)
    else pcall(function() image:SetRenderOpacity(0.22) end) end
    pcall(function() image:SetVisibility(3) end)
    add(panel, image, 3, 3, 86, 86, 3)
end

local function choice(ui, role, source, lifted)
    local state = ui.state
    local payload = { home = role.home, source = source, lifted = lifted, id = source and state.items[source].id,
        expected = state.items[role.home] and state.items[role.home].id, address = state.address,
        container = state.id, bag = state.bag_id, bag_address = state.bag_address }
    return function()
        ui.drag, ui.pick, ui.busy, ui.focus = nil, nil, true, role
        ui.submit(ui, "tool_edit", payload)
    end
end

local function begin_drag(ui, widget)
    if not ui or not ui.state or ui.busy or ui.state.size ~= 10 then return end
    local source = adapter.drag_source(widget, ui.state) or adapter.tool_lift(ui.pc, ui.state)
    if not source then
        if valid(widget) then
            print("[UtilitySlots] Inventory drag: no matching source on " .. adapter.class_name(widget) .. "\n")
        end
        return
    end
    local item = ui.state.items[source]
    local role = slots.by_key[slots.role(item.name)]
    if not role then return end
    -- Freeze both identities at pickup, including the previous occupant.
    ui.drag = { source = source, id = item.id, role = role, sender = address(widget),
        assign = choice(ui, role, source, "drag") }
    print(("[UtilitySlots] Inventory drag: source=%d role=%s\n"):format(source, role.key))
end

local function drop(ui, role, drag)
    local state = ui.state
    local source, model = adapter.tool_lift(ui.pc, state)
    if drag then
        print(("[UtilitySlots] Inventory release: role=%s source=%d cursor=%s\n")
            :format(role.key, drag.source, tostring(source)))
        local entry = state.items[drag.source]
        if role ~= drag.role or not entry or entry.id ~= drag.id
            or (source ~= nil and source ~= drag.source) then
            ui.submit(ui, "tool_edit", { invalid_drop = true })
        else
            drag.assign()
        end
        return true
    end
    if source == nil then
        if not valid(model) and not ui.warned_lift then
            print("[UtilitySlots] Inventory lift model unavailable. Using tool picker.\n")
            ui.warned_lift = true
        end
        return false
    end
    print(("[UtilitySlots] Inventory drop: role=%s source=%s\n"):format(role.key, tostring(source)))
    if not source or slots.role(state.items[source].name) ~= role.key or state.size ~= 10 then
        ui.submit(ui, "tool_edit", { invalid_drop = true })
    else
        choice(ui, role, source, true)()
    end
    return true
end

local draw
local function picker(ui, role, row)
    local entries, state = {}, ui.state
    local function candidate(i)
        local item = state.items[i]
        if (i >= 0 and i == state.index) or not item.id or item.id == state.held
            or slots.reserved(ui.swap, role.home, i, item.id)
            or slots.role(item.name) ~= role.key then return end
        local info = adapter.tool_details(ui.ctx, state, i)
        local where = t(ui.lang, i < 0 and "tool_bag" or "tool_grid", i < 0 and -i or i + 1)
        local title = (info.label or item.name) .. "  ·  " .. where
        if info.durability then title = title .. ("  ·  %d"):format(math.floor(info.durability)) end
        entries[#entries + 1] = { title, choice(ui, role, i) }
    end
    if state.items[role.home].id then
        entries[1] = { t(ui.lang, "tool_return"), choice(ui, role) }
    end
    for i = 0, state.unlocked - 1 do candidate(i) end
    for i = 1, state.bag_size or 0 do candidate(-i) end
    if #entries == 0 then entries[1] = { t(ui.lang, "tool_none") } end
    local pages = math.ceil(#entries / 4)
    ui.offset = math.min(ui.offset, pages - 1)
    local count = math.min(4, #entries - ui.offset * 4)
    local panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    local slot = add(ui.canvas, panel, 0, 0, 302, (count + (pages > 1 and 1 or 0)) * 38, 51)
    if not valid(slot) then return end
    ui.popup = { row = row, slot = slot, panel = panel }
    pcall(function() panel:SetRenderTransformPivot({ X = 0, Y = 0 }) end)
    local function option(title, n, fn)
        local y = (n - 1) * 38
        rect(ui, panel, dark, 0, y, 302, 38, 1)
        rect(ui, panel, edge, 0, y, 302, 1, 2)
        text(ui, panel, title, 8, y + 7, 286, 26, 13, white)
        if fn then
            local btn = button(ui, panel, title, title, 0, y, 302, 38, fn)
            ui.options[#ui.options + 1] = { btn = btn, edge = rect(ui, panel, edge, 0, y, 3, 38, 4) }
        end
    end
    for n = 1, count do
        local item = entries[ui.offset * 4 + n]
        option(item[1], n, item[2])
    end
    if pages > 1 then
        option(t(ui.lang, "tool_next", ui.offset + 1, pages), count + 1, function()
            ui.offset = (ui.offset + 1) % pages
            draw(ui)
        end)
    end
end

local function cell(ui, role, row)
    local home, state = role.home, ui.state
    local borrowed = ui.swap and ui.swap.home == home
    local index = borrowed and ui.swap.index or home
    local item = state.items[index]
    if item and not item.id then item = nil end
    local title = t(ui.lang, role.key)
    -- Palworld's animated focus frame reads the button's layout size, before
    -- render transforms. Keep the hit box unscaled and scale only the art.
    local outer = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    local panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    if not valid(add(outer, panel, 0, 0, 92, 92, 0)) then return end
    local slot = add(ui.canvas, outer, 0, 0, 92, 92, 50)
    if not valid(slot) then return end
    local c = { panel = outer, art = panel, slot = slot, role = role, row = row }
    pcall(function() outer:SetVisibility(4) end)
    ui.cells[#ui.cells + 1] = c
    pcall(function() panel:SetRenderTransformPivot({ X = 0, Y = 0 }) end)
    pcall(function() panel:SetVisibility(4) end)
    pcall(function() panel:SetClipping(0) end)
    c.edge = rect(ui, panel, edge, 0, 0, 92, 92, 0)
    rect(ui, panel, dark, 1, 1, 90, 90, 1)
    local wide = role.key == "rod" and ui.lang == "fr"
    rect(ui, panel, heading, -15, -33, 3, 23, 2)
    local label = text(ui, panel, title, 1, wide and -29 or -30, 100, 25, wide and 11 or 13, heading, 0)
    if valid(label) then
        pcall(function()
            local font = label.Font
            font.TypefaceFontName = FName("Regular")
            label:SetFont(font)
        end)
    end
    local shortcut = ui.keys[role.key]
    local hint = title .. (shortcut and ("  ·  Alt+" .. (digits[shortcut] or shortcut)) or "")
    if item then
        local info = adapter.tool_details(ui.ctx, state, index)
        hint = hint .. "\n" .. (info.label or item.name)
        local color = rarity[info.rarity] or edge
        rect(ui, panel, color, 0, 88, 92, 4, 4)
        if info.weight then
            local weight = ("%.1f"):format(info.weight)
            if ui.lang == "fr" then weight = weight:gsub("%.", ",") end
            text(ui, panel, weight, 3, 0, 50, 20, 11, white, 0)
        end
        if info.durability and info.max and info.max > 0 then
            hint = hint .. ("\n%.0f / %.0f"):format(info.durability, info.max)
            rect(ui, panel, white, 1, 83, 90 * math.min(1, math.max(0, info.durability / info.max)), 3, 4)
        end
    end
    icon(ui, panel, role, item)
    local help = state.size == 6 and "tool_prepare_first" or borrowed and "tool_stow_first"
        or item and "tool_replace" or "tool_choose"
    c.btn, c.hit = button(ui, outer, title, hint .. "\n" .. t(ui.lang, help), 0, 0, 92, 92, function()
        if state.size ~= 10 or borrowed then return ui.submit(ui, "tool_edit", { home = home }) end
        if drop(ui, role) then return end
        ui.drag = nil
        ui.focus = role
        if ui.pick == role then ui.pick = nil else ui.pick = role end
        ui.offset = 0
        draw(ui)
    end)
    c.button_id = address(c.btn)
    if valid(c.btn) then c.inner_id = address(safe(function() return c.btn.WBP_PalInvisibleButton end)) end
    if item then c.remove = choice(ui, role) end
    if ui.pick == role then picker(ui, role, row) end
end

local function highlight(c, selected)
    local hover = valid(c.btn) and safe(function() return c.btn:IsHovered() end)
    local focus = valid(c.btn) and safe(function() return c.btn:HasKeyboardFocus() or c.btn:HasFocusedDescendants() end)
    local color = (selected or focus or hover) and cyan or edge
    if c.color ~= color and valid(c.edge) then
        if pcall(function() c.edge:SetBrushColor(color) end) then c.color = color end
    end
    return hover
end

local function place(ui)
    local function align(c, offset)
        if not valid(c.slot) or not valid(c.panel) then return end
        local r = ui.rows[c.row]
        local scale = r.w / 92
        local x = r.x - 1.34 * r.w - offset * scale
        if x == c.x and r.y == c.y and scale == c.scale then return end
        c.x, c.y, c.scale = x, r.y, scale
        pcall(function()
            c.slot:SetPosition({ X = x, Y = r.y })
            if valid(c.art) then
                c.slot:SetSize({ X = r.w, Y = r.w })
                if valid(c.hit) then c.hit:SetSize({ X = r.w, Y = r.w }) end
                c.art:SetRenderScale({ X = scale, Y = scale })
            else
                c.panel:SetRenderScale({ X = scale, Y = scale })
            end
        end)
        local pos = safe(function() return c.slot:GetPosition() end)
        if pos then pcall(function() c.panel:SetRenderTranslation({ X = x - pos.X, Y = r.y - pos.Y }) end) end
    end
    if ui.popup then align(ui.popup, 314) end
    for _, c in ipairs(ui.cells) do
        align(c, 0)
        highlight(c, ui.pick == c.role)
    end
    for _, opt in ipairs(ui.options) do highlight(opt) end
end

draw = function(ui)
    local signature = ui.signature
    clear(ui)
    ui.signature = signature
    for i, role in ipairs(slots.list) do cell(ui, role, i) end
    place(ui)
    if ui.focus and valid(ui.pc) then
        local target = ui.options[1] or ui.cells[ui.focus.home - 5]
        if target and valid(target.btn) then
            local inner = safe(function() return target.btn.WBP_PalInvisibleButton end)
            local focus = valid(inner) and inner or target.btn
            pcall(function() focus:SetUserFocus(ui.pc) end)
        end
        ui.focus = nil
    end
end

local function start_native(widget)
    local ui = active
    if not ui or not inventory.current(ui) then return end
    ui.drag, ui.cancel_drag = nil, false
    begin_drag(ui, widget)
end

-- A utility cell is outside Palworld's item-slot class. The source receives
-- an unhandled drop, which is actionable only inside a matching cell.
local function finish_native(widget)
    local ui = active
    if not ui or not ui.drag or ui.drag.sender ~= address(widget) then return end
    local drag = ui.drag
    local c, hit = layout.target(ui)
    print(("[UtilitySlots] Inventory handoff: source=%d target=%s (%s)\n")
        :format(drag.source, c and c.role.key or "-", hit))
    if not c or ui.busy or ui.cancel_drag or adapter.cancelled_drag(ui.pc) or not inventory.current(ui) then
        ui.drag = nil
        return
    end
    -- Keep the release target until the deferred callback runs, even if a
    -- Slate poll observes the end of the drag after the pointer has moved.
    drag.released = c.role
    ExecuteInGameThread(function()
        if ui.drag ~= drag then return end
        ui.drag = nil
        if inventory.current(ui) and not ui.busy and not ui.cancel_drag and not adapter.cancelled_drag(ui.pc) then
            drop(ui, drag.released, drag)
        end
    end)
end

function inventory.cancel_drag()
    if active then active.drag, active.cancel_drag = nil, true end
end

function inventory.right_click(ui, origin, cell)
    if not inventory.current(ui) or ui.busy or not ui.state or not valid(ui.pc) then return end
    if cell and ui.cells[cell.row] ~= cell then return end
    if ui.drag or ui.dragging then
        print("[UtilitySlots] Inventory right click: drag cancelled\n")
        return inventory.cancel_drag()
    end
    local c, hit = cell, "event"
    if not c then c, hit = layout.target(ui) end
    if not c and ui.miss_logged then return end
    if not c then ui.miss_logged = true end
    print(("[UtilitySlots] Inventory right click: %s target=%s (%s)\n")
        :format(origin or "controller", c and c.role.key or "-", hit))
    if c and c.remove and adapter.tool_lift(ui.pc, ui.state) == nil then c.remove() end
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
end

function inventory.sample(pc)
    local ui = active
    if not ui or ui.suspended then return end
    local down = adapter.right_click(pc)
    local left, released = adapter.left_mouse(pc)
    local dragging = valid(ui.widget_lib) and safe(function() return ui.widget_lib:IsDragDropping() end)
    local ended = ui.dragging and dragging == false
    if (dragging and not ui.dragging) or (left and not ui.left) then
        ui.cancel_drag = false
        if not ui.drag then
            local payload = dragging and safe(function()
                local op = ui.widget_lib:GetDragDroppingContent()
                if valid(op) then return op.Payload end
            end)
            begin_drag(ui, payload)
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
        if ui.cancel_drag or adapter.cancelled_drag(pc) then return end
        local c = layout.target(ui)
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

local function find_page(pc)
    for _, candidate in ipairs(safe(function() return FindAllOf("WBP_InventoryEquipment_C") end) or {}) do
        if layout.visible(candidate) then
            local name = safe(function() return candidate:GetFullName() end) or ""
            local owner = safe(function() return candidate:GetOwningPlayer() end)
            if not name:find("Default__", 1, true) and (not valid(owner) or address(owner) == address(pc)) then
                return candidate
            end
        end
    end
end

local function hide(ui, reason)
    if ui.warning ~= reason then
        print("[UtilitySlots] Inventory tools hidden: " .. reason .. "\n")
        ui.warning = reason
    end
    ui.pick, ui.drag = nil, nil
    clear(ui)
end

function inventory.poll(ctx, root, lang, keys, submit, busy, refresh)
    if active and (not layout.visible(active.page) or address(ctx.pc) ~= address(active.pc)) then inventory.close() end
    if not active then
        local page = find_page(ctx.pc)
        if not page then return end
        active = { page = page, pc = ctx.pc, actions = {}, cells = {} }
        adapter.install_tool_input(start_native, finish_native, preview_mouse, function(sender)
            local ui = active
            if not ui or not valid(sender) or address(sender) ~= address(ui.page) then return end
            ExecuteInGameThread(function()
                if active == ui then refresh() end
            end)
        end)
    end
    local ui = active
    ui.ticks, ui.busy = 0, busy
    if suspend_if_hidden(ui) then return end
    ui.suspended = nil
    if not valid(ui.canvas) or not valid(ui.tree) then
        if ui.attempts and ui.attempts >= 2 then return end
        ui.attempts = (ui.attempts or 0) + 1
        local reason = layout.open(ui)
        if reason then return hide(ui, reason) end
        ui.attempts = nil
    end
    local rows, source = layout.find(ui)
    if not rows then return hide(ui, "geometry unavailable on " .. ui.root_class) end
    if not widgets.install() then return hide(ui, "click hook unavailable") end
    local state, why = adapter.tool_snapshot(ctx, true)
    local rec, _, err = store.load(root, ctx)
    if not state or err or (state.size ~= 6 and state.size ~= 10) or (rec and rec.legacy)
        or (state.size == 10 and (not rec or rec.container ~= state.id)) then
        return hide(ui, tostring(why or err or "unrecognized layout"))
    end
    ui.warning = nil
    local swap = rec and (rec.swap or rec.last_swap)
    if swap and slots.pair(state, swap) ~= "out" then swap = nil end
    ui.ctx, ui.lang, ui.keys = ctx, lang, keys
    ui.rows, ui.submit = rows, submit
    ui.state, ui.busy, ui.swap = state, busy, swap
    local parts = { tostring(address(ui.canvas)), tostring(state.address), tostring(state.index),
        tostring(state.unlocked), tostring(state.bag_address), tostring(swap and swap.tool), tostring(busy) }
    for i = -(state.bag_size or 0), state.size - 1 do parts[#parts + 1] = state.items[i].id or "-" end
    local signature = table.concat(parts, "|")
    for _, c in ipairs(ui.cells) do
        if not valid(c.panel) or address(safe(function() return c.panel:GetParent() end)) ~= address(ui.canvas) then
            ui.signature = nil
        end
    end
    if ui.signature ~= signature or #ui.cells ~= 4 then
        ui.signature, ui.pick = signature, nil
        draw(ui)
    else place(ui) end
    if ui.attached ~= source then
        local first = rows[1]
        print(("[UtilitySlots] Inventory tools: source=%s root=%s cells=%d head=%.1f,%.1f size=%.1f slots=%d\n")
            :format(source, ui.root_class, #ui.cells, first.x, first.y, first.w, state.size))
        ui.attached = source
    end
end

return inventory
