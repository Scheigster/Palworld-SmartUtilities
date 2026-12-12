local adapter = require("UtilitySlots.ue4ss_adapter")
local grid = require("UtilitySlots.palbox_grid")
local widgets = require("UtilitySlots.widgets")
local view = require("UtilitySlots.view_model")
local t = require("UtilitySlots.i18n").t
local rgb = require("UtilitySlots.slot_manager").srgb_to_linear
local valid, safe, address, add = widgets.valid, widgets.safe, widgets.address, widgets.add
local palbox = {}
local active
local MENU = "/Game/Pal/Blueprint/UI/PalStorage/WBP_PalStorageMenu.WBP_PalStorageMenu_C"
local SCREEN = "/Game/Pal/Blueprint/UI/UserInterface/IngameMenu/PalBox/WBP_IngameMenu_PalBox.WBP_IngameMenu_PalBox_C"
local WIDTH, HEIGHT = 370, 140
local accent, white, muted = rgb(0, 194, 248), rgb(240, 246, 247), rgb(172, 190, 195)
local line, cap = rgb(166, 189, 195, 0.38), rgb(204, 221, 226, 0.72)

local function remove_panel(ui)
    widgets.release(ui)
    if valid(ui.panel) then pcall(function() ui.panel:RemoveFromParent() end) end
    ui.panel, ui.layout, ui.signature, ui.bounds, ui.translated = nil, nil, nil, nil, nil
end

function palbox.close()
    local ui = active
    active = nil
    if ui then
        ExecuteInGameThread(function()
            grid.clear(ui)
            remove_panel(ui)
        end)
    end
end

function palbox.active()
    return active ~= nil
end

local function visible(widget)
    return valid(widget) and safe(function() return widget:IsVisible() end) == true
end

function palbox.current(ui)
    return active == ui and visible(ui.menu) and visible(ui.screen)
end

local function new_view(menu, owner)
    return { owner = owner, menu = menu, cells = {}, actions = {} }
end

local function suspend(ui)
    if not ui.panel and not ui.pick and not ui.busy then return end
    -- Invalidate callbacks from the old view, but keep polling the same live menu.
    active = new_view(ui.menu, ui.owner)
    active.was_open = ui.was_open
    grid.clear(ui)
    remove_panel(ui)
end

local function detached(ui)
    if not ui.panel then return false end
    if not valid(ui.panel) or not valid(ui.layout) or not valid(ui.canvas) or not valid(ui.screen) then
        return true
    end
    local ok, parent = pcall(function() return ui.panel:GetParent() end)
    return ok and address(parent) ~= address(ui.canvas)
end

function palbox.install(wake)
    local opened, closed
    local function register()
        if not closed then
            closed = pcall(RegisterHook, MENU .. ":Destruct", function(param)
                if active and active.owner == address(widgets.unwrap(param)) then palbox.close() end
            end)
        end
        if closed and not opened then
            opened = pcall(RegisterHook, MENU .. ":SetupInternal", function(param)
                local menu = widgets.unwrap(param)
                local owner = address(menu)
                if not owner then return end
                palbox.close()
                active = new_view(menu, owner)
                wake()
            end)
        end
        return opened and closed
    end
    if not register() then pcall(NotifyOnNewObject, SCREEN, register) end
end

local function find_screen(ui)
    local function matches(screen)
        if not valid(screen) or adapter.class_name(screen) ~= "WBP_IngameMenu_PalBox_C" then return false end
        local tree = safe(function() return screen:GetOuter() end)
        return valid(tree) and address(safe(function() return tree:GetOuter() end)) == ui.owner
    end
    local screen = safe(function() return ui.menu.WBP_IngameMenu_PalBox end)
    if matches(screen) then return screen end
    for _, candidate in ipairs(safe(function() return FindAllOf("WBP_IngameMenu_PalBox_C") end) or {}) do
        if matches(candidate) then return candidate end
    end
end

