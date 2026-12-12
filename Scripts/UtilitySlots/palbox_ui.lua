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
local WIDTH, HEIGHT = 400, 144
local accent, white, muted = rgb(83, 222, 230), rgb(242, 250, 253), rgb(185, 212, 220)

local function remove_panel(ui)
    widgets.release(ui)
    if valid(ui.panel) then pcall(function() ui.panel:RemoveFromParent() end) end
    ui.panel, ui.layout, ui.signature, ui.bounds = nil, nil, nil, nil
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
                active = { owner = owner, menu = menu, cells = {}, actions = {} }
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

local function place(ui)
    if not valid(ui.layout) or not valid(ui.last) or not valid(ui.canvas) then return end
    local slate = safe(function() return StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary") end)
    local bounds = valid(slate) and safe(function()
        local row, parent = ui.last:GetCachedGeometry(), ui.canvas:GetCachedGeometry()
        local size = slate:GetLocalSize(row)
        local function point(x)
            return slate:AbsoluteToLocal(parent, slate:LocalToAbsolute(row, { X = x, Y = size.Y }))
        end
        local left, right = point(0), point(size.X)
        local width = right.X - left.X
        if width < 100 then return end
        -- Leave room for the team preset button below the last combat row.
        return { x = left.X, y = left.Y + width * 0.21, scale = width / WIDTH }
    end)
    local x, y, alignment = 0, 0, 0
    if not bounds then
        x, y, alignment = 0.19, 0.69, 0.5
        bounds = { x = 0, y = 0, scale = 1 }
    end
    local old = ui.bounds
    if old and old.x == bounds.x and old.y == bounds.y and old.scale == bounds.scale then return end
    local ok = pcall(function()
        ui.layout:SetAnchors({ Minimum = { X = x, Y = y }, Maximum = { X = x, Y = y } })
        ui.layout:SetAlignment({ X = alignment, Y = 0 })
        ui.layout:SetPosition({ X = bounds.x, Y = bounds.y })
        ui.panel:SetRenderTransformPivot({ X = 0, Y = 0 })
        ui.panel:SetRenderScale({ X = bounds.scale, Y = bounds.scale })
    end)
    if ok then ui.bounds = bounds end
end

local function label(ui, value, x, y, width, height, size, color)
    local text = widgets.text(ui.tree, value, size, color, true)
    if valid(text) then
        pcall(function() text:SetJustification(1) end)
        pcall(function() text:SetClipping(1) end)
        add(ui.panel, text, x, y, width, height, 4)
    end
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
    if ok then add(ui.panel, image, x + 17, 53, 56, 56, 3) end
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

local function role(ui, row, x)
    local selected = ui.pick and ui.pick.role.key == row.role.key
    local color = selected and rgb(13, 104, 132) or rgb(16, 51, 65)
    add(ui.panel, widgets.border(ui.tree, color, true), x, 32, 90, 104, 1)
    if selected then add(ui.panel, widgets.border(ui.tree, accent, true), x, 32, 90, 2, 2) end
    local title = t(ui.lang, row.role.key)
    label(ui, title, x, 34, 90, 22, 12, selected and white or accent)
    if row.pal then
        local icon = portrait(ui, row.pal, x)
        label(ui, row.pal.display_name, x + 2, icon and 111 or 74, 86, 21, 11, white)
    elseif row.unlocked then
        label(ui, "+", x, 60, 90, 52, 28, muted)
    else
        label(ui, t(ui.lang, "locked"), x, 76, 90, 24, 10, muted)
    end
    if ui.busy or not (row.unlocked or row.pal) then return end
    local button = widgets.button(ui, title, function()
        if not palbox.current(ui) then return end
        grid.clear(ui)
        ui.pick = nil
        if not selected then ui.pick = row end
        refresh(ui)
    end)
    if valid(button) then
        pcall(function() button:SetRenderOpacity(0.08) end)
        pcall(function() button:SetToolTipText(FText(row.name .. "\n" .. row.detail)) end)
        add(ui.panel, button, x, 32, 90, 104, 5)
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
    local hint = ui.busy and "box_wait" or "box_choose"
    if ui.pick then
        parts[#parts + 1] = ui.pick.role.key
        local count = ui.pick.unlocked and grid.refresh(ui, ui.pick, function(pal) submit(ui, "assign", pal) end) or 0
        hint = not ui.pick.unlocked and "locked" or count > 0 and "box_pick" or "box_none"
    end
    local signature = table.concat(parts, "|") .. hint
    if ui.signature == signature and valid(ui.panel) then return place(ui) end
    remove_panel(ui)
    ui.panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    ui.layout = add(ui.canvas, ui.panel, 0, 0, WIDTH, HEIGHT, 50)
    if not valid(ui.layout) then return end
    place(ui)
    add(ui.panel, widgets.border(ui.tree, rgb(8, 24, 32, 0.96), true), 0, 0, WIDTH, HEIGHT, 0)
    if ui.pick and ui.pick.pal then
        local button = widgets.button(ui, t(ui.lang, "return_pal"), function() submit(ui, "return") end)
        add(ui.panel, button, 272, 0, 120, 30, 5)
        label(ui, t(ui.lang, hint), 6, 5, 264, 24, 12, white)
    else
        label(ui, t(ui.lang, "title") .. "   ·   " .. t(ui.lang, hint), 6, 5, 388, 24, 12, white)
    end
    for i, row in ipairs(rows) do role(ui, row, 8 + (i - 1) * 98) end
    ui.signature = signature
end

function palbox.poll(ctx, cfg, lang, submit_action, busy)
    local ui = active
    if not ui then return end
    if not valid(ui.menu) or (ui.panel and not visible(ui.menu)) then return palbox.close() end
    if not valid(ui.screen) then ui.screen = find_screen(ui) end
    if not palbox.current(ui) then
        grid.clear(ui)
        remove_panel(ui)
        ui.pick = nil
        return
    end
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
    if not state then return palbox.close() end
    ui.pc, ui.cfg, ui.lang, ui.submit = ctx.pc, cfg, lang, submit_action
    ui.state, ui.busy = state, busy
    refresh(ui)
end

return palbox
