local widgets = require("SLib.widgets")
local input = require("SLib.input")
local native_dialog = require("SmartUtilities.native_dialog")
local valid, safe, address = widgets.valid, widgets.safe, widgets.address
local navigation = {}
local LEFT, RIGHT, UP, DOWN = 0, 1, 2, 3
local ESCAPE, STOP = 0, 3

local function target(button)
    if not valid(button) then
        return
    end
    local inner = safe(function()
        return button.WBP_PalInvisibleButton
    end)
    return valid(inner) and inner or button
end

local function route(button, direction, next_button)
    if not valid(button) then
        return
    end
    pcall(function()
        if valid(next_button) then
            button:SetNavigationRuleExplicit(direction, next_button)
        else
            button:SetNavigationRuleBase(direction, STOP)
        end
    end)
end

local function preset(ui)
    local screen = ui.screen
    local batch = safe(function()
        return screen.WBP_CommonButton_Preset_1
    end)
    if ui.bounds.extra > 0 and valid(batch) then
        return target(batch)
    end
    local first = safe(function()
        return screen.WBP_CommonButton_Preset
    end)
    if valid(first) and safe(function()
        return first:IsVisible()
    end) then
        return target(first)
    end
    return target(ui.last)
end

-- Let CommonUI own cancel and suspend the Palbox shortcuts. SLib already
-- draws the window in the Palbox canvas, including its live detail preview.
local function open_dialog(ui)
    local param = native_dialog(ui.pc, "")
    if not param then
        return
    end
    for _, dialog in ipairs(FindAllOf("WBP_PalDialog_C") or {}) do
        ---@cast dialog SU.Dialog
        if
            valid(dialog)
            and address(dialog.Parameter) == address(param)
            and address(dialog:GetOwningPlayer()) == address(ui.pc)
        then
            ui.dialog, ui.parameter = dialog, address(param)
            dialog.WBP_CommonPopupWindow:SetVisibility(1)
            dialog.WidgetTree.RootWidget:GetChildAt(0):SetVisibility(1)
            return
        end
    end
end

local function active(ui)
    local dialog = ui.dialog
    return valid(dialog)
        and safe(function()
            return address(dialog.Parameter) == ui.parameter and dialog:IsVisible()
        end)
end

function navigation.release(ui)
    if valid(ui.entry) then
        pcall(function()
            ui.entry:SetNavigationRuleBase(DOWN, ESCAPE)
        end)
    end
    if valid(ui.first_pal) then
        pcall(function()
            ui.first_pal:SetNavigationRuleBase(UP, ESCAPE)
        end)
    end
    ui.first_pal = nil
    if active(ui) then
        pcall(function()
            ui.dialog:OnCancelAction()
        end)
    end
    ui.entry, ui.dialog, ui.parameter, ui.routed = nil, nil, nil, nil
end

function navigation.remember(ui)
    if ui.team or not input.gamepad(ui.pc) then
        return
    end
    for _, cell in pairs(ui.cells) do
        if
            valid(cell.button)
            and safe(function()
                return cell.button:HasFocusedDescendants()
            end)
        then
            ui.restore_role = cell.row.role.key
            return
        end
    end
end

function navigation.slots(ui)
    if ui.team or ui.busy or ui.pick then
        return
    end
    local entry = preset(ui)
    if not entry then
        return
    end
    -- The outer PalList owns vanilla's custom wrap. Only route its inner button.
    local first = safe(function()
        local button = ui.screen.WBP_IngameMenu_PalBox_PalList_0.WBP_PalInvisibleButton
        if valid(button) then
            return button
        end
    end)
    local wrap = first
        and safe(function()
            return not valid(first.Navigation) or first.Navigation.Up.Rule == ESCAPE
        end)
    local cells = {}
    for _, cell in pairs(ui.cells) do
        if cell.row.unlocked or cell.row.pal then
            cells[#cells + 1] = cell
        end
    end
    table.sort(cells, function(a, b)
        return a.x < b.x
    end)
    local previous
    for _, cell in ipairs(cells) do
        local button = target(cell.button)
        if button then
            if previous then
                route(previous, RIGHT, button)
                route(button, LEFT, previous)
            else
                route(entry, DOWN, button)
                ui.entry = entry
                if wrap then
                    route(first, UP, button)
                    ui.first_pal = first
                end
            end
            route(button, UP, entry)
            if first then
                route(button, DOWN, first)
            end
            previous = button
        end
    end
end

local function horizontal(buttons, up, down)
    for i, button in ipairs(buttons) do
        route(button, LEFT, buttons[i - 1])
        route(button, RIGHT, buttons[i + 1])
        route(button, UP, up)
        route(button, DOWN, down)
    end
end

local function connect_picker(ui)
    local rows, arrows = {}, {}
    for _, item in ipairs(ui.options or {}) do
        local list = item.id and rows or arrows
        list[#list + 1] = target(item.button)
    end
    local prev, next_page
    if ui.pick.page > 1 then
        prev, next_page = arrows[1], arrows[2]
    else
        next_page = arrows[1]
    end
    local headers = ui.headers
    local stats, passives = target(headers.box_stats.button), target(headers.box_passives.button)
    local name, speed, reserve =
        target(headers.name.button), target(headers.speed.button), target(headers.reserve.button)
    local close = target(ui.close_button)
    local filter = headers.filter and target(headers.filter.button)
    horizontal({ stats, passives, close }, nil, speed)
    horizontal({ name, speed, reserve }, stats, rows[1] or filter)
    route(reserve, UP, passives)
    for i, button in ipairs(rows) do
        route(button, UP, rows[i - 1] or name)
        route(button, DOWN, rows[i + 1] or next_page or prev or filter)
        route(button, LEFT, prev)
        route(button, RIGHT, next_page or filter)
    end
    if filter then
        arrows[#arrows + 1] = filter
    end
    horizontal(arrows, rows[#rows] or reserve, nil)
    return rows[1] or filter or close
end

function navigation.sample(ui)
    if ui.restore_role then
        local role = ui.restore_role
        ui.restore_role = nil
        if not ui.pick and input.gamepad(ui.pc) then
            for _, cell in pairs(ui.cells) do
                if cell.row.role.key == role then
                    pcall(function()
                        target(cell.button):SetUserFocus(ui.pc)
                    end)
                    break
                end
            end
        end
    end
    if not valid(ui.popup) or not ui.pick then
        return
    end
    if ui.dialog and not active(ui) then
        local close = ui.actions[address(ui.close_button)]
        if close then
            close()
        end
        return
    end
    if ui.routed == ui.results and ui.routed then
        return
    end
    if not input.gamepad(ui.pc) then
        return
    end
    if not ui.dialog then
        safe(function()
            open_dialog(ui)
        end)
    end
    local first = connect_picker(ui)
    ui.routed = ui.results
    if valid(first) then
        pcall(function()
            first:SetUserFocus(ui.pc)
        end)
    end
end

return navigation
