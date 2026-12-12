local srgb = require("UtilitySlots.slot_manager").srgb_to_linear
local view = require("UtilitySlots.view_model")
local manager = require("UtilitySlots.slot_manager")
local t = require("UtilitySlots.i18n").t
local window = {}
local ui = { window_epoch = 0, log_fn = function(fmt, ...) print("[UtilitySlots] " .. fmt:format(...) .. "\n") end }
local VIS_VISIBLE, VIS_COLLAPSED, VIS_HIT_TEST_INVISIBLE = 0, 1, 3
local COL = {
    scrim = srgb(4, 10, 14, 0.62), panel = srgb(9, 28, 38, 0.97), row = srgb(16, 51, 65),
    text_main = srgb(242, 250, 253), accent = srgb(83, 222, 230), muted = srgb(185, 212, 220),
    warning = srgb(255, 202, 119),
}

local WIDGET_LIB_PATH = "/Script/UMG.Default__WidgetBlueprintLibrary"
local OVERLAY_UI_CLASS = "/Script/Pal.PalUserWidgetOverlayUI"
local DISPATCH_PARAM_CLASS = "/Script/Pal.PalHUDDispatchParameterBase"
local STACKABLE_CLOSE_FN = "/Script/Pal.PalUserWidgetStackableUI:Close"
local widgets = require("UtilitySlots.widgets")
local safe, is_valid, addr_of, unwrap = widgets.safe, widgets.valid, widgets.address, widgets.unwrap
local add_to_canvas, fill_canvas = widgets.add, widgets.fill

local function create_border(color, invisible)
    return widgets.border(ui.widget_tree, color, invisible)
end

local function add_centered_to_canvas(canvas, child, w, h, z)
    if not is_valid(canvas) or not is_valid(child) then return nil end
    local slot = safe(function() return canvas:AddChildToCanvas(child) end)
    if is_valid(slot) then
        pcall(function()
            slot:SetAnchors({ Minimum = { X = 0.5, Y = 0.5 }, Maximum = { X = 0.5, Y = 0.5 } })
            slot:SetAlignment({ X = 0.5, Y = 0.5 })
            slot:SetPosition({ X = 0, Y = 0 })
            slot:SetSize({ X = w, Y = h })
            if z then slot:SetZOrder(z) end
        end)
    end
    return slot
end

-- Draws a crisp 1px-2px framed panel (vanilla Palworld style: translucent fill + thin glowing border)
local function add_framed_box(canvas, x, y, w, h, fill_col, border_col, border_t, z)
    local t = border_t or 1.5
    local zb = z or 1
    add_to_canvas(canvas, create_border(fill_col, true), x, y, w, h, zb)
    if border_col then
        add_to_canvas(canvas, create_border(border_col, true), x, y, w, t, zb + 1)
        add_to_canvas(canvas, create_border(border_col, true), x, y + h - t, w, t, zb + 1)
        add_to_canvas(canvas, create_border(border_col, true), x, y, t, h, zb + 1)
        add_to_canvas(canvas, create_border(border_col, true), x + w - t, y, t, h, zb + 1)
    end
end

local function install_button_hook()
    if not widgets.install() then return false end
    if not ui.esc_guard_registered then
        ui.esc_guard_registered = true

        pcall(function()
            RegisterHook(STACKABLE_CLOSE_FN, function(self_param)
                if ui.closing_overlay or not ui.is_open or not ui.overlay_addr then
                    return
                end
                local w = unwrap(self_param)
                if addr_of(w) == ui.overlay_addr then
                    ui.last_esc_close_time = os.clock()
                    local close_fn = function()
                        window.close(true)
                    end
                    if type(ExecuteInGameThread) == "function" then
                        ExecuteInGameThread(close_fn)
                    else
                        close_fn()
                    end
                end
            end)
        end)
    end
    return true
end

