import pytest


@pytest.mark.parametrize("lock,work", [("Fire", 1), ("Water", 2), ("Electric", 4)])
def test_pick_first_living_worker_in_physical_party_order(lua, lock, work):
    lua.execute(
        """
        local lock,work=...
        local chest=require("SmartUtilities.chest_suggestion")
        local pals={
            [0]={dead=true}, [1]={rank=0}, [2]={rank=1}, [3]={rank=5}, [5]={rank=5}, [8]={rank=2}
        }
        local function read(i,w)
            assert(w==work)
            local p=pals[i]
            if p then return {index=i,id=tostring(i),rank=p.rank,dead=p.dead} end
        end
        local key="UnlockTreasureBox"..lock
        assert(chest.choose(key,9,read).index==2)
        pals[2],pals[3]=nil,nil
        assert(chest.choose(key,9,read).index==5)
        pals[5]=nil
        assert(chest.choose(key,9,read).index==8)
        assert(not chest.choose(key,5,read))
        assert(not chest.choose("UnlockTreasureBoxIce",9,read))
    """,
        lock,
        work,
    )


def setup_chest(lua, tmp_path):
    from test_context_tools import setup_interaction

    setup_interaction(lua, tmp_path)
    lua.execute("""
        vanilla=obj({IsVisible=function() return true end,CachedActionInfo={IndicatorType=4,bValid=false}})
        function interaction_box:GetChildAt(i) if i==0 then return vanilla end end
        function chest()
            local actor=widget("BP_MapObject_TreasureBox_ElementalLock_Fire_C")
            actor.TreasureBoxLock=obj({UnlockWorkAssignDefineId="UnlockTreasureBoxFire"})
            actor.IsUnlockedElement=false
            function actor:IsExistsAssignedAnyWorker() return false end
            function actor:IsExistsWorkingAnyWorker() return false end
            function actor:GetTransform() return {Translation={X=21,Y=52,Z=4}} end
            return actor
        end
        owner=chest()
        function worker(i,id,nickname)
            local handle=pal(id,"Fox")
            local param=obj({SaveParameter={CharacterID="Fox",NickName=nickname,HP=500}})
            function param:GetWorkSuitabilityRankWithCharacterRank(work) return work==1 and 2 or 0 end
            function param:IsDead() return false end
            function handle:TryGetIndividualParameter() return param end
            party:Get(i).pal=handle
        end
        holder=pc.BP_OtomoPalHolderComponent
        function holder:TryFixAssignNearestWorkSelectedOtomo(hit) assigned=hit end
        function holder:ActivateCurrentOtomoFromBallNative(transform,hit)
            assert(hit==owner and transform.Translation.X==21)
            active,thrown=selected,hit
        end
    """)


def setup_pad_chest(lua, tmp_path):
    from test_gamepad import pad_controls

    setup_chest(lua, tmp_path)
    lua.execute("""
        device=0
        pc.Player=obj({})
        objects.set("CommonInputSubsystem",obj({
            GetOuter=function() return pc.Player end,
            GetCurrentInputType=function() return device end,
        }))
    """)
    pad_controls(lua)
    lua.globals().device = 1


def test_unavailable_chest_reserves_y_and_updates_the_native_guide(lua, tmp_path):
    setup_pad_chest(lua, tmp_path)
    lua.execute("""
        local guide=StaticConstructObject()
        guide.Image_32=obj({Brush={ResourceObject=obj({})}})
        function guide:ChangeBindActionName(action) self.action=action end
        function guide:Reflesh() end
        function guide:SetColorAndOpacity(color) self.tint=color end
        local lookup,icon=StaticFindObject,obj({})
        function StaticFindObject(path)
            if path:find("WBP_PlayerInputKeyGuideIcon_C") then return icon end
            return lookup(path)
        end
        local lib=lookup("WidgetBlueprintLibrary")
        local create=lib.Create
        function lib:Create(player,class,...)
            if class==icon then return guide end
            return create(self,player,class,...)
        end
        target=tree
        frames()
        local row=interaction_box.row
        assert(not row.available and row.caption=="No suitable Pal available")
        assert(guide.action=="ChangeWeaponNext_GamePad" and guide.visibility==3 and labels.Y.visibility==1)
        assert(guide.tint and guide.tint.R>guide.tint.G)
        controls(true,false)
        assert(swap_guard)
        controls(false,false,80) settle()
        assert(not swap_guard and not thrown and active==-1 and exchanges==0)
        worker(1,38,"Ember")
        frames()
        assert(row.available and guide.tint.R==1 and guide.tint.G==1 and guide.tint.B==1)
    """)


