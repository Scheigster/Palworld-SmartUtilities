local widgets = require("SmartUtility.widgets")
local adapter = require("SmartUtility.ue4ss_adapter")
local style = require("SmartUtility.palbox_style")
local t = require("SmartUtility.i18n").t
local rgb = require("SmartUtility.slot_manager").srgb_to_linear
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local rect, label = style.rect, style.label
local view = require("SmartUtility.view_model")
local picker = {}
local WINDOW = "/Game/Pal/Blueprint/UI/UserInterface/Common/WBP_PalCommonWindow"
local WIDTH, HEIGHT, PAGE = 520, 540, 6
local PARTY_SLOT, BOX_SLOT = 0, 1
local CLOSE_TEXTURE = "/Game/Pal/Texture/UI/Main_Menu/T_btn_close.T_btn_close"
local white, muted = rgb(240, 246, 247), rgb(184, 199, 205)
local edge, focus = rgb(118, 135, 142, 0.6), rgb(0, 194, 248)
local speed, reserve = rgb(66, 195, 91), rgb(225, 125, 53)

local function gauge(panel, source, x, y, value, fraction, color)
    label(panel, value and ("%g"):format(value) or "—", x, y, 108, 24, 14, white)
    local bar = widgets.construct(panel.tree, "/Script/UMG.ProgressBar")
    if not valid(bar) then return end
    if valid(source) then pcall(function() bar.WidgetStyle = source.WidgetStyle end) end
    pcall(function() bar:SetVisibility(3) end)
    pcall(function() bar:SetFillColorAndOpacity(color) end)
    pcall(function() bar:SetPercent(fraction) end)
    add(panel.panel, bar, x, y + 30, 108, 8, 3)
end

local function option(panel, title, tooltip, x, y, w, h, action, background, pal)
    local frame = rect(panel, edge, x, y, w, h, 1)
    local fill = rect(panel, rgb(29, 38, 44), x + 1, y + 1, w - 2, h - 2, 2)
    if valid(fill) and valid(background) then
        pcall(function()
            fill:SetBrush(background.Brush)
            fill:SetBrushColor(background.ColorAndOpacity)
        end)
    end
    local button = style.hit_area(panel, title, tooltip, x, y, w, h, action)
    panel.options[#panel.options + 1] = { frame = frame, button = button,
        id = pal and pal.stable_id, index = pal and pal.slot_index }
end

local function hovered_slot(ui)
    if valid(ui.menu) then return widgets.address(safe(function() return ui.menu.CachedLastHoveredSlot end)) end
end

function picker.clear(ui)
    local preview, party_hover = ui.preview, ui.party_hover
    ui.preview, ui.party_hover, ui.hovered_choice = nil, nil, nil
    if party_hover then
        -- Only release our bindings if another native slot hasn't taken them over.
        if valid(ui.screen) and hovered_slot(ui) == party_hover then
            pcall(function() ui.screen:OnUnhoveredPartySlot_Internal() end)
        end
        return
    end
    if not preview or not valid(preview.detail) then return end
    -- A native hover may have taken over between two samples.
    local handle = safe(function()
        local out = {}
        local result = preview.detail:GetBindedHandle(out)
        return out.targetHandle or out.TargetHandle or result
    end)
    if widgets.address(handle) == preview.handle then
        pcall(function() preview.detail:SetEmpty() end)
    end
end