local function focus_widget_safely(pc, widget)
    if not is_valid(pc) or not is_valid(widget) then return end
    local target = widget
    local inner = safe(function() return widget.WBP_PalInvisibleButton end)
    if is_valid(inner) then
        target = inner
    end
    pcall(function() target:SetUserFocus(pc) end)
    pcall(function() target:SetKeyboardFocus() end)
end

local function push_native_overlay_shell(pc)
    if ui.overlay_guid or is_valid(ui.overlay_widget) then
        return true
    end
    local hud = (is_valid(pc) and safe(function() return pc.MyHUD end))
        or safe(function() return FindFirstOf("BP_PalHUD_InGame_C") end)
        or safe(function() return FindFirstOf("PalHUDInGame") end)
    local hud_service = safe(function() return FindFirstOf("PalHUDService") end)
    local overlay_cls = safe(function() return StaticFindObject(OVERLAY_UI_CLASS) end)

    if not is_valid(hud) or not is_valid(overlay_cls) then
        return false
    end

    local param = nil
    if is_valid(hud_service) then
        local param_cls = safe(function() return StaticFindObject(DISPATCH_PARAM_CLASS) end)
        if is_valid(param_cls) then
            param = safe(function() return hud_service:CreateDispatchParameterForK2Node(pc, param_cls) end)
        end
    end

    local ok_g, guid = pcall(function() return hud:PushWidgetStackableUI(overlay_cls, param) end)
    if not ok_g or not guid then
        return false
    end

    ui.overlay_guid = guid
    if is_valid(hud_service) then
        local w = safe(function() return hud_service:GetWidget(guid) end)
        if is_valid(w) then
            ui.overlay_widget = w
            ui.overlay_addr = addr_of(w)
            pcall(function() w:SetRenderOpacity(0.0) end)
            pcall(function() w:SetVisibility(VIS_HIT_TEST_INVISIBLE) end)
        end
    end
    ui.log_fn("Pushed native PalUserWidgetOverlayUI shell for CommonUI menu routing.")
    return true
end

local function close_native_overlay_shell(pc, already_closed)
    local guid = ui.overlay_guid
    local w = ui.overlay_widget
    ui.overlay_guid = nil
    ui.overlay_widget = nil
    ui.overlay_addr = nil

    if already_closed then
        return
    end

    ui.closing_overlay = true
    if is_valid(w) then
        pcall(function() w:Close() end)
    elseif guid then
        local hud = (is_valid(pc) and safe(function() return pc.MyHUD end))
            or safe(function() return FindFirstOf("BP_PalHUD_InGame_C") end)
            or safe(function() return FindFirstOf("PalHUDInGame") end)
        if is_valid(hud) then
            pcall(function() hud:CloseOverlayUI(guid) end)
        end
    end
    ui.closing_overlay = false
end

local function apply_ui_only_input_mode(lib, pc, target)
    if not is_valid(lib) or not is_valid(pc) then
        return false
    end
    -- UE 5.1 UWidgetBlueprintLibrary::SetInputMode_UIOnlyEx takes 4 args (with bFlushInput)
    local ok4 = pcall(function()
        lib:SetInputMode_UIOnlyEx(pc, target, 0, true)
    end)
    if ok4 then
        return true
    end
    local ok3 = pcall(function()
        lib:SetInputMode_UIOnlyEx(pc, target, 0)
    end)
    if ok3 then
        return true
    end
    local ok5 = pcall(function()
        lib:SetInputMode_GameAndUIEx(pc, target, 0, false, true)
    end)
    if ok5 then
        return true
    end
    return pcall(function()
        lib:SetInputMode_GameAndUIEx(pc, target, 0, false)
    end)
end

local function apply_game_only_input_mode(lib, pc)
    if not is_valid(lib) or not is_valid(pc) then
        return false
    end
    -- UE 5.1 UWidgetBlueprintLibrary::SetInputMode_GameOnly takes 2 args (with bFlushInput)
    local ok2 = pcall(function()
        lib:SetInputMode_GameOnly(pc, true)
    end)
    if ok2 then
        return true
    end
    return pcall(function()
        lib:SetInputMode_GameOnly(pc)
    end)
end

