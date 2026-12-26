from conftest import require_mod
from fake_engine import setup_host
from test_session import setup_palbox


def test_sprint_advantage_selects_water_without_displacing_flight(lua):
    classify = require_mod(lua, "SmartUtilities.pal_classifier")
    cfg = lua.table(allow_hybrid_mounts=False)

    def roles(movement, sprint, swim):
        profile = classify.mount(movement, sprint, swim, False)
        pal = lua.table(species_id="NewVariant", profile=profile)
        return {key for key in ("ground_mount", "water_mount", "flying_mount") if classify.accepts(pal, key, cfg)}

    assert roles("GroundOnly", 800, 1350) == {"water_mount"}
    assert roles("GroundOnly", 800, 800) == {"ground_mount"}
    assert roles("Swim", 800, 700) == {"water_mount"}
    assert roles("FlyAndLanding", 800, 1440) == {"flying_mount"}
    cfg.allow_hybrid_mounts = True
    assert roles("GroundOnly", 800, 1350) == {"water_mount", "ground_mount"}
    assert roles("FlyAndLanding", 800, 1440) == {"flying_mount", "ground_mount", "water_mount"}
    assert roles("Fly", 800, 1440) == {"flying_mount", "water_mount"}
    assert roles("SwimGroundDamage", 800, 1440) == {"water_mount"}
    assert roles("GroundOnly", 0, 1000) == {"ground_mount"}
    assert roles("Unknown", 800, 1440) == set()


def test_water_element_adds_a_secondary_role_only_to_rideable_pals(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local c=require("SmartUtilities.pal_classifier")
        local cfg={allow_hybrid_mounts=true}
        box=container(4)
        local function add(i,mode,e1,e2,dash)
            local id="Variant"..i
            native_modes[id]=mode
            native_stats[id]={RideSprintSpeed=1000,SwimDashSpeed=dash,ElementType1=e1,ElementType2=e2}
            box:Get(i).pal=pal(100+i,id)
        end
        add(0,0,4,3,1000)
        add(1,1,3,0,850)
        add(2,0,6,9,1000)
        add(3,nil,3,0,1400)
        local rows=a.snapshot(a.get_context(),true,"water_mount").box
        assert(c.accepts(rows[1],"water_mount",cfg) and c.accepts(rows[2],"water_mount",cfg))
        assert(not c.accepts(rows[3],"water_mount",cfg) and not c.accepts(rows[4],"water_mount",cfg))
        cfg.allow_hybrid_mounts=false
        assert(c.accepts(rows[1],"ground_mount",cfg) and c.accepts(rows[2],"flying_mount",cfg))
        assert(not c.accepts(rows[1],"water_mount",cfg) and not c.accepts(rows[2],"water_mount",cfg))
    """)


def test_box_and_summon_use_exact_native_row_without_actor(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a = require("SmartUtilities.ue4ss_adapter")
        local view = require("SmartUtilities.view_model")
        local m = require("SmartUtilities.slot_manager")
        local cfg={base_party_size=5,progression="free",require_saddle=true}
        local ctx=a.get_context()
        local id="BOSS_GhostAnglerFish_Fire"
        native_modes[id], native_gear[id] = 0, "VariantGear"
        native_stats[id]={RideSprintSpeed=800, SwimDashSpeed=1350}
        local fish=pal(9,id)
        function fish:TryGetIndividualActor() return nil end
        box:Get(0).pal=fish
        box:Get(1).pal=pal(10,id)
        local state=a.snapshot(ctx,true,"water_mount")
        state.owned={SkillUnlock_GhostAnglerfish_Fire=true}
        local choices=view.choices(cfg,state,"water_mount")
        assert(#choices==2 and choices[1].missing_saddle=="VariantGear")
        assert(not choices[1].blocked and not m.validate("water_mount",choices[1].pal,cfg,state,false))
        assert(m.validate("water_mount",choices[1].pal,cfg,state,true)=="saddle")
        local restored=m.restore(cfg,state,{water_mount=choices[1].pal.stable_id})
        assert(#restored==1 and restored[1].party==6 and restored[1].incoming==choices[1].pal.stable_id)
        cfg.require_saddle=false
        local optional=view.choices(cfg,state,"water_mount")[1]
        assert(optional.missing_saddle=="VariantGear" and not optional.blocked)
        cfg.require_saddle=true
        state.party={choices[1].pal}
        assert(#view.choices(cfg,state,"water_mount")==1)
        state.party={}
        state.owned={variantgear=true}
        choices=view.choices(cfg,state,"water_mount")
        assert(#choices==2 and not choices[1].missing_saddle)
        assert(movement_reads==1)
        party:Get(6).pal=fish
        local current,target=a.mount_state(ctx,"water_mount",cfg)
        current.owned=state.owned
        assert(not m.validate("water_mount",target,cfg,current,true))
        assert(movement_reads==1)
    """)