def test_y_summons_the_displayed_party_pal_on_release(lua, tmp_path):
    setup_pad_chest(lua, tmp_path)
    lua.execute("""
        worker(1,38,"Ember")
        worker(7,42,"Second")
        target=tree
        frames()
        local row=interaction_box.row
        assert(row and row.visibility==3 and row.caption=="Summon Ember" and labels.Y)
        device=0 sample()
        assert(interaction_box.row==row and labels.Alt.value=="Alt")
        device=1 sample()
        assert(labels.Y.value=="Y")
        controls(true,false)
        assert(swap_guard and not thrown)
        controls(false,false,80) settle()
        assert(not swap_guard and thrown==owner and selected==1 and active==1 and exchanges==0)
    """)


def test_y_summons_a_utility_pal_with_utility_tools_disabled(lua, tmp_path):
    lua.execute('require("config").utility_tools=false')
    setup_pad_chest(lua, tmp_path)
    lua.execute("""
        worker(7,42,"Ember")
        frames()
        assert(interaction_box.row.caption=="Summon Ember")
        controls(true,false)
        assert(swap_guard)
        controls(false,false,80)
        assert(not swap_guard and thrown==owner and assigned==owner and active==7 and selected==2)
        owner.IsUnlockedElement=true
        frames()
        controls(true,false)
        assert(not swap_guard)
    """)


def test_disabling_gestures_cancels_a_pending_y_summon(lua, tmp_path):
    profile = tmp_path / "shared/SmartUtilities_user.lua"
    profile.parent.mkdir()
    profile.write_text('return {language="en",gestures=true}')
    setup_pad_chest(lua, tmp_path)
    lua.execute('worker(1,38,"Ember") frames() controls(true,false) assert(swap_guard)')
    profile.write_text('return {language="en",gestures=false}')
    lua.execute("""
        timers[900]()
        controls(false,false,80)
        assert(not swap_guard and not thrown and active==-1)
    """)


@pytest.mark.parametrize("change", ["chest", "pal", "palette", "aim", "shoulder"])
def test_y_cancels_the_summon_without_drawing_a_nearby_tool(lua, tmp_path, change):
    setup_pad_chest(lua, tmp_path)
    lua.execute(
        """
        local change=...
        worker(1,38,"Ember")
        target=tree
        frames()
        controls(true,false)
        assert(swap_guard)
        if change=="chest" then owner=chest()
        elseif change=="pal" then worker(1,39,"New")
        elseif change=="palette" then wheel=true
        elseif change=="shoulder" then keys.Gamepad_LeftShoulder=true end
        controls(true,change=="aim",100)
        if change=="palette" then assert(not swap_guard and interaction_box.row.visibility==1) end
        wheel=false
        controls(false,false,40) settle()
        assert(not swap_guard and not thrown and active==-1 and exchanges==0)
    """,
        change,
    )


def test_chest_adds_passive_row_and_consumes_unavailable_alt(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        target=tree
        frames()
        assert(interaction_box.row and interaction_box.row.available==false and interaction_box.row.visibility==3, "missing disabled row")
        assert(interaction_box.row.caption=="No suitable Pal available" and labels.Alt)
        local plate=interaction_box.row.CanvasPanel_btn.first
        assert(plate.brush.R>plate.brush.G)
        press("LeftAlt") settle()
        assert(not thrown and active==-1 and exchanges==0)
        worker(7,33,"Ember")
        frames()
        assert(interaction_box.row.available and interaction_box.row.caption=="Summon Ember")
        press("LeftAlt")
        assert(plate.brush.R<plate.brush.G)
        assert(active==7 and assigned==owner and thrown==owner and selected==2 and not riding)
        owner.IsUnlockedElement=true
        target=nil
        frames()
        assert(interaction_box.row.visibility==1 or interaction_box.row.removed)
        assert(interaction_box:GetChildAt(0)==vanilla and not vanilla.CachedActionInfo.bValid)
    """)


def test_chest_reuses_the_validated_interaction_row(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        frames()
        local owners=0
        indicator["Interactive Object"].GetOwner=function() owners=owners+1 return owner end
        sample()
        assert(owners==1 and interaction_box.row.visibility==3)
    """)


