local controls = require("SLib.pal_controls")
local widgets = require("SLib.widgets")
local valid, add, image_for = widgets.valid, widgets.add, controls.image_for
local SKILL_ICON = "/Game/Pal/Texture/UI/InGame/SkillIcon/T_icon_skill_pal_"
-- The native silhouettes have different transparent margins.
local ROLE_ICONS = {
    ground_mount = { id = "017", size = 29, dx = -1, dy = 0 },
    water_mount = { id = "019", size = 32, dx = 0, dy = 0 },
    flying_mount = { id = "018", size = 27, dx = -1, dy = 0 },
    glider = { id = "008", size = 32, dx = 1, dy = 1 },
}

local function role_icon(ui, key, cx, cy, tint)
    local icon = ROLE_ICONS[key]
    if not icon then
        return false
    end
    local image = image_for(ui, SKILL_ICON .. icon.id, tint)
    if not image then
        return false
    end
    local x, y = cx + icon.dx - icon.size / 2, cy + icon.dy - icon.size / 2
    return valid(add(ui.panel, image, x, y, icon.size, icon.size, 3))
end

return setmetatable({ role_icon = role_icon }, { __index = controls })
