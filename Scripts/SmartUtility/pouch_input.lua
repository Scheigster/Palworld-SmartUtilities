local adapter = require("SmartUtility.ue4ss_adapter")
local layout = require("SmartUtility.inventory_layout")
local grid = require("SmartUtility.pouch_ui")
local transfer = require("SmartUtility.pouch_transfer")
local spheres = require("SmartUtility.sphere_selector")
local widgets = require("SmartUtility.widgets")
local valid, address, safe = widgets.valid, widgets.address, widgets.safe
local input = {}
input.__index = input

local function current(self)
    local ui = self.ui
    return ui and ui.pouch == self and not ui.busy and not ui.suspended and not ui.quick
        and not ui.drag and layout.visible(ui.page) and layout.equipment_visible(ui.page)
end

function input.new(read, changed)
    local self = setmetatable({ read = read, changed = changed, grid = grid.new() }, input)
    self.gate = transfer.new(function()
        assert(current(self))
        return read(self.ui)
    end)
    return self
end

function input.solo(ready, changed)
    local inventory = require("SmartUtility.pouch_inventory")
    return input.new(function(ui)
        return inventory.read(adapter, function(ctx)
            local _, model = adapter.tool_lift(ctx.pc, {})
            assert(valid(model) and model:IsLift() == false and address(ui.pc) == address(ctx.pc))
            assert(address(ui.page:GetOwningPlayer()) == address(ctx.pc) and ready(ctx))
            return table.concat({ address(ui.page), address(ui.canvas), address(model) }, ":")
        end)
    end, changed)
end

local function restore(self)
    local press = self.press
    self.press = nil
    if press and press.quick and valid(press.button) then
        pcall(function() press.button.IsEnableQuickEquip = true end)
    end
    return press
end

local function enable_sources(self)
    if not self.view then return end
    for _, cell in ipairs(self.grid.cells) do
        local item = cell.area == "equipment" and self.view.equipment or self.view.child[cell.index + 1]
        if valid(cell.button) then cell.button.IsEnableDragDrop = not self.drag and item.count > 0 end
    end
end

function input:cancel()
    restore(self)
    if self.ticket then self.gate:cancel(self.ticket) end
    self.ticket, self.drag, self.toggle = nil, nil, nil
    enable_sources(self)
end

function input:close()
    self:cancel()
    self.grid:close()
    self.ui, self.view = nil, nil
end

function input:update(ui, toggle)
    if self.ui ~= ui then self:close() self.ui = ui end
    if not current(self) then self:close() return end
    local ok, view, _, refs = pcall(self.read, ui)
    if not ok or not view or not refs or refs.scope ~= view.scope then self:close() return end
    if self.grid.scope ~= view.scope then self:cancel() end
    if not self.grid:update(ui, refs, toggle) then self:close() return end
    self.view = view
    enable_sources(self)
end

local function endpoint(self, button)
    if not self.view or not valid(button) then return end
    local cell = self.grid:target(button)
    local addr = address(adapter.inventory_slot(cell and cell.button or button))
    if not addr then return end
    if cell then
        local item = cell.area == "equipment" and self.view.equipment or self.view.child[cell.index + 1]
        if item.address == tostring(addr) then return cell.area, cell.index, item end
    else
        for i, item in ipairs(self.view.bag) do
            if item.address == tostring(addr) then return "bag", i - 1, item end
        end
    end
end

local function prepare(self, area, index, item, amount, target)
    if not item or self.ticket or self.toggle or not current(self) then return end
    local ticket
    if item.key then
        ticket = self.gate:equip(area, area == "bag" and index or target)
    elseif spheres.by_id[item.id] then
        ticket = self.gate:prepare(area, index, amount or item.count, target)
    end
    if not ticket then return end
    local plan = self.gate.pending
    if plan.from.address ~= item.address or plan.from.id ~= item.id or plan.from.key ~= item.key
        or plan.from.count ~= item.count or plan.from.contents ~= item.contents
        or (plan.scope and plan.scope ~= self.view.scope) or (plan.owner and plan.owner ~= self.view.owner) then
        self.gate:cancel(ticket)
        return
    end
    self.ticket = ticket
    return ticket
end

local function submit(self)
    local ticket = self.ticket
    ExecuteInGameThread(function()
        if not ticket or ticket ~= self.ticket then return end
        if not current(self) or safe(function() return self.ui.widget_lib:IsDragDropping() end) == true then
            return self:cancel()
        end
        local n, err = self.gate:commit(ticket)
        self.ticket = nil
        if self.changed and (n or err) then self.changed(n, err) end
        if self.ui then self:update(self.ui) end
    end)
end

function input:click(button)
    if not current(self) or self.ticket or self.toggle then return end
    local area, _, item = endpoint(self, button)
    if area ~= "equipment" or not item.key then return end
    local token = {}
    self.toggle = token
    ExecuteInGameThread(function()
        if self.toggle ~= token then return end
        self.toggle = nil
        if current(self) and self.grid:target(button) and not self.ui.dragging then self:update(self.ui, true) end
    end)
    return true
end

function input:preview(button)
    if not current(self) or self.ui.dragging then return end
    if self.press then return self.press.id == address(button) end
    local area, index, item = endpoint(self, button)
    if area == "bag" and address(safe(function() return self.ui.page.CurrentSlot end)) ~= address(button) then return end
    if not prepare(self, area, index, item) then return end
    local quick = area == "bag" and safe(function() return button.IsEnableQuickEquip end) == true
    if quick and not pcall(function() button.IsEnableQuickEquip = false end) then self:cancel() return end
    self.press = { id = address(button), button = button, quick = quick, area = area, index = index }
    return true
end

function input:release(button)
    local press = restore(self)
    if not press then return end
    local area, index = endpoint(self, button)
    if press.id ~= address(button) or area ~= press.area or index ~= press.index then self:cancel()
    else submit(self) end
    return true
end

function input:leave(button)
    if self.press and self.press.id == address(button) then self:cancel() end
end

function input:start(button, op)
    if not current(self) or not valid(op) or self.ticket or self.toggle then return end
    local area, index, item = endpoint(self, button)
    if not item or (not item.key and not spheres.by_id[item.id]) or address(op.Payload) ~= address(button) then return end
    local amount = adapter.inventory_drag_amount(self.ui.pc, button, item.count)
    if not amount then return end
    local payload = button
    if area ~= "bag" then
        payload = self.grid.panels[1]
        if not valid(payload) then return end
        op.Payload = payload
        if address(op.Payload) ~= address(payload) then return end
    end
    self.drag = { area = area, index = index, item = item, amount = amount, sender = address(button),
        operation = address(op), payload = address(payload), scope = self.view.scope }
    enable_sources(self)
    return true
end

function input:drop(button, op)
    local drag = self.drag
    self.drag = nil
    enable_sources(self)
    if not drag or not current(self) or not valid(op) or drag.operation ~= address(op)
        or address(op.Payload) ~= drag.payload or self.view.scope ~= drag.scope
        or adapter.cancelled_drag(self.ui.pc) then return end
    local area, index = endpoint(self, button)
    if drag.area == "bag" then
        if area == "equipment" then index = nil
        elseif area ~= "child" or drag.item.key then return end
    elseif area ~= "bag" then return end
    if prepare(self, drag.area, drag.index, drag.item, drag.amount, index) then submit(self) end
end

return input
