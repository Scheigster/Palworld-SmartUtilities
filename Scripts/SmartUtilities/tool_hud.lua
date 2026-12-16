local ue = require("SLib.ue4ss_read")
local widgets = require("SLib.widgets")
local hud = {}
local asset = "/Game/Pal/Blueprint/UI/UserInterface/InGame/PlayerGauge/WBP_Ingame_WeaponChangeList"
local entry, cached

function hud.clear()
    local old = entry
    entry, cached = nil, nil
    if not old then return end
    pcall(function()
        if ue.valid(old.row) then old.row:RemoveFromParent() end
        if not ue.valid(old.panel) then return end
        local map = old.panel.WeaponListWidgetMap
        local found = map:Find(old.index)
        if found and ue.address(found:get()) == old.address then map:Remove(old.index) end
    end)
end

local function panel_for(pc)
    if ue.valid(cached) and ue.address(cached:GetOwningPlayer()) == ue.address(pc)
        and ue.valid(cached:GetParent()) then return cached end
    for _, panel in ipairs(FindAllOf("WBP_Ingame_WeaponChange_C") or {}) do
        if ue.address(panel:GetOwningPlayer()) == ue.address(pc) and ue.valid(panel:GetParent()) then
            cached = panel
            return panel
        end
    end
end

function hud.attached()
    return entry and ue.valid(entry.row) and ue.valid(entry.panel)
        and ue.safe(function()
            return ue.address(entry.row:GetParent()) == ue.address(entry.panel.VerticalBox_List)
        end)
end

function hud.ready(pc, address)
    return ue.safe(function()
        local panel = panel_for(pc)
        if not panel then return end
        return panel:IsVisible() and ue.address(panel.BoundLoadoutConatiner) == address
    end)
end

function hud.show(pc, state)
    local panel = panel_for(pc)
    if not panel or ue.address(panel.BoundLoadoutConatiner) ~= state.address then return end
    hud.clear()
    cached = panel
    local box = panel.VerticalBox_List
    local row = widgets.blueprint(pc, asset)
    if not ue.valid(box) or not ue.valid(row) then return end
    local index = state.index
    entry = { panel = panel, row = row, address = ue.address(row), index = index }
    box:AddChild(row)
    row:SetWeaponSlot(state.container:Get(index))
    panel.WeaponListWidgetMap:Add(index, row)
    panel:SelectWeapon(state.selector.spawnedWeaponsArray[index + 1])
    return hud.attached()
end

return hud
