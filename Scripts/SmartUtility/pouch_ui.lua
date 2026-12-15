local adapter = require("SmartUtility.ue4ss_adapter")
local layout = require("SmartUtility.inventory_layout")
local widgets = require("SmartUtility.widgets")
local style = require("SmartUtility.palbox_style")
local spheres = require("SmartUtility.sphere_selector")
local rgb = require("SmartUtility.slot_manager").srgb_to_linear
local t = require("SmartUtility.i18n").t
local add, address, valid, safe = widgets.add, widgets.address, widgets.valid, widgets.safe
local pouch = {}
pouch.__index = pouch

function pouch.new()
    return setmetatable({ cells = {} }, pouch)
end

function pouch:close()
    for _, panel in ipairs(self.panels or {}) do
        if valid(panel) then pcall(function() panel:RemoveFromParent() end) end
    end
    self.panels, self.cells, self.scope, self.open = {}, {}, nil, false
end

function pouch:target(widget)
    local id = address(widget)
    if not id then return end
    for _, c in ipairs(self.cells) do
        if id == address(c.button) or id == c.inner then return c end
    end
end

local function panel(self, ui, parent, x, y, w, h, z)
    local canvas = assert(widgets.construct(ui.tree, "/Script/UMG.CanvasPanel"))
    self.panels[#self.panels + 1] = canvas
    assert(add(parent, canvas, x, y, w, h, z))
    canvas:SetVisibility(4)
    return { panel = canvas, tree = ui.tree, pc = ui.pc }
end

local function bind(self, frame, ui, slot, x, y, w, index, empty)
    local btn = assert(adapter.inventory_button(ui, function() return slot end))
    assert(add(frame.panel, btn, x, y, w, w, 10))
    local c = { button = btn, inner = address(safe(function() return btn.WBP_PalInvisibleButton end)),
        area = index and "child" or "equipment", index = index or 0, x = x, y = y }
    self.cells[#self.cells + 1] = c
    if index and empty then
        local image = widgets.construct(ui.tree, "/Script/UMG.Image")
        if valid(image) and adapter.sphere_texture(image, spheres.list[index + 1].id) then
            image:SetVisibility(3)
            image:SetRenderOpacity(0.33)
            assert(add(frame.panel, image, x + w * 0.14, y + w * 0.14, w * 0.72, w * 0.72, 11))
        end
    end
end

local function draw(self, ui, data, row)
    local w, k = row.w, row.w / 80
    local cell = panel(self, ui, row.canvas, row.x, row.y, w, w, 51)
    style.rect(cell, rgb(160, 237, 250), -13 * k, -29 * k, 3 * k, 20 * k, 1)
    style.label(cell, t(ui.lang, "pouch_slot"), 0, -28 * k, w + 10, 23 * k,
        math.floor(12 * k + 0.5), rgb(160, 237, 250), true)
    bind(self, cell, ui, data.equipment, 0, 0, w)
    if not self.open then return end
    local pitch = 0.94 * w
    local width, height = 5 * pitch + 20, 2 * pitch + 52
    local grid = panel(self, ui, row.canvas, row.x - width - 18, row.y + w - height, width, height, 60)
    style.rect(grid, rgb(7, 17, 25, 0.97), 0, 0, width, height, 0)
    style.header(grid, t(ui.lang, "pouch_title"), width, height)
    for i = 0, #spheres.list - 1 do
        local entry = data.slots[i + 1]
        bind(self, grid, ui, entry.slot, 13 + (i % 5) * pitch, 41 + (i // 5) * pitch, pitch - 6, i, entry.empty)
    end
end

function pouch:update(ui, data, toggle)
    local row = data and layout.visible(ui.page) and layout.pouch_row(ui)
    if not row or not data.scope or not valid(data.equipment) then self:close() return false end
    local opened = self.open and data.scope == self.scope
    if toggle and data.scope == self.scope and data.slots and #data.slots == #spheres.list then opened = not opened end
    local signature = table.concat({ data.scope, address(row.canvas), ui.lang, row.x, row.y, row.w,
        tostring(opened), data.contents or "" }, "|")
    if self.scope and signature == self.signature then return true end
    self:close()
    self.scope, self.signature, self.open = data.scope, signature, opened
    local ok, err = pcall(draw, self, ui, data, row)
    if not ok then self:close() return false, err end
    return true
end

function pouch:toggle(ui, data)
    return self:update(ui, data, true)
end

return pouch
