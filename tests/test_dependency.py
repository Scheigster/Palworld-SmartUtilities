import pytest
from conftest import SCRIPTS_DIR, require_mod


@pytest.mark.parametrize(
    ("version", "reason"),
    [
        ("true", "invalid"),
        ("{major=1,minor='12'}", "invalid"),
        ("{major=1,minor=11}", "outdated"),
        ("{major=2,minor=0}", "incompatible"),
    ],
)
def test_bad_version_stops_before_gameplay_and_schedules_warning(lua, version, reason):
    lua.execute(f"""
        package.loaded["SLib.version"] = {version}
        local log
        function print(msg) assert(not log) log = msg end
        function ExecuteInGameThreadWithDelay(_, fn) pending = fn end
        dofile("{SCRIPTS_DIR.as_posix()}/main.lua")
        assert(not package.loaded["SmartUtilities.slot_manager"])
        assert(log:find("{reason}") and log:find("SLib 1.12", 1, true))
        assert(pending)
    """)


@pytest.mark.parametrize("module", ["version", "inventory_view", "sphere_stock"])
def test_missing_library_or_module_never_starts_gameplay(lua, module):
    lua.execute(f"""
        package.path = "{SCRIPTS_DIR.as_posix()}/?.lua;" .. package.path
        package.preload["SLib.{module}"] = function() error("module unavailable") end
        function ExecuteInGameThreadWithDelay(_, fn) pending = fn end
        dofile("{SCRIPTS_DIR.as_posix()}/main.lua")
        assert(pending and not package.loaded["SmartUtilities.slot_manager"])
    """)


@pytest.mark.parametrize(
    ("folder", "left", "right"),
    [
        ("SmartUtilities", "Nexus Mods", "Close"),
        ("PalworldSmartUtilities", "Steam Workshop", "Close"),
        ("Custom", "Nexus Mods", "Steam Workshop"),
    ],
)
def test_download_choices_follow_installed_package(lua, tmp_path, folder, left, right):
    dialog = require_mod(lua, "SmartUtilities.dependency_dialog")
    assert dialog.choices(str(tmp_path / folder), "Close") == (left, right)


def test_manual_install_with_managed_slib_offers_both_sources(lua, tmp_path):
    root = tmp_path / "NativeMods/UE4SS/Mods/SmartUtilities"
    root.mkdir(parents=True)
    manifest = tmp_path / "ManagedMods/SLib/InstallManifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"WorkshopId": 3859254147}')
    dialog = require_mod(lua, "SmartUtilities.dependency_dialog")
    assert dialog.choices(str(root), "Close") == ("Nexus Mods", "Steam Workshop")


@pytest.mark.parametrize(
    ("action", "culture", "close"),
    [
        ("download", "fr", "Fermer"),
        ("cancel", "zh-TW", "關閉"),
        ("native", "en", "Dismiss"),
        ("changed_menu", "zh-Hans", "关闭"),
        ("mixed", "fr", "Fermer"),
    ],
)
def test_warning_waits_for_title_and_only_opens_link_after_own_click(lua, action, culture, close):
    lua.globals().action = action
    lua.globals().culture = culture
    lua.globals().close = close
    lua.execute("""
        package.preload["SLib.i18n"] = function() error("SLib absent") end
        local pending, hooks, opened = {}, {}
        function ExecuteInGameThreadWithDelay(_, fn) table.insert(pending, fn) end
        local function tick() table.remove(pending, 1)() end
        local function object(t)
            t = t or {}
            function t:IsValid() return true end
            function t:GetAddress() return self end
            function t:IsVisible() return true end
            function t:GetIsEnabled() return true end
            return t
        end
        local pc = object()
        local title = object({WBP_Title_MenuButton_StartLocalGame=object(),
                              GetOwningPlayer=function() return pc end})
        local widgets = {WBP_TitleMenu_C={title}, WBP_LoadingScreen_C={object()}}
        function FindAllOf(name) return widgets[name] end
        function FText(text) return text end
        local labels = {}
        local popup = object({
            OverrideLeftButtonText=function(_, text) labels.left=text end,
            OverrideRightButtonText=function(_, text) labels.right=text end,
        })
        local param = object({SetParameters=function(_, text) labels.text=text end})
        local dialog = object({Parameter=param, WBP_CommonPopupWindow=popup})
        function StaticConstructObject(class, hud, ...)
            assert(class:IsValid() and hud:IsValid() and select("#", ...) == 0)
            return param
        end
        local lib = object({
            GetHUDService=function() return object() end,
            GetCurrentCulture=function() return {ToString=function() return culture end} end,
            DialogWithParameter=function() widgets.WBP_PalDialog_C={dialog} end,
            LaunchURL=function(_, url) opened=url end,
        })
        function StaticFindObject(path)
            if (action == "native" or action == "mixed") and path:find("DT_UI_Common_Text_Common") then
                return object({FindRow=function(_, id)
                    if id == "INPUT_ACTION_Close" then return {TextData={ToString=function() return "Dismiss" end}} end
                    if id == "COMMON_BACK" then return {TextData={ToString=function() return "Revenir" end}} end
                end})
            end
            return lib
        end
        function RegisterHook(name, fn)
            hooks[name:match("OnClicked(%a+)Button")] = fn
            return 1, 2
        end
        function UnregisterHook(name) hooks[name:match("OnClicked(%a+)Button")] = nil end
        local root = action=="mixed" and "Custom" or "SmartUtilities"
        require("SmartUtilities.dependency_dialog").show(root, "outdated", "1.11", "1.12")
        assert(not labels.text)
        widgets.WBP_LoadingScreen_C=nil
        tick()
        assert(labels.text:find("1.11",1,true) and labels.left=="Nexus Mods")
        if action=="mixed" then
            assert(labels.right=="Steam Workshop" and labels.text:find("Utilise Revenir"))
        else
            assert(labels.right==close)
        end
        hooks.Left({get=function() return object() end})
        assert(not opened)
        if action~="cancel" then
            local click=action=="mixed" and hooks.Right or hooks.Left
            click({get=function() return dialog end})
        end
        if action=="changed_menu" then widgets.WBP_TitleMenu_C=nil end
        assert(not opened)
        widgets.WBP_PalDialog_C=nil
        while #pending>0 do tick() end
        assert(not next(hooks))
        if action=="download" or action=="native" then
            assert(opened:find("nexusmods.com/palworld/mods/6281",1,true))
        elseif action=="mixed" then
            assert(opened=="https://steamcommunity.com/sharedfiles/filedetails/?id=3859254147")
        else
            assert(not opened)
        end
    """)
