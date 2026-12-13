local adapter = require("SmartUtility.ue4ss_adapter")
local manager = require("SmartUtility.slot_manager")
local widgets = require("SmartUtility.widgets")
local safe, valid, address = widgets.safe, widgets.valid, widgets.address
local grid = {}
local badge = manager.srgb_to_linear(62, 224, 232)
local ink = manager.srgb_to_linear(5, 29, 42)

local function child(parent, field)
    if not valid(parent) then return end
    return safe(function() return widgets.unwrap(parent[field]) end)
end

local function wrap_box(screen)
    local list = child(screen, "WBP_BoxPalList")
    local base = child(list, "WBP_BoxPalListBase")
    local scroll = child(base, "WBP_BoxPalScrollList")
    return child(child(scroll, "MyBlock"), "WrapBox_92")
end

local function target(cell)
    return child(child(cell, "WBP_PalCommonCharacterSlot"), "TargetSlot")
end

local function release(entry)
    widgets.release(entry)
    if valid(entry.badge) then pcall(function() entry.badge:RemoveFromParent() end) end
    entry.button, entry.badge = nil, nil
end

function grid.clear(ui)
    for _, entry in pairs(ui.cells) do release(entry) end
    ui.cells = {}
end

-- Keep the native cell available for hover and drag. Only the small + submits a choice.
local function decorate(ui, entry, canvas, cell, choose)
    local id = entry.pal.stable_id
    local marker = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    if not valid(marker) then return end
    entry.button = widgets.button(entry, "+", function()
        local wrap = wrap_box(ui.screen)
        if not valid(cell) or not valid(wrap)
            or address(safe(function() return wrap:GetChildAt(entry.index) end)) ~= address(cell) then
            return
        end
        local now = adapter.palbox_reader()(target(cell))
        if now and now.stable_id == id then choose(now) end
    end)
    if not valid(entry.button) then return end
    entry.badge = marker
    local plus = widgets.text(ui.tree, "+", 16, ink, true)
    if valid(plus) then pcall(function() plus:SetJustification(1) end) end
    widgets.add(marker, widgets.border(ui.tree, badge, true), 1, 1, 26, 26, 0)
    widgets.add(marker, plus, 1, 0, 26, 28, 1)
    pcall(function() entry.button:SetRenderOpacity(0.1) end)
    pcall(function() entry.button:SetToolTipText(FText(entry.pal.display_name)) end)
    if not valid(widgets.add(marker, entry.button, 0, 0, 28, 28, 2))
        or not valid(widgets.add(canvas, marker, 1, 1, 28, 28, 100)) then release(entry) end
end

function grid.refresh(ui, row, choose)
    local wrap = wrap_box(ui.screen)
    if not valid(wrap) then grid.clear(ui) return 0 end
    local count = safe(function() return wrap:GetChildrenCount() end) or 0
    local seen, matches, read = {}, 0, nil
    for i = 0, count - 1 do
        local cell = safe(function() return wrap:GetChildAt(i) end)
        local canvas = child(cell, "CanvasPanel_36")
        local slot = target(cell)
        local handle = valid(slot) and safe(function() return slot:GetHandle() end)
        local key, occupant = address(canvas), address(handle)
        if key and occupant then
            seen[key] = true
            local entry = ui.cells[key]
            if not entry or not entry.pal or entry.handle ~= occupant or entry.index ~= i then
                if entry then release(entry) end
                read = read or adapter.palbox_reader()
                entry = { index = i, handle = occupant, pal = read(slot), pc = ui.pc, actions = {} }
                ui.cells[key] = entry
            end
            if entry.pal and not manager.validate(row.role.key, entry.pal, ui.cfg, ui.state, false) then
                if not valid(entry.button) or not valid(entry.badge) then
                    release(entry)
                    decorate(ui, entry, canvas, cell, choose)
                end
                if valid(entry.button) then matches = matches + 1 end
            elseif entry.button then
                release(entry)
            end
        end
    end
    for key, entry in pairs(ui.cells) do
        if not seen[key] then
            release(entry)
            ui.cells[key] = nil
        end
    end
    return matches
end

return grid
