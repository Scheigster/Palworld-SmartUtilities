from test_session import setup_host


def test_import_migrates_legacy_bindings_and_unlocks(lua):
    lua.execute("""
        local settings = require("SmartUtility.settings")
        local user = settings.import({
            debug_unlock_all=true, auto_mount=false, grapple_hold_ms=false,
            tool_keys={axe=false, rod="P"},
            hotkeys={menu={"NUM_ZERO"}, smart={"F","ALT"}, ground_mount={"NUM_ONE"},
                flying_mount={"J","SHIFT"}, water_mount=false, shrink={"NUM_ZERO","CONTROL","ALT"}}
        })
        local cfg = assert(settings.resolve(user))
        assert(cfg.progression=="free" and not cfg.auto_mount and not cfg.grapple_hold_ms)
        assert(cfg.master=="LeftAlt" and cfg.gestures and not cfg.hotkeys.smart)
        assert(cfg.linked.ground_mount=="Five" and not cfg.linked.water_mount)
        assert(cfg.hotkeys.flying_mount[1]=="J" and cfg.hotkeys.flying_mount[2]=="SHIFT")
        assert(not cfg.linked.axe and cfg.linked.rod=="P")
        assert(cfg.hotkeys.shrink[1]=="E" and not cfg.hotkeys.menu and not cfg.hotkeys.tool_report)
        assert(settings.resolve({}).progression=="auto")
    """)


def test_invalid_or_duplicate_bindings_fail_as_a_group(lua):
    lua.execute("""
        local settings = require("SmartUtility.settings")
        local cfg, err = settings.resolve({mode_water_mount="custom",key_water_mount={key="ONE",modifiers={"ALT"}}})
        assert(not cfg and err:find("tool_grapple") and err:find("water_mount"))
        assert(not settings.resolve({master_key="custom",custom_master="ONE"}))
        assert(not settings.resolve({key_shrink={key="E", modifiers={"META"}}}))
        assert(not settings.resolve({key_shrink=false}))
        assert(not settings.resolve({double_tap_ms=-1}))
        cfg = assert(settings.resolve({master_key="custom", custom_master="G", key_tool_rod="H"}))
        assert(cfg.master=="G" and cfg.hints.tool_rod=="G+H" and cfg.hints.shrink=="Ctrl+Shift+E")
    """)


def test_menu_registration_import_live_changes_and_recovery(lua, tmp_path):
    import os
    from pathlib import Path
    import shutil
    import pytest

    source = Path(os.environ.get("DARN_MENU_SCRIPTS",
        "D:/SteamLibrary/steamapps/common/Palworld/Mods/NativeMods/UE4SS/Mods/DarnMenu/Scripts"))
    if not (source / "writers.lua").exists():
        pytest.skip("Optional integration check requires DarnMenu")
    mods = tmp_path / "Mods"
    scripts = mods / "DarnMenu/Scripts"
    scripts.mkdir(parents=True)
    (mods / "shared").mkdir()
    (mods / "SmartUtility").mkdir()
    shutil.copy(source / "writers.lua", scripts)
    lua.globals().root = (mods / "SmartUtility").as_posix()
    lua.globals().source = source.as_posix()
    lua.execute("""
        package.path=source.."/?.lua;"..package.path
        local menu=require("SmartUtility.darn_menu")
        local writers=require("writers")
        local schemas=require("schemas")
        local dir=root.."/../shared/"
        local path=dir.."SmartUtility_user.lua"
        local cfg, poll=menu.open(root, {debug_unlock_all=true,language="fr"},print)
        assert(cfg.progression=="free")
        assert(writers.read(path).progression=="free")
        local list=schemas.loadAll(dir,print)
        assert(#list==1 and list[1].target=="SmartUtility_user")
        local n=0
        for _,section in ipairs(list[1].sections) do
            for _,opt in ipairs(section.options) do
                local val=list[1].defaults[opt.path]
                assert(schemas.coerce(opt,val)~=nil, opt.path)
                if opt.kind=="keychord" then n=n+1 end
            end
        end
        assert(n>=11)
        assert(writers.apply(path,{auto_mount=false, progression="milestones", key_ground_mount="H"}))
        poll()
        assert(not cfg.auto_mount and cfg.progression=="free" and cfg.linked.ground_mount=="Five")
        assert(writers.apply(path,{key_water_mount="H"}))
        local _, conflict=poll()
        assert(conflict and cfg.linked.water_mount=="Six")
        local nextcfg=menu.open(root, {auto_mount=true},print)
        assert(nextcfg.progression=="milestones" and nextcfg.linked.ground_mount=="H")
        assert(nextcfg.linked.water_mount=="Six" and not nextcfg.auto_mount)
    """)
    (scripts / "writers.lua").unlink()
    lua.execute("""
        local cfg=require("SmartUtility.darn_menu").open(root, {},print)
        assert(not cfg.auto_mount and cfg.progression=="milestones")
    """)


