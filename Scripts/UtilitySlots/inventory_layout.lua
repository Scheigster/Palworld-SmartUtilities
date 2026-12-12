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

-- Scope discovery to this page. In particular, never enumerate all item
-- widgets in the world when the inventory uses a different slot class.
local function discover(root)
    local queue, refs, canvas, overlay = { root }, {}
    for i = 1, 256 do
        local node = queue[i]
        if not node then break end
        local class = adapter.class_name(node)
        if class == "CanvasPanel" and not canvas then canvas = node end
        if class == "Overlay" and not overlay then overlay = node end
        if class:find("ItemSlot", 1, true) then
            refs[#refs + 1] = node
        else
            local count = safe(function() return node:GetChildrenCount() end) or 0
            for j = 0, math.min(count, 256 - #queue) - 1 do
                local child = safe(function() return node:GetChildAt(j) end)
                if valid(child) then queue[#queue + 1] = child end
            end
        end
    end
    return canvas, refs, overlay
end

local function mount_overlay(ui, overlay)
    local canvas = widgets.construct(ui.tree, "/Script/UMG.CanvasPanel")
    if not valid(canvas) then return end
    local ok = pcall(function()
        canvas:SetVisibility(4) -- SelfHitTestInvisible, keep the page interactive.
        local slot = overlay:AddChildToOverlay(canvas)
        assert(valid(slot))
        slot:SetHorizontalAlignment(0)
        slot:SetVerticalAlignment(0)
    end)
    if not ok then
        pcall(function() canvas:RemoveFromParent() end)
        return
    end
    ui.host, ui.canvas = canvas, canvas
end

function layout.open(ui)
    local tree = safe(function() return ui.page.WidgetTree end)
    if not valid(tree) then tree = safe(function() return ui.page:GetOuter() end) end
    if not valid(tree) then return "no inventory WidgetTree" end
    local root = safe(function() return tree.RootWidget end)
    if not valid(root) then return "no inventory root" end
    ui.tree = tree
    local overlay
    ui.canvas, ui.refs, overlay = discover(root)
    ui.slate = safe(function() return StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary") end)
    ui.lib = safe(function() return StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end)
    ui.widget_lib = safe(function() return StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary") end)
    ui.root_class = adapter.class_name(root)
    if valid(overlay) and (not ui.canvas or ui.root_class == "Overlay") then mount_overlay(ui, overlay) end
    if not valid(ui.canvas) then
        local node = ui.page
        for _ = 1, 12 do
            node = parent(node)
            if not valid(node) then break end
            if adapter.class_name(node) == "CanvasPanel" then ui.canvas = node break end
        end
    end
    if not valid(ui.canvas) then return "no canvas under " .. ui.root_class end
end

-- Slate mouse capture during a drag can suppress the usual hover event.
function layout.under_cursor(ui, button)
    if not valid(button) then return false end
    if valid(ui.lib) and valid(ui.slate) then
        local hit = safe(function()
            return ui.slate:IsUnderLocation(button:GetCachedGeometry(), ui.lib:GetMousePositionOnPlatform())
        end)
        if hit ~= nil then return hit end
    end
    if safe(function() return button:IsHovered() end) then return true end
    local inner = safe(function() return button.WBP_PalInvisibleButton end)
    return valid(inner) and safe(function() return inner:IsHovered() end)
end

local function measured(ui)
    if not valid(ui.slate) or #ui.refs < 5 then return end
    local rows = {}
    for _, ref in ipairs(ui.refs) do
        local row = measure(ui.slate, ref, ui.canvas)
        if row then rows[#rows + 1] = row end
    end
    local group = column(rows)
    if group then
        ui.refs = {}
        for i, row in ipairs(group) do ui.refs[i] = row.ref end
    else
        ui.refs = {}
    end
    return group
end

local function bounds(ui)
    if valid(ui.slate) then
        local rect = safe(function()
            local g = ui.canvas:GetCachedGeometry()
            local size = ui.slate:GetLocalSize(g)
            if size.X > 0 and size.Y > 0 then return { w = size.X, h = size.Y } end
        end)
        if rect then return rect end
    end
    if valid(ui.lib) and valid(ui.pc) then
        return safe(function()
            local size = ui.lib:GetViewportSize(ui.pc)
            local dpi = ui.lib:GetViewportScale(ui.pc)
            if dpi > 0 then return { w = size.X / dpi, h = size.Y / dpi } end
        end)
    end
end

-- Palworld 1.0.5: the centred inventory content is 1704 x 890 on a
-- 2000 x 1133 viewport. Some builds expose only this inner panel to Lua.
function layout.find(ui)
    if not valid(ui.canvas) then return end
    local group = measured(ui)
    if group then return group, "equipment" end
    local rect = bounds(ui)
    if not rect then return end
    local w, h = rect.w, rect.h
    if not (w > 0 and w < 20000 and h > 0 and h < 20000) then return end
    local scale, x, y, source
    if math.abs(w / h - 1704 / 890) < 0.06 then
        scale, x, y, source = w / 1704, 1190, 96, "content"
    else
        scale = math.min(w / 2000, h / 1125)
        x, y, source = w / (2 * scale) + 345, h / (2 * scale) - 335, "viewport"
    end
    local rows = {}
    for i = 1, 4 do
        rows[i] = { x = x * scale, y = (y + (i - 1) * 140) * scale, w = 80 * scale }
    end
    return rows, source
end

return layout
