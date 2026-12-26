local adapter = require("SmartUtilities.ue4ss_adapter")
local trace = require("SmartUtilities.log").debug
local slots = require("SmartUtilities.tool_slots")
local store = require("SmartUtilities.tool_store")
local view = require("SLib.inventory_view")
local widgets = require("SLib.widgets")
local input = require("SLib.input")
local pal = require("SLib.pal_ui")
local t = require("SmartUtilities.i18n").t
local rgb = require("SLib.color").srgb_to_linear
local valid, safe, address, add = widgets.valid, widgets.safe, widgets.address, widgets.add
local decimal = require("SLib.i18n").decimal
local inventory
local white, cyan = rgb(219, 239, 242), rgb(0, 194, 248)
local dark, edge = rgb(7, 17, 25, 0.94), rgb(158, 177, 180, 0.34)
local rarity = { rgb(76, 158, 59), rgb(0, 169, 236), rgb(184, 70, 235), rgb(247, 158, 36) }

local function rect(ui, panel, color, x, y, w, h, z)
    local border = widgets.border(ui.tree, color, true)
    add(panel, border, x, y, w, h, z)
    return border
end

local function text(ui, panel, value, x, y, w, h, size, color, align)
    local label = widgets.text(ui.tree, value, size, color, true)
    if not valid(label) then
        return
    end
    pcall(function()
        label:SetJustification(align or 1)
    end)
    pcall(function()
        label:SetClipping(1)
    end)
    add(panel, label, x, y, w, h, 5)
    return label
end

local function drop_button(ui, panel, title, hint, fn)
    local btn = widgets.button(ui, title, function()
        if inventory.current(ui) and inventory.live(ui) and ui.session:available() and not ui.busy then
            fn()
        end
    end)
    if not valid(btn) then
        return
    end
    pcall(function()
        btn:SetRenderOpacity(0.001)
    end)
    if hint then
        pcall(function()
            btn:SetToolTipText(FText(hint))
        end)
        local inner = safe(function()
            return btn.WBP_PalInvisibleButton
        end)
        if valid(inner) then
            pcall(function()
                inner:SetToolTipText(FText(hint))
            end)
        end
    end
    return btn, add(panel, btn, 0, 0, 92, 92, 10)
end

local function icon(ui, panel, role, item)
    local image = widgets.construct(ui.tree, "/Script/UMG.Image")
    if not valid(image) then
        return
    end
    local suffix = slots.kind(item.name) == "multicutter" and "LaserMiningTool" or role.icon
    local n = item.name:match("^FishingRod_0?([1-6])")
    if n then
        suffix = "FishingRod_" .. n
    end
    if item.name:lower():find("stone") then
        suffix = suffix:gsub("_03$", "_00")
    end
    local asset = "T_itemicon_Weapon_" .. suffix
    local path = "/Game/Others/InventoryItemIcon/Texture/" .. asset .. "." .. asset
    local texture = safe(function()
        return StaticFindObject(path)
    end)
    if not valid(texture) then
        pcall(function()
            LoadAsset(path)
        end)
        texture = safe(function()
            return StaticFindObject(path)
        end)
    end
    if valid(texture) then
        pcall(function()
            image:SetBrushFromTexture(texture, false)
        end)
    end
    adapter.tool_texture(image, item.name)
    pcall(function()
        image:SetVisibility(3)
    end)
    add(panel, image, 3, 3, 86, 86, 3)
end

local function choice(ui, role, other, options)
    local state = options.snapshot or ui.state
    local id = other and state.items[other].id
    local payload = {
        home = role.home,
        lifted = options.lifted,
        id = id,
        quick = options.quick,
        expected = state.items[role.home] and state.items[role.home].id,
        address = state.address,
        container = state.id,
        bag = state.bag_id,
        bag_address = state.bag_address,
    }
    if id then
        payload.source = other
    else
        payload.target = other
    end
    return function()
        ui.drag = nil
        ui.submit(ui, payload)
    end
end

local function pickup(ui, widget)
    if ui.withdraw_only then
        return
    end
    if ui.state.size ~= 10 then
        return
    end
    local source = adapter.drag_source(widget, ui.state) or adapter.tool_lift(ui.pc, ui.state)
    if not source then
        return
    end
    local item = ui.state.items[source]
    if not item or not item.id then
        return
    end
    local name = item.name
    local kind = slots.kind(name)
    if not kind then
        return
    end
    trace("Inventory drag: source=%d item=%s", source, name)
    return {
        source = source,
        id = item.id,
        name = name,
        matcher = slots.by_key[kind] or function(role)
            return slots.accepts(role.key, name)
        end,
    }
end

