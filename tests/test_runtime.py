import pytest
from conftest import SCRIPTS_DIR
from fake_engine import setup_host
from test_session import setup_worker_camp


def test_picker_localizes_a_species_once_per_snapshot(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local db,reads=obj({}),0
        function db:GetLocalizedCharacterName(id,out)
            if id=="Fox" then reads=reads+1 out.OutText="Foxparks" end
        end
        objects.set("PalDatabaseCharacterParameter",db)
        box:Get(0).pal,box:Get(1).pal=pal(9,"Fox"),pal(10,"Fox")
        local state=adapter.snapshot(adapter.get_context(),true,"flying_mount")
        assert(state.box[1].species_name=="Foxparks" and state.box[2].display_name=="Foxparks")
        assert(reads==1)
    """)


def test_picker_reads_swim_dash_and_rank_specific_glider_speed(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local view = require("SmartUtilities.view_model")
        local cfg = {base_party_size=5, progression="free", require_saddle=false}
        local ctx, find = adapter.get_context(), StaticFindObject
        box:Get(0).pal=pal(9, "Serpent")
        local bird=pal(10, "BOSS_Eagle")
        bird.TryGetIndividualParameter=function()
            return obj({SaveParameter={CharacterID="BOSS_Eagle", Rank=4,
                PassiveSkillList={ForEach=function(_,fn)
                    for i,id in ipairs({"Legend","MoveSpeed_up_2","Deffence_up2","Stamina_Up_1"}) do
                        fn(i,id)
                    end
                end}}})
        end
        box:Get(1).pal=bird
        function StaticFindObject(path)
            if path:find("DT_PalMonsterParameter_Common") then
                return obj({FindRow=function(_, id)
                    if id=="Serpent" then return {SwimDashSpeed=910, RideSprintSpeed=510, Stamina=120} end
                end})
            end
            if path:find("Default__BP_Glider_Eagle_Tier3_C") then return obj({GliderMaxSpeed=1500}) end
            return find(path)
        end
        local function choice(key)
            return view.choices(cfg, adapter.snapshot(ctx,true,key), key)[1]
        end
        local water=choice("water_mount")
        assert(water.speed==910 and water.reserve==120)
        local glide=choice("glider")
        assert(glide.speed==1500 and glide.reserve==4 and glide.reserve_fraction==0.8)
        assert(table.concat(glide.pal.passives,",")=="Legend,MoveSpeed_up_2,Deffence_up2,Stamina_Up_1")
        assert(#view.search({glide},"Legend")==0)
    """)


def test_picker_ranks_individual_passives_by_terrain_and_stamina(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local view = require("SmartUtilities.view_model")
        local cfg = {base_party_size=5, progression="free", allow_hybrid_mounts=true}
        local ctx, find = adapter.get_context(), StaticFindObject
        local function skills(...)
            local names={...}
            return {ForEach=function(_,fn)
                for i,name in ipairs(names) do
                    fn(i,{get=function() return {ToString=function() return name end} end})
                end
            end}
        end
        local a,b=pal(9,"WeaselDragon"),pal(10,"WeaselDragon")
        function a:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="WeaselDragon",
                PassiveSkillList=skills("SwimSpeed_up_3","Stamina_Up_1","Stamina_Down_1")}})
        end
        function b:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="WeaselDragon"},GetPassiveSkillList=function()
                return skills("MoveSpeed_up_2","Legend","Stamina_Up_2","Unknown")
            end})
        end
        box:Get(0).pal,box:Get(1).pal=a,b
        function StaticFindObject(path)
            if path:find("DT_PalMonsterParameter_Common") then
                return obj({FindRow=function(_, id)
                    if id=="WeaselDragon" then return {SwimDashSpeed=900,RideSprintSpeed=700,Stamina=110} end
                end})
            end
            return find(path)
        end
        local function choices(key)
            return view.choices(cfg, adapter.snapshot(ctx,true,key), key)
        end
        local water=choices("water_mount")
        assert(water[1].pal.handle==a and water[1].speed==1350 and water[1].reserve==137.5)
        assert(water[2].pal.handle==b and water[2].speed==1260 and water[2].reserve==137.5)
        local land=choices("ground_mount")
        assert(land[1].pal.handle==b and land[1].speed==980 and land[2].speed==700)
    """)


@pytest.mark.parametrize("layout", ["loaded", "expanded", "replaced"])
def test_direct_party_swap_notifies_the_holder_once_per_slot(lua, tmp_path, layout):
    setup_host(lua, tmp_path)
    lua.globals().layout = layout
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        party=container(layout=="loaded" and 9 or 5)
        function StaticConstructObject()
            local slot=container(1):Get(0)
            function slot:Setup(index) self.GetSlotIndex=function() return index end end
            return slot
        end
        local ctx=adapter.get_context()
        assert(adapter.expand(ctx,9))
        if layout=="replaced" then party.SlotArray[9]=container(9):Get(8) end
        local donor,glider=pal(9,"Eagle"),pal(10,"Eagle")
        party:Get(0).pal,party:Get(8).pal=donor,glider
        local updates={}
        local function notify(_,_,previous)
            updates[previous]=(updates[previous] or 0)+1
        end
        ctx.holder.OnUpdateSlot=notify
        ctx.holder.UpdateSlotInServer=notify
        ctx.holder.UpdateSlot=notify
        local swap=ctx.net_container.RequestSwap_ToServer_Rep
        function ctx.net_container:RequestSwap_ToServer_Rep(a,b)
            local first,second=a.pal,b.pal
            swap(self,a,b)
            local function native_update(slot,previous)
                if layout~="expanded" or slot:GetSlotIndex()<5 then
                    ctx.holder:OnUpdateSlot(slot,previous)
                end
            end
            native_update(a,first)
            native_update(b,second)
        end
        local function exchange(incoming,outgoing)
            assert(adapter.apply(ctx,{{party=8,other_party=0,incoming=incoming,outgoing=outgoing}},5,false))
        end
        exchange("9-1-2-3","10-1-2-3")
        assert(party:Get(0).pal==glider and party:Get(8).pal==donor)
        assert(updates[donor]==1 and updates[glider]==1)
        exchange("10-1-2-3","9-1-2-3")
        assert(party:Get(0).pal==donor and party:Get(8).pal==glider)
        assert(updates[donor]==2 and updates[glider]==2)
    """)


