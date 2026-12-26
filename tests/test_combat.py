from fake_engine import setup_host


def test_independent_protections_on_existing_and_new_profiles(lua):
    lua.execute("""
        local settings = require("SmartUtilities.settings")
        local schema = require("SmartUtilities.menu_schema")
        local defaults = require("config")
        local old = assert(settings.resolve({auto_mount=false}))
        local keys = {"block_utility_mount_attacks", "force_utility_peaceful_order",
                      "block_utility_work", "exclude_utility_bonuses"}
        for _,lang in ipairs({"fr", "en"}) do
            local fields = {}
            for _,section in ipairs(schema.build(lang).sections) do
                for _,opt in ipairs(section.options) do fields[opt.path]=opt end
            end
            for _,key in ipairs(keys) do
                assert(defaults[key] == true and old[key] == true, key)
                assert(fields[key].kind=="bool" and fields[key].help and fields[key].label)
                assert(fields[key].live == (key ~= "exclude_utility_bonuses"))
                local cfg = assert(settings.resolve(settings.import({[key]=false})))
                for _,k in ipairs(keys) do assert(cfg[k] == (k ~= key)) end
            end
        end
    """)


def start_host(lua, tmp_path, *, with_inventory=False):
    scripts = setup_host(lua, tmp_path)
    if with_inventory:
        from tool_host import inventory

        inventory(lua)
    lua.execute("""
        holder=pc.BP_OtomoPalHolderComponent
        order,at_spawn,writes=1,nil,0
        function holder:GetOtomoOrder() return order end
        function holder:RequestSetOtomoOrder(value) order,writes=value,writes+1 end
        wheel_arg={value=0,get=function(s) return s.value end,set=function(s,v) s.value=v end}
        function pc:ActivateCurrentOtomoNearThePlayer() at_spawn,active=order,selected end
        function wolf:TryGetIndividualActor() return holder:TryGetOtomoActorBySlotIndex(5) end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        wheel=hooks["/Script/Pal.PalOtomoHolderComponentBase:RequestSetOtomoOrder"]
    """)


def test_peace_precedes_spawn_and_survives_mount_and_wheel_until_recall(lua, tmp_path):
    start_host(lua, tmp_path)
    lua.execute("""
        bindings[72]()
        assert(at_spawn==2 and active==5 and order==2 and selected==2)
        timers[50]()
        assert(riding)
        pc.Pawn=obj({GetComponentByClass=pc.Pawn.GetComponentByClass})
        timers[900]()
        wheel(obj({}),wheel_arg)
        assert(wheel_arg.value==0)
        wheel(holder,wheel_arg)
        assert(wheel_arg.value==2)
        riding=false
        timers[900]()
        assert(order==2 and writes==1)
        bindings[72]()
        assert(order==0 and active==-1)
    """)


def test_wheel_ignores_replaced_party_even_when_holder_and_mount_match(lua, tmp_path):
    start_host(lua, tmp_path)
    lua.execute("""
        bindings[72]()
        local previous=party
        party=container(9)
        party:Get(5).pal=wolf
        wheel(holder,wheel_arg)
        assert(wheel_arg.value==0)
        party=previous
        before_load_map()
        assert(order==1)
    """)


def test_native_filters_load_before_world_and_only_live_flags_change(lua):
    lua.execute("""
        local calls={}
        package.loadlib=function(path,name)
            assert(path=="mod/Scripts/SmartUtilities/Combat.dll")
            return function(arg) calls[#calls+1]=name return arg end
        end
        local cfg={base_party_size=6,block_utility_mount_attacks=true,force_utility_peaceful_order=true,
                   block_utility_work=true,exclude_utility_bonuses=true}
        local update=assert(require("SmartUtilities.combat").open("mod",cfg))
        assert(table.concat(calls,",")=="su_start,"..string.rep("su_combat_slot,",6)..
            "su_presets,su_bonuses,su_exclude_bonuses,su_attacks,su_orders,su_work,"..
            "su_block_attacks,su_force_peace,su_block_work")
        calls={}
        cfg.exclude_utility_bonuses=false
        update()
        assert(#calls==0)
        cfg.block_utility_mount_attacks=false
        update()
        assert(table.concat(calls,",")=="su_allow_attacks")
        cfg.force_utility_peaceful_order=false
        update()
        assert(table.concat(calls,",")=="su_allow_attacks,su_allow_combat")
        calls={}
        cfg.block_utility_work=false
        update()
        update()
        cfg.block_utility_work=true
        update()
        assert(table.concat(calls,",")=="su_allow_work,su_refresh_work,su_block_work,su_refresh_work")
    """)