local function anchor(ui)
    local last = safe(function() return ui.screen.WBP_IngameMenu_PalBox_PalList_4 end)
    if not valid(last) then return end
    local tree = safe(function() return ui.screen.WidgetTree end)
    if not valid(tree) then tree = safe(function() return last:GetOuter() end) end
    if not valid(tree) then return end
    local canvas = safe(function() return tree.RootWidget end)
    if adapter.class_name(canvas) ~= "CanvasPanel" then
        canvas = nil
        local node = last
        for _ = 1, 16 do
            node = safe(function() return node:GetParent() end)
            if not valid(node) then break end
            if adapter.class_name(node) == "CanvasPanel" then canvas = node end
        end
    end
    if valid(canvas) then ui.tree, ui.canvas, ui.last = tree, canvas, last end
end

local function finite(n)
    return type(n) == "number" and n > -math.huge and n < math.huge
end

local function measured_bounds(ui)
    local slate = safe(function() return StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary") end)
    if not valid(slate) or not valid(ui.last) or not valid(ui.canvas) then return end
    return safe(function()
        local row, parent = ui.last:GetCachedGeometry(), ui.canvas:GetCachedGeometry()
        local size = slate:GetLocalSize(row)
        local function point(x)
            local absolute = slate:LocalToAbsolute(row, { X = x, Y = size.Y })
            local pos = slate:AbsoluteToLocal(parent, absolute)
            return pos.X, pos.Y
        end
        local left, bottom = point(0)
        local right = point(size.X)
        local width = right - left
        if not finite(width) or not finite(left) or not finite(bottom) then return end
        if width < 100 or left < 1 or bottom < width then return end
        return { x = left, y = bottom + width * 0.21, scale = width / WIDTH, source = "party" }
    end)
end

local function fallback_bounds(ui)
    -- The Palbox is centered in a 1920 x 1080 design area. Use explicit local offsets:
    -- a nested FAnchors table can leave both anchors at the origin in UE4SS.
    local lib = safe(function() return StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end)
    local viewport = valid(lib) and valid(ui.pc) and safe(function()
        local size = lib:GetViewportSize(ui.pc)
        local dpi = lib:GetViewportScale(ui.pc)
        local w, h = size.X / dpi, size.Y / dpi
        if finite(w) and finite(h) and w > 0 and h > 0 then return { w = w, h = h } end
    end)
    local w, h = viewport and viewport.w or 1920, viewport and viewport.h or 1080
    local scale = math.min(w / 1920, h / 1080)
    return { x = w / 2 - 760 * scale, y = h / 2 + 176 * scale, scale = scale, source = "viewport" }
end

local function read_position(slot)
    if not valid(slot) then return end
    return safe(function()
        local pos = slot:GetPosition()
        if finite(pos.X) and finite(pos.Y) then return { x = pos.X, y = pos.Y } end
    end)
end

local function matches(pos, bounds)
    return pos and math.abs(pos.x - bounds.x) <= 1 and math.abs(pos.y - bounds.y) <= 1
end

local function place(ui)
    local bounds = measured_bounds(ui) or fallback_bounds(ui)
    if not valid(ui.panel) then
        ui.panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
        ui.layout = add(ui.canvas, ui.panel, bounds.x, bounds.y, WIDTH, HEIGHT, 50)
    end
    local slot = ui.layout
    if not valid(slot) then return end
    local pos = read_position(slot)
    local old = ui.bounds
    if matches(old, bounds) and old.scale == bounds.scale then
        if not pos or matches(pos, ui.translated or bounds) then return end
    end

    -- Some Canvas slots accept coordinates without exposing a readable FVector2D.
    -- A failed read must never tear down a successfully attached panel.
    if not matches(pos, bounds) then
        local v = safe(function() return slot:GetPosition() end) or {}
        pcall(function()
            v.X, v.Y = bounds.x, bounds.y
            slot:SetPosition(v)
        end)
        pos = read_position(slot)
    end
    if pos and not matches(pos, bounds) then
        pcall(function()
            local offsets = slot:GetOffsets()
            offsets.Left, offsets.Top = bounds.x, bounds.y
            offsets.Right, offsets.Bottom = WIDTH, HEIGHT
            slot:SetOffsets(offsets)
        end)
        pos = read_position(slot)
    end

    local method = pos and "canvas" or "unverified"
    if pos and not matches(pos, bounds) then
        local ok = pcall(function()
            ui.panel:SetRenderTranslation({ X = bounds.x - pos.x, Y = bounds.y - pos.y })
        end)
        ui.translated = ok and pos or nil
        method = ok and "translation" or "translation failed"
    elseif ui.translated then
        pcall(function() ui.panel:SetRenderTranslation({ X = 0, Y = 0 }) end)
        ui.translated = nil
    end
    pcall(function() ui.panel:SetRenderTransformPivot({ X = 0, Y = 0 }) end)
    pcall(function() ui.panel:SetRenderScale({ X = bounds.scale, Y = bounds.scale }) end)
    local source = bounds.source .. "/" .. method
    if ui.position_source ~= source then
        ui.position_source = source
        local actual = pos and ("%.1f,%.1f"):format(pos.x, pos.y) or "unavailable"
        print(("[UtilitySlots] Palbox panel (%s): target=%.1f,%.1f canvas=%s scale=%.3f\n")
            :format(source, bounds.x, bounds.y, actual, bounds.scale))
    end
    ui.bounds = bounds
end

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
end

local function portrait(ui, pal, x)
    local id = pal.species_id:gsub("^BOSS_", ""):gsub("^GYM_", ""):gsub("^PREDATOR_", ""):gsub("^RAID_", "")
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
        add(ui.panel, image, x + 11, 40, 66, 66, 3)
    end
    return ok
end

local refresh

local function submit(ui, action, pal)
    if not palbox.current(ui) or not ui.pick or ui.busy then return end
    local row = ui.pick
    ui.pick, ui.busy = nil, true
    grid.clear(ui)
    refresh(ui)
    ui.submit(action, row.role.key, pal, row.pal, ui)
end

local function hit_area(ui, title, tooltip, x, y, width, height, click)
    local button = widgets.button(ui, title, click)
    if not valid(button) then return end
    -- Keep CommonUI hit testing active without painting a second caption over the portrait.
    pcall(function() button:SetRenderOpacity(0.001) end)
    pcall(function() button:SetToolTipText(FText(tooltip)) end)
    add(ui.panel, button, x, y, width, height, 5)
end

local function role(ui, row, x)
    local selected = ui.pick and ui.pick.role.key == row.role.key
    local ring = selected and accent or rgb(40, 50, 56)
    rect(ui, ring, x + 8, 37, 72, 72, 1, true)
    rect(ui, rgb(24, 34, 40), x + 10, 39, 68, 68, 2, true)
    local title = t(ui.lang, row.role.key)
    if row.pal then
        if not portrait(ui, row.pal, x) then
            label(ui, row.pal.display_name, x + 4, 63, 80, 23, 11, white)
        end
    elseif row.unlocked then
        label(ui, "+", x, 52, 88, 42, 24, rgb(84, 99, 104))
    else
        label(ui, t(ui.lang, "locked"), x, 64, 88, 23, 10, muted)
    end
    label(ui, title, x, 110, 88, 23, 13, selected and accent or row.unlocked and white or muted)
    if ui.busy or not (row.unlocked or row.pal) then return end
    hit_area(ui, title, row.name .. "\n" .. row.detail, x, 34, 88, 100, function()
        if not palbox.current(ui) then return end
        grid.clear(ui)
        ui.pick = nil
        if not selected then ui.pick = row end
        refresh(ui)
    end)
end

local function draw_panel(ui, hint)
    local list = safe(function() return ui.screen.WBP_BoxPalList end)
    local base = valid(list) and safe(function() return list.WBP_BoxPalListBase end)
    ui.font_source = valid(base) and safe(function() return base.Text_BoxName end)
    local blur = widgets.construct(ui.tree, "/Script/UMG.BackgroundBlur")
    if valid(blur) then
        pcall(function() blur:SetBlurStrength(6) end)
        pcall(function() blur:SetVisibility(3) end)
        add(ui.panel, blur, -8, -5, WIDTH + 16, HEIGHT + 10, -2)
    end
    rect(ui, rgb(7, 17, 25, 0.85), -8, -5, WIDTH + 16, HEIGHT + 10, -1)
    rect(ui, rgb(56, 68, 70), 0, 0, WIDTH, 28, 0)
    rect(ui, line, 0, 0, WIDTH, 1, 1)
    rect(ui, line, 0, 27, WIDTH, 1, 1)
    for _, x in ipairs({ 0, WIDTH - 2 }) do
        rect(ui, cap, x, 0, 2, 2, 2)
        rect(ui, cap, x, 26, 2, 2, 2)
        rect(ui, line, x == 0 and 0 or WIDTH - 6, 34, 6, 3, 1)
        rect(ui, line, x == 0 and 0 or WIDTH - 6, HEIGHT - 3, 6, 3, 1)
    end
    local can_return = ui.pick and ui.pick.pal
    label(ui, t(ui.lang, hint), 14, 2, can_return and 236 or WIDTH - 24, 26, 14, white, true)
    if can_return then
        local title = t(ui.lang, "return_pal")
        rect(ui, rgb(85, 95, 101), 256, 0, 114, 28, 1)
        rect(ui, cap, 256, 0, 1, 28, 2)
        label(ui, title, 256, 2, 114, 26, 14, white)
        hit_area(ui, title, title, 256, 0, 114, 28, function() submit(ui, "return") end)
    end
end

refresh = function(ui)
    local rows = view.rows(ui.cfg, ui.state, ui.lang)
    local parts = { tostring(ui.busy) }
    for _, row in ipairs(rows) do
        local id = row.pal and row.pal.stable_id
        if ui.pick and ui.pick.role.key == row.role.key then
            if (ui.pick.pal and ui.pick.pal.stable_id) ~= id or ui.pick.unlocked ~= row.unlocked then
                grid.clear(ui)
                ui.pick = nil
            end
        end
        parts[#parts + 1] = tostring(id) .. row.name .. row.detail .. tostring(row.unlocked)
    end
    local hint = ui.busy and "box_wait" or "box_title"
    if ui.pick then
        parts[#parts + 1] = ui.pick.role.key
        local count = ui.pick.unlocked and grid.refresh(ui, ui.pick, function(pal) submit(ui, "assign", pal) end) or 0
        hint = not ui.pick.unlocked and "locked" or count > 0 and "box_pick" or "box_none"
    end
    local signature = table.concat(parts, "|") .. hint
    if ui.signature == signature and valid(ui.panel) then return place(ui) end
    remove_panel(ui)
    place(ui)
    if not valid(ui.layout) then return end
    draw_panel(ui, hint)
    for i, row in ipairs(rows) do role(ui, row, 9 + (i - 1) * 88) end
    ui.signature = signature
end

function palbox.poll(ctx, cfg, lang, submit_action, busy)
    local ui = active
    if not ui then return end
    if not valid(ui.menu) then return palbox.close() end
    if detached(ui) then
        suspend(ui)
        ui = active
    end
    if not valid(ui.screen) then ui.screen = find_screen(ui) end
    if not palbox.current(ui) then
        if ui.was_open and safe(function() return ui.menu:IsVisible() end) == false
            and not adapter.menu_open(ctx) then
            return palbox.close()
        end
        return suspend(ui)
    end
    ui.was_open = true
    if not valid(ui.canvas) then anchor(ui) end
    if not valid(ui.canvas) then
        if not ui.warned then
            print("[UtilitySlots] Palbox team layout unavailable. Retrying while the menu is open.\n")
            ui.warned = true
        end
        return
    end
    if not widgets.install() then return end
    local state = adapter.snapshot(ctx, false)
    if not state then return suspend(ui) end
    ui.pc, ui.cfg, ui.lang, ui.submit = ctx.pc, cfg, lang, submit_action
    ui.state, ui.busy = state, busy
    refresh(ui)
end

return palbox