local function show_detail(ui, item)
    if not valid(ui.screen) then return end
    local slot, handle, kind
    if item.row then
        slot, handle = adapter.party_preview(ui.ctx, item.row.pal)
        kind = PARTY_SLOT
    else
        local index
        slot, handle, index = adapter.box_preview(ui.ctx, item.index, item.id)
        if index then item.index = index end
        kind = BOX_SLOT
    end
    local id = widgets.address(handle)
    if not id or not valid(slot) then return end
    -- The party event also registers the PalStorageMenu actions and the bottom-right key guide.
    if item.row then
        local target = widgets.address(slot)
        if target and pcall(function() ui.screen:OnHoveredPartySlot_Internal(slot) end)
            and hovered_slot(ui) == target then
            ui.party_hover = target
            return
        end
    end
    local detail = safe(function() return ui.screen.WBP_IngameMenu_PalBox_PalDetail end)
    if not valid(detail) then return end
    local ok = pcall(function() ui.screen["Display Pal Detail"](ui.screen, slot, kind) end)
    if not ok then ok = pcall(function() detail:BindFromHandle(handle) end) end
    if ok then ui.preview = { detail = detail, handle = id } end
end

function picker.hover(ui, choice)
    for _, item in ipairs(ui.options or {}) do
        local hover = widgets.hovered(item.button)
        if hover and item.id then choice = item end
        if hover ~= item.hover and valid(item.frame) then
            item.hover = hover
            pcall(function() item.frame:SetBrushColor(hover and focus or edge) end)
        end
    end
    if choice == ui.hovered_choice then return end
    picker.clear(ui)
    ui.hovered_choice = choice
    if choice then show_detail(ui, choice) end
end

local function close_button(ui, panel, refresh)
    local x, size = WIDTH - 28, 28
    rect(panel, edge, x, 0, size, size, 1)
    rect(panel, rgb(136, 49, 49), x + 1, 1, size - 2, size - 2, 2)
    local icon = widgets.construct(ui.tree, "/Script/UMG.Image")
    local source = valid(ui.screen) and safe(function() return ui.screen.Close end)
    local painted = valid(icon) and valid(source) and pcall(function() icon:SetBrush(source.Brush) end)
    if valid(icon) and not painted then
        local texture = safe(function() return StaticFindObject(CLOSE_TEXTURE) end)
        painted = valid(texture) and pcall(function() icon:SetBrushFromTexture(texture, false) end)
    end
    if painted then
        pcall(function() icon:SetVisibility(3) end)
        add(panel.panel, icon, x + 2, 2, 24, 24, 3)
    else
        label(panel, "×", x, 0, size, size, 18, white)
    end
    local close = t(ui.lang, "close")
    style.hit_area(panel, close, close, x, 0, size, size, function()
        ui.pick = nil
        refresh(ui)
    end)
end

function picker.release(ui)
    picker.clear(ui)
    if ui.results then widgets.release(ui.results) end
    ui.results, ui.search, ui.popup = nil, nil, nil
end

