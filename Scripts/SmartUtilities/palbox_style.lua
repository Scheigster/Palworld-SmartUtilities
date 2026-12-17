local widgets = require("SLib.widgets")
local classifier = require("SmartUtilities.pal_classifier")
local rgb = require("SmartUtilities.slot_manager").srgb_to_linear
local valid, safe, add = widgets.valid, widgets.safe, widgets.add
local style = require("SLib.style")
local native = require("SLib.pal_ui")
local label, rect, round = style.label, style.rect, style.round
local SADDLE = "/Game/Others/InventoryItemIcon/Texture/T_itemicon_Essential_SkillUnlock_Saddle"
local LOCK = "/Game/Pal/Texture/UI/Main_Menu/T_icon_PalLock"
local FAVORITES = { LOCK, LOCK .. "_2", LOCK .. "_3" }
local SKILL_ICON = "/Game/Pal/Texture/UI/InGame/SkillIcon/T_icon_skill_pal_"
local PASSIVE = "/Game/Pal/Blueprint/UI/UserInterface/MainMenu/Pal/WBP_MainMenu_Pal_Skill_Passive"
-- The native silhouettes have different transparent margins.
local ROLE_ICONS = {
    ground_mount = { id = "017", size = 29, dx = -1, dy = 0 },
    water_mount = { id = "019", size = 32, dx = 0, dy = 0 },
    flying_mount = { id = "018", size = 27, dx = -1, dy = 0 },
    glider = { id = "008", size = 32, dx = 1, dy = 1 },
}

local function image_for(ui, asset, tint)
    local path = asset .. "." .. asset:match("[^/]+$")
    local texture = safe(function() return StaticFindObject(path) end)
    if not valid(texture) then
        pcall(function() LoadAsset(path) end)
        texture = safe(function() return StaticFindObject(path) end)
    end
    if not valid(texture) then return end
    local image = widgets.construct(ui.tree, "/Script/UMG.Image")
    if not valid(image) then return end
    local ok = pcall(function()
        image:SetBrushFromTexture(texture, false)
        if tint then image:SetColorAndOpacity(tint) end
        image:SetVisibility(3)
    end)
    if ok then return image end
end

local function role_icon(ui, key, cx, cy, tint)
    local icon = ROLE_ICONS[key]
    if not icon then return false end
    local image = image_for(ui, SKILL_ICON .. icon.id, tint)
    if not image then return false end
    local x, y = cx + icon.dx - icon.size / 2, cy + icon.dy - icon.size / 2
    return valid(add(ui.panel, image, x, y, icon.size, icon.size, 3))
end

local function fallback_icon(ui, pal, x, y, size)
    local image = image_for(ui, "/Game/Pal/Texture/PalIcon/Normal/T_" .. classifier.species(pal) .. "_icon_normal")
    if not image then return false end
    round(image, "Brush")
    if not valid(add(ui.panel, image, x, y, size, size, 3)) then return false end
    if pal.expedition then
        local path = "/Game/Pal/Texture/UI/IngameMenu/"
        local ban = image_for(ui, path .. "T_icon_Ban_L", rgb(137, 151, 155, 0.9))
        local cave = image_for(ui, path .. "T_icon_dungeon_S", rgb(255, 164, 64))
        local badge = math.floor(size / 3)
        add(ui.panel, ban, x, y, size, size, 4)
        add(ui.panel, cave, x + size - badge, y + size - badge, badge, badge, 5)
    end
    return true
end

local function portrait(ui, pal, x, y, size, selected, plus)
    local slot = native.character_slot(ui, pal and pal.species_id, x, y, size, pal and pal.expedition, plus)
    if selected or not slot then
        rect(ui, selected and rgb(0, 194, 248) or rgb(40, 50, 56), x, y, size, size, 1, true)
        rect(ui, rgb(24, 34, 40), x + 2, y + 2, size - 4, size - 4, 2, true)
    end
    if slot then return slot end
    if pal then
        if not fallback_icon(ui, pal, x + 3, y + 3, size - 6) then
            label(ui, pal.display_name, x, y + 22, size, 23, 11, rgb(240, 246, 247))
        end
    elseif plus then
        local gray = rgb(84, 99, 104)
        local cx, cy = x + size / 2, y + size / 2
        rect(ui, gray, cx - 8, cy - 1.5, 16, 3, 3)
        rect(ui, gray, cx - 1.5, cy - 8, 3, 16, 3)
    end