def test_warming_skips_vitals_but_picker_rereads_replacements_with_either_slib(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local pals=require("SLib.pals")
        local view=require("SmartUtilities.view_model")
        local cfg={base_party_size=5,progression="free",require_saddle=true}
        local species="BOSS_IceHorse_Dark"
        native_gear[species]="DarkGear"
        for _,legacy in ipairs({false,true}) do
            if legacy then pals.inspect_species=nil end
            local reads,hp,expeditions=0,0,0
            box=container(200)
            for i=0,199 do
                local handle=pal(100+i,species)
                box:Get(i).pal=handle
                function handle:TryGetIndividualParameter()
                    reads=reads+1
                    return obj({SaveParameter={CharacterID=species},
                        GetHP=function() hp=hp+1 return 1 end,
                        IsAssignedToExpedition=function() expeditions=expeditions+1 return false end})
                end
            end
            local ctx=a.get_context()
            local start=movement_reads
            os.clock=function() return reads>0 and 0.002 or 0 end
            assert(not a.warm_profiles(ctx) and reads==2)
            assert(not a.warm_profiles(ctx) and reads==66)
            assert(not a.warm_profiles(ctx) and not a.warm_profiles(ctx) and a.warm_profiles(ctx))
            assert(reads==201 and movement_reads==start+1)
            assert(hp==(legacy and 200 or 0) and expeditions==hp)
            box:Get(0).pal=pal(500,"Alpaca")
            local state=a.snapshot(ctx,true,"flying_mount")
            assert(state.box[1].species_id=="Alpaca" and hp==(legacy and 399 or 199))
            local choices=view.choices(cfg,state,"flying_mount")
            assert(#choices==199 and choices[1].missing_saddle=="DarkGear")
        end
    """)


def test_warming_is_bounded_and_does_not_keep_stale_box_handles(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        box=container(200)
        box:Get(0).pal=pal(1,"Garm")
        box:Get(198).pal=pal(2,"Alpaca")
        ctx=a.get_context()
        assert(not a.warm_profiles(ctx))
        assert(movement_reads==1)
        box:Get(198).pal=pal(3,"BOSS_Eagle")
        for i=1,10 do if a.warm_profiles(a.get_context()) then break end end
        assert(a.warm_profiles(ctx) and movement_reads==1)
        local state=a.snapshot(ctx,true,"glider")
        assert(state.box[2].profile.primary=="glider")
        assert(movement_reads==1)
        local fresh=a.get_context()
        fresh.world="different"
        native_modes.Garm=1
        assert(a.snapshot(fresh,true,"flying_mount").box[1].profile.primary=="flying_mount")
        assert(movement_reads==2)
    """)


def test_native_restrictions_and_failures_are_distinct(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local c=require("SmartUtilities.pal_classifier")
        local ctx=a.get_context()
        local cfg={require_saddle=true}
        local id="BOSS_NewPal_otomo"
        box:Get(0).pal=pal(10,id)
        native_modes[id]=1
        native_gear[id]=false
        local function read() return a.snapshot(ctx,true,"flying_mount").box[1] end
        local find=StaticFindObject
        function StaticFindObject(path)
            if path:find("PalUIItemUseHandler") then return nil end
            return find(path)
        end
        assert(not c.accepts(read(),"flying_mount",cfg))
        StaticFindObject=find
        local p=read()
        assert(c.accepts(p,"flying_mount",cfg) and c.saddle(p,cfg)==nil)
        cfg.species={NewPal={primary="ground_mount"},NewPal_otomo={primary="water_mount",saddle="Special"}}
        assert(c.accepts(p,"water_mount",cfg) and c.saddle(p,cfg)=="Special")
        cfg.species.NewPal_otomo.saddle=false
        assert(c.saddle(p,cfg)==nil)
        box:Get(1).pal=pal(11,"NotRideable")
        native_stats.NotRideable={SwimDashSpeed=5000,RideSprintSpeed=10}
        assert(not c.accepts(a.snapshot(ctx,true,"water_mount").box[2],"water_mount",cfg))
    """)


def test_picker_waits_for_cold_profiles_and_cancels_on_close(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local a = require("SmartUtilities.ue4ss_adapter")
        local ready = false
        function a.warm_profiles() return ready end
        press_role(5)
        assert(not window)
        timers[16]()
        assert(not window)
        close_box()
        ready = true
        open_box()
        assert(not window)
        ready = false
        press_role(5)
        assert(not window)
        ready = true
        timers[16]()
        assert(window and buttons.Alpaca)
    """)


def test_override_matches_fname_case_and_keeps_native_gear(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local c=require("SmartUtilities.pal_classifier")
        local config=require("config")
        config.species={GhostAnglerfish={primary="ground_mount"},GhostAnglerfish_Fire={primary="water_mount"}}
        local cfg=require("SmartUtilities.darn_menu").open(test_root,config,print)
        local pal={species_id="BOSS_GhostAnglerFish_Fire",profile=c.mount("GroundOnly",100,80,"Special")}
        assert(c.accepts(pal,"water_mount",cfg))
        assert(c.saddle(pal,cfg)=="Special")
    """)
