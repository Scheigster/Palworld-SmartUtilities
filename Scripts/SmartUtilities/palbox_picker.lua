local adapter = require("SmartUtilities.ue4ss_adapter")
local view = require("SmartUtilities.view_model")
local style = require("SmartUtilities.palbox_style")
local t = require("SmartUtilities.i18n").t

return require("SLib.pal_picker").new({
    text = t,
    search = view.search,
    sort = view.sort_choices,
    get_context = adapter.get_context,
    box_preview = adapter.box_preview,
    party_preview = adapter.party_preview,
    origin = function(cell, pick)
        return cell.row.role.key == pick.role.key
    end,
    icon = function(panel, pick, ...)
        return style.role_icon(panel, pick.role.key, ...)
    end,
    badge = function(panel, row, x, y, size)
        if row.missing_saddle then
            local badge = math.floor(size / 2)
            -- The expedition marker already occupies the lower right corner.
            style.crossed_saddle(panel, x + size - badge, row.pal.expedition and y or y + size - badge, badge)
        end
    end,
    action = function(ui, pick, row)
        if row.blocked then
            return t(ui.lang, row.blocked)
        end
        local hint = row.missing_saddle and t(ui.lang, "saddle") or nil
        return hint, function()
            ui.submit("assign", pick, row.pal)
        end
    end,
    columns = function(pick)
        local key = pick.role.key
        local speed = key == "water_mount" and "box_swim" or key == "glider" and "box_glide" or "box_speed"
        return {
            { key = "speed", label = speed },
            { key = "reserve", label = key == "glider" and "box_rank" or "box_stamina" },
        }
    end,
})