end

-- CanvasPanelLineLock uses a dark veil and a centered Line_Lock.
-- On a round portrait the diagonal spans the diameter.
local function locked(ui, x, y, size)
    rect(ui, rgb(5, 19, 25, 0.3), x, y, size, size, 4, true)
    local thickness = 1.5
    local line = widgets.border(ui.tree, rgb(255, 255, 255, 0.3), true)
    if not valid(line) or not pcall(function() line:SetRenderTransformAngle(-45) end) then return false end
    return valid(add(ui.panel, line, x, y + (size - thickness) / 2, size, thickness, 4))
end

local function saddle(ui, x, y, size)
    local badge = image_for(ui, SADDLE, rgb(255, 77, 65))
    if not badge then return end
    rect(ui, rgb(255, 109, 91), x - 1, y - 1, size + 2, size + 2, 4, true)
    if valid(add(ui.panel, badge, x, y, size, size, 4)) then
        rect(ui, rgb(150, 27, 24), x + size - 8, y - 3, 13, 13, 4, true)
        label(ui, "!", x + size - 1, y + 3, 0, 0, 9, rgb(255, 255, 255))
        return badge
    end
end

local function focus_frame(ui, x, y)
    -- FocusedFrame is a filled disc behind the portrait in the native slot.
    local frame = native.image(ui, ui.focus_source, x + 5, y + 2, 78, 78, 2)
    if valid(frame) then
        frame:SetVisibility(1)
        pcall(function() frame:SetRenderOpacity(1) end)
        return frame
    end
end

local function favorite(ui, cell, index, x, y, size)
    -- Species-only portraits have no bound Pal to drive the native favorite badge.
    local asset = FAVORITES[index]
    if asset == cell.favorite_asset then return end
    if valid(cell.lock) then pcall(function() cell.lock:RemoveFromParent() end) end
    cell.lock, cell.favorite_asset = nil, nil
    if not asset then return end
    local lock = image_for(ui, asset, rgb(255, 225, 33))
    if lock and valid(add(ui.panel, lock, x, y, size, size, 4)) then
        cell.lock, cell.favorite_asset = lock, asset
    end
end

local function passive(ui, id, x, y)
    local skill = widgets.blueprint(ui.pc, PASSIVE)
    -- Keep the native rank arrow and name together in a 138 × 21 cell.
    local slot = add(ui.panel, skill, x, y, 184, 28, 4)
    if not valid(slot) then return false end
    local ok = pcall(function()
        skill:SetVisibility(3)
        skill:SetClipping(1)
        skill:SetRenderTransformPivot({ X = 0, Y = 0 })
        skill:SetRenderScale({ X = 0.75, Y = 0.75 })
        skill:SetPassiveSkill(FName(id))
    end)
    if not ok then
        pcall(function() skill:RemoveFromParent() end)
        return false
    end
    local text = safe(function() return skill.Text_SkillName end)
    if valid(text) then
        pcall(function()
            skill:ForceLayoutPrepass()
            -- The native text slot reserves 6 units on the left and 30 for rank arrows.
            local width = math.min(256, text:GetDesiredSize().X + 40)
            if width <= 184 then return end
            local scale = 138 / width
            slot:SetSize({ X = width, Y = 21 / scale })
            skill:SetRenderScale({ X = scale, Y = scale })
        end)
    end
    return true
end

local function hit_area(ui, title, tooltip, x, y, width, height, click)
    local button = widgets.button(ui, title, click)
    if not valid(button) then return end
    -- Keep CommonUI hit testing active without painting a second caption over the portrait.
    pcall(function() button:SetRenderOpacity(0.001) end)
    if tooltip then pcall(function() button:SetToolTipText(FText(tooltip)) end) end
    add(ui.panel, button, x, y, width, height, 5)
    return button
end

return { label = label, rect = rect, portrait = portrait, role_icon = role_icon, hit_area = hit_area, passive = passive,
    locked = locked, saddle = saddle, favorite = favorite, focus_frame = focus_frame }
