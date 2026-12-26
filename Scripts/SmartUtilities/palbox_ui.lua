local adapter = require("SmartUtilities.ue4ss_adapter")
local sessions = require("SLib.session")
local style = require("SmartUtilities.palbox_style")
local native = require("SLib.pal_ui")
local picker = require("SmartUtilities.palbox_picker")
local navigation = require("SmartUtilities.palbox_navigation")
local input = require("SmartUtilities.palbox_input")
local controls = require("SLib.input")
local widgets = require("SLib.widgets")
local view = require("SmartUtilities.view_model")
local status_ui = require("SLib.pal_status")
local t = require("SmartUtilities.i18n").t
local rgb = require("SLib.color").srgb_to_linear
local valid, safe, address, add = widgets.valid, widgets.safe, widgets.address, widgets.add
local palbox = {}
local active, detail_hook
local missing_icons = {}
local MENU = "/Game/Pal/Blueprint/UI/PalStorage/WBP_PalStorageMenu.WBP_PalStorageMenu_C"
local SCREEN = "/Game/Pal/Blueprint/UI/UserInterface/IngameMenu/PalBox/WBP_IngameMenu_PalBox.WBP_IngameMenu_PalBox_C"
local BOX = { width = 370, height = 162, first = 9, pitch = 88, top = 34 }
local TEAM = { width = 460, height = 174, first = 21, pitch = 110, top = 44 }
local BADGE_X, SADDLE_Y, BADGE_SIZE = 4, 53, 24
local LOCK_SIZE = 20
local accent, white, muted = rgb(0, 194, 248), rgb(240, 246, 247), rgb(172, 190, 195)
local label, rect = style.label, style.rect
local colors = { allow = rgb(49, 231, 110), deny = rgb(255, 67, 64), focus = accent }

local function remove_panel(ui)
    navigation.release(ui)
    ui.build = nil
    ui.bars = {}
    picker.release(ui)
    widgets.release(ui)
    ui.cells, ui.pressed, ui.drag, ui.options = {}, nil, nil, nil
    if valid(ui.panel) then
        pcall(function()
            ui.panel:RemoveFromParent()
        end)
    end
    ui.panel, ui.layout, ui.signature, ui.bounds, ui.translated = nil, nil, nil, nil, nil
end

function palbox.close()
    local ui = active
    active = nil
    if ui then
        ExecuteInGameThread(function()
            remove_panel(ui)
        end)
    end
end

function palbox.active()
    return active ~= nil
end

function palbox.invalidate()
    if active then
        active.reuse = 0
    end
end

function palbox.opening(ui)
    return active == ui and not ui.panel
end

function palbox.cancel_drag()
    if active and active.drag then
        active.drag.cancelled = true
    end
end

local function visible(widget)
    return valid(widget) and safe(function()
        return widget:IsVisible()
    end) == true
end

function palbox.current(ui)
    return active == ui
        and visible(ui.menu)
        and visible(ui.screen)
        and (
            not ui.team
            or safe(function()
                return not ui.menu.IsOnePalModel
                    and ui.screen.isShowStatusWithList == false
                    and address(ui.menu.WBP_MainMenu_Pal_00) == address(ui.screen)
            end)
        )
end

local function new_view(menu, owner, team)
    return { owner = owner, menu = menu, team = team, design = team and TEAM or BOX, cells = {}, actions = {} }
end

function palbox.team_active()
    return active and active.team
end

function palbox.open_team(status)
    if not valid(safe(function()
        return status.WBP_MainMenu_Pal_00
    end)) then
        return
    end
    palbox.close()
    active = new_view(status, address(status), true)
end

function palbox.close_team(owner)
    if palbox.team_active() and active.owner == owner then
        palbox.close()
    end
end

local function suspend(ui)
    if not ui.panel and not ui.pick and not ui.busy then
        return
    end
    -- Invalidate callbacks from the old view, but keep polling the same live menu.
    active = new_view(ui.menu, ui.owner, ui.team)
    active.was_open = ui.was_open
    remove_panel(ui)
end

local function detached(ui)
    if not ui.panel then
        return false
    end
    if not valid(ui.panel) or not valid(ui.layout) or not valid(ui.canvas) or not valid(ui.screen) then
        return true
    end
    local ok, parent = pcall(function()
        return ui.panel:GetParent()
    end)
    return ok and address(parent) ~= address(ui.canvas)