-- Idempotent input lock:
--   1. Pushes a native PalUserWidgetOverlayUI shell onto CommonUI so menu input mode is active immediately
--      (no extra click to focus, Escape closes our UI instead of opening Pause).
--   2. Disables pawn input so mouse wheel (weapon switch) and character actions never bleed through.
--   3. Applies UE 5.1 SetInputMode_UIOnlyEx(pc, target, 0, true) + next-tick Slate focus.
local function acquire_input_lock(pc, focus_widget)
    if not is_valid(pc) then return end
    local target = is_valid(focus_widget) and focus_widget or ui.root_widget
    pcall(function() pc:FlushPressedKeys() end)

    push_native_overlay_shell(pc)

    local pawn = safe(function() return pc.Pawn end)
    if is_valid(pawn) and ui.pawn_input_disabled ~= pawn then
        pcall(function() pawn:DisableInput(pc) end)
        ui.pawn_input_disabled = pawn
    end

    local lib = safe(function() return StaticFindObject(WIDGET_LIB_PATH) end)
    if is_valid(lib) then
        apply_ui_only_input_mode(lib, pc, target)
    end
    pcall(function() pc.bShowMouseCursor = true end)
    pcall(function() pc.bEnableClickEvents = true end)
    pcall(function() pc.bEnableMouseOverEvents = true end)
    focus_widget_safely(pc, target)

    -- Re-apply Slate focus on the next game-thread tick once Slate has realized the newly added widgets,
    -- eliminating the need for an extra "activation" click before clicking a column header.
    local epoch = ui.window_epoch
    if type(ExecuteInGameThread) == "function" then
        ExecuteInGameThread(function()
            if not ui.is_open or ui.window_epoch ~= epoch or not is_valid(pc) then
                return
            end
            local t = is_valid(focus_widget) and focus_widget or ui.root_widget
            if is_valid(lib) and is_valid(t) then
                apply_ui_only_input_mode(lib, pc, t)
            end
            pcall(function() pc.bShowMouseCursor = true end)
            focus_widget_safely(pc, t)
        end)
    end

    if not ui.ignore_input_applied then
        pcall(function() pc:SetIgnoreLookInput(true) end)
        pcall(function() pc:SetIgnoreMoveInput(true) end)
        ui.ignore_input_applied = true
    end
    ui.input_locked = true
end

local function release_input_lock(pc, overlay_already_closed)
    ui.input_locked = false
    close_native_overlay_shell(pc, overlay_already_closed)

    if is_valid(ui.pawn_input_disabled) and is_valid(pc) then
        pcall(function() ui.pawn_input_disabled:EnableInput(pc) end)
    elseif is_valid(pc) then
        local pawn = safe(function() return pc.Pawn end)
        if is_valid(pawn) then
            pcall(function() pawn:EnableInput(pc) end)
        end
    end
    ui.pawn_input_disabled = nil

    if not is_valid(pc) then
        ui.ignore_input_applied = false
        return
    end
    if ui.ignore_input_applied then
        ui.ignore_input_applied = false
        pcall(function() pc:SetIgnoreLookInput(false) end)
        pcall(function() pc:SetIgnoreMoveInput(false) end)
    end
    pcall(function() pc:FlushPressedKeys() end)
    local lib = safe(function() return StaticFindObject(WIDGET_LIB_PATH) end)
    if is_valid(lib) then
        apply_game_only_input_mode(lib, pc)
        pcall(function() lib:SetFocusToGameViewport() end)
    end
    pcall(function() pc.bShowMouseCursor = false end)
    pcall(function() pc.bEnableClickEvents = ui.click end)
    pcall(function() pc.bEnableMouseOverEvents = ui.hover end)
end

local function destroy_root()
    ui.window_epoch = ui.window_epoch + 1
    widgets.release(ui)
    ui.refs = {}
    if is_valid(ui.root_widget) then
        pcall(function() ui.root_widget:RemoveFromParent() end)
        pcall(function() ui.root_widget:RemoveFromViewport() end)
    end
    ui.root_widget = nil
    ui.widget_tree = nil