def test_failed_native_start_keeps_peaceful_order_and_does_not_arm_filters(lua, tmp_path):
    lua.execute("""
        started=0
        package.loadlib=function(path,name)
            if name=="su_palette" then return nil end
            return function(arg) assert(name=="su_start") started=started+1 end
        end
    """)
    start_host(lua, tmp_path)
    lua.execute("""
        bindings[72]()
        assert(started==1 and order==2 and active==5)
        for path in pairs(hooks) do assert(not path:find("WBP_PalSkill_KeyGuide")) end
    """)


def start_mounted_hud(lua, tmp_path):
    lua.execute("package.loadlib=function() return function(v) return v end end")
    start_host(lua, tmp_path)
    lua.execute("""
        function guide(owner)
            local w=obj({GetOwningPlayer=function() return owner end})
            for _,key in ipairs({"1","2","3","Aim","RideSkill"}) do
                w["WBP_PalSkillEntry_"..key]=obj({RenderOpacity=0.75,
                    SetRenderOpacity=function(s,v) s.RenderOpacity=v end})
            end
            return w
        end
        hud,other=guide(pc),guide(obj({}))
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_PalSkill_KeyGuide_C" then return {other,hud} end
            return find(name)
        end
        function check(expected)
            for i=1,3 do
                assert(hud["WBP_PalSkillEntry_"..i].RenderOpacity==expected,"attack "..i)
                assert(other["WBP_PalSkillEntry_"..i].RenderOpacity==0.75)
            end
            assert(hud.WBP_PalSkillEntry_Aim.RenderOpacity==0.75)
            assert(hud.WBP_PalSkillEntry_RideSkill.RenderOpacity==0.75)
        end
        local mount=holder:TryGetOtomoActorBySlotIndex(5)
        function holder:TryGetOtomoActorBySlotIndex(i) if i==5 or i==duplicate then return mount end end
        active=5
        timers[900]()
        check(0.75)
        player=pc.Pawn
        pc.Pawn,riding=mount,true
    """)


def test_mount_hud_hides_only_local_attack_rows_and_restores_on_switch(lua, tmp_path):
    start_mounted_hud(lua, tmp_path)
    lua.execute("""
        timers[900]()
        check(0)
        duplicate=0
        timers[900]()
        check(0.75)
        duplicate=nil
        timers[900]()
        check(0)
        active=0
        timers[900]()
        check(0.75)
        active=5
        timers[900]()
        check(0)
        pc.Pawn,riding=player,false
        timers[900]()
        check(0.75)
    """)


def test_mount_hud_reacts_to_ride_events_and_map_changes(lua, tmp_path):
    start_mounted_hud(lua, tmp_path)
    lua.execute("""
        local path="/Game/Pal/Blueprint/UI/UserInterface/InGame/PalGauge/WBP_PalSkill_KeyGuide.WBP_PalSkill_KeyGuide_C:"
        hooks[path.."OnRide"](hud)
        check(0)
        hooks[path.."OnGetoff"](other)
        check(0)
        hooks[path.."OnGetoff"](hud)
        check(0.75)
        hooks[path.."OnRide"](hud)
        before_load_map()
        check(0.75)
    """)


def test_mount_hud_restores_detached_guide_without_overwriting_vanilla_changes(lua, tmp_path):
    start_mounted_hud(lua, tmp_path)
    lua.execute("""
        timers[900]()
        check(0)
        hud.WBP_PalSkillEntry_2.RenderOpacity=0.5
        hud.GetOwningPlayer=function() return nil end
        timers[900]()
        assert(hud.WBP_PalSkillEntry_1.RenderOpacity==0.75)
        assert(hud.WBP_PalSkillEntry_2.RenderOpacity==0.5)
        hud=guide(pc)
        timers[900]()
        check(0)
    """)