end

function palbox.install(wake, preferences)
    picker.load_preferences(preferences)
    local opened, closed
    local function register()
        if not closed then
            closed = pcall(RegisterHook, MENU .. ":Destruct", function(param)
                if active and active.owner == address(widgets.unwrap(param)) then
                    palbox.close()
                end
            end)
        end
        if closed and not opened then
            opened = pcall(RegisterHook, MENU .. ":SetupInternal", function(param)
                local menu = widgets.unwrap(param)
                local owner = address(menu)
                if not owner then
                    return
                end
                palbox.close()
                active = new_view(menu, owner)
                active.mounting = true
                wake(active)
            end)
        end
        return opened and closed
    end
    if not register() then
        pcall(NotifyOnNewObject, SCREEN, register)
    end
end

local function find_screen(ui)
    if ui.team then
        return safe(function()
            return ui.menu.WBP_MainMenu_Pal_00
        end)
    end
    local function matches(screen)
        if not valid(screen) or adapter.class_name(screen) ~= "WBP_IngameMenu_PalBox_C" then
            return false
        end
        local tree = safe(function()
            return screen:GetOuter()
        end)
        return valid(tree) and address(safe(function()
            return tree:GetOuter()
        end)) == ui.owner
    end
    local screen = safe(function()
        return ui.menu.WBP_IngameMenu_PalBox
    end)
    if matches(screen) then
        return screen
    end
    for _, candidate in
        ipairs(safe(function()
            return FindAllOf("WBP_IngameMenu_PalBox_C")
        end) or {})
    do
        if matches(candidate) then
            return candidate
        end
    end
end

local function anchor(ui)
    if ui.team then
        local tree = safe(function()
            return ui.menu.WidgetTree
        end)
        if not valid(tree) then
            tree = safe(function()
                return ui.screen:GetOuter()
            end)
        end
        local canvas = valid(tree) and safe(function()
            return tree.RootWidget
        end)
        if adapter.class_name(canvas) ~= "CanvasPanel" then
            canvas = safe(function()
                return ui.screen:GetParent()
            end)
        end
        if adapter.class_name(canvas) == "CanvasPanel" then
            ui.tree, ui.canvas = tree, canvas
            ui.last = safe(function()
                return ui.screen.Canvas_DropGuide
            end)
        end
        return
    end
    local last = safe(function()
        return ui.screen.WBP_IngameMenu_PalBox_PalList_4
    end)
    if not valid(last) then
        return
    end
    local tree = safe(function()
        return ui.screen.WidgetTree
    end)
    if not valid(tree) then
        tree = safe(function()
            return last:GetOuter()
        end)
    end
    if not valid(tree) then
        return
    end
    local canvas = safe(function()
        return tree.RootWidget
    end)
    if adapter.class_name(canvas) ~= "CanvasPanel" then
        canvas = nil
        local node = last
        for _ = 1, 16 do
            node = safe(function()
                return node:GetParent()
            end)
            if not valid(node) then
                break
            end
            if adapter.class_name(node) == "CanvasPanel" then
                canvas = node
            end
        end
    end
    if valid(canvas) then
        ui.tree, ui.canvas, ui.last = tree, canvas, last
    end
end

local function finite(n)
    return type(n) == "number" and n > -math.huge and n < math.huge
end

local function measure(ui, widget)
    local slate = ui.slate
    if not valid(slate) or not valid(widget) or not valid(ui.canvas) then
        return
    end
    return safe(function()
        local row, parent = widget:GetCachedGeometry(), ui.canvas:GetCachedGeometry()
        local size = slate:GetLocalSize(row)
        local function point(x)
            local absolute = slate:LocalToAbsolute(row, { X = x, Y = size.Y })
            local pos = slate:AbsoluteToLocal(parent, absolute)
            return pos.X, pos.Y
        end
        local left, bottom = point(0)
        local right = point(size.X)
        local width = right - left
        if not finite(width) or not finite(left) or not finite(bottom) then
            return
        end
        if width < 100 or left < 1 or bottom < 1 then
            return
        end
        return { left = left, bottom = bottom, width = width }
    end)
end