end

local function create_root_window(pc)
    destroy_root()
    if not install_button_hook() then return nil end

    local lib = safe(function() return StaticFindObject(WIDGET_LIB_PATH) end)
    local uw_cls = safe(function() return StaticFindObject("/Script/UMG.UserWidget") end)
    if not is_valid(lib) or not is_valid(uw_cls) then
        return nil, nil
    end

    local root_widget = safe(function() return lib:Create(pc, uw_cls, pc) end)
    if not is_valid(root_widget) then
        return nil, nil
    end

    local tree = safe(function() return root_widget.WidgetTree end)
    if not is_valid(tree) then
        return nil, nil
    end

    ui.root_widget = root_widget
    ui.widget_tree = tree
    ui.pc = pc

    pcall(function() root_widget.bIsFocusable = true end)
    pcall(function() root_widget:SetVisibility(VIS_VISIBLE) end)

    local root_canvas = widgets.construct(ui.widget_tree, "/Script/UMG.CanvasPanel")
    if not root_canvas then
        destroy_root()
        return nil, nil
    end
    pcall(function() tree.RootWidget = root_canvas end)

    -- Visible backdrop scrim blocks any stray click from reaching the game world
    local scrim = create_border(COL.scrim, false)
    fill_canvas(root_canvas, scrim, 0)

    pcall(function() root_widget:AddToViewport(120) end)
    acquire_input_lock(pc, root_widget)
    ui.is_open = true
    return root_widget, root_canvas
end

function window.is_open() return ui.is_open == true end

function window.close(native)
    if not ui.is_open then return end
    ui.is_open = false
    release_input_lock(ui.pc, native)
    destroy_root()
    ui.pc, ui.state, ui.canvas, ui.search, ui.pick, ui.callback = nil, nil, nil, nil, nil, nil
end

local function label(text, x, y, w, h, size, color)
    local widget = widgets.text(ui.widget_tree, text, size, color or COL.text_main, true)
    add_to_canvas(ui.canvas, widget, x, y, w, h, 5)
    return widget
end

local function button(text, x, y, w, fn)
    local widget = widgets.button(ui, text, fn)
    if not is_valid(widget) then error("Button creation failed") end
    add_to_canvas(ui.canvas, widget, x, y, w, 42, 6)
    return widget
end

local function set_text(widget, text)
    if is_valid(widget) then pcall(function() widget:SetText(FText(text)) end) end
end

local function visible(widget, show)
    if is_valid(widget) then pcall(function() widget:SetVisibility(show and VIS_VISIBLE or VIS_COLLAPSED) end) end
end

local function submit(action, role, pal, previous)
    local callback = ui.callback
    window.close()
    callback(action, role and role.key, pal, previous)
end