def test_mount_hud_tracks_live_attack_option_independently_of_peace(lua, tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    settings = shared / "SmartUtilities_user.lua"
    settings.write_text("return {force_utility_peaceful_order=false}")
    start_mounted_hud(lua, tmp_path)
    lua.execute("timers[900]() check(0)")
    settings.write_text("return {block_utility_mount_attacks=false}")
    lua.execute("timers[900]() check(0.75)")
    settings.write_text("return {block_utility_mount_attacks=true}")
    lua.execute("timers[900]() check(0)")


def test_orders_restore_on_failed_summon_and_before_map_load(lua, tmp_path):
    start_host(lua, tmp_path)
    lua.execute("""
        local activate=pc.ActivateCurrentOtomoNearThePlayer
        pc.ActivateCurrentOtomoNearThePlayer=function() error("refused") end
        bindings[72]()
        assert(order==1 and active==-1)
        pc.ActivateCurrentOtomoNearThePlayer=activate
        bindings[72]()
        assert(order==2)
        before_load_map()
        assert(order==1)
    """)


def test_order_guard_handles_live_disable_and_unreadable_or_foreign_slots(lua, tmp_path):
    start_host(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local cfg={base_party_size=5,force_utility_peaceful_order=true}
        local sync=adapter.utility_orders(cfg,print)
        local ctx=adapter.get_context()
        active=0 sync(ctx) assert(order==1)
        active=5 sync(ctx) assert(order==2)
        active=nil sync(ctx) assert(order==2)
        cfg.force_utility_peaceful_order=false sync(ctx) assert(order==1)
        active=5 cfg.force_utility_peaceful_order=true sync(ctx) assert(order==2)
        ctx.world="other"
        active=-1 sync(ctx) assert(order==2)
        active=6 order=1 sync(ctx) assert(order==1)
    """)


def test_diagnostic_reads_player_effects_by_full_granter_id_in_the_saddle(lua, tmp_path):
    start_host(lua, tmp_path)
    lua.execute("""
        local id=wolf:GetIndividualID()
        wolf.GetIndividualID=function() return id end
        local params=obj({GetDefense_withBuff=function() return 213 end,GetShotAttack_withBuff=function() return 122 end})
        local data=obj({GetIndividualParameter=function() return params end})
        local buffs=obj({GetPassiveSkillsByGranterInstanceID=function(_,source)
            assert(source==id)
            return {GetArrayNum=function() return 1 end}
        end})
        local player=obj({GetCharacterParameterComponent=function() return data end,
            GetComponentByClass=function() return buffs end})
        pc.GetDefaultPlayerCharacter=function() return player end
        active,riding=5,true
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local output={}
        local function log(fmt,...) output[#output+1]=fmt:format(...) end
        adapter.report_combat(adapter.get_context(),5,log)
        assert(output[1]:find("defense=213") and output[1]:find("attack=122"))
        assert(output[3]:find("slot=5") and output[3]:find("effects=1"))
        buffs.GetPassiveSkillsByGranterInstanceID=function(_,source)
            return source==id and {"first","second"} or {}
        end
        adapter.report_combat(adapter.get_context(),5,log)
        assert(output[#output-1]:find("effects=0") and output[#output]:find("effects=2"))
        buffs.GetPassiveSkillsByGranterInstanceID=function() error("unknown") end
        adapter.report_combat(adapter.get_context(),5,log)
        assert(output[#output]:find("effects=unknown"))
    """)


def test_delayed_recall_restores_order_after_desummon(lua, tmp_path):
    start_host(lua, tmp_path, with_inventory=True)
    lua.execute("""
        function holder:SetActivateOtomoID_ToALL() end
        bindings[72]()
        timers[50]()
        assert(order==2 and active==5)
        active=-1
        timers[900]()
        assert(party:Num()==9 and order==1)
    """)


def test_palette_survives_failed_combat_start(lua, tmp_path):
    lua.execute("""
        palette_calls=0
        package.loadlib=function(_,name)
            return function(arg)
                if name=="su_palette" then palette_calls=palette_calls+1 return arg end
            end
        end
    """)
    start_host(lua, tmp_path)
    assert lua.globals().palette_calls == 1


def test_missing_attack_and_work_hooks_keep_other_filters_live(lua):
    lua.execute("""
        local calls={}
        package.loadlib=function(_,name)
            if name=="su_attacks" then return nil end
            return function(arg)
                if name=="su_work" or name=="su_presets" then return end
                calls[name]=(calls[name] or 0)+1
                return arg
            end
        end
        local cfg={base_party_size=5,block_utility_mount_attacks=true,force_utility_peaceful_order=true,
                   block_utility_work=true,exclude_utility_bonuses=true}
        local update,missing,attacks=require("SmartUtilities.combat").open("mod",cfg)
        assert(missing:find("presets"))
        assert(update and not attacks and missing:find("attacks") and missing:find("work"))
        assert(calls.su_force_peace and calls.su_exclude_bonuses)
        assert(not calls.su_block_attacks and not calls.su_block_work)
        cfg.block_utility_work=false
        cfg.force_utility_peaceful_order=false
        update()
        assert(calls.su_allow_combat and not calls.su_allow_work and not calls.su_refresh_work)
    """)
