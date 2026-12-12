import json
import shutil

import pytest

from conftest import SCRIPTS_DIR


def setup_host(lua, tmp_path):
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
    return scripts


@pytest.mark.parametrize("debug_unlock_all", [True, False])
def test_host_assigns_rides_and_evacuates_then_restores_on_reload(lua, tmp_path, debug_unlock_all):
    scripts = setup_host(lua, tmp_path)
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


def setup_palbox(lua, tmp_path, *, unlocked=True, require_saddle=False):
    scripts = setup_host(lua, tmp_path)
    lua.eval('require("config")').debug_unlock_all = unlocked
    lua.eval('require("config")').require_saddle = require_saddle
    lua.execute("""
        local function canvas(name)
            local w=widget(name or "CanvasPanel")
            w.children={}
            function w:AddChildToCanvas(child)
                self.children[child]=true
                child.RemoveFromParent=function() self.children[child]=nil end
                return obj({SetAnchors=function() end,SetAlignment=function() end,
                    SetPosition=function(_,v) self.position=v end,SetSize=function() end,SetZOrder=function() end})
            end
            return w
        end
        function StaticConstructObject() return canvas() end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create=lib.Create
        function lib:Create()
            local w=create()
            w.Text_Main.SetText=function(_,text)
                if text=="Assign" then assign_count=assign_count+1 end
                buttons[text]=w
            end
            w.SetRenderOpacity=function() end
            return w
        end
        menu=widget("WBP_PalStorageMenu_C")
        menu.IsVisible=function() return true end
        root,grid=canvas(),canvas()
        local tree=obj({GetOuter=function() return menu end})
        screen=widget("WBP_IngameMenu_PalBox_C")
        screen.GetOuter=function() return tree end
        screen.WidgetTree=obj({RootWidget=root})
        screen.IsVisible=function() return true end
        screen.WBP_IngameMenu_PalBox_PalList_4=obj({GetParent=function() return root end})
        menu.WBP_IngameMenu_PalBox=screen
        cell=widget("WBP_PalCommonCharacterSlotButton_C")
        cell.CanvasPanel_36=grid
        visual=obj({TargetSlot=box:Get(1)})
        cell.WBP_PalCommonCharacterSlot=visual
        local wrap=obj({GetChildrenCount=function() return 1 end,GetChildAt=function() return cell end})
        screen.WBP_BoxPalList=obj({WBP_BoxPalListBase=obj({WBP_BoxPalScrollList=obj({MyBlock=obj({WrapBox_92=wrap})})})})
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_IngameMenu_PalBox_C" then return {screen} end
            return find(name)
        end
        box:Get(1).pal=pal(9,"Alpaca")
        alpaca=box:Get(1).pal
        storage="/Game/Pal/Blueprint/UI/PalStorage/WBP_PalStorageMenu.WBP_PalStorageMenu_C:"
        function open_box()
            buttons={}
            pc.bShowMouseCursor=true
            hooks[storage.."SetupInternal"](menu)
            timers[75]()
            assert(next(root.children))
            timers[900]()
            assert(next(root.children))
        end
        function close_box()
            hooks[storage.."Destruct"](menu)
            assert(not next(root.children) and not next(grid.children))
        end
        function choose_ground()
            buttons["+"]=nil
            click(buttons.Ground)
            assert(buttons["+"] and next(grid.children))
            return buttons["+"]
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("timers[900](); open_box()")


def test_palbox_click_rechecks_filtered_target_and_returns_pal(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        bindings[96]()
        assert(assign_count==0)
        click(buttons.Glider)
        assert(not next(grid.children))
        local stale=choose_ground()
        visual.TargetSlot=box:Get(0)
        click(stale)
        assert(party:Get(5):IsEmpty())
        visual.TargetSlot=box:Get(1)
        timers[300]()
        if not next(grid.children) then choose_ground() end
        click(buttons["+"])
        assert(party:Get(5).pal==alpaca and box:Get(0).pal==wolf and box:Get(1):IsEmpty())
        assert(not next(grid.children) and pc.bShowMouseCursor)
        timers[300]()
        click(buttons.Ground)
        click(buttons.Return)
        timers[400]()
        assert(box:Get(1).pal==alpaca and party:Get(5):IsEmpty())
        close_box()
        assert(pc.bShowMouseCursor)
    """)


