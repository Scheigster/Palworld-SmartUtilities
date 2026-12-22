import pytest
from test_session import setup_host


def test_import_migrates_legacy_bindings_and_unlocks(lua):
    lua.execute("""
        local settings = require("SmartUtilities.settings")
        local user = settings.import({
            debug_unlock_all=true, auto_mount=false, grapple_hold_ms=false,
            tool_keys={axe=false, rod="P"},
            hotkeys={menu={"NUM_ZERO"}, smart={"F","ALT"}, ground_mount={"NUM_ONE"},
                flying_mount={"J","SHIFT"}, water_mount=false, shrink={"NUM_ZERO","CONTROL","ALT"}}
        })
        local cfg = assert(settings.resolve(user))
        assert(cfg.progression=="free" and not cfg.auto_mount and not cfg.grapple_hold_ms)
        assert(cfg.master=="LeftAlt" and cfg.gestures and not cfg.hotkeys.smart)
        assert(cfg.linked.ground_mount=="One" and not cfg.linked.water_mount)
        assert(cfg.hotkeys.flying_mount[1]=="J" and cfg.hotkeys.flying_mount[2]=="SHIFT")
        assert(not cfg.linked.axe and cfg.linked.rod=="P")
        assert(not cfg.hotkeys.shrink and not cfg.hotkeys.menu and not cfg.hotkeys.tool_report)
        assert(settings.resolve({}).progression=="milestones")
        for _,old in ipairs({"auto","palschema"}) do
            local config={progression=old,auto_mount=false}
            assert(settings.import(config).progression=="milestones")
            local cfg=settings.resolve(config)
            assert(cfg.progression=="milestones" and not cfg.auto_mount)
        end
    """)


def test_invalid_or_duplicate_bindings_fail_as_a_group(lua):
    lua.execute("""
        local settings = require("SmartUtilities.settings")
        local cfg, err = settings.resolve({mode_water_mount="custom",key_water_mount={key="ONE",modifiers={"ALT"}}})
        assert(not cfg and err:find("ground_mount") and err:find("water_mount"))
        assert(not settings.resolve({master_key="custom",custom_master="ONE"}))
        assert(not settings.resolve({key_tool_axe={key="E", modifiers={"META"}}}))
        assert(not settings.resolve({key_tool_axe=false}))
        assert(not settings.resolve({key_tool_axe={key="E", modifiers=false}}))
        assert(not settings.resolve({key_tool_axe={key="E", modifiers={"SHIFT","SHIFT"}}}))
        assert(not settings.resolve({key_tool_axe={key="E", modifiers={[2]="CONTROL"}}}))
        assert(not settings.resolve({key_ground_mount="F9000"}))
        assert(not settings.resolve({double_tap_ms=-1}))
        cfg = assert(settings.resolve({master_key="custom", custom_master="G", mode_tool_rod="master", key_tool_rod="H"}))
        assert(cfg.master=="G" and cfg.hints.tool_rod=="G+H")
    """)