def test_toasts_use_channel_and_respect_mute_except_for_evacuation(lua, tmp_path):
    scripts = tmp_path / "DarnToasts/Scripts"
    scripts.mkdir(parents=True)
    (tmp_path / "SmartUtility").mkdir()
    (scripts / "ToastLib.lua").write_text("""
        return {new=function(name,...)
            assert(name=="SmartUtility" and select("#",...)==0)
            return {muted=function() return mute end,notify=function(msg) sent=msg end}
        end}
    """)
    lua.globals().root = (tmp_path / "SmartUtility").as_posix()
    lua.execute("""
        local hud=require("SmartUtility.hud_toast")
        hud.show=function(msg) fallback=msg end
        local notify=hud.connect(root,print)
        notify("Hello",200)
        assert(sent=="Hello" and not fallback)
        mute=true
        notify("Hidden",200)
        assert(sent=="Hello" and not fallback)
        notify("Confirm",200,true)
        assert(fallback:find("Confirm"))
    """)


def test_master_key_gestures_direct_mount_and_confirmation(lua, tmp_path):
    from test_pickaxe import inventory

    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.execute('require("config").master_key="G"; require("config").hotkeys.ground_mount=nil')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        function sample() timers[16]() end
        keys.G=true sample()
        keys.Five=true sample()
        keys={} sample()
        assert(active==5 and not timers[300])
        timers[350]()
        keys.G=true sample() keys={} sample()
        assert(active==-1)
        local trigger=bindings["69:2+4"]
        keys.E=true trigger() sample() trigger()
        assert(not timers[400] and not timers[5000])
        keys={} sample()
        timers[5000]()
        trigger() sample()
        assert(not timers[400])
        pc.bShowMouseCursor=true sample()
        pc.bShowMouseCursor=false trigger() sample()
        assert(not timers[400])
        trigger()
        assert(timers[400] and party:Num()==9)
        timers[400]()
        assert(party:Num()==5 and box:Get(0).pal==wolf)
    """)


def test_custom_master_reaches_resource_prompt_and_diagnostic(lua, tmp_path):
    from test_context_tools import setup_prompt

    lua.execute('require("config").master_key="LEFT_CONTROL"')
    setup_prompt(lua, tmp_path)
    lua.execute("""
        target=tree frames()
        assert(labels.Ctrl and labels["Equip axe"])
        require("SmartUtility.hud_toast").show=function(s) message=s end
        report()
        assert(message:find("Ctrl · Equip axe"))
        press("LeftControl") settle()
        assert(loadout:Get(index).item==axe)
    """)


def test_unbound_actions_give_setup_instructions_and_bound_actions_show_real_keys(lua):
    lua.execute("""
        local i=require("SmartUtility.i18n")
        local msg=i.message("en", {}, "tool_first")
        assert(msg:find("Darn Mod Options") and msg:find("config.lua") and not msg:find("F5"))
        msg=i.message("fr", {tool_prepare="Ctrl+K"}, "tool_prepare_first")
        assert(msg:find("Ctrl+K",1,true) and not msg:find("F6"))
    """)


def test_installed_toastlib_registers_consumer_in_isolated_game_tree(lua, tmp_path):
    import os
    from pathlib import Path
    import shutil
    import pytest

    source = Path(os.environ.get("DARN_TOASTS_SCRIPTS",
        "D:/SteamLibrary/steamapps/common/Palworld/Mods/NativeMods/UE4SS/Mods/DarnToasts/Scripts"))
    if not (source / "ToastLib.lua").exists():
        pytest.skip("Optional integration check requires DarnToasts")
    scripts = tmp_path / "DarnToasts/Scripts"
    scripts.mkdir(parents=True)
    (tmp_path / "SmartUtility").mkdir()
    (tmp_path / "shared").mkdir()
    shutil.copy(source / "ToastLib.lua", scripts)
    lua.globals().root = (tmp_path / "SmartUtility").as_posix()
    lua.execute("""
        function ExecuteWithDelay() end
        function RegisterHook(path,fn) registered=path return 1,2 end
        local hud=require("SmartUtility.hud_toast")
        hud.show=function() fallback=true end
        local send=hud.connect(root,print)
        send("Test",200)
        assert(not fallback and registered)
        local consumers=dofile(root.."/../shared/DarnToasts_consumers.lua")
        assert(consumers.SmartUtility=="channel")
    """)


def test_custom_action_using_master_does_not_also_summon_on_release(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute('require("config").hotkeys.ground_mount={"H","ALT"}')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        keys.LeftAlt=true timers[16]()
        bindings["72:1"]()
        timers[350]()
        keys={} timers[16]()
        assert(active==5 and riding)
    """)


