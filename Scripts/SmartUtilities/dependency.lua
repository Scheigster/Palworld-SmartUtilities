local dependency = {}
local minimum = 12

local function check()
    local ok, version = pcall(require, "SLib.version")
    if not ok then
        local found = package.searchpath("SLib.version", package.path)
        return found and "invalid" or "missing", nil, found and version or nil
    end
    if
        type(version) ~= "table"
        or math.type(version.major) ~= "integer"
        or math.type(version.minor) ~= "integer"
        or version.major < 0
        or version.minor < 0
    then
        return "invalid"
    end
    local installed = version.major .. "." .. version.minor
    if version.major ~= 1 then
        return "incompatible", installed
    end
    if version.minor < minimum then
        return "outdated", installed
    end
    -- Include lazy imports before any gameplay hook or journal is opened.
    for _, name in ipairs({
        "color",
        "context",
        "darn_menu",
        "gestures",
        "hud",
        "hud_toast",
        "i18n",
        "input",
        "inventory",
        "inventory_view",
        "item_transfer",
        "journal",
        "pal_controls",
        "pal_picker",
        "pal_status",
        "pal_ui",
        "pals",
        "session",
        "shortcuts",
        "sphere_stock",
        "spheres",
        "targets",
        "ue4ss_read",
        "widgets",
    }) do
        local loaded, module = pcall(require, "SLib." .. name)
        if not loaded or type(module) ~= "table" then
            return "incomplete", installed, name .. ": " .. tostring(module)
        end
    end
end

function dependency.ready(root)
    local ok, reason, installed, detail = pcall(check)
    if not ok then
        reason, detail = "invalid", reason
    end
    if not reason then
        return true
    end
    local required = "1." .. minimum
    print(
        ("[SmartUtilities] Disabled: SLib %s or later (1.x) required, %s (%s). %s\n"):format(
            required,
            reason,
            installed or "unknown",
            detail or ""
        )
    )
    if ExecuteInGameThreadWithDelay then
        ExecuteInGameThreadWithDelay(250, function()
            local loaded, dialog = pcall(require, "SmartUtilities.dependency_dialog")
            if loaded then
                dialog.show(root, reason, installed, required)
            else
                print("[SmartUtilities] Cannot load SLib warning: " .. tostring(dialog) .. "\n")
            end
        end)
    end
    return false
end

return dependency