local function results(ui)
    local pick, lang = ui.pick, ui.lang
    local choices = view.search(pick.choices, pick.query or "")
    local pages = math.ceil(#choices / PAGE)
    pick.page = math.min(pick.page, math.max(1, pages))
    local panel = { panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel"), tree = ui.tree,
        pc = ui.pc, font_source = ui.font_source, actions = {}, options = {} }
    if not valid(add(ui.popup, panel.panel, 0, 0, WIDTH, HEIGHT, 5)) then return end
    pcall(function() panel.panel:SetVisibility(4) end)
    ui.results, ui.options = panel, panel.options
    local first = (pick.page - 1) * PAGE
    local background = valid(ui.last) and safe(function() return ui.last.PalSelect_base end)
    local hp = valid(ui.last) and safe(function() return ui.last.Gauge_HP end)
    local hunger = valid(ui.last) and safe(function() return ui.last.Gauge_Hunger end)
    for i = 1, PAGE do
        local row = choices[first + i]
        if not row then break end
        local pal, y = row.pal, 64 + (i - 1) * 70
        local tooltip, assign
        if pal.expedition then
            tooltip = t(lang, "expedition")
        else
            assign = function() ui.submit("assign", pick, pal) end
        end
        option(panel, pal.display_name, tooltip, 12, y, WIDTH - 24, 64, assign, background, pal)
        style.portrait(panel, pal, 18, y + 5, 54)
        label(panel, pal.display_name, 82, y + 7, 172, 25, 15, white, true)
        local detail = t(lang, "level", pal.level) .. "  ·  #" .. (pal.slot_index + 1)
        label(panel, detail, 82, y + 33, 172, 22, 12, muted, true)
        gauge(panel, hp, 264, y + 11, row.speed, row.speed_fraction, speed)
        gauge(panel, hunger, 388, y + 11, row.reserve, row.reserve_fraction, reserve)
    end
    if pages == 0 then
        label(panel, t(lang, "none"), 12, 244, WIDTH - 24, 32, 16, muted)
        return
    end
    label(panel, ("%d / %d"):format(pick.page, pages), 170, 492, 180, 32, 14, white)
    local function page(title, x, step)
        option(panel, title, nil, x, 492, 62, 32, function()
            pick.page = pick.page + step
            picker.update(ui, true)
        end)
        label(panel, title, x + 31, 508, 0, 0, 16, white)
    end
    if pick.page > 1 then page("<", 118, -1) end
    if pick.page < pages then page(">", 340, 1) end
end

function picker.update(ui, page_changed)
    if not ui.pick or not valid(ui.popup) then return end
    local query = valid(ui.search) and safe(function() return ui.search:GetText():ToString() end) or ""
    if not page_changed and query == (ui.pick.query or "") then return end
    if not page_changed then ui.pick.query, ui.pick.page = query, 1 end
    picker.clear(ui)
    if ui.results then
        widgets.release(ui.results)
        pcall(function() ui.results.panel:RemoveFromParent() end)
    end
    results(ui)
end

function picker.draw(ui, refresh)
    local pick, lang = ui.pick, ui.lang
    local key = pick.role.key
    local panel = { panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel"), tree = ui.tree,
        pc = ui.pc, font_source = ui.font_source, actions = ui.actions, options = {} }
    if not valid(add(ui.panel, panel.panel, 440, -526, WIDTH, HEIGHT, 60)) then return end
    -- Keep gaps between choices from passing clicks to the Palbox grid underneath.
    pcall(function() panel.panel:SetVisibility(0) end)
    ui.popup = panel.panel
    local window = widgets.blueprint(ui.pc, WINDOW)
    if valid(window) then
        pcall(function() window:SetVisibility(3) end)
        add(panel.panel, window, -8, -6, WIDTH + 16, HEIGHT + 14, -2)
    else
        rect(panel, rgb(7, 17, 25, 0.96), -8, -6, WIDTH + 16, HEIGHT + 14, -2)
    end
    style.header(panel, t(lang, "box_pick", t(lang, key)), WIDTH, HEIGHT, WIDTH - 130)
    close_button(ui, panel, refresh)
    local speed_key = key == "water_mount" and "box_swim" or key == "glider" and "box_glide" or "box_speed"
    local search = widgets.construct(ui.tree, "/Script/UMG.EditableText")
    if valid(search) then
        rect(panel, edge, 12, 32, 235, 29, 6)
        rect(panel, rgb(15, 26, 34), 13, 33, 233, 27, 7)
        -- Set the Slate style before AddChildToCanvas constructs the editable widget.
        pcall(function() search.WidgetStyle.Font.Size = 11 end)
        pcall(function()
            local color = search.WidgetStyle.ColorAndOpacity
            color.SpecifiedColor = white
            color.ColorUseRule = 0
        end)
        pcall(function() search:SetClipping(1) end)
    end
    if valid(add(panel.panel, search, 19, 37, 221, 20, 8)) then
        ui.search = search
        pcall(function() search:SetHintText(FText(t(lang, "search"))) end)
        if pick.query then pcall(function() search:SetText(FText(pick.query)) end) end
    end
    label(panel, t(lang, speed_key), 264, 36, 108, 22, 12, muted)
    label(panel, t(lang, key == "glider" and "box_rank" or "box_stamina"), 388, 36, 108, 22, 12, muted)
    results(ui)
end

return picker
