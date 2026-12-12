import json
import shutil

import pytest

from conftest import SCRIPTS_DIR


@pytest.mark.parametrize("debug_unlock_all", [True, False])
def test_host_assigns_rides_and_evacuates_then_restores_on_reload(lua, tmp_path, debug_unlock_all):
    scripts = tmp_path / "Scripts"
    shutil.copytree(SCRIPTS_DIR, scripts)
    lua.execute("""
        local address = 0
        function obj(t)
            address = address + 1
            local id = address
            t.IsValid = function() return true end
            t.GetAddress = function() return id end
            return t
        end
        function container(count)
            local array = {Empty=function(s) for i=#s,1,-1 do s[i]=nil end end}
            for i=1,count do
                array[i]=obj({
                    GetHandle=function(s) return s.pal end,
                    IsEmpty=function(s) return s.pal==nil end,
                    GetSlotId=function(s) return s end
                })
            end
            return obj({Num=function() return #array end, Get=function(_,i) return array[i+1] end,
                SlotArray=array,GetId=function() return {} end})
        end
        function pal(id, species)
            return obj({GetIndividualID=function() return {InstanceId={A=id,B=1,C=2,D=3}} end,
                TryGetIndividualParameter=function() return obj({SaveParameter={CharacterID=species,Level=18}}) end})
        end
        party,box=container(9),container(2)
        combat,wolf=pal(7,"PinkCat"),pal(8,"Garm")
        party:Get(0).pal=combat
        box:Get(0).pal=wolf
        local net=obj({RequestSwap_ToServer_Rep=function(_,a,b) a.pal,b.pal=b.pal,a.pal end})
        local actor=obj({GetComponentByClass=function() return obj({}) end})
        local rider=obj({IsRiding=function() return riding end,
            GetOff=function() riding=false end, Ride=function() riding=true end})
        local holder=obj({GetCharacterContainer=function() return party end,
            GetMaxOtomoNum=function() return 5 end,
            GetSelectedOtomoID=function() return selected end,
            GetSpawnedOtomoID=function() return active end,
            SetActivateOtomoID_ToALL=function(_,i) active=i end,
            TryGetOtomoActorBySlotIndex=function() return actor end})
        local player=obj({GetPlayerUId=function() return {A=0,B=0,C=0,D=1} end,
            GetPalStorage=function() return obj({TargetContainer=box}) end})
        selected,active,riding=2,-1,false
        pc=obj({IsLocalPlayerController=function() return true end, HasAuthority=function() return true end,
            PlayerState=player, Pawn=obj({GetComponentByClass=function() return rider end}),
            BP_OtomoPalHolderComponent=holder, Transmitter=obj({GetCharacterContainer=function() return net end}),
            SetOtomoSlot=function(_,i) selected=i end,
            ActivateCurrentOtomoNearThePlayer=function() active=selected end})
        local game=obj({GetSelectedWorldSaveDirectoryName=function() return string.rep("a",32) end})
        local setting=obj({OtomoSlotNum=5})
        local lib=obj({})
        function lib:Create()
            local w=obj({WidgetTree=obj({})})
            w.Text_Main=obj({SetText=function(_,value)
                if value=="Assign" then assign_count=assign_count+1 end
                buttons[value]=buttons[value] or w
            end})
            return w
        end
        function FText(value) return value end
        function FName(value) return value end
        function StaticFindObject(path) if path:find("WidgetBlueprintLibrary") then return lib end return obj({}) end
        function StaticConstructObject() return obj({}) end
        function FindFirstOf(name)
            if name=="PalGameInstance" then return game end
            if name=="PalItemIDManager" then return obj({GetStaticItemData=function() return obj({}) end}) end
            if name=="PalArenaWorldSubsystem" then return arena end
        end
        function widget(name)
            return obj({GetClass=function() return obj({GetFName=function() return name end}) end})
        end
        function FindAllOf(name)
            if name=="PalPlayerController" then return {pc} end
            if name=="PalGameSetting" then return {setting} end
            return {}
        end
        buttons,bindings,timers,hooks={},{},{},{}
        assign_count=0
        function RegisterHook(path,fn,post)
            if path:find("DelegateSignature") then click=fn end
            hooks[path]=post or fn
        end
        Key={F7=7,F=70,NUM_ZERO=96,NUM_ONE=97,NUM_TWO=98,NUM_THREE=99}
        ModifierKey={ALT=1,CONTROL=2}
        function RegisterKeyBind(k,mods,fn)
            if fn then bindings[k .. ":" .. table.concat(mods, "+")]=fn else bindings[k]=mods end
        end
        function ExecuteInGameThread(fn) fn() end
        function ExecuteInGameThreadWithDelay(ms,fn) timers[ms]=fn end
        local cfg=require("config")
        cfg.language,cfg.require_saddle="en",false
        assert(cfg.debug_unlock_all)
    """)
    if not debug_unlock_all:
        lua.execute('require("config").debug_unlock_all = false')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        bindings[96]()
        assert(pc.bShowMouseCursor and not timers[400])
        assert(require("config").progression=="auto")
    """)
    if not debug_unlock_all:
        assert lua.globals().assign_count == 0
        return
    lua.execute("""
        assert(assign_count==4)
        bindings[96]()
        assert(not pc.bShowMouseCursor and party:Num()==9)
        buttons={}
        bindings[96]()
        click(buttons.Assign)
        click(buttons.Select)
        assert(not pc.bShowMouseCursor and party:Get(5).pal==wolf and box:Get(0):IsEmpty())
        local open=hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"]
        local close=hooks["/Script/CommonUI.CommonActivatableWidget:DeactivateWidget"]
        open(widget("WBP_InGameMainMenu_C"))
        assert(party:Num()==9)
        open(widget("WBP_Menu_PalList_C"))
        assert(party:Num()==5)
        bindings[97]()
        assert(active==-1)
        close(widget("WBP_Menu_PalList_C"))
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings[97]()
        arena=obj({GetLocalPlayerSequencer=function()
            return obj({CurrentSequence=obj({GetFullName=function() return "BP_ArenaSequence_InBattle_C" end})})
        end})
        timers[900]()
        timers[350]()
        bindings[97]()
        assert(active==-1 and not riding)
        arena=nil
        timers[900]()
        bindings[97]()
        timers[350]()
        assert(riding and active==5 and selected==2)
        box:Get(0).pal,box:Get(1).pal=pal(9,"Eagle"),pal(10,"Alpaca")
        bindings["96:2+1"]()
        assert(riding and active==5 and party:Num()==9)
        box:Get(0).pal=nil
        bindings["96:2+1"]()
        assert(not riding and active==-1)
        timers[400]()
        assert(party:Num()==5 and box:Get(0).pal==wolf and party:Get(0).pal==combat)
        timers[900]()
        assert(party:Num()==5)
    """)
    data = json.loads((tmp_path / "state_store.json").read_text())
    assert data["a"*32]["0-0-0-1"]["slots"]["ground_mount"] == "8-1-2-3"
    lua.execute("""
        party=container(9)
        party:Get(0).pal=combat
        timers[900]()
        assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty() and party:Get(0).pal==combat)
        party:Get(7).pal=pal(12,"JetDragon")
        bindings["70:1"]()
        assert(active==-1)
        bindings["70:1"]()
        timers[300]()
        timers[350]()
        assert(active==7 and riding and selected==2)
        bindings[97]()
        timers[400]()
        timers[350]()
        assert(active==5 and riding and selected==2)
        bindings["70:1"]()
        assert(active==-1 and not riding)
        party:Get(5).pal=pal(44,"Garm")
        party:Get(5).pal.TryGetIndividualParameter=function() return obj({SaveParameter={CharacterID="Garm",HP={Value=0}}}) end
        bindings[97]()
        assert(active==-1)
    """)
