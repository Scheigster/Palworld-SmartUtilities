local widgets = require("UtilitySlots.widgets")
local adapter = require("UtilitySlots.ue4ss_adapter")
local safe, valid, address = widgets.safe, widgets.valid, widgets.address
local layout = {}

-- A UserWidget's root has no panel parent. Traverse its WidgetTree outer
-- to reach the next UserWidget, including nested equipment slot buttons.
local function parent(node)
    local p = safe(function() return node:GetParent() end)
    if valid(p) then return p end
    local tree = safe(function() return node:GetOuter() end)
    if valid(tree) then return safe(function() return tree:GetOuter() end) end
end

function layout.visible(page)
    if not valid(page) or safe(function() return page:IsVisible() end) ~= true then return false end
    local node = page
    for _ = 1, 24 do
        local p = parent(node)
        if not valid(p) then break end
        if safe(function() return p:IsVisible() end) == false then return false end
        local active = safe(function() return p:GetActiveWidget() end)
        if valid(active) and address(active) ~= address(node) then return false end
        node = p
    end
    return true
end

local function owner_canvas(ref, owner)
    local node, canvas = ref
    for _ = 1, 36 do
        if not valid(node) or safe(function() return node:IsVisible() end) == false then return end
        if address(node) == owner then return canvas end
        if adapter.class_name(node) == "CanvasPanel" then canvas = node end
        node = parent(node)
    end
end

local function measure(slate, ref, canvas)
    if not valid(ref) or not valid(canvas) then return end
    return safe(function()
        local g, p = ref:GetCachedGeometry(), canvas:GetCachedGeometry()
        local size = slate:GetLocalSize(g)
        local function point(x, y)
            return slate:AbsoluteToLocal(p, slate:LocalToAbsolute(g, { X = x, Y = y }))
        end
        local a, b = point(0, 0), point(size.X, size.Y)
        local w, h = b.X - a.X, b.Y - a.Y
        if w > 20 and w < 320 and math.abs(w - h) < w * 0.18 and a.X > w * 1.34 and a.Y > 0 then
            return { x = a.X, y = a.Y, w = w, ref = ref, canvas = canvas }
        end
    end)
end

-- The equipment column has five square cells, spaced farther apart than
-- the inventory and weapon grids. The fifth is only a geometry reference.
local function column(rows)
    table.sort(rows, function(a, b) return a.y < b.y end)
    local best
    for i, first in ipairs(rows) do
        local group = { first }
        for j = i + 1, #rows do
            local row = rows[j]
            local gap = (row.y - group[#group].y) / first.w
            if math.abs(row.x - first.x) < first.w * 0.15 and math.abs(row.w - first.w) < first.w * 0.15
                and address(first.canvas) == address(row.canvas) and gap > 1.38 and gap < 2.12 then
                group[#group + 1] = row
                if #group == 5 then
                    if not best or first.x > best[1].x then best = group end
                    break
                end
            end
        end
    end
    return best
end

function layout.find(page, previous)
    local slate = safe(function() return StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary") end)
    if not valid(slate) then return end
    local owner = address(page)
    if previous then
        local rows = {}
        for _, row in ipairs(previous) do
            local canvas = owner_canvas(row.ref, owner)
            local measured = measure(slate, row.ref, canvas)
            if measured then rows[#rows + 1] = measured end
        end
        if #rows == 5 then return column(rows) end
    end
    for _, name in ipairs({ "WBP_PalInGameMenuItemSlot_C", "WBP_PalInGameMenuItemSlotButton_C" }) do
        local rows = {}
        for _, ref in ipairs(safe(function() return FindAllOf(name) end) or {}) do
            local canvas = owner_canvas(ref, owner)
            local row = measure(slate, ref, canvas)
            if row then rows[#rows + 1] = row end
        end
        local group = column(rows)
        if group then return group end
    end
end

return layout