local function measured_bounds(ui)
    local row = measure(ui, ui.last)
    if not row or (not ui.team and row.bottom < row.width) then
        return
    end
    local head = measure(ui, ui.head)
    if head then
        local scale = head.width / ui.design.width
        local gap = ui.team and 32 or 84
        return { x = head.left, y = row.bottom + gap * scale, scale = scale, source = "party header" }
    end
    if ui.team then
        -- Canvas_DropGuide is inset 38 units from the 460-wide TextHead.
        local scale = row.width / 386
        return { x = row.left - 38 * scale, y = row.bottom + 32 * scale, scale = scale, source = "drop guide" }
    end
    return { x = row.left, y = row.bottom + row.width * 0.21, scale = row.width / BOX.width, source = "party" }
end

local function fallback_bounds(ui)
    -- The Palbox is centered in a 1920 x 1080 design area. Use explicit local offsets:
    -- a nested FAnchors table can leave both anchors at the origin in UE4SS.
    local lib = ui.layout_lib
    local viewport = valid(lib)
        and valid(ui.pc)
        and safe(function()
            local size = lib:GetViewportSize(ui.pc)
            local dpi = lib:GetViewportScale(ui.pc)
            local w, h = size.X / dpi, size.Y / dpi
            if finite(w) and finite(h) and w > 0 and h > 0 then
                return { w = w, h = h }
            end
        end)
    local w, h = viewport and viewport.w or 1920, viewport and viewport.h or 1080
    local scale = math.min(w / 1920, h / 1080)
    if ui.team then
        return { x = w / 2 - 812 * scale, y = h / 2 + 260 * scale, scale = scale, source = "team" }
    end
    return {
        x = w / 2 - 760 * scale,
        y = h / 2 + 176 * scale,
        center_y = h / 2,
        scale = scale,
        source = "viewport",
    }
end

local function read_position(slot)
    if not valid(slot) then
        return
    end
    return safe(function()
        local pos = slot:GetPosition()
        if finite(pos.X) and finite(pos.Y) then
            return { x = pos.X, y = pos.Y }
        end
    end)
end

local function matches(pos, bounds)
    return pos and math.abs(pos.x - bounds.x) <= 1 and math.abs(pos.y - bounds.y) <= 1
end

local function batch_height(ui)
    if ui.team then
        return 0
    end
    -- The base Palbox adds Batch Change Base Pals below Party Pal Presets.
    local row = safe(function()
        return ui.screen.SizeBox_PresetButton_1
    end)
    if not visible(row) then
        return 0
    end
    local button = safe(function()
        return ui.screen.WBP_CommonButton_Preset_1
    end)
    if valid(button) and not visible(button) then
        return 0
    end
    local height = safe(function()
        return row:GetDesiredSize().Y
    end)
    local padding = safe(function()
        return row.Slot.Padding.Top + row.Slot.Padding.Bottom
    end)
    -- The first layout pass can precede Slate's prepass.
    return (finite(height) and height > 0 and height or 40) + (finite(padding) and padding or 9)
end

local function place(ui)
    local bounds = measured_bounds(ui) or fallback_bounds(ui)
    bounds.extra = batch_height(ui)
    bounds.y = bounds.y + bounds.extra * bounds.scale
    if not valid(ui.panel) then
        ui.panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
        ui.layout = add(ui.canvas, ui.panel, bounds.x, bounds.y, ui.design.width, ui.design.height, 50)
    end
    local slot = ui.layout
    if not valid(slot) then
        return
    end
    local pos = read_position(slot)
    local old = ui.bounds
    if matches(old, bounds) and old.scale == bounds.scale and old.extra == bounds.extra then
        if not pos or matches(pos, ui.translated or bounds) then
            if valid(ui.popup) then
                picker.align(ui)
            end
            return
        end
    end

    -- Some Canvas slots accept coordinates without exposing a readable FVector2D.
    -- A failed read must never tear down a successfully attached panel.
    if not matches(pos, bounds) then
        local v = safe(function()
            return slot:GetPosition()
        end) or {}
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
            offsets.Right, offsets.Bottom = ui.design.width, ui.design.height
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
        pcall(function()
            ui.panel:SetRenderTranslation({ X = 0, Y = 0 })
        end)
        ui.translated = nil
    end
    pcall(function()
        ui.panel:SetRenderTransformPivot({ X = 0, Y = 0 })
    end)
    pcall(function()
        ui.panel:SetRenderScale({ X = bounds.scale, Y = bounds.scale })
    end)
    local source = bounds.source .. "/" .. method
    if ui.cfg.debug and ui.position_source ~= source then
        ui.position_source = source
        local actual = pos and ("%.1f,%.1f"):format(pos.x, pos.y) or "unavailable"
        print(
            ("[SmartUtilities] Utility panel (%s): target=%.1f,%.1f canvas=%s scale=%.3f\n"):format(
                source,
                bounds.x,
                bounds.y,
                actual,
                bounds.scale
            )
        )
    end
    ui.bounds = bounds
    if valid(ui.popup) then
        picker.align(ui)
    end
