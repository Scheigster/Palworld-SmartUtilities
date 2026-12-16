local widgets = require("SLib.widgets")
local native = require("SLib.pal_ui")
local style = require("SLib.style")
local rgb = require("SLib.color").srgb_to_linear
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local status = {}
local red = rgb(232, 10, 32)

function status.gauge(pc)
    local owner = widgets.address(pc)
    if not owner then return end
    for _, gauge in ipairs(safe(function() return FindAllOf("WBP_Ingame_PalHPGauge_C") end) or {}) do
        if valid(gauge) and widgets.address(safe(function() return gauge:GetOwningPlayer() end)) == owner
            and valid(safe(function() return gauge:GetParent() end)) then
            return gauge
        end
    end
end

function status.ring(ui, gauge, x, y, size, dead)
    local source = valid(gauge) and safe(function() return gauge.Image_ActiveCircle_Center end)
    local side = size * 98 / 80
    local offset = (side - size) / 2
    local image = native.image(ui, source, x - offset, y - offset, side, side, 2)
    if valid(image) then
        if dead then pcall(function() image:SetColorAndOpacity(red) end) end
    else
        style.rect(ui, dead and red or rgb(0, 185, 255), x - 3, y - 3, size + 6, size + 6, 2, true)
    end
end

function status.decorate(ui, gauge, portrait, x, y, size, dead)
    status.ring(ui, gauge, x, y, size, dead)
    if dead and valid(portrait) then
        pcall(function() portrait.WBP_PalCommonCharacterIcon:SetColorAndOpacity(rgb(164, 77, 89)) end)
    end
end

function status.bar(ui, source, x, y, width, height, food)
    local bar = widgets.construct(ui.tree, "/Script/UMG.ProgressBar")
    if not valid(bar) then return end
    if valid(source) then pcall(function() bar.WidgetStyle = source.WidgetStyle end) end
    local tint = food and rgb(221, 119, 43) or rgb(65, 191, 89)
    if valid(source) then tint = safe(function() return source.FillColorAndOpacity end) or tint end
    pcall(function() bar:SetFillColorAndOpacity(tint) end)
    if valid(add(ui.panel, bar, x, y, width, height, 3)) then return bar end
end

function status.update(bar, value)
    if not valid(bar) then return end
    pcall(function()
        if value then bar:SetPercent(value) end
        bar:SetVisibility(value and 3 or 1)
    end)
end

return status