def test_palbox_locked_slots_only_allow_return(lua, tmp_path):
    setup_palbox(lua, tmp_path, unlocked=False)
    lua.execute("""
        assert(not buttons.Ground and not buttons.Glider and not next(grid.children))
        party:Get(5).pal=pal(12,"Garm")
        timers[300]()
        click(buttons.Ground)
        assert(buttons.Return and not next(grid.children))
        close_box()
    """)


def test_palbox_debug_unlock_keeps_saddle_check(lua, tmp_path):
    setup_palbox(lua, tmp_path, require_saddle=True)
    lua.execute("""
        assert(buttons.Ground and buttons.Glider)
        click(buttons.Ground)
        assert(not next(grid.children))
        close_box()
    """)


def test_palbox_reopening_cancels_pending_replacement(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        party:Get(5).pal=pal(10,"Garm")
        local previous=party:Get(5).pal
        timers[300]()
        local target=choose_ground()
        click(target)
        assert(timers[400] and party:Get(5).pal==previous)
        close_box()
        open_box()
        timers[400]()
        click(target)
        assert(party:Get(5).pal==previous and box:Get(1).pal==alpaca)
        timers[300]()
        click(choose_ground())
        timers[400]()
        assert(party:Get(5).pal==alpaca and box:Get(1).pal==previous)
        close_box()
    """)


def test_palbox_paging_cancellation_and_changed_party(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local previous=choose_ground()
        visual.TargetSlot=box:Get(0)
        timers[300]()
        assert(buttons["+"]~=previous)
        click(previous)
        assert(party:Get(5):IsEmpty())
        click(buttons.Ground)
        assert(not next(grid.children))
        local plus=choose_ground()
        party:Get(5).pal=pal(14,"Garm")
        click(plus)
        assert(not timers[400] and box:Get(0).pal==wolf)
        timers[300]()
        choose_ground()
        visual.TargetSlot=nil
        timers[300]()
        assert(not next(grid.children))
        close_box()
    """)


def test_palbox_position_uses_last_party_row_and_checks_screen_owner(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local outer=screen.GetOuter
        screen.GetOuter=function() return obj({GetOuter=function() return widget("OtherMenu") end}) end
        hooks[storage.."SetupInternal"](menu)
        timers[75]()
        assert(not next(root.children))
        close_box()
        screen.GetOuter=outer
        local find=StaticFindObject
        local slate=obj({
            GetLocalSize=function(_,row) return row end,
            LocalToAbsolute=function(_,row,point) return {X=210+point.X,Y=602+point.Y} end,
            AbsoluteToLocal=function(_,parent,point) return {X=point.X-40,Y=point.Y-20} end
        })
        function StaticFindObject(path)
            if path:find("SlateBlueprintLibrary") then return slate end
            return find(path)
        end
        screen.WBP_IngameMenu_PalBox_PalList_4.GetCachedGeometry=function() return {X=420,Y=98} end
        root.GetCachedGeometry=function() return {} end
        open_box()
        assert(root.position.X==170 and math.abs(root.position.Y-768.2)<0.01)
        local old=choose_ground()
        local queued={}
        function ExecuteInGameThread(fn) queued[#queued+1]=fn end
        click(old)
        hooks[storage.."Destruct"](menu)
        for _, fn in ipairs(queued) do fn() end
        assert(not next(root.children) and not next(grid.children))
        assert(party:Get(5):IsEmpty() and box:Get(1).pal==alpaca)
    """)
