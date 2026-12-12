import pytest

from conftest import SCRIPTS_DIR, require_mod


def test_rejected_second_swap_rolls_back_and_never_truncates_party(lua):
    adapter = require_mod(lua, "UtilitySlots.ue4ss_adapter")
    lua.globals().adapter = adapter
    lua.execute("""
        function valid(t)
            t.IsValid = function() return true end
            return t
        end
        function container(ids)
            local slots = {}
            for i, id in ipairs(ids) do
                local handle = valid({
                    TryGetIndividualParameter = function() return valid({SaveParameter={CharacterID="Garm"}}) end,
                    GetIndividualID = function() return {InstanceId={A=id,B=2,C=3,D=4}} end
                })
                slots[i] = valid({
                    handle = id and handle or nil,
                    GetSlotId = function(s) return s end,
                    GetHandle = function(s) return s.handle end,
                    IsEmpty = function(s) return s.handle == nil end
                })
            end
            slots.Empty = function(s) for i=#s,1,-1 do s[i]=nil end end
            return valid({SlotArray=slots, Num=function() return #slots end, Get=function(_,i) return slots[i+1] end})
        end
        ctx = {holder=valid({}), otomo_container=container({1,2,3}), palbox_container=container({false,false}),
               net_container=valid({RequestSwap_ToServer_Rep=function(_,a,b)
                   if reject and (a==ctx.palbox_container:Get(1) or b==ctx.palbox_container:Get(1)) then return end
                   a.handle,b.handle=b.handle,a.handle
               end})}
        steps = {{party=1,box=0,outgoing="2-2-3-4"},{party=2,box=1,outgoing="3-2-3-4"}}
        reject = true
        assert(not adapter.apply(ctx,steps,1,true))
        assert(ctx.otomo_container:Num()==3 and not ctx.otomo_container:Get(1):IsEmpty())
        assert(ctx.palbox_container:Get(0):IsEmpty())
        reject = false
        assert(adapter.apply(ctx,steps,1,true))
        assert(ctx.otomo_container:Num()==1 and not ctx.otomo_container:Get(0):IsEmpty())
        assert(not ctx.palbox_container:Get(1):IsEmpty())
    """)

def test_progression_reads_essential_items_and_distinct_tower_flags(lua):
    lua.execute("""
        local adapter = require("UtilitySlots.ue4ss_adapter")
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
        assert(state.owned.SkillUnlock_Garm and state.towers == 2 and not state.pack)
    """)

def test_summon_restores_combat_selection_even_when_activation_fails(lua):
    lua.execute("""
        local adapter = require("UtilitySlots.ue4ss_adapter")
        local holder = {IsValid=function() return true end, GetSelectedOtomoID=function() return 3 end}
        local pc = {IsValid=holder.IsValid, SetOtomoSlot=function(_,i) holder.selected=i end,
            ActivateCurrentOtomoNearThePlayer=function() error("blocked") end}
        local ctx = {pc=pc, holder=holder}
        assert(not adapter.summon(ctx, 7, 5))
        assert(holder.selected==3)
    """)


@pytest.mark.parametrize("old_config", [False, True])
def test_startup_extends_before_world_load_and_respects_poc_setting(lua, old_config):
    if old_config:
        lua.execute("package.loaded.config = {base_party_size=5, poc_extra_slots=2, shrink_hotkey='NUM_ZERO'}")
    lua.execute("""
        setting = {IsValid=function() return true end, OtomoSlotNum=5}
        function FindAllOf(name) if name=="PalGameSetting" then return {setting} end return {} end
        function RegisterHook() end
        Key = {F5=116,F6=117,F7=7,F=70,NUM_ZERO=96,NUM_ONE=97,NUM_TWO=98,NUM_THREE=99,NUM_EIGHT=104}
        ModifierKey = {CONTROL=2,ALT=1}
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
    expected = {"96", "96:2+1", "97", "98", "99"}
    if not old_config:
        expected.update({"117", "117:2", "116:2", "104"})
    assert set(lua.globals().bindings.keys()) == expected
    assert lua.globals().read_alt is not None
    lua.globals().tick()



def test_startup_never_truncates_an_existing_larger_setting(lua):
    lua.execute("""
        local adapter = require("UtilitySlots.ue4ss_adapter")
        local setting = {IsValid=function() return true end, OtomoSlotNum=12}
        function FindAllOf() return {setting} end
        adapter.install_startup_otomo_size_hook({base_party_size=5})
        assert(setting.OtomoSlotNum==12)
    """)