local function drop(ui, role, drag)
    if ui.withdraw_only then
        return
    end
    local state = ui.state
    local source, _, home = adapter.tool_lift(ui.pc, state)
    if home then
        return
    end
    if drag then
        trace("Inventory release: role=%s source=%d cursor=%s", role.key, drag.source, tostring(source))
        local entry = state.items[drag.source]
        if
            not slots.accepts(role.key, drag.name)
            or not entry
            or entry.id ~= drag.id
            or (source ~= nil and source ~= drag.source)
        then
            ui.submit(ui, { invalid_drop = true })
        else
            choice(ui, role, drag.source, { lifted = "drag", snapshot = drag.snapshot })()
        end
        return true
    end
    if source == nil then
        return
    end
    trace("Inventory drop: role=%s source=%s", role.key, tostring(source))
    if not source or not slots.accepts(role.key, state.items[source].name) or state.size ~= 10 then
        ui.submit(ui, { invalid_drop = true })
    else
        choice(ui, role, source, { lifted = true })()
    end
    return true
end

local function fallback_button(ui, c, title, item, index)
    local panel, role = c.art, c.role
    local ref = ui.equipment and ui.equipment[c.row]
    local art = { panel = panel, tree = ui.tree }
    local function copy(field, z)
        local source = valid(ref) and safe(function()
            return ref[field]
        end)
        return pal.image(art, source, 0, 0, 92, 92, z)
    end
    local base = copy("Base", 0)
    if not base then
        rect(ui, panel, dark, 1, 1, 90, 90, 0)
    end
    local body = valid(ref) and safe(function()
        return ref.Base:GetParent()
    end)
    local frame = pal.image(art, pal.child(body, "Frame"), 0, 0, 92, 92, 2)
    c.focus = copy("FocusFrame", 8)
    if not frame or not c.focus then
        c.edge = rect(ui, panel, edge, 0, 0, 92, 92, -1)
    end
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
            local plate = valid(ref) and safe(function()
                return ref.WeightnumBase
            end)
            pal.image(art, plate, 0, 0, 39, 17, 4)
            local weight = decimal(ui.lang, info.weight)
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
                local repair = valid(ref)
                    and safe(function()
                        return ref.OverlayRepair
                    end)
                local count = valid(repair)
                        and safe(function()
                            return repair:GetChildrenCount()
                        end)
                    or 0
                local painted
                for i = 0, count - 1 do
                    local source = safe(function()
                        return repair:GetChildAt(i)
                    end)
                    local size = safe(function()
                        if source.Slot.HorizontalAlignment == 2 then
                            return source.Brush.ImageSize.X * 92 / 76
                        end
                    end) or 92
                    local inset = (92 - size) / 2
                    painted = pal.image(art, source, inset, inset, size, size, 6) or painted
                end
                if not painted then
                    rect(ui, panel, rgb(255, 40, 35, 0.32), 0, 0, 92, 92, 6)
                end
            end
        end
    else
        local shortcut = ui.keys["tool_" .. role.key]
        hint = title .. (shortcut and ("  ·  " .. shortcut) or "") .. "\n" .. t(ui.lang, "tool_choose")
    end
    return drop_button(ui, c.outer, title, hint, c.click)
end

local headings = { grapple = "grapple_heading", rod = "rod_heading" }

local function cell(ui, row)
    local role = slots.list[row]
    local home, state = role.home, ui.state
    local borrowed = ui.swap and ui.swap.home == home
    local active = borrowed or (state.direct and state.index == home)
    local index = borrowed and ui.swap.index or home
    local item = state.items[index]
    if item and not item.id then
        item = nil
    end
    local title = t(ui.lang, headings[role.key] or role.key)
    local c = { role = role, row = row }
    c.click = function()
        if state.size == 10 and not active then
            drop(ui, role)
        end
    end
    if state.size == 10 then
        c.native = adapter.tool_button(ui, index)
    end
    c.can_drag = item ~= nil and not active and not ui.busy
    view.cell(ui, c, title, function()
        return fallback_button(ui, c, t(ui.lang, role.key), item, index)
    end)
    if item then
        c.remove = choice(ui, role, nil, { quick = true })
    end
end

local function highlight(c)
    local hover = valid(c.btn) and safe(function()
        return c.btn:IsHovered()
    end)
    local focus = valid(c.btn)
        and safe(function()
            return c.btn:HasKeyboardFocus() or c.btn:HasFocusedDescendants()
        end)
    local color = (focus or hover) and cyan or edge
    if c.color ~= color and valid(c.focus) then
        if pcall(function()
            c.focus:SetVisibility((focus or hover) and 3 or 1)
        end) then
            c.color = color
        end
    elseif c.color ~= color and valid(c.edge) then
        if pcall(function()
            c.edge:SetBrushColor(color)
        end) then
            c.color = color
        end
    end
    return hover