def setup_worker_transfer(lua, tmp_path):
    setup_host(lua, tmp_path)
    setup_worker_camp(lua)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local ctx=adapter.get_context()
        glider=pal(9,"Eagle")
        party:Get(8).pal=glider
        function transfer(incoming,outgoing)
            return adapter.apply(ctx,{{party=8,worker=0,worker_container_id=workers:GetAddress(),
                slot_address=workers:Get(0):GetAddress(),incoming=incoming,outgoing=outgoing}},5)
        end
    """)


def test_worker_transfer_uses_base_camp_request_in_both_directions(lua, tmp_path):
    setup_worker_transfer(lua, tmp_path)
    lua.execute("""
        local calls=0
        function baseNet:RequestSwapWorkerSlot_ToServer(base,from,to,point)
            assert(base==campId and point==pointId)
            assert(from.pal==glider and to:IsEmpty())
            calls=calls+1
            from.pal,to.pal=to.pal,from.pal
        end
        assert(transfer(nil,"9-1-2-3"))
        assert(workers:Get(0).pal==glider and calls==1)
        assert(transfer("9-1-2-3",nil))
        assert(party:Get(8).pal==glider and calls==2)
    """)


def test_worker_transfer_requires_the_original_base_and_valid_ids(lua, tmp_path):
    setup_worker_transfer(lua, tmp_path)
    lua.execute("""
        local calls=0
        function baseNet:RequestSwapWorkerSlot_ToServer() calls=calls+1 end
        local function refused()
            assert(not transfer(nil,"9-1-2-3"))
            assert(calls==0 and party:Get(8).pal==glider and workers:Get(0):IsEmpty())
        end
        set_workers(container(4))
        refused()
        set_workers(workers)
        pointId={A=0,B=0,C=0,D=0}
        refused()
        pointId, campId=campId, nil
        refused()
    """)


def test_worker_transfer_rechecks_both_ids_without_retrying_a_rejected_request(lua, tmp_path):
    setup_worker_transfer(lua, tmp_path)
    lua.execute("""
        local donor=pal(10,"Eagle")
        workers:Get(0).pal=donor
        local calls=0
        function baseNet:RequestSwapWorkerSlot_ToServer(base,from,to,point)
            calls=calls+1
            if calls==2 then to.pal=from.pal end
        end
        assert(not transfer("10-1-2-3","9-1-2-3"))
        assert(party:Get(8).pal==glider and workers:Get(0).pal==donor)
        assert(not transfer("10-1-2-3","9-1-2-3"))
        assert(calls==2 and party:Get(8).pal==donor and workers:Get(0).pal==donor)
    """)


def test_rejected_second_swap_rolls_back_and_never_truncates_party(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local ctx=adapter.get_context()
        local flyer=pal(9,"JetDragon")
        party:Get(5).pal,party:Get(7).pal,box:Get(0).pal=wolf,flyer,nil
        local swap=ctx.net_container.RequestSwap_ToServer_Rep
        function ctx.net_container:RequestSwap_ToServer_Rep(a,b)
            if a~=box:Get(1) and b~=box:Get(1) then swap(self,a,b) end
        end
        local steps={{party=5,box=0,outgoing="8-1-2-3"},{party=7,box=1,outgoing="9-1-2-3"}}
        assert(not adapter.apply(ctx,steps,5))
        assert(party:Num()==9 and party:Get(5).pal==wolf and party:Get(7).pal==flyer)
        assert(box:Get(0):IsEmpty() and box:Get(1):IsEmpty())
        ctx.net_container.RequestSwap_ToServer_Rep=swap
        assert(adapter.apply(ctx,steps,5))
        assert(party:Num()==9 and adapter.remove_empty_party_slots(ctx,5))
        assert(party:Num()==5 and party:Get(0).pal==combat)
        assert(box:Get(0).pal==wolf and box:Get(1).pal==flyer)
    """)


