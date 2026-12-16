from test_session import setup_host, setup_palbox


def test_vitals_use_buffed_hp_and_keep_missing_readings_unknown(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local param=obj({})
        function wolf:TryGetIndividualParameter() return param end
        local pal={handle=wolf}
        function param:GetHP() return {Value=1500000} end
        function param:GetMaxHP_withBuff() return {Value=6000000} end
        function param:GetMaxHP() return 5000 end
        function param:GetFullStomach() return 300 end
        function param:GetMaxFullStomach() return 400 end
        local v=adapter.vitals(pal)
        assert(v.hp==0.25 and v.food==0.75)
        function param:GetHP() error("unavailable") end
        function param:GetMaxFullStomach() return 0 end
        v=adapter.vitals(pal)
        assert(v.hp==nil and v.food==nil)
        pal.dead=true
        assert(adapter.vitals(pal).hp==0)
    """)


def test_palbox_shows_knockout_and_updates_food_without_replacing_the_button(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local food=100
        local param=obj({SaveParameter={CharacterID="Garm",HP={Value=0}}})
        function param:GetFullStomach() return food end
        function param:GetMaxFullStomach() return 400 end
        function wolf:TryGetIndividualParameter() return param end
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        local row=screen.WBP_IngameMenu_PalBox_PalList_4
        row.Gauge_HP=obj({WidgetStyle={}})
        row.Gauge_Hunger=obj({WidgetStyle={}})
        row.ProgressBar_219={IsValid=function() return false end}
        row.ProgressBar_Hunger=row.ProgressBar_219
        open_box()
        local panel=next(root.children)
        local ko,empty,bar
        for w in pairs(panel.children) do
            if w.text=="K.O." then ko=w end
            if w.percent==0 then empty=w end
            if w.percent==0.25 then bar=w end
        end
        assert(not ko and empty and bar)
        assert(empty.WidgetStyle==row.Gauge_HP.WidgetStyle and bar.WidgetStyle==row.Gauge_Hunger.WidgetStyle)
        local button=assert(team[5])
        food=200
        timers[300]()
        assert(bar.percent==0.5 and team[5]==button)
    """)


def test_deployed_mount_must_match_native_actor_and_slot(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local ctx=adapter.get_context()
        local actor=ctx.holder:TryGetOtomoActorBySlotIndex(7)
        party:Get(7).pal=wolf
        function wolf:TryGetIndividualActor() return actor end
        active=7
        assert(adapter.deployed_mount(ctx,5).stable_id=="8-1-2-3")
        active=0
        assert(not adapter.deployed_mount(ctx,5))
        active=8
        party:Get(8).pal=wolf
        assert(not adapter.deployed_mount(ctx,5))
        active=7
        function wolf:TryGetIndividualActor() return obj({}) end
        assert(not adapter.deployed_mount(ctx,5))
    """)


def test_hud_follows_terrain_and_keeps_the_deployed_mount_in_the_saddle(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local hud=require("SmartUtilities.deployed_hud")
        local ctx=adapter.get_context()
        local actor=ctx.holder:TryGetOtomoActorBySlotIndex(7)
        local air=pal(12,"JetDragon")
        function air:TryGetIndividualActor() return actor end
        party:Get(5).pal,party:Get(6).pal,party:Get(7).pal=wolf,pal(11,"Serpent"),air
        function wolf:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Garm",HP={Value=0}}})
        end
        local ground=hud.target(ctx,5)
        assert(ground.primary.slot_index==5 and ground.primary.dead)
        assert(ground.double.slot_index==7 and not ground.deployed)
        function pc.Pawn:IsSwimming() return true end
        local swim=hud.target(ctx,5)
        assert(swim.primary.slot_index==6 and swim.double.slot_index==7)
        active=7
        for _,in_saddle in ipairs({true,false}) do
            riding=in_saddle
            local shown=hud.target(ctx,5)
            assert(shown.primary.slot_index==7 and shown.deployed and not shown.double)
        end
        pc.bShowMouseCursor=true
        assert(not hud.target(ctx,5))
        pc.bShowMouseCursor,active=false,-1
        party:Get(6).pal=nil
        local empty=hud.target(ctx,5)
        assert(not empty.primary and empty.double.slot_index==7)
    """)