end

local refresh

local function same_context(ui, ctx)
    return ui.scope and ui.scope:matches(ctx)
end

local function submit(ui, action, row, pal)
    if not palbox.current(ui) or ui.busy then
        return
    end
    if action ~= "assign" then
        ui.pick = nil
    elseif ui.dialog then
        ui.restore_role = row.role.key
    end
    ui.busy = true
    refresh(ui)
    ui.mutate(action, row.role.key, pal, row.pal, ui)
end

local function open_picker(ui, row)
    if ui.cfg.utility_pals == false then
        return
    end
    if not palbox.current(ui) or ui.busy or ui.pending_role or ui.build or not row.unlocked then
        return
    end
    local ctx = adapter.get_context()
    if not same_context(ui, ctx) then
        return
    end
    local key = row.role.key
    if ui.pick and ui.pick.role.key == key then
        ui.pick = nil
    else
        if not adapter.warm_profiles(ctx) then
            ui.pending_role = key
            refresh(ui)
            return
        end
        local state = adapter.snapshot(ctx, true, key)
        if not state then
            return
        end
        ui.state, ui.reuse = state, 0
        ui.pick = {
            role = row.role,
            pal = row.pal,
            unlocked = row.unlocked,
            choices = view.choices(ui.cfg, state, key),
            filter = row.role.mount and picker.mount_filter(ui.lang) or nil,
            page = 1,
            column = "speed",
            ascending = false,
            passives = false,
        }
    end
    refresh(ui)
end