local PAGE = 6
local function results()
    local selection = ui.pick
    local pals = selection and view.search(ui.cfg, ui.state, selection.role.key, ui.query) or {}
    local pages = math.max(1, math.ceil(#pals / PAGE))
    ui.page = math.max(1, math.min(ui.page, pages))
    local status = ("%d / %d   ·   %d"):format(ui.page, pages, #pals)
    if #pals == 0 then status = t(ui.lang, selection and "none" or "choose") end
    set_text(ui.refs.status, status)
    visible(ui.refs.prev, ui.page > 1)
    visible(ui.refs.next, ui.page < pages)
    for i, row in ipairs(ui.refs.results) do
        local pal = pals[(ui.page - 1) * PAGE + i]
        row.pal = pal
        visible(row.button, pal ~= nil)
        local name, info = "", ""
        if pal then
            name, info = view.describe(ui.cfg, ui.state, ui.lang, pal, selection.role)
            info = "#" .. (pal.slot_index + 1) .. "   ·   " .. info
            local reason = manager.validate(selection.role.key, pal, ui.cfg, ui.state, false)
            if is_valid(row.button) then pcall(function() row.button:SetIsEnabled(reason == nil) end) end
        end
        set_text(row.name, name)
        set_text(row.info, info)
    end
end

function window.poll()
    if not ui.is_open or not is_valid(ui.search) then return end
    local query = safe(function() return ui.search:GetText():ToString() end) or ""
    if ui.query ~= query then
        ui.query, ui.page = query, 1
        results()
    end
end

local function build(cfg, state, lang, recovery)
    local function tr(k) return t(lang, k) end
    local canvas = ui.canvas
    add_framed_box(canvas, 0, 0, 1120, 620, COL.panel, COL.accent, 1)
    label(tr("title"), 28, 16, 420, 42, 24)
    button(tr("close"), 960, 12, 134, function() window.close() end)
    for i, row in ipairs(view.rows(cfg, state, lang)) do
        local y = 72 + (i - 1) * 112
        add_framed_box(canvas, 22, y, 526, 104, COL.row)
        label(tr(row.role.key), 38, y + 6, 355, 26, 16, COL.accent)
        label(row.name, 38, y + 33, 360, 26, 15)
        label(row.detail, 38, y + 60, 364, 44, 13, row.unlocked and COL.muted or COL.warning)
        if row.unlocked then
            button(tr(row.pal and "replace" or "assign"), 402, y + 6, 134, function()
                ui.pick, ui.page = row, 1
                set_text(ui.refs.title, tr("box") .. "   /   " .. tr(row.role.key))
                results()
                if is_valid(ui.search) then focus_widget_safely(ui.pc, ui.search) end
            end)
        end
        if row.pal then
            button(tr("return_pal"), 402, y + 54, 134, function() submit("return", row.role, nil, row.pal) end)
        end
    end
    ui.refs.title = label(tr("box"), 582, 21, 360, 34, 20, COL.accent)
    ui.search = widgets.construct(ui.widget_tree, "/Script/UMG.EditableTextBox")
    if not is_valid(ui.search) then error("Search field unavailable") end
    pcall(function() ui.search:SetHintText(FText(tr("search"))) end)
    add_to_canvas(canvas, ui.search, 576, 72, 518, 42, 6)
    ui.refs.results = {}
    for i = 1, PAGE do
        local y = 124 + (i - 1) * 65
        add_framed_box(canvas, 576, y, 518, 60, COL.row)
        local row = { name = label("", 590, y + 5, 345, 26, 15), info = label("", 590, y + 31, 345, 23, 13, COL.muted) }
        row.button = button(tr("select"), 950, y + 9, 132, function()
            if row.pal and ui.pick then submit("assign", ui.pick.role, row.pal, ui.pick.pal) end
        end)
        ui.refs.results[i] = row
    end
    ui.refs.status = label("", 580, 532, 315, 38, 15, COL.muted)
    ui.refs.prev = button("<", 902, 526, 90, function() ui.page = ui.page - 1 results() end)
    ui.refs.next = button(">", 1004, 526, 90, function() ui.page = ui.page + 1 results() end)
    button(tr("shrink"), 22, 526, 526, function() submit("shrink") end)
    if recovery then label(tr("recovery"), 28, 580, 1050, 30, 14, COL.warning) end
    results()
end

function window.open(ctx, cfg, state, lang, recovery, callback)
    if ui.is_open or not is_valid(ctx.pc) then return false end
    ui.click = safe(function() return ctx.pc.bEnableClickEvents end) or false
    ui.hover = safe(function() return ctx.pc.bEnableMouseOverEvents end) or false
    local _, canvas = create_root_window(ctx.pc)
    if not canvas then return false end
    ui.cfg, ui.state, ui.lang, ui.callback = cfg, state, lang, callback
    ui.query, ui.page = "", 1
    ui.canvas = widgets.construct(ui.widget_tree, "/Script/UMG.CanvasPanel")
    add_centered_to_canvas(canvas, ui.canvas, 1120, 620, 1)
    local ok, err = pcall(build, cfg, state, lang, recovery)
    if not ok then
        ui.log_fn("UI error: %s", tostring(err))
        window.close()
    end
    return ok
end

return window
