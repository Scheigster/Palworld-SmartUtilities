local locale = require("SmartUtilities.locale")
local game_text = require("SmartUtilities.game_text")
local native_dialog = require("SmartUtilities.native_dialog")
local dialog = {}
local nexus, steam = "Nexus Mods", "Steam Workshop"
local urls = {
    [nexus] = "https://www.nexusmods.com/palworld/mods/6281?tab=files",
    [steam] = "https://steamcommunity.com/sharedfiles/filedetails/?id=3859254147",
}

function dialog.choices(root, close)
    local folder = root:match("[^/\\]+$"):lower()
    if folder == "palworldsmartutilities" then
        return steam, close
    end
    if folder == "smartutilities" then
        local path = root .. "/../../../../ManagedMods/SLib/InstallManifest.json"
        local file = io.open(path, "r")
        if not file then
            return nexus, close
        end
        local manifest = file:read("a")
        file:close()
        if manifest and manifest:match('"WorkshopId"%s*:%s*3859254147%f[%D]') then
            return nexus, steam
        end
        return nexus, close
    end
    return nexus, steam
end

local function valid(obj)
    return obj and obj:IsValid()
end

local function visible(class)
    for _, widget in ipairs(FindAllOf(class) or {}) do
        ---@cast widget SU.Widget
        if valid(widget) and widget:IsVisible() then
            return widget
        end
    end
end

local function title_menu()
    if visible("WBP_LoadingScreen_C") or visible("WBP_LoadingScreen_Transition_C") then
        return
    end
    local menu = visible("WBP_TitleMenu_C")
    if not menu then
        return
    end
    ---@cast menu SU.TitleMenu
    local button, pc = menu.WBP_Title_MenuButton_StartLocalGame, menu:GetOwningPlayer()
    if valid(button) and button:IsVisible() and button:GetIsEnabled() and valid(pc) then
        return menu, pc
    end
end

local function guarded(fn)
    return function(...)
        local ok, err = pcall(fn, ...)
        if not ok then
            print("[SmartUtilities] SLib warning failed: " .. tostring(err) .. "\n")
        end
    end
end

local click = "/Game/Pal/Blueprint/UI/Dialog/WBP_PalDialog.WBP_PalDialog_C:"
    .. "BndEvt__WBP_PalDialog_WBP_CommonPopupWindow_K2Node_ComponentBoundEvent_%s__DelegateSignature"

local function listen(menu, pc, widget, param, left, right)
    local title_id, player_id = menu:GetAddress(), pc:GetAddress()
    local widget_id, param_id = widget:GetAddress(), param:GetAddress()
    local hooks, finished = {}, false
    local function cleanup()
        finished = true
        for path, ids in pairs(hooks) do
            pcall(UnregisterHook, path, ids[1], ids[2])
        end
        hooks = {}
    end
    local function matches(current)
        return valid(current)
            and current:GetAddress() == widget_id
            and valid(current.Parameter)
            and current.Parameter:GetAddress() == param_id
    end
    local function bind(event, url)
        if not url then
            return
        end
        local path = click:format(event)
        hooks[path] = {
            RegisterHook(
                path,
                guarded(function(context)
                    if finished or not matches(context:get()) then
                        return
                    end
                    finished = true
                    ExecuteInGameThreadWithDelay(
                        1,
                        guarded(function()
                            cleanup()
                            local title, owner = title_menu()
                            if not title or title:GetAddress() ~= title_id or owner:GetAddress() ~= player_id then
                                return
                            end
                            local system = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
                            ---@cast system SU.System
                            if valid(system) then
                                system:LaunchURL(url)
                                print("[SmartUtilities] Requested SLib download page: " .. url .. "\n")
                            end
                        end)
                    )
                end)
            ),
        }
    end
    local check
    check = guarded(function()
        if finished then
            return
        end
        if not matches(visible("WBP_PalDialog_C")) then
            return cleanup()
        end
        ExecuteInGameThreadWithDelay(500, check)
    end)
    ExecuteInGameThreadWithDelay(500, check)
    bind("2_OnClickedLeftButton", urls[left])
    bind("3_OnClickedRightButton", urls[right])
end

function dialog.show(root, reason, installed, required)
    local attempts = 0
    local show
    show = guarded(function()
        local menu, pc = title_menu()
        if not menu or visible("WBP_PalDialog_C") then
            attempts = attempts + 1
            if attempts < 480 then
                ExecuteInGameThreadWithDelay(250, show)
            end
            return
        end
        local culture = StaticFindObject("/Script/Engine.Default__KismetInternationalizationLibrary")
        ---@cast culture SU.Internationalization
        local strings = locale.load(valid(culture) and culture:GetCurrentCulture():ToString() or "en")
        local text = strings.dependency
        local left, right = dialog.choices(root, game_text.dialog_label("close") or strings.close)
        local action = reason == "missing" and text.install or reason == "outdated" and text.update or text.repair
        local body = text.body:format(text[reason]:format(installed), action, required)
        if right == steam then
            body = body .. "\n" .. text.back:format(game_text.dialog_label("back") or strings.back)
        end
        local param = native_dialog(pc, body)
        if not param then
            return
        end
        local widget = visible("WBP_PalDialog_C")
        ---@cast widget SU.Dialog
        if not widget or not valid(widget.Parameter) or widget.Parameter:GetAddress() ~= param:GetAddress() then
            return
        end
        local popup = widget.WBP_CommonPopupWindow
        if not valid(popup) then
            return
        end
        popup:OverrideLeftButtonText(FText(left))
        popup:OverrideRightButtonText(FText(right))
        listen(menu, pc, widget, param, left, right)
    end)
    show()
end

return dialog