local function corners(ui, x, y)
    local strokes = {}
    local function stroke(left, top, w, h)
        local part = rect(ui, accent, left, top, w, h, 6)
        if not valid(part) then
            return
        end
        pcall(function()
            part:SetVisibility(1)
        end)
        strokes[#strokes + 1] = part
    end
    for _, dx in ipairs({ 0, 1 }) do
        for _, dy in ipairs({ 0, 1 }) do
            stroke(x + dx * 77, y + dy * 97, 11, 3)
            stroke(x + dx * 85, y + dy * 89, 3, 11)
        end
    end
    return strokes
end

local function saddle_hint(ui, cell, hovered)
    if not cell.badge then
        return
    end
    local show = hovered
        and valid(cell.badge)
        and input.over_badge(ui, cell.badge, cell.x + BADGE_X, cell.y + SADDLE_Y, BADGE_SIZE)
    if show == cell.show_hint then
        return
    end
    -- The transparent native button owns clicks and drops. Draw the hint outside its tree.
    if show and not valid(cell.hint) then
        local hint = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
        local x = ui.design.width - 162
        if not valid(add(ui.panel, hint, x, 1, 160, 26, 70)) then
            return
        end
        local panel = { panel = hint, tree = ui.tree, font_source = ui.font_source }
        rect(panel, rgb(13, 23, 30, 0.95), 0, 0, 160, 26, 1)
        rect(panel, colors.deny, 0, 3, 3, 20, 2)
        label(panel, t(ui.lang, "saddle"), 82, 13, 0, 0, 13, white)
        cell.hint = hint
    end
    cell.show_hint = show
    if valid(cell.hint) then
        pcall(function()
            cell.hint:SetVisibility(show and 3 or 1)
        end)
    end
end

local function favorites(ui)
    for _, cell in pairs(ui.cells) do
        local index = adapter.favorite_index(cell.row.pal)
        style.favorite(ui, cell, index, cell.x + cell.w - BADGE_X - LOCK_SIZE, cell.y + 2, LOCK_SIZE)
    end
end

function palbox.sample(refresh_menu)
    local ui = active
    if not ui then
        return
    end
    if not ui.panel then
        -- Rebuild on the first list frame, before the next 300 ms menu poll.
        if ui.team_return and palbox.current(ui) then
            refresh_menu()
            if not ui.panel then
                ui.team_return = nil
            end
        end
        return
    end
    if not palbox.current(ui) then
        if ui.team or ui.build then
            suspend(ui)
        end
        return
    end
    if ui.build then
        if detached(ui) or not valid(ui.tree) or not same_context(ui, adapter.get_context()) then
            return suspend(ui)
        end
        ui.build()
        if ui.build then
            return
        end
        navigation.slots(ui)
        favorites(ui)
    end
    if ui.pending_role then
        local ctx = adapter.get_context()
        if not same_context(ui, ctx) then
            return suspend(ui)
        end
        if not adapter.warm_profiles(ctx) then
            return
        end
        local key = ui.pending_role
        ui.pending_role = nil
        for _, row in ipairs(view.rows(ui.cfg, ui.state, ui.lang)) do
            if row.role.key == key then
                open_picker(ui, row)
                break
            end
        end
        return
    end
    local origin = ui.team_return
    ui.team_return = nil
    if ui.busy then
        return
    end
    if
        origin
        and address(ui.screen) == origin.screen
        and same_context(origin, ui.ctx)
        and adapter.party_preview(ui.ctx, origin)
    then
        ui.restore_role = origin.role
    end
    navigation.sample(ui)
    local hovered, status = input.hover(ui)
    local choice
    for _, cell in pairs(ui.cells) do
        local hot = not ui.drag and widgets.hovered(cell.button)
        if hot and cell.row.pal then
            choice = cell
        end
        saddle_hint(ui, cell, cell == choice)
        local state = cell == hovered and status or nil
        if cell.frame and not state and (hot or cell.selected) then
            state = "focus"
        end
        if state ~= cell.highlight then
            cell.highlight = state
            if valid(cell.frame) then
                pcall(function()
                    if state then
                        cell.frame:SetColorAndOpacity(colors[state])
                    end
                    cell.frame:SetVisibility(state and 3 or 1)
                end)
            end
            for _, part in ipairs(cell.corners or {}) do
                if valid(part) then
                    pcall(function()
                        if state then
                            part:SetBrushColor(colors[state])
                        end
                        part:SetVisibility(state and 3 or 1)
                    end)
                end
            end
        end
    end
    if ui.team then
        if choice == ui.hovered_choice then
            return
        end
        ui.hovered_choice = choice
        if choice then
            adapter.preview_team_pal(ui.ctx, ui.menu, choice.row.pal)
        end
    else
        if choice or ui.hovered_choice or ui.pick then
            picker.hover(ui, choice)
        end
    end
end

local function update_bars(bars, pal)
    if not bars or not pal then
        return
    end
    local v = adapter.vitals(pal)
    status_ui.update(bars.hp, v.hp)
    status_ui.update(bars.food, v.food)
end

local function role(ui, row, x, y)
    local selected = ui.pick and ui.pick.role.key == row.role.key
    local cx, cy = x + 44, y + 41
    local title = t(ui.lang, row.role.key)
    local slot = style.portrait(ui, row.pal, cx - 36, cy - 36, 72, selected, row.unlocked and not ui.team)
    if not row.unlocked and not style.locked(ui, cx - 36, cy - 36, 72) then
        label(ui, t(ui.lang, "locked"), x, y + 30, 88, 23, 10, muted)
    end
    if row.pal then
        local source = ui.team and safe(function()
            return ui.screen.WBP_Menu_PalList
        end) or ui.last
        local hp = safe(function()
            return source[ui.team and "ProgressBar_219" or "Gauge_HP"]
        end)
        local food = safe(function()
            return source[ui.team and "ProgressBar_Hunger" or "Gauge_Hunger"]
        end)
        local bars = {
            hp = status_ui.bar(ui, hp, x + 8, y + 84, 72, 12),
            food = status_ui.bar(ui, food, x + 8, y + 98, 72, 3, true),
        }
        ui.bars[row.role.key] = bars
        update_bars(bars, row.pal)
        if row.pal.dead then
            status_ui.tint_knockout(slot)
        elseif row.deployed then
            status_ui.ring(ui, status_ui.gauge(ui.pc), cx - 36, cy - 36, 72)
        end
    end
    local tint = selected and accent or row.unlocked and white or muted
    if not style.role_icon(ui, row.role.key, cx, y + 114, tint) then
        if not missing_icons[row.role.key] then
            print("[SmartUtilities] Using text for unavailable role icon: " .. row.role.key .. "\n")
            missing_icons[row.role.key] = true
        end
        label(ui, title, cx, y + 112, 0, 0, 13, tint)
    end
    if ui.busy or (ui.team and not row.pal) then
        return
    end
    local button = ui.native and input.button(ui, row, x, y, 88, 122)
    if not valid(button) and (row.unlocked or row.pal) then
        button = style.hit_area(ui, title, nil, x, y, 88, 122, function()
            ui.open(row)
        end)
        if valid(button) then
            ui.cells[address(button)] = { button = button, row = row, x = x, y = y, w = 88, h = 122 }
        end
    end
    if valid(button) then
        local cell = ui.cells[address(button)]
        if not ui.team then
            cell.selected = selected
            cell.frame = style.focus_frame(ui, x, y)
            if not cell.frame then
                cell.corners = corners(ui, x, y)
            end
        end
        if row.missing_saddle then
            cell.badge = style.crossed_saddle(ui, x + BADGE_X, y + SADDLE_Y, BADGE_SIZE)
        end
    end
end

local function draw_panel(ui, hint)
    local list = not ui.team and safe(function()
        return ui.screen.WBP_BoxPalList
    end)
    local base = valid(list) and safe(function()
        return list.WBP_BoxPalListBase
    end)
    ui.font_source = valid(base) and safe(function()
        return base.Text_BoxName
    end)
    ui.focus_source = valid(base)
        and safe(function()
            return base.WBP_BoxPalScrollList.MyBlock.WrapBox_92:GetChildAt(0).FocusedFrame
        end)
    if ui.team then
        ui.font_source = safe(function()
            return ui.screen.BP_PalTextBlock_LvText
        end)
    end
    local width, height = ui.design.width, ui.design.height
    if not ui.team then
        native.party_backdrop(ui)
    end
    native.party_header(ui, t(ui.lang, hint))
    if ui.recovery then
        local notice = { tree = ui.tree, panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel") }
        if not valid(add(ui.panel, notice.panel, 0, height + 8, width, 48, 2)) then
            return
        end
        notice.panel:SetVisibility(3)
        local base_image = safe(function()
            return ui.screen.PalBoxBase
        end)
        native.backdrop(notice, width, 48, base_image)
        rect(notice, rgb(255, 170, 72), 0, 3, 3, 42, 1)
        local warning = widgets.text(ui.tree, t(ui.lang, "recovery"), 12, rgb(255, 195, 110), true, true)
        if valid(ui.font_source) and valid(warning) then
            pcall(function()
                warning:SetFont(ui.font_source.Font)
                local font = warning.Font
                font.Size = 12
                warning:SetFont(font)
            end)
        end
        add(notice.panel, warning, 12, 3, width - 20, 44, 2)
    end
end

refresh = function(ui, completed)
    local rows = view.rows(ui.cfg, ui.state, ui.lang)
    local deployed = adapter.deployed_mount(ui.ctx, ui.cfg.base_party_size)
    local parts = { tostring(ui.busy), tostring(ui.native), ui.lang, tostring(ui.recovery) }
    for _, row in ipairs(rows) do
        local id = row.pal and row.pal.stable_id
        if ui.pick and ui.pick.role.key == row.role.key then
            if (ui.pick.pal and ui.pick.pal.stable_id) ~= id or ui.pick.unlocked ~= row.unlocked then
                ui.pick = nil
            end
        end
        row.deployed = deployed and deployed.stable_id == id
        parts[#parts + 1] = tostring(id) .. row.name .. row.detail .. tostring(row.unlocked) .. tostring(row.deployed)
    end
    -- If the assignment left the occupant unchanged, refresh availability but keep the filter and page.
    if completed and ui.pick then
        local key = ui.pick.role.key
        local state = adapter.snapshot(ui.ctx, true, key)
        if not state then
            return suspend(ui)
        end
        ui.pick.choices = view.choices(ui.cfg, state, key, ui.pick.column, ui.pick.ascending)
    end
    local hint = (ui.busy or ui.pending_role) and "box_wait" or "box_title"
    if ui.pick then
        parts[#parts + 1] = ui.pick.role.key
    end
    local signature = table.concat(parts, "|") .. hint
    if ui.signature == signature and valid(ui.panel) then
        for _, row in ipairs(rows) do
            update_bars(ui.bars[row.role.key], row.pal)
        end
        picker.update(ui)
        return place(ui)
    end
    navigation.remember(ui)
    remove_panel(ui)
    place(ui)
    if not valid(ui.layout) then
        return
    end
    draw_panel(ui, hint)
    local design = ui.design
    local function draw(first, last)
        for i = first, last do
            role(ui, rows[i], design.first + (i - 1) * design.pitch, design.top)
        end
    end
    if ui.mounting and not ui.busy then
        local first = 1
        ui.build = function()
            draw(first, math.min(first + 1, #rows))
            first = first + 2
            if first > #rows then
                ui.build = nil
            end
        end
    else
        draw(1, #rows)
        navigation.slots(ui)
    end
    ui.mounting = nil
    if ui.pick then
        picker.draw(ui, refresh)
    end
    ui.signature = signature
end

function palbox.poll(ctx, cfg, lang, submit_action, busy, recovery)
    local ui = active
    if not ui then
        return
    end
    if not valid(ui.menu) or (ui.team and ui.was_open and not adapter.menu_open(ctx)) then
        return palbox.close()
    end
    if detached(ui) or (ui.ctx and not same_context(ui, ctx)) then
        suspend(ui)
        ui = active
    end
    local scope = ui.scope or sessions.capture(ctx, "box_id", "holder_id")
    if not scope then
        return suspend(ui)
    end
    if not valid(ui.screen) then
        ui.screen = find_screen(ui)
    end
    if not palbox.current(ui) then
        if
            ui.was_open
            and safe(function()
                return ui.menu:IsVisible()
            end) == false
            and not adapter.menu_open(ctx)
        then
            return palbox.close()
        end
        return suspend(ui)
    end
    ui.was_open = true
    if not valid(ui.canvas) then
        anchor(ui)
        ui.head = native.party_head(ui)
    end
    if not valid(ui.canvas) then
        if not ui.warned then
            print("[SmartUtilities] Palbox team layout unavailable. Retrying while the menu is open.\n")
            ui.warned = true
        end
        return
    end
    if not widgets.install() then
        return
    end
    local state = ui.state
    if
        not ui.team
        and not ui.busy
        and not busy
        and not ui.pick
        and (ui.reuse or 0) > 0
        and adapter.party_unchanged(ctx, state)
    then
        ui.reuse = ui.reuse - 1
        for _, cell in pairs(ui.cells) do
            if cell.row.missing_saddle then
                state.owned = adapter.essential_items(ctx)
                break
            end
        end
    else
        state = adapter.snapshot(ctx, false)
        ui.reuse = 4
    end
    if not state then
        return suspend(ui)
    end
    ui.scope = scope
    ui.ctx, ui.pc, ui.cfg, ui.lang, ui.mutate = ctx, ctx.pc, cfg, lang, submit_action
    ui.widget_lib = safe(function()
        return StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
    end)
    ui.layout_lib = safe(function()
        return StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
    end)
    ui.slate = safe(function()
        return StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary")
    end)
    if ui.team and not ui.open then
        ui.open = function(row)
            if not palbox.current(ui) or ui.busy then
                return
            end
            adapter.open_team_pal(ui.ctx, ui.menu, row.pal)
            if
                active == ui
                and controls.gamepad(ui.pc)
                and safe(function()
                    return ui.screen.isShowStatusWithList
                end)
            then
                suspend(ui)
                active.screen = ui.screen
                active.team_return = {
                    screen = address(ui.screen),
                    scope = ui.scope,
                    role = row.role.key,
                    stable_id = row.pal.stable_id,
                    slot_index = row.pal.slot_index,
                }
            end
        end
    elseif not ui.team and not ui.current then
        ui.current = palbox.current
        ui.open = function(row)
            open_picker(ui, row)
        end
        ui.submit = function(action, row, pal)
            submit(ui, action, row, pal)
        end
    end
    if not ui.team and not detail_hook then
        -- A native hover can reclaim the very same handle before the next sample.
        -- The picker records ownership only after its own display call returns.
        detail_hook = pcall(RegisterHook, SCREEN .. ":Display Pal Detail", function(param)
            if active and active.preview and address(widgets.unwrap(param)) == address(active.screen) then
                active.preview = nil
            end
        end)
    end
    if not ui.team and not ui.native then
        ui.native = input.install(function()
            return active and not active.team and active
        end)
    end
    local completed = ui.busy and not busy
    ui.state, ui.busy, ui.recovery = state, busy, recovery
    refresh(ui, completed)
    favorites(ui)
end

return palbox
