local ue = require("SLib.ue4ss_read")
local widgets = require("SLib.widgets")
local hud = {}
local anchors = require("SLib.hud")
local asset = "/Game/Pal/Blueprint/UI/UserInterface/InGame/PlayerGauge/WBP_Ingame_WeaponChangeList"
local entry, cached

function hud.clear()
    local old = entry
    entry, cached = nil, nil
    if not old then return end
    old.claim:release()
    pcall(function()
        if ue.valid(old.row) then old.row:RemoveFromParent() end
        if not ue.valid(old.panel) then return end
        local map = old.panel.WeaponListWidgetMap
        local found = map:Find(old.index)
        if found and ue.address(found:get()) == old.address then map:Remove(old.index) end
    end)
end

local function panel_for(pc, container)
    cached = anchors.weapons(pc, cached, container)
    return cached
end

function hud.attached()
    return entry and ue.valid(entry.row) and ue.valid(entry.panel)
        and ue.safe(function()
            return ue.address(entry.row:GetParent()) == ue.address(entry.panel.VerticalBox_List)
        end)
end

function hud.ready(pc, address)
    return ue.safe(function()
        local panel = panel_for(pc, address)
        if not panel then return end
        return panel:IsVisible() and ue.address(panel.BoundLoadoutConatiner) == address
    end)
end

function hud.show(pc, state)
    local panel = panel_for(pc, state.address)
    if not panel or ue.address(panel.BoundLoadoutConatiner) ~= state.address then return end
    hud.clear()
    cached = panel
    local box = panel.VerticalBox_List
    local row = widgets.blueprint(pc, asset)
    if not ue.valid(box) or not ue.valid(row) then return end
    local index = state.index
    local claim = anchors.claim(panel, "weapons")
    if not claim then return end
    entry = { claim = claim, panel = panel, row = row, address = ue.address(row), index = index }
    local ok = pcall(function()
        box:AddChild(row)
        row:SetWeaponSlot(state.container:Get(index))
        panel.WeaponListWidgetMap:Add(index, row)
        panel:SelectWeapon(state.selector.spawnedWeaponsArray[index + 1])
    end)
    if ok and hud.attached() then return true end
    hud.clear()
end

return hud