def test_damaged_user_settings_keep_last_valid_progression_without_menu(lua, tmp_path):
    root = tmp_path / "SmartUtility"
    root.mkdir()
    shared = tmp_path / "shared"
    shared.mkdir()
    path = shared / "SmartUtility_user.lua"
    path.write_text("return { broken")
    (shared / "SmartUtility_last.lua").write_text('return { progression="free" }')
    lua.globals().root = root.as_posix()
    lua.execute("""
        local cfg,_,issue=require("SmartUtility.darn_menu").open(root,{},print)
        assert(issue and cfg.progression=="free")
    """)
    assert path.read_text() == "return { broken"


def test_palbox_recovery_alert_survives_a_muted_startup(lua, tmp_path):
    from test_session import setup_palbox

    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        pc.bShowMouseCursor=false
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        timers[900]()
        open_box()
        local panel=next(root.children)
        local warning
        for w in pairs(panel.children) do
            if w.text and w.text:find("Unrecognized slots") then warning=w end
        end
        assert(warning)
        press_role(5,"RightMouseButton")
        timers[400]()
        timers[300]()
        assert(box:Get(0).pal==wolf)
        for w in pairs(next(root.children).children) do
            assert(not w.text or not w.text:find("Unrecognized slots"))
        end
    """)


def test_unbound_and_remapped_tool_keys_do_not_reserve_the_orders_wheel(lua, tmp_path):
    from test_pickaxe import ready

    lua.execute('require("config").tool_keys.rod="P"')
    ready(lua, tmp_path)
    lua.execute("""
        function pc:SetDisablePartnerInstructionsFlag(name,value) guarded=value end
        keys.LeftAlt=true sample()
        assert(not guarded)
    """)


def test_auto_language_is_resolved_on_the_game_thread(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute("""
        local find=StaticFindObject
        function StaticFindObject(path)
            if path:find("KismetInternationalizationLibrary") then
                cultures=(cultures or 0)+1
                return obj({GetCurrentCulture=function() return "fr-FR" end})
            end
            return find(path)
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("assert(not cultures) timers[900]() assert(cultures==1)")