def test_invalid_technical_settings_never_resize_or_start_native_hooks(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        local config=require("config")
        local logs={}
        print=function(s) logs[#logs+1]=s end
        package.loadlib=function() native=true end
        for _,value in ipairs({0,-1,1.5,10000,"5",false}) do
            config.base_party_size=value
            dofile(main)
            assert(not native and FindAllOf("PalGameSetting")[1].OtomoSlotNum==5)
            assert(logs[#logs]:find("base_party_size"))
        end
    """)


def test_broken_bindings_or_optional_menu_cannot_abort_startup(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    writers = tmp_path / "DarnMenu/Scripts"
    (tmp_path / "SmartUtilities").mkdir()
    writers.mkdir(parents=True)
    (writers / "writers.lua").write_text('return {readState=function() error("unavailable") end, write=function() end}')
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        local config=require("config")
        local open=require("SmartUtilities.darn_menu").open
        for _,bad in ipairs({{hotkeys=1}, {tool_keys={axe=2}}, {hotkeys={tool_rod=true}},
            {debug_unlock_all="false"}, {species={MyPal={saddle=1}}}, {toast_duration_frames="300"}}) do
            local cfg,_,issue=open("missing",bad,print)
            assert(issue and cfg.progression=="milestones" and cfg.toast_duration_frames==300)
        end
        local bind=RegisterKeyBind
        function RegisterKeyBind(k,...)
            if k==72 then error("key refused") end
            bind(k,...)
        end
        local root=main:match("^(.*)/Scripts/")
        local cfg=open(root.."/SmartUtilities",config,print)
        assert(cfg.progression=="free")
        dofile(main)
        assert(timers[900] and not bindings["69:2+4"])
    """)


def test_conflicts_ignore_disabled_keys_and_prioritize_internal_duplicates(lua):
    lua.execute("""
        local settings=require("SmartUtilities.settings")
        local schema=require("SmartUtilities.menu_schema")
        local _,_,draft=settings.resolve({master_key="custom",custom_master="ONE",
            key_ground_mount="FIVE",key_water_mount="SIX",key_flying_mount="SEVEN",
            mode_tool_grapple="master",key_tool_grapple="ONE",
            mode_tool_rod="master",key_tool_rod="TWO",mode_tool_pickaxe="master",key_tool_pickaxe="TWO"})
        local warnings,signature=schema.conflicts("en",draft,{One={Jump=true},Three={Attack=true},
            Five={Zoom=true,Interact=true}})
        local _,reordered=schema.conflicts("en",draft,{Five={Interact=true,Zoom=true},One={Jump=true}})
        assert(signature==reordered)
        assert(not warnings.key_tool_axe and not warnings.key_smart)
        assert(warnings.master_key.peer=="key_tool_grapple" and warnings.key_tool_grapple.peer=="master_key")
        assert(warnings.key_tool_rod.peer=="key_tool_pickaxe" and warnings.key_tool_pickaxe.peer=="key_tool_rod")
        assert(table.concat(warnings.key_ground_mount.actions,",")=="Interact,Zoom")
        local count=0
        for _,section in ipairs(schema.build("en",warnings).sections) do
            for _,opt in ipairs(section.options) do
                if opt.note=="Conflict" then count=count+1 end
            end
        end
        assert(count==5)
    """)


def test_menu_explains_secondary_roles_and_custom_keys_in_both_languages(lua):
    lua.execute("""
        local schema=require("SmartUtilities.menu_schema")
        for _,lang in ipairs({"fr","en"}) do
            local fields={}
            local page=schema.build(lang)
            assert(page.tab=="Smart Utilities" and page.target=="SmartUtilities_user")
            for _,section in ipairs(page.sections) do
                for _,opt in ipairs(section.options) do fields[opt.path]=opt end
            end
            for _,key in ipairs({"utility_pals","utility_tools"}) do
                local help=fields[key].help
                assert(help:find(lang=="fr" and "Retire.-avant de désactiver" or "Remove.-before disabling"))
                assert(not help:find(lang=="fr" and "[Cc]lic droit" or "[Rr]ight[ %-]click"))
            end
            assert(page.defaults.progression=="milestones")
            local modes=fields.progression.values
            assert(#modes==2 and modes[1].value=="milestones" and modes[2].value=="free")
            assert(fields.allow_hybrid_mounts.help:find(lang=="fr" and "Terre" or "Ground"))
            assert(fields.custom_master.dependsOn=="master_key" and fields.custom_master.dependsValue=="custom")
            assert(fields.custom_master.help:find(lang=="fr" and "lettre" or "letter"))
            assert(not fields.mode_tool_prepare and not fields.mode_tool_remove)
            local report=fields.mode_tool_report
            assert(report.help:find(lang=="fr" and "ressource visée" or "targeted resource"))
            assert(report.values[1].value=="custom" and report.values[1].label==(lang=="fr" and "Activé" or "On"))
            assert(fields.key_tool_report.help:find("Ctrl"))
            local rod=fields.mode_tool_rod
            assert(rod.values[1].value=="master" and rod.values[2].value=="custom")
            assert(rod.values[2].label==(lang=="fr" and "Personnalisé" or "Custom"))
            assert(rod.help:find(lang=="fr" and "touche principale" or "master key"))
            assert(fields.context_tools.help and fields.gestures.help and fields.mode_smart.help)
        end
    """)


def test_menu_registration_import_live_changes_and_recovery(lua, tmp_path):
    import os
    import shutil
    from pathlib import Path

    import pytest

    source = Path(os.environ.get("DARN_MENU_SCRIPTS",
        "D:/SteamLibrary/steamapps/common/Palworld/Mods/NativeMods/UE4SS/Mods/DarnMenu/Scripts"))
    if not (source / "writers.lua").exists():
        pytest.skip("Optional integration check requires DarnMenu")
    mods = tmp_path / "Mods"
    scripts = mods / "DarnMenu/Scripts"
    scripts.mkdir(parents=True)
    (mods / "shared").mkdir()
    (mods / "SmartUtilities").mkdir()
    shutil.copy(source / "writers.lua", scripts)
    lua.globals().root = (mods / "SmartUtilities").as_posix()
    lua.globals().source = source.as_posix()
    lua.execute("""
        package.path=source.."/?.lua;"..package.path
        local menu=require("SmartUtilities.darn_menu")
        local writers=require("writers")
        local schemas=require("schemas")
        local dir=root.."/../shared/"
        local path=dir.."SmartUtilities_user.lua"
        local cfg, poll, _, refresh=menu.open(root, {debug_unlock_all=true,language="fr"},print)
        assert(cfg.progression=="free")
        assert(writers.read(path).progression=="free")
        local list=schemas.loadAll(dir,print)
        assert(#list==1 and list[1].target=="SmartUtilities_user")
        local n=0
        for _,section in ipairs(list[1].sections) do
            for _,opt in ipairs(section.options) do
                local val=list[1].defaults[opt.path]
                assert(schemas.coerce(opt,val)~=nil, opt.path)
                if opt.kind=="keychord" then n=n+1 end
            end
        end
        assert(n==9)
        assert(writers.apply(path,{utility_pals=false,utility_tools=false,mode_sphere="custom",key_sphere="R"}))
        assert(poll() and cfg.sphere_input=="R" and cfg.utility_pals and cfg.utility_tools)
        assert(writers.apply(path,{smart_spheres=false}))
        assert(poll() and not cfg.sphere_input and not cfg.smart_spheres)
        assert(writers.apply(path,{smart_spheres=true,utility_pals=true,utility_tools=true,mode_sphere="native"}))
        assert(poll() and cfg.smart_spheres and not cfg.sphere_input)
        local function controls()
            local page=schemas.loadAll(dir,print)[1]
            local indexed={}
            for _,section in ipairs(page.sections) do
                for _,opt in ipairs(section.options) do indexed[opt.path]=opt end
            end
            return indexed
        end
        for _,language in ipairs({"zh-Hans","zh-Hant","es-MX","es","fr"}) do
            assert(writers.apply(path,{language=language}))
            local changed,err,lang=poll()
            assert(changed and not err and lang==language)
            local option=controls().language
            assert(schemas.coerce(option,lang)==lang)
            assert(option.label==require("SmartUtilities.i18n").t(lang,"menu_language"))
        end
        refresh({LeftAlt={DirectAttackOrder=true}, Four={PartnerPalInstructions=true}})
        local fields=controls()
        assert(fields.master_key.note=="Conflit" and fields.master_key.help:find("attaque"))
        assert(not fields.key_tool_rod.note)
        assert(not fields.key_tool_axe.note)
        refresh({})
        assert(not controls().master_key.note)
        refresh({One={Jump=true}})
        assert(controls().key_ground_mount.note=="Conflit")
        assert(writers.apply(path,{auto_mount=false, progression="milestones", key_ground_mount="H",
            block_utility_mount_attacks=false, force_utility_peaceful_order=false,
            block_utility_work=false, exclude_utility_bonuses=false}))
        poll()
        assert(cfg.block_utility_work == false)
        assert(not cfg.block_utility_mount_attacks and not cfg.force_utility_peaceful_order and cfg.exclude_utility_bonuses)
        assert(not cfg.auto_mount and cfg.progression=="free" and cfg.linked.ground_mount=="One")
        assert(not controls().key_ground_mount.note)
        assert(writers.apply(path,{key_water_mount="H"}))
        local _, conflict=poll()
        assert(not conflict and cfg.linked.water_mount=="Two")
        fields=controls()
        assert(fields.key_water_mount.note=="Conflit" and fields.key_ground_mount.note=="Conflit")
        assert(fields.key_water_mount.help:find(fields.mode_ground_mount.label,1,true))
        local nextcfg, nextpoll, issue=menu.open(root, {auto_mount=true},print)
        assert(not issue and controls().key_ground_mount.note=="Conflit")
        assert(nextcfg.progression=="milestones" and nextcfg.linked.ground_mount=="H")
        assert(nextcfg.exclude_utility_bonuses==false)
        assert(nextcfg.linked.water_mount=="Two" and not nextcfg.auto_mount)
        assert(writers.apply(path,{key_water_mount="SIX"}))
        assert(nextpoll())
        assert(not controls().key_ground_mount.note)
        assert(writers.apply(path,{double_tap_ms=-1}))
        local _,invalid=nextpoll()
        assert(invalid=="double_tap_ms")

        local legacy=writers.read(path)
        legacy.shortcut_layout,legacy.double_tap_ms=nil,300
        legacy.mode_tool_pickaxe,legacy.key_tool_pickaxe="master","TWO"
        assert(writers.write(path,legacy))
        local migrated=menu.open(root,{},print)
        local saved=writers.read(path)
        assert(migrated.linked.water_mount=="Two" and not migrated.linked.pickaxe)
        assert(saved.key_water_mount=="TWO" and saved.mode_tool_pickaxe=="off")
        assert(writers.apply(path,{key_water_mount="SIX",mode_tool_pickaxe="master",key_tool_pickaxe="TWO"}))
        local custom=menu.open(root,{},print)
        assert(custom.linked.water_mount=="Six" and custom.linked.pickaxe=="Two")
    """)
    (scripts / "writers.lua").unlink()
    lua.execute("""
        local cfg=require("SmartUtilities.darn_menu").open(root, {},print)
        assert(not cfg.auto_mount and cfg.progression=="milestones")
    """)


@pytest.mark.parametrize("debug", [False, True])
def test_gameplay_toasts_require_debug_and_use_prefix(lua, tmp_path, debug):
    from test_pickaxe import inventory, start

    lua.globals().debug_enabled = debug
    lua.execute("""
        require("config").debug=debug_enabled
        messages={}
        require("config").toast_duration_frames=180
        local hud=require("SLib.hud_toast")
        hud.connect=function() error("Unexpected external channel") end
        hud.show=function(text,frames)
            assert(frames==180)
            table.insert(messages,{text=text})
        end
    """)
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        function wolf:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Garm", HP={Value=0}}})
        end
        press("LeftAlt") timers[300]()
        assert(active==-1)
        if debug_enabled then
            assert(messages[#messages].text=="[SmartUtilities] Pal knocked out")
        else
            assert(#messages==0)
        end
    """)


def test_master_key_gestures_direct_mount_without_maintenance_shortcut(lua, tmp_path):
    from test_pickaxe import inventory

    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.execute('require("config").master_key="G"; require("config").hotkeys.ground_mount=nil')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        function sample() timers[16]() end
        keys.G=true sample()
        keys.One=true sample()
        keys={} sample()
        assert(active==5 and not timers[300])
        timers[350]()
        keys.G=true sample() keys={} sample()
        assert(active==-1)
        assert(not bindings["69:2+4"])
    """)


def test_custom_master_reaches_resource_prompt_and_diagnostic(lua, tmp_path):
    from test_context_tools import setup_prompt

    lua.execute('require("config").master_key="LEFT_CONTROL"; require("config").debug=true')
    setup_prompt(lua, tmp_path)
    lua.execute("""
        target=tree frames()
        assert(labels.Ctrl and labels["Equip axe"])
        require("SLib.hud_toast").show=function(s) message=s end
        report()
        assert(message:find("Ctrl · Equip axe"))
        press("LeftControl") settle()
        assert(loadout:Get(index).item==axe)
    """)


def test_unbound_actions_give_setup_instructions_and_bound_actions_show_real_keys(lua):
    lua.execute("""
        local i=require("SmartUtilities.i18n")
        local msg=i.message("en", {}, "tool_layout")
        assert(msg:find("Darn Mod Options → Smart Utilities → Diagnostic") and msg:find("config.lua") and not msg:find("F5"))
        msg=i.message("fr", {tool_report="Ctrl+K"}, "tool_layout")
        assert(msg:find("Ctrl+K",1,true) and not msg:find("F6"))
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
    root = tmp_path / "SmartUtilities"
    root.mkdir()
    shared = tmp_path / "shared"
    shared.mkdir()
    path = shared / "SmartUtilities_user.lua"
    path.write_text("return { broken")
    (shared / "SmartUtilities_last.lua").write_text('return { progression="free" }')
    lua.globals().root = root.as_posix()
    lua.execute("""
        local cfg,_,issue=require("SmartUtilities.darn_menu").open(root,{},print)
        assert(issue and cfg.progression=="free")
    """)
    assert path.read_text() == "return { broken"


@pytest.mark.parametrize("existing_journal", [True, False])
def test_palbox_recovery_alert_requires_unrecognized_slots(lua, tmp_path, existing_journal):
    from test_session import setup_palbox

    setup_palbox(lua, tmp_path)
    if existing_journal:
        (tmp_path / "shared/SmartUtilities_state_store.json").write_text("{}")
    lua.globals().expect_warning = existing_journal
    lua.execute("""
        close_box()
        pc.bShowMouseCursor=false
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        timers[900]()
        open_box()
        local function find_warning(node)
            for w in pairs(node.children or {}) do
                if w.text and w.text:find("Unrecognized slots") then return w end
                local nested = find_warning(w)
                if nested then return nested end
            end
        end
        assert((find_warning(next(root.children)) ~= nil) == expect_warning)
        press_role(5,"RightMouseButton")
        timers[400]()
        timers[300]()
        assert(box:Get(0).pal==wolf)
        assert(not find_warning(next(root.children)))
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


def test_repeated_controller_restarts_keep_native_conflicts_out_of_toasts(lua, tmp_path):
    scripts = setup_host(lua, tmp_path / "SmartUtilities")
    writers = tmp_path / "DarnMenu/Scripts/writers.lua"
    writers.parent.mkdir(parents=True)
    writers.write_text("""
        return {
            readState=function() return {value={"SmartUtilities"}} end,
            write=function(path,page)
                if page.sections then
                    pages=(pages or 0)+1
                    fields={}
                    for _,section in ipairs(page.sections) do
                        for _,opt in ipairs(section.options) do fields[opt.path]=opt end
                    end
                end
                return true
            end
        }
    """)
    lua.execute("""
        local find=FindFirstOf
        mappings={
            DirectAttackOrder={MainKey={KeyName="LeftAlt"}, SecondaryKey={KeyName="LeftAlt"}},
            PartnerPalInstructions={MainKey={KeyName="Apostrophe"}}
        }
        function FindFirstOf(name)
            if name=="PalOptionSubsystem" then
                return obj({GetKeyConfigSettings=function() return {MouseAndKeyboardActionMappings=mappings} end})
            end
            return find(name)
        end
        package.loadlib=function() return function(v) return v end end
        messages={}
        require("SLib.hud_toast").show=function(s) table.insert(messages,s) end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        for i=1,3 do
            timers[900]()
            hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        end
        timers[900]()
        assert(#messages==0,table.concat(messages," / "))
        assert(pages==1 and fields.master_key.note=="Conflict")
        assert(fields.master_key.help:find("Tap") and fields.master_key.help:find("Direct attack order"))
        assert(not fields.key_tool_rod.note)
        pc.bShowMouseCursor=true timers[900]()
        mappings.DirectAttackOrder=nil
        pc.bShowMouseCursor=false timers[900]()
        assert(pages==2 and not fields.master_key.note and not fields.key_tool_rod.note)
        assert(#messages==0)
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


def test_module_switches_and_effective_bindings(lua):
    lua.execute("""
        local settings = require("SmartUtilities.settings")
        local page = require("SmartUtilities.menu_schema").build("en")
        local fields = {}
        for i, section in ipairs(page.sections) do
            if i > 1 then assert(section.collapsed) end
            for _, opt in ipairs(section.options) do fields[opt.path] = opt end
        end
        for i, id in ipairs({"utility_pals","utility_tools","smart_spheres"}) do
            assert(page.sections[1].options[i].path == id and page.defaults[id])
        end
        assert(not fields.key_shrink and fields.key_sphere.live)
        assert(fields.mode_tool_axe.dependsOn=="utility_tools" and fields.progression.dependsOn=="utility_pals")
        local user={utility_pals=false, mode_ground_mount="custom", key_ground_mount="R",
            mode_sphere="custom", key_sphere="R"}
        local cfg=assert(settings.resolve(user))
        assert(not cfg.hotkeys.ground_mount and not cfg.linked.axe and cfg.sphere_input=="R")
        user.utility_pals=true
        assert(not settings.resolve(user))
        user.smart_spheres=false
        assert(settings.resolve(user).hotkeys.ground_mount)
        local empty=assert(settings.resolve({mode_sphere="custom"}))
        assert(not empty.sphere_input)
        local alone=assert(settings.resolve({utility_pals=false,utility_tools=false,
            master_key="custom",custom_master="R",mode_sphere="custom",key_sphere="R"}))
        assert(alone.sphere_input=="R" and not alone.bindings.master_key)
        assert(fields.key_sphere.dependsOn=="smart_spheres")
    """)


def test_import_preserves_explicit_tool_chords_that_use_new_mount_keys(lua):
    lua.execute("""
        local settings=require("SmartUtilities.settings")
        local user=settings.import({tool_keys={pickaxe="Two"},hotkeys={tool_rod={"THREE","ALT"}}})
        local cfg=assert(settings.resolve(user))
        assert(cfg.linked.pickaxe=="Two" and cfg.hotkeys.tool_rod[1]=="THREE")
        assert(cfg.linked.ground_mount=="One" and cfg.linked.water_mount=="Six" and cfg.linked.flying_mount=="Seven")
    """)


def test_old_profile_migrates_once_and_keeps_custom_bindings(lua):
    lua.execute("""
        local settings=require("SmartUtilities.settings")
        local user={
            mode_ground_mount="master", key_ground_mount="FIVE",
            mode_water_mount="master", key_water_mount="SIX",
            mode_flying_mount="off", key_flying_mount="SEVEN",
            mode_tool_grapple="master", key_tool_grapple="ONE",
            mode_tool_pickaxe="master", key_tool_pickaxe="P",
            mode_tool_axe="custom", key_tool_axe={key="TWO",modifiers={"ALT"}},
            mode_tool_rod="master",key_tool_rod="FOUR", other="untouched"
        }
        local cfg=assert(settings.resolve(user))
        assert(cfg.linked.ground_mount=="One" and cfg.linked.water_mount=="Six" and not cfg.linked.flying_mount)
        assert(not cfg.linked.grapple and not cfg.linked.rod and cfg.linked.pickaxe=="P")
        assert(cfg.hotkeys.tool_axe[1]=="TWO" and cfg.hotkeys.tool_axe[2]=="ALT")
        local migrated=settings.migrate(user)
        assert(migrated.other=="untouched" and migrated.key_water_mount=="SIX")
        migrated.mode_tool_rod,migrated.key_tool_rod="master","FOUR"
        migrated.key_ground_mount="FIVE"
        assert(not settings.migrate(migrated))
        local custom=assert(settings.resolve(migrated))
        assert(custom.linked.rod=="Four" and custom.linked.ground_mount=="Five")
    """)