def test_chest_caches_the_localized_species_and_prefers_a_nickname(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        local names=0
        local db=obj({})
        function db:GetLocalizedCharacterName(id,out)
            names=names+1
            if id=="Fox" then out.OutText="Foxparks" end
        end
        objects.set("PalDatabaseCharacterParameter",db)
        worker(1,38,"")
        frames()
        assert(interaction_box.row.caption=="Summon Foxparks" and names==1)
        worker(1,39,"Ember")
        frames()
        assert(interaction_box.row.caption=="Summon Ember" and names==1)
        objects.set("PalDatabaseCharacterParameter")
        worker(1,40,"")
        frames()
        assert(interaction_box.row.caption=="Summon Fox")
    """)


def test_changed_chest_or_pal_cancels_without_falling_back(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        target=tree
        worker(1,38,"First")
        worker(7,42,"Second")
        frames()
        assert(interaction_box.row.caption=="Summon First")
        keys.LeftAlt=true sample()
        owner=chest()
        keys.LeftAlt=false sample() settle()
        assert(not thrown and active==-1 and exchanges==0)
        frames()
        keys.LeftAlt=true sample()
        worker(1,39,"New")
        keys.LeftAlt=false sample() settle()
        assert(not thrown and active==-1 and exchanges==0)
        frames()
        press("LeftAlt")
        assert(active==1 and selected==1 and thrown==owner and not assigned)
    """)


def test_party_chest_summon_keeps_the_worker_selected_until_manual_cycling(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        selected,active=0,0
        party:Get(0).pal=pal(7,"Anubis")
        worker(1,38,"Pyrin Noct")
        local gauge=obj({status=0,center=0})
        function gauge:GetOwningPlayer() return pc end
        function gauge:GetParent() return interaction_box end
        function gauge:IsVisible() return true end
        gauge["On Update Otomo Index"]=function() gauge.status=selected end
        gauge["Update Otomo List"]=function() gauge.center=selected end
        objects.set("WBP_Ingame_PalHPGauge_C",gauge)
        frames()
        press("LeftAlt")
        assert(thrown==owner and active==1 and selected==1)
        assert(gauge.status==1 and gauge.center==1)
        pc:SetOtomoSlot(2)
        settle()
        assert(active==1 and selected==2)
    """)


def test_refused_party_chest_summon_restores_previous_selection(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        worker(1,38,"Pyrin Noct")
        function holder:ActivateCurrentOtomoFromBallNative() attempted=selected end
        frames()
        press("LeftAlt")
        assert(attempted==1 and active==-1 and selected==2)
    """)


def test_same_worker_is_recalled_and_work_filter_scoped_to_fixed_assignment(lua, tmp_path):
    setup_chest(lua, tmp_path)
    lua.execute("""
        worker(6,43,"Luna")
        active=6
        local combat=require("SmartUtilities.combat")
        local calls={}
        package.loadlib=function(_,name)
            return function(arg) calls[#calls+1]=name return arg end
        end
        combat.open("mod",{base_party_size=5,block_utility_work=true})
        calls={}
        function holder:InactivateCurrentOtomo() active=-1 end
        local activate=holder.ActivateCurrentOtomoFromBallNative
        function holder:ActivateCurrentOtomoFromBallNative(...)
            assert(active==-1)
            activate(self,...)
        end
        function holder:TryFixAssignNearestWorkSelectedOtomo(hit)
            assert(hit==owner and selected==6 and active==6)
            calls[#calls+1]="assigned"
            error("engine failure")
        end
        frames()
        press("LeftAlt")
        assert(active==6 and selected==2 and thrown==owner)
        assert(table.concat(calls,",")=="su_begin_chest,assigned,su_end_chest",table.concat(calls,","))
    """)


def test_only_the_visible_locked_row_offers_a_summon_without_context_tools(lua, tmp_path):
    lua.execute('require("config").context_tools=false')
    setup_chest(lua, tmp_path)
    lua.execute("""
        worker(0,39,"New")
        local locked=owner
        owner=widget("BP_MapObject_TreasureBox_C")
        frames()
        assert(not interaction_box.row)
        owner=locked
        vanilla.CachedActionInfo.bValid=true
        frames()
        assert(not interaction_box.row)
        vanilla.CachedActionInfo.bValid=false
        frames()
        assert(interaction_box.row.caption=="Summon New")
        keys.LeftAlt=true sample()
        function vanilla:IsVisible() return false end
        keys.LeftAlt=false sample()
        assert(interaction_box.row.visibility==1 and not thrown and active==-1)
        function vanilla:IsVisible() return true end
        frames()
        press("LeftAlt")
        assert(active==0 and selected==0 and thrown==owner)
    """)
