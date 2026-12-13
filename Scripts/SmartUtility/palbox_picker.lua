local widgets = require("SmartUtility.widgets")
local style = require("SmartUtility.palbox_style")
local view = require("SmartUtility.view_model")
local t = require("SmartUtility.i18n").t
local rgb = require("SmartUtility.slot_manager").srgb_to_linear
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local rect, label = style.rect, style.label
local picker = {}
local WINDOW = "/Game/Pal/Blueprint/UI/UserInterface/Common/WBP_PalCommonWindow"
local WIDTH, HEIGHT, PAGE = 520, 540, 6
local white, muted = rgb(240, 246, 247), rgb(184, 199, 205)
local edge, focus = rgb(118, 135, 142, 0.6), rgb(0, 194, 248)
local speed, reserve = rgb(66, 195, 91), rgb(225, 125, 53)

local function gauge(panel, source, x, y, value, fraction, color)
    label(panel, value and tostring(value) or "—", x, y, 108, 24, 14, white)
    local bar = widgets.construct(panel.tree, "/Script/UMG.ProgressBar")
    if not valid(bar) then return end
    if valid(source) then pcall(function() bar.WidgetStyle = source.WidgetStyle end) end
    pcall(function() bar:SetVisibility(3) end)
    pcall(function() bar:SetFillColorAndOpacity(color) end)
    pcall(function() bar:SetPercent(fraction) end)
    add(panel.panel, bar, x, y + 30, 108, 8, 3)
end

local function option(panel, title, tooltip, x, y, w, h, action, background)
    local frame = rect(panel, edge, x, y, w, h, 1)
    local fill = rect(panel, rgb(29, 38, 44), x + 1, y + 1, w - 2, h - 2, 2)
    if valid(fill) and valid(background) then
        pcall(function()
            fill:SetBrush(background.Brush)
            fill:SetBrushColor(background.ColorAndOpacity)
        end)
    end
    local button = style.hit_area(panel, title, tooltip, x, y, w, h, action)
    panel.options[#panel.options + 1] = { frame = frame, button = button }
end

function picker.hover(ui)
    if not ui.options then return end
    for _, item in ipairs(ui.options) do
        local hover = valid(item.button) and safe(function() return item.button:IsHovered() end) == true
        if hover ~= item.hover and valid(item.frame) then
            item.hover = hover
            pcall(function() item.frame:SetBrushColor(hover and focus or edge) end)
        end
    end
end

function picker.draw(ui, refresh)
    local pick, lang = ui.pick, ui.lang
    local key = pick.role.key
    local panel = { panel = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel"), tree = ui.tree,
        pc = ui.pc, font_source = ui.font_source, actions = ui.actions, options = {} }
    if not valid(add(ui.panel, panel.panel, 440, -526, WIDTH, HEIGHT, 60)) then return end
    -- Keep gaps between choices from passing clicks to the Palbox grid underneath.
    pcall(function() panel.panel:SetVisibility(0) end)
    ui.options = panel.options
    local window = widgets.blueprint(ui.pc, WINDOW)
    if valid(window) then
        pcall(function() window:SetVisibility(3) end)
        add(panel.panel, window, -8, -6, WIDTH + 16, HEIGHT + 14, -2)
    else
        rect(panel, rgb(7, 17, 25, 0.96), -8, -6, WIDTH + 16, HEIGHT + 14, -2)
    end
    style.header(panel, t(lang, "box_pick", t(lang, key)), WIDTH, HEIGHT, WIDTH - 130)
    local close = t(lang, "close")
    option(panel, close, close, WIDTH - 100, 0, 100, 28, function()
        ui.pick = nil
        refresh(ui)
    end)
    label(panel, close, WIDTH - 100, 2, 100, 26, 14, white)
    local speed_key = key == "water_mount" and "box_swim" or key == "glider" and "box_glide" or "box_speed"
    label(panel, t(lang, "box_base"), 20, 36, 200, 22, 12, muted, true)
    label(panel, t(lang, speed_key), 264, 36, 108, 22, 12, muted)
    label(panel, t(lang, key == "glider" and "box_rank" or "box_stamina"), 388, 36, 108, 22, 12, muted)
    local first = (pick.page - 1) * PAGE
    local background = valid(ui.last) and safe(function() return ui.last.PalSelect_base end)
    local hp = valid(ui.last) and safe(function() return ui.last.Gauge_HP end)
    local hunger = valid(ui.last) and safe(function() return ui.last.Gauge_Hunger end)
    for i = 1, PAGE do
        local row = pick.choices[first + i]
        if not row then break end
        local pal, y = row.pal, 64 + (i - 1) * 70
        local name, info = view.describe(ui.cfg, ui.state, lang, pal, pick.role)
        option(panel, pal.display_name, name .. "\n" .. info, 12, y, WIDTH - 24, 64, function()
            ui.submit("assign", pick, pal)
        end, background)
        style.portrait(panel, pal, 18, y + 5, 54)
        label(panel, pal.display_name, 82, y + 7, 172, 25, 15, white, true)
        local detail = t(lang, "level", pal.level) .. "  ·  #" .. (pal.slot_index + 1)
        label(panel, detail, 82, y + 33, 172, 22, 12, muted, true)
        gauge(panel, hp, 264, y + 11, row.speed, row.speed_fraction, speed)
        gauge(panel, hunger, 388, y + 11, row.reserve, row.reserve_fraction, reserve)
    end
    local pages = math.ceil(#pick.choices / PAGE)
    if pages == 0 then
        label(panel, t(lang, "none"), 12, 244, WIDTH - 24, 32, 16, muted)
        return
    end
    label(panel, ("%d / %d"):format(pick.page, pages), 170, 492, 180, 32, 14, white)
    local function page(title, x, step)
        option(panel, title, title, x, 492, 62, 32, function()
            pick.page = pick.page + step
            refresh(ui)
        end)
        label(panel, title, x, 492, 62, 32, 16, white)
    end
    if pick.page > 1 then page("<", 118, -1) end
    if pick.page < pages then page(">", 340, 1) end
end

return picker