end

local function destination(ui, c, state, widget)
    local other = adapter.drop_destination(widget, state)
    if not other then
        return
    end
    local item = state.items[other]
    if ui.withdraw_only and item.id then
        return
    end
    if item.id and not slots.accepts(c.role.key, item.name) then
        return
    end
    local submit = choice(ui, c.role, other, { snapshot = state })
    return function()
        if adapter.drop_destination(widget, state) == other then
            submit()
        end
    end
end

local function click(ui, c)
    local state = ui.state
    local source, model, home = adapter.tool_lift(ui.pc, state)
    local cursor_id = address(model)
    if not cursor_id then
        return
    end
    return function()
        local current, cursor, held = adapter.tool_lift(ui.pc, ui.state)
        if current ~= source or home ~= held or address(cursor) ~= cursor_id then
            return
        end
        if c.can_drag and adapter.lift_slot and (source == nil or home == c.role.home) then
            adapter.click_stored_tool(state, c.native, c.role.home, cursor, home ~= nil)
        elseif source then
            c.click()
        end
    end
end

local function quick_role(ui, state, name)
    if adapter.tool_lift(ui.pc, state) ~= nil then
        return
    end
    local role = slots.quick_target(state, name)
    if not role or not ui.claimed[role.home - 5] then
        return
    end
    if ui.columns and ui.columns[role.home - 5] == 2 then
        return
    end
    return role
end

local function quick(ui, widget, press)
    if ui.withdraw_only then
        return
    end
    if not ui.state or ui.state.size ~= 10 then
        return
    end
    -- Sorting can rebind a bag button between two display polls.
    local state = ui.state
    local source, id, name = adapter.bag_tool(widget, state)
    if not source or (press and (source ~= press.source or id ~= press.item)) then
        return
    end
    if state.items[source].id ~= id then
        state = adapter.tool_snapshot(ui.ctx, true)
        if
            not state
            or state.address ~= ui.state.address
            or state.bag_address ~= ui.state.bag_address
            or state.size ~= 10
            or not state.items[source]
            or state.items[source].id ~= id
        then
            return
        end
    end
    local role = quick_role(ui, state, name)
    if not role then
        return
    end
    local assign = choice(ui, role, source, { quick = true, snapshot = state })
    return function()
        if adapter.drag_source(widget, state) == source then
            assign()
        end
    end
end

