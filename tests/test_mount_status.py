from fake_engine import setup_host
from test_session import setup_palbox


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
        local icon=StaticConstructObject()
        require("SLib.pal_ui").character_slot=function(ui,species)
            if species=="Garm" then return obj({WBP_PalCommonCharacterIcon=icon}) end
        end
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
            assert(not (w.color and w.color.R>0.7 and w.color.G<0.01 and w.size.X==w.size.Y),
                "knocked-out portrait should not have a red ring")
            if w.percent==0 then empty=w end
            if w.percent==0.25 then bar=w end
        end
        assert(not ko and empty and bar)
        assert(icon.tint and icon.tint.R>icon.tint.G and icon.tint.R>icon.tint.B)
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


def test_empty_hud_skips_motion_reads_until_the_next_mount_check(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local hud=require("SmartUtilities.deployed_hud")
        local ctx=require("SmartUtilities.ue4ss_adapter").get_context()
        local cfg={base_party_size=5,gestures=true,caption="Alt"}
        local slots,swims,gauges=0,0,0
        function ctx.holder:GetSpawnedOtomoID() slots=slots+1 return active end
        function ctx.pawn:IsSwimming() swims=swims+1 return false end
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_Ingame_PalHPGauge_C" then gauges=gauges+1 end
            return find(name)
        end
        hud.sample(ctx,cfg)
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        for i=2,10 do hud.sample(ctx,cfg) end
        assert(gauges==0 and slots==2 and swims==2)
        hud.sample(ctx,cfg)
        assert(gauges==1)
        pc.bShowMouseCursor=true
        hud.sample(ctx,cfg)
        pc.bShowMouseCursor=false
        hud.sample(ctx,cfg)
        assert(gauges==2, "opening a menu must reset the skip counter")
    """)


def test_hud_follows_visible_gauge_across_worlds_and_widget_replacement(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        pc.bShowMouseCursor=false
        local hud=require("SmartUtilities.deployed_hud")
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local cfg={base_party_size=5,gestures=true,caption="Alt"}
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        function lib:Create()
            local slot=StaticConstructObject()
            function slot:SetupByCharacterID(id) self.species=id end
            return slot
        end
        local function gauge()
            local g=obj({WidgetTree=obj({RootWidget=StaticConstructObject()})})
            function g:GetOwningPlayer() return pc end
            function g:GetParent() return root end
            function g:IsVisible() return self.shown end
            return g
        end
        local old,live=gauge(),gauge()
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_Ingame_PalHPGauge_C" then return {old,live} end
            return find(name)
        end
        local function shown(g)
            local panel=next(g.WidgetTree.RootWidget.children)
            if not panel then return false end
            for child in pairs(panel.children) do
                if child.species=="Garm" then return true end
            end
            return false
        end
        old.shown,live.shown=true,false
        party:Get(8).pal=pal(14,"Eagle")
        hud.sample(adapter.get_context(),cfg)
        assert(not shown(old))
        before_load_map()
        party=container(9)
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        old.shown,live.shown=false,true
        local ctx=adapter.get_context()
        hud.sample(ctx,cfg)
        assert(shown(live) and not shown(old), "mounted on an invisible gauge after travel")
        live.shown,old.shown=false,true
        hud.sample(ctx,cfg)
        assert(shown(old) and not shown(live), "cached gauge is no longer visible")
    """)


def test_hud_stacks_plain_portraits_with_native_ko_and_repeated_key(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        pc.bShowMouseCursor=false
        party:Get(5).pal,party:Get(7).pal,box:Get(0).pal=wolf,pal(12,"JetDragon"),nil
        function wolf:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Garm",HP={Value=0}}})
        end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local slots={}
        function lib:Create()
            local slot=StaticConstructObject()
            function slot:SetupByCharacterID()
                slot.Image_PalDying=StaticConstructObject()
                slot.Image_Strong=StaticConstructObject()
                slot.Image_Strong:SetVisibility(4)
                slots[#slots+1]=slot
            end
            return slot
        end
        local gauge=obj({WidgetTree=obj({RootWidget=StaticConstructObject()})})
        function gauge:GetOwningPlayer() return pc end
        function gauge:GetParent() return root end
        function gauge:IsVisible() return true end
        local find,lookup,key=FindAllOf,StaticFindObject,obj({})
        function FindAllOf(name)
            if name=="WBP_Ingame_PalHPGauge_C" then return {gauge} end
            return find(name)
        end
        function StaticFindObject(path)
            if path:find("T_KeyGuide_Keyboard_Alt") then return key end
            return lookup(path)
        end
        local ctx=require("SmartUtilities.ue4ss_adapter").get_context()
        require("SmartUtilities.deployed_hud").sample(ctx,{base_party_size=5,gestures=true,caption="Alt"})
        local panel=assert(next(gauge.WidgetTree.RootWidget.children))
        assert(#slots==2)
        local top,bottom=slots[1],slots[2]
        assert(top.position.X==bottom.position.X and top.position.Y+top.size.Y<bottom.position.Y)
        assert(top.Image_PalDying.visibility==3 and bottom.Image_PalDying.visibility~=3)
        assert(top.Image_Strong.visibility==1 and bottom.Image_Strong.visibility==1)
        local single,double=0,0
        for w in pairs(panel.children) do
            if w.texture==key then
                assert(w.position.X+w.size.X<top.position.X)
                if w.position.Y<bottom.position.Y then single=single+1 else double=double+1 end
            end
        end
        assert(single==1 and double==2)
        local input=require("SLib.input")
        local stick=obj({})
        input.stick_texture=function() return stick end
        input.dash_hold=function() return true end
        local function count(controller, texture)
            require("SmartUtilities.deployed_hud").sample(ctx,
                {base_party_size=5,gestures=true,caption="Alt",progression="free"},controller,"en")
            local n=0
            for child in pairs(assert(next(gauge.WidgetTree.RootWidget.children)).children) do
                if child.texture==texture then n=n+1 end
            end
            return n
        end
        assert(count(true,stick)==3)
        assert(count(false,key)==3)
        function wolf:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Garm",HP={Value=100}}})
        end
        local actor=ctx.holder:TryGetOtomoActorBySlotIndex(5)
        function wolf:TryGetIndividualActor() return actor end
        active,riding=5,true
        assert(count(true,stick)==3)
        assert(count(false,key)==3)
        party:Get(7).pal=pal(14,"Garm")
        assert(count(true,stick)==1)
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
        local cfg={base_party_size=5,progression="free"}
        local ground=hud.target(ctx,cfg)
        assert(ground.primary.slot_index==5 and ground.primary.dead)
        assert(ground.double.slot_index==7 and not ground.deployed)
        function pc.Pawn:IsSwimming() return true end
        local swim=hud.target(ctx,cfg)
        assert(swim.primary.slot_index==6 and swim.double.slot_index==7)
        active=7
        for _,in_saddle in ipairs({true,false}) do
            riding=in_saddle
            local shown=hud.target(ctx,cfg)
            assert(shown.primary.slot_index==7 and shown.deployed and not shown.double)
        end
        pc.bShowMouseCursor=true
        assert(not hud.target(ctx,cfg))
        pc.bShowMouseCursor,active=false,-1
        party:Get(6).pal=nil
        local empty=hud.target(ctx,cfg)
        assert(not empty.primary and empty.double.slot_index==7)
    """)