def test_ue4ss_reads_preserve_false_and_return_one_nil_on_error(lua):
    lua.execute("""
        local widgets=require("SLib.widgets")
        assert(widgets.safe(function() return false end)==false)
        assert(widgets.unwrap({get=function() return false end})==false)
        local function failed() error("read failed") end
        assert(select("#",widgets.safe(failed))==1 and widgets.safe(failed)==nil)
        assert(not widgets.valid({IsValid=failed}))
    """)


def test_progression_reads_essential_items_and_distinct_tower_flags(lua):
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local function valid(t) t.IsValid=function() return true end return t end
        local function array(items)
            return {ForEach=function(_,fn) for i,v in ipairs(items) do fn(i,v) end end}
        end
        local record = valid({TowerBossDefeatFlag={Items=array({
            {Key="B",Value=true},{Key="B",Value=true},{Key="D",Value=false},{Key="A",Value=true}
        })}})
        local item = valid({GetStackCount=function() return 1 end,
            GetItemId=function() return {StaticId="SkillUnlock_Garm"} end})
        local inv = valid({TryGetContainerFromInventoryType=function(_,kind,out)
            if kind==2 then out.OutContainer=valid({GetItemSlotArray=function() return array({item}) end}) end
        end})
        local state = adapter.progression({inv_data=inv,player_state=valid({GetRecordData=function() return record end})})
        assert(state.owned.SkillUnlock_Garm and state.towers == 2)
    """)


def test_summon_restores_combat_selection_even_when_activation_fails(lua):
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local holder = {IsValid=function() return true end, GetSelectedOtomoID=function() return 3 end}
        local pc = {IsValid=holder.IsValid, SetOtomoSlot=function(_,i) holder.selected=i end,
            ActivateCurrentOtomoNearThePlayer=function() error("blocked") end}
        local ctx = {pc=pc, holder=holder}
        assert(not adapter.summon(ctx, 7, 5))
        assert(holder.selected==3)
    """)


@pytest.mark.parametrize("old_config", [False, True])
def test_startup_preserves_party_size_and_retires_num8_with_old_configs(lua, old_config):
    if old_config:
        lua.execute(
            "package.loaded.config = {base_party_size=5, poc_extra_slots=2, pickaxe_poc=true, shrink_hotkey='NUM_ZERO'}"
        )
    lua.execute("""
        setting = {IsValid=function() return true end, OtomoSlotNum=5}
        function FindAllOf(name) if name=="PalGameSetting" then return {setting} end return {} end
        function FName(value) return value end
        function RegisterHook() end
        Key = {F5=116,F6=117,F7=7,F=70,NUM_ZERO=96,NUM_ONE=97,NUM_TWO=98,NUM_THREE=99,NUM_EIGHT=104}
        Key.E,Key.ONE,Key.TWO,Key.THREE,Key.FOUR,Key.FIVE,Key.SIX,Key.SEVEN=69,49,50,51,52,53,54,55
        ModifierKey = {CONTROL=2,ALT=1,SHIFT=4}
        bindings = {}
        function RegisterKeyBind(key,mods,fn)
            local chord = fn and (key .. ":" .. table.concat(mods, "+")) or tostring(key)
            bindings[chord] = fn or mods
        end
        function ExecuteInGameThread(fn) fn() end
        function ExecuteInGameThreadWithDelay(ms,fn) tick=fn end
        function LoopInGameThreadWithDelay(ms,fn) read_alt=fn end
    """)
    lua.execute(f"dofile('{SCRIPTS_DIR.as_posix()}/main.lua')")
    assert lua.globals().setting.OtomoSlotNum == 9
    expected = {"49:1", "50:1", "51:1"}
    assert set(lua.globals().bindings.keys()) == expected
    assert lua.globals().read_alt is not None
    lua.globals().tick()


def test_missing_setting_and_notification_api_do_not_report_startup_success(lua):
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        function FindAllOf() return {} end
        assert(not adapter.install_startup_otomo_size_hook({base_party_size=5}))
    """)


def test_startup_never_truncates_an_existing_larger_setting(lua):
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local setting = {IsValid=function() return true end, OtomoSlotNum=12}
        function FindAllOf() return {setting} end
        adapter.install_startup_otomo_size_hook({base_party_size=5})
        assert(setting.OtomoSlotNum==12)
    """)