local function read(ui, root, lang, keys, submit, withdraw_only)
    ui.withdraw_only = withdraw_only
    local ctx = ui.ctx
    ui.lang, ui.keys, ui.submit = lang, keys, submit
    local state, why = adapter.tool_snapshot(ctx, true)
    local rec, _, err = store.load(root, ctx)
    if not state or err or state.size ~= 10 or not rec or rec.legacy or rec.container ~= state.id then
        return nil, tostring(why or err or "unrecognized layout")
    end
    local swap = rec.swap or rec.last_swap
    if swap and slots.pair(state, swap) ~= "out" then
        swap = nil
    end
    ui.state, ui.swap = state, swap
    local parts = {
        lang,
        tostring(address(ui.canvas)),
        tostring(state.address),
        tostring(state.index),
        tostring(state.unlocked),
        tostring(state.bag_address),
        tostring(swap and swap.tool),
        tostring(ui.busy),
    }
    for i = -(state.bag_size or 0), state.size - 1 do
        parts[#parts + 1] = state.items[i].id or "-"
    end
    return table.concat(parts, "|")
end

local function changed(ui, c)
    if c.detail_index then
        local info = adapter.tool_durability(ui.ctx, ui.state, c.detail_index)
        return info.durability ~= c.durability or info.max ~= c.max
    end
end

local function mounted(ui, source)
    local rows, state = ui.rows, ui.state
    local native = 0
    for _, c in ipairs(ui.cells) do
        if c.native then
            native = native + 1
        end
    end
    if ui.attached ~= source or ui.native_count ~= native then
        local first = rows[1]
        trace(
            "Inventory tools: source=%s root=%s cells=%d native=%d head=%.1f,%.1f size=%.1f slots=%d",
            source,
            ui.root_class,
            #ui.cells,
            native,
            first.x,
            first.y,
            first.w,
            state.size
        )
        ui.native_count = native
    end
end

inventory = view.new({
    owner = "SmartUtilities",
    rows = { 1, 2, 3, 4 },
    report = require("SmartUtilities.log").write,
    context = adapter.get_context,
    read = read,
    draw = cell,
    changed = changed,
    mounted = mounted,
    highlight = highlight,
    click = click,
    quick = quick,
    pickup = pickup,
    destination = destination,
    drop = drop,
    free = function(ui)
        return adapter.tool_lift(ui.pc, ui.state) == nil
    end,
})

local slot_class = "/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
local reserved
local installed = {}

local function release_button()
    if reserved and valid(reserved.button) then
        pcall(function()
            reserved.button.IsEnableQuickEquip = true
        end)
    end
    reserved = nil
end

local function ready(ui)
    return ui
        and ui.state
        and not (ui.busy or ui.pending or ui.quick or ui.drag or ui.dragging)
        and inventory.current(ui)
        and ui.session:available()
        and input.gamepad(ui.pc)
end

local function focused(ui, press)
    return press
        and reserved == press
        and ui == press.ui
        and valid(press.button)
        and address(press.button) == address(ui.page.CurrentSlot)
end

local function matches(ui, press)
    if not focused(ui, press) then
        return false
    end
    local source, id = adapter.bag_tool(press.button, ui.state)
    return source == press.source and id == press.item
end

local function removable(ui, button)
    local id = address(button)
    for _, c in ipairs(ui.cells) do
        if id and c.button_id == id and c.native and c.can_drag and c.remove then
            return c
        end
    end
end

local function guide(_, param)
    local ui = inventory.active_page()
    if not ready(ui) then
        return
    end
    local data = widgets.unwrap(param)
    safe(function()
        local button = data.RelativeWidget
        if removable(ui, button) and address(data.TargetItemSlot) == address(adapter.inventory_slot(button)) then
            data.IsEnableQuickEquip = true
        end
    end)
end

local function reserve_bag(ui, button)
    if
        ui.withdraw_only
        or ui.state.size ~= 10
        or button.IsEnableQuickEquip ~= true
        or address(ui.page.CurrentSlot) ~= address(button)
    then
        return
    end
    local source, id, name = adapter.bag_tool(button, ui.state)
    if source and quick_role(ui, ui.state, name) then
        reserved = { ui = ui, button = button, source = source, item = id }
        button.IsEnableQuickEquip = false
    end
end

local function hover(ui, button)
    release_button()
    if not ready(ui) then
        return
    end
    if removable(ui, button) then
        -- Register Palworld's Remove action, then keep the actual transfer
        -- on the journaled path when the Blueprint dispatches it.
        button:UnregisterAction()
        button.IsEnableQuickEquip = true
        local ok, err = pcall(function()
            button:RegisterAction()
        end)
        button.IsEnableQuickEquip = false
        if not ok then
            error(err)
        end
        return
    end
    reserve_bag(ui, button)
end

local function use(ui, button)
    if not ready(ui) or button.IsEnableQuickEquip ~= false then
        return
    end
    local press, id, cell, submit = reserved, address(button)
    if focused(ui, press) and id == address(press.button) then
        submit = quick(ui, button, press)
        if not submit then
            return
        end
    else
        cell = removable(ui, button)
        if not cell then
            return
        end
    end
    ExecuteInGameThread(function()
        if not ready(ui) or not inventory.live(ui) or adapter.tool_lift(ui.pc, ui.state) ~= nil then
            return
        end
        if cell then
            inventory.right_click(ui, "gamepad", cell)
        elseif matches(ui, press) then
            submit()
        end
    end)
end

local function bind(name, fn)
    if installed[name] then
        return
    end
    installed[name] = pcall(RegisterHook, slot_class .. name, function(param)
        local ok, err = pcall(fn, inventory.active_page(), widgets.unwrap(param))
        if not ok then
            require("SmartUtilities.log").write("Inventory controller: %s", tostring(err))
        end
    end)
end

local sample, close = inventory.sample, inventory.close
function inventory.sample(pc)
    if reserved then
        local ui = inventory.active_page()
        if not ready(ui) or not matches(ui, reserved) then
            release_button()
        end
    end
    sample(pc)
end

function inventory.close()
    release_button()
    close()
end

local poll = inventory.poll
function inventory.poll(ctx, root, lang, keys, submit, busy, refresh, page, withdraw_only)
    bind("On Use or Move Slot Input Pad", use)
    if installed["On Use or Move Slot Input Pad"] then
        bind("On Hovered Internal", hover)
        if not installed.guide and installed["On Hovered Internal"] then
            installed.guide = pcall(RegisterHook, "/Script/Pal.PalHUDService:ShowCommonItemInfo", guide)
        end
    end
    local result = poll(ctx, busy, refresh, page, root, lang, keys, submit, withdraw_only)
    -- A swap can change the focused bag item without another hover event.
    local ui = inventory.active_page()
    if installed["On Use or Move Slot Input Pad"] and ready(ui) then
        if reserved and not matches(ui, reserved) then
            release_button()
        end
        local button = ui.page.CurrentSlot
        if not reserved and valid(button) then
            reserve_bag(ui, button)
        end
    end
    return result
end

return inventory
