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
        local function native_array()
            return {Empty=function(s) for i=#s,1,-1 do s[i]=nil end end}
        end
        function container(count)
            local array = native_array()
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
        EObjectFlags={RF_Transient=0x40,RF_MarkAsRootSet=0x80}
        local referencer_class=obj({})
        local rooted_referencers={}
        function StaticFindObject(path)
            if path:find("WidgetBlueprintLibrary") then return lib end
            if path=="/Script/Engine.ObjectReferencer" then return referencer_class end
            return obj({})
        end
        function StaticConstructObject(class, outer, name, flags)
            if class~=referencer_class then return obj({}) end
            local referencer=obj({ReferencedObjects=native_array()})
            if (flags & EObjectFlags.RF_MarkAsRootSet)~=0 then
                rooted_referencers[#rooted_referencers+1]=referencer
            end
            return referencer
        end
        function collect_slots(slots)
            local reachable={}
            for _,slot in ipairs(party.SlotArray) do reachable[slot]=true end
            for _,referencer in ipairs(rooted_referencers) do
                for _,slot in ipairs(referencer.ReferencedObjects) do reachable[slot]=true end
            end
            for _,slot in ipairs(slots) do
                if not reachable[slot] then slot.IsValid=function() return false end end
            end
        end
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
        function RegisterLoadMapPreHook(fn) before_load_map=fn end
        Key={F7=7,F=70,NUM_ZERO=96,NUM_ONE=97,NUM_TWO=98,NUM_THREE=99}
        ModifierKey={ALT=1,CONTROL=2}
        function RegisterKeyBind(k,mods,fn)
            if fn then bindings[k .. ":" .. table.concat(mods, "+")]=fn else bindings[k]=mods end
        end
        function ExecuteInGameThread(fn) fn() end
        function ExecuteInGameThreadWithDelay(ms,fn) timers[ms]=fn end
        local cfg=require("config")
        cfg.language,cfg.require_saddle=cfg.language or "en",false
        assert(cfg.debug_unlock_all)
    """)
    return scripts


@pytest.mark.parametrize("debug_unlock_all", [True, False])
def test_host_assigns_rides_and_evacuates_then_restores_on_reload(lua, tmp_path, debug_unlock_all):
    from test_pickaxe import inventory

    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.execute('require("config").hotkeys.smart={"F","ALT"}')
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
        assert(party:Num()==9 and party:Get(5).pal==wolf)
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
                child.GetParent=function() if self.children[child] then return self end end
                child.RemoveFromParent=function() self.children[child]=nil end
                local slot=obj({SetAnchors=function() end,SetAlignment=function() end,
                    SetPosition=function(_,v) self.position=v end,SetSize=function(_,v) self.size=v end,
                    GetPosition=function() return {X=self.position.X,Y=self.position.Y} end,
                    SetZOrder=function() end})
                child.Slot=slot
                return slot
            end
            return w
        end
        function StaticConstructObject()
            local w=canvas()
            w.Font={}
            w.Background={OutlineSettings={}}
            w.Brush={OutlineSettings={}}
            function w:SetText(value) self.text=value end
            function w:SetFont(value)
                self.Font={FontObject=value.FontObject, Size=value.Size, TypefaceFontName=value.TypefaceFontName}
            end
            function w:SetBrush(value) self.brush=value end
            function w:SetBrushFromTexture(value) self.texture=value end
            function w:SetVisibility(value) self.visibility=value end
            function w:SetRenderTransformPivot(value) self.pivot=value end
            function w:SetRenderScale(value) self.scale=value end
            function w:SetRenderTranslation(value) self.translation=value end
            return w
        end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create=lib.Create
        function lib:Create()
            local w=create()
            w.Text_Main.SetText=function(_,text)
                if text=="Assign" then assign_count=assign_count+1 end
                buttons[text]=w
            end
            w.SetRenderOpacity=function(_,v) w.opacity=v end
            w.SetToolTipText=function(_,v) w.tooltip=v end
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
        native_title=obj({Font={FontObject=obj({}),Size=14,TypefaceFontName="Palbox"}})
        screen.WBP_BoxPalList.WBP_BoxPalListBase.Text_BoxName=native_title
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


def test_palbox_missing_geometry_uses_nonzero_canvas_offsets_and_recovers(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        -- Blueprint geometry can be unavailable while opening. Nested anchor writes may be ignored.
        assert(root.position.X==200 and root.position.Y==716)
        assert(root.size.X==370)
        local find=StaticFindObject
        local viewport={X=3440,Y=1440}
        local layout=obj({GetViewportSize=function() return viewport end,
                          GetViewportScale=function() return 4/3 end})
        function StaticFindObject(path)
            if path:find("WidgetLayoutLibrary") then return layout end
            return find(path)
        end
        timers[300]()
        assert(root.position.X==530 and root.position.Y==716)
        choose_ground()
        assert(root.position.X==530 and root.position.Y==716)
        close_box()
    """)


def test_palbox_uses_native_title_font_round_portraits_and_role_tooltips(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        party:Get(5).pal=pal(14,"Garm")
        timers[300]()
        local panel=next(root.children)
        local labels, portrait={},nil
        for widget in pairs(panel.children) do
            if widget.text then labels[widget.text]=widget end
            if widget.texture then portrait=widget end
        end
        assert(labels["Utility Pals"] and labels.Ground and labels.Glider)
        assert(labels.Ground.Font.TypefaceFontName=="Palbox" and native_title.Font.Size==14)
        assert(portrait and portrait.brush.DrawAs==4 and portrait.visibility==3)
        assert(not labels.Garm and buttons.Ground.tooltip:find("Garm"))
        assert(buttons.Ground.opacity<0.004)
        choose_ground()
        assert(buttons.Return)
        close_box()
    """)


def test_palbox_recovers_when_canvas_ignores_position(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local add=root.AddChildToCanvas
        function root:AddChildToCanvas(child)
            local slot=add(self,child)
            root.position={X=0,Y=0}
            slot.SetPosition=function() end
            slot.GetOffsets=function() return {} end
            slot.SetOffsets=function(_,v)
                root.position={X=v.Left,Y=v.Top}
                root.size={X=v.Right,Y=v.Bottom}
            end
            return slot
        end
        open_box()
        assert(root.position.X==200 and root.position.Y==716 and root.size.X==370)
        choose_ground()
        assert(root.position.Y==716)
        close_box()
    """)


def test_palbox_uses_render_translation_if_canvas_stays_at_origin(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        choose_ground()
        local panel=next(root.children)
        root.position={X=0,Y=0}
        panel.Slot.SetPosition=function() end
        timers[300]()
        assert(next(root.children)==panel and next(grid.children))
        assert(panel.translation.X==200 and panel.translation.Y==716)
        timers[300]()
        assert(next(root.children)==panel)
        click(buttons["+"])
        assert(party:Get(5).pal==alpaca)
        close_box()
    """)


def test_palbox_stays_attached_when_position_readback_is_unavailable(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local add=root.AddChildToCanvas
        function root:AddChildToCanvas(child)
            local slot=add(self,child)
            slot.GetPosition=function() error("unavailable") end
            return slot
        end
        open_box()
        local panel=next(root.children)
        for _=1,20 do timers[300]() end
        assert(next(root.children)==panel and root.position.Y==716)
        choose_ground()
        close_box()
    """)


def test_palbox_recovers_after_temporary_menu_hide(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local previous=choose_ground()
        menu.IsVisible=function() return false end
        timers[300]()
        assert(not next(grid.children))
        menu.IsVisible=function() return true end
        timers[300]()
        assert(next(root.children))
        click(previous)
        assert(party:Get(5):IsEmpty())
        choose_ground()
        close_box()
    """)


def test_palbox_invalid_slate_coordinates_use_viewport_instead_of_disappearing(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local find=StaticFindObject
        local slate=obj({
            GetLocalSize=function() return {X=370,Y=82} end,
            LocalToAbsolute=function(_,_,point) return point end,
            AbsoluteToLocal=function() return {X=0/0,Y=0/0} end
        })
        function StaticFindObject(path)
            if path:find("SlateBlueprintLibrary") then return slate end
            return find(path)
        end
        screen.WBP_IngameMenu_PalBox_PalList_4.GetCachedGeometry=function() return {} end
        root.GetCachedGeometry=function() return {} end
        open_box()
        assert(root.position.X==200 and root.position.Y==716)
        choose_ground()
        close_box()
    """)


def test_palbox_recovers_after_transient_party_read_failure(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local previous=choose_ground()
        local get=party.Get
        party.Get=function() return nil end
        timers[300]()
        party.Get=get
        timers[300]()
        assert(next(root.children))
        click(previous)
        assert(party:Get(5):IsEmpty())
        choose_ground()
        close_box()
    """)


def test_palbox_rebuilds_detached_panel_and_cancels_stale_click(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local old=choose_ground()
        local panel=next(root.children)
        panel:RemoveFromParent()
        timers[300]()
        assert(next(root.children) and next(root.children)~=panel)
        assert(not next(grid.children))
        click(old)
        assert(party:Get(5):IsEmpty())
        choose_ground()
        close_box()
    """)


def test_palbox_suspension_invalidates_pending_swap_even_after_resume(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local occupant=pal(14,"Garm")
        party:Get(5).pal=occupant
        timers[300]()
        click(choose_ground())
        assert(timers[400])
        menu.IsVisible=function() return false end
        timers[300]()
        menu.IsVisible=function() return true end
        timers[300]()
        timers[400]()
        assert(party:Get(5).pal==occupant and box:Get(1).pal==alpaca)
        timers[300]()
        choose_ground()
        close_box()
    """)


@pytest.mark.parametrize("page", ["WBP_Menu_PalList_C", "WBP_MainMenu_Pal_00_C"])
def test_autosave_during_team_menu_keeps_all_four_pals_in_native_slots(lua, tmp_path, page):
    scripts = setup_host(lua, tmp_path)
    lua.globals().page_name = page
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local expected = {}
        for i=5,8 do
            expected[i]=pal(i+20,"Eagle")
            party:Get(i).pal=expected[i]
        end
        local function check_save()
            local saved={}
            for i=0,party:Num()-1 do saved[i]=party:Get(i).pal end
            for i=5,8 do
                assert(saved[i]==expected[i], "autosave lost slot "..i.." (party size "..party:Num()..")")
            end
        end
        check_save()
        local page=widget(page_name)
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](page)
        check_save()
        hooks["/Script/CommonUI.CommonActivatableWidget:DeactivateWidget"](page)
        check_save()
    """)


def test_team_menu_never_truncates_if_the_last_slot_is_unreadable(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local last=party:Get(8)
        function last:IsEmpty() error("unavailable") end
        local page=widget("WBP_MainMenu_Pal_00_C")
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](page)
        assert(party:Num()==9 and party:Get(8)==last)
        before_load_map()
        assert(party:Num()==9 and party:Get(8)==last)
        assert(not require("SmartUtility.ue4ss_adapter").menu_stashed({token=party:GetAddress()}))
    """)


def test_smart_mount_recovers_after_restart_during_team_menu(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute('require("config").hotkeys.smart={"F","ALT"}')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        party:Get(5).pal=wolf
        box:Get(0).pal=nil
        pc.bShowMouseCursor=true
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](widget("WBP_Menu_PalList_C"))
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings["70:1"]()
        assert(not timers[300])
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        pc.bShowMouseCursor=false
        for i=1,10 do timers[900]() end
        bindings["70:1"]()
        assert(timers[300],"Smart Mount stopped accepting input after ClientRestart")
        timers[300]()
        assert(active==5 and party:Get(5).pal==wolf)
    """)


def test_guard_recovers_only_after_team_ui_and_cursor_are_gone(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local page=widget("WBP_Menu_PalList_C")
        local activePage=true
        page.IsActivated=function() return activePage end
        party:Get(5).pal=wolf
        box:Get(0).pal=nil
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](page)
        for i=1,3 do timers[900]() end
        bindings[97]()
        assert(active==-1 and party:Num()==9 and party:Get(5).pal==wolf)
        activePage=false
        pc.bShowMouseCursor=true
        for i=1,3 do timers[900]() end
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        pc.bShowMouseCursor=false
        for i=1,3 do timers[900]() end
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings[97]()
        assert(active==5)
    """)


@pytest.mark.parametrize("leave_menu", ["close", "load_map"])
def test_team_menu_keeps_empty_slots_alive_through_unreal_gc(lua, tmp_path, leave_menu):
    scripts = setup_host(lua, tmp_path)
    lua.globals().leave_menu = leave_menu
    lua.execute('require("config").hotkeys.smart={"F","ALT"}')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local utility={}
        for i=1,4 do utility[i]=party:Get(4+i) end
        local page=widget("WBP_Menu_PalList_C")
        for i=1,2 do
            hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](page)
            assert(party:Num()==5, "team menu can hide empty utility slots")
            collect_slots(utility)
            if leave_menu=="load_map" then
                local player=pc.PlayerState
                pc.PlayerState=nil
                before_load_map()
                pc.PlayerState=player
            else
                hooks["/Script/CommonUI.CommonActivatableWidget:DeactivateWidget"](page)
            end
            assert(party:Num()==9, "team menu failed to restore slots after garbage collection")
            for idx,slot in ipairs(utility) do
                assert(slot:IsValid() and party:Get(4+idx)==slot)
            end
        end
        party:Get(5).pal=wolf
        box:Get(0).pal=nil
        bindings["70:1"]()
        assert(timers[300], "Smart Mount must accept input after restoration")
        timers[300]()
        assert(active==5 and party:Get(5).pal==wolf)
        party.SlotArray:Empty()
        collect_slots(utility)
        for _,slot in ipairs(utility) do
            assert(not slot:IsValid(), "menu guard kept a slot alive after restoration")
        end
    """)


@pytest.mark.parametrize("failure", ["missing_referencer", "interrupted_shrink"])
def test_team_menu_preserves_party_if_slots_cannot_be_hidden(lua, tmp_path, failure):
    scripts = setup_host(lua, tmp_path)
    lua.globals().stash_failure = failure
    lua.execute("""
        if stash_failure=="missing_referencer" then
            local find=StaticFindObject
            function StaticFindObject(path)
                if path~="/Script/Engine.ObjectReferencer" then return find(path) end
            end
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local ground=party:Get(5)
        local original={}
        for idx,slot in ipairs(party.SlotArray) do original[idx]=slot end
        if stash_failure=="interrupted_shrink" then
            local failed=false
            setmetatable(party.SlotArray, {__newindex=function(array,idx,slot)
                if idx==3 and not failed then
                    failed=true
                    error("simulated failure rebuilding combat slots")
                end
                rawset(array,idx,slot)
            end})
        end
        local page=widget("WBP_Menu_PalList_C")
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](page)
        assert(party:Num()==9)
        for idx,slot in ipairs(original) do
            assert(party:Get(idx-1)==slot)
        end
        hooks["/Script/CommonUI.CommonActivatableWidget:DeactivateWidget"](page)
        ground.pal=wolf
        box:Get(0).pal=nil
        bindings[97]()
        assert(active==5 and ground.pal==wolf)
    """)


def test_controller_restart_rearms_missing_poll_and_ignores_old_callback(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local old=timers[900]
        timers[900]=nil
        local restart=hooks["/Script/Engine.PlayerController:ClientRestart"]
        for i=1,8 do restart(pc) end
        assert(timers[900])
        local live=timers[900]
        old()
        assert(timers[900]==live)
        live()
        party:Get(5).pal=wolf
        bindings[97]()
        assert(active==5)
    """)


def test_left_alt_taps_summon_once_and_ignore_menu_and_shortcut_chords(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute("""
        function LoopInGameThreadWithDelay(ms,fn) read_alt=fn end
        keys={}
        function pc:IsInputKeyDown(key) return keys[key.KeyName] or false end
        function tap()
            keys.LeftAlt=true
            read_alt()
            read_alt()
            keys.LeftAlt=false
            read_alt()
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        party:Get(5).pal=wolf
        party:Get(7).pal=pal(12,"JetDragon")
        box:Get(0).pal=nil
        assert(read_alt and not bindings["70:1"])
        read_alt()
        keys.RightAlt=true
        read_alt()
        keys.RightAlt=false
        read_alt()
        pc.bShowMouseCursor=true
        tap()
        pc.bShowMouseCursor=false
        keys.LeftControl=true
        tap()
        keys.LeftControl=false
        keys.LeftAlt=true
        read_alt()
        keys.Tab=true
        read_alt()
        keys.Tab=false
        keys.LeftAlt=false
        read_alt()
        assert(not timers[300] and active==-1)
        keys.LeftAlt=true
        for i=1,10 do read_alt() end
        assert(not timers[300])
        keys.LeftAlt=false
        read_alt()
        read_alt()
        assert(timers[300] and active==-1)
        timers[300]()
        timers[350]()
        assert(active==5 and riding)
        tap()
        assert(active==-1 and not riding)
        tap()
        tap()
        timers[300]()
        timers[350]()
        assert(active==7 and riding)
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        timers[900]()
        tap()
        assert(active==-1 and not riding)
    """)


def test_smart_mount_after_palbox_closed_without_destruct(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        party:Get(5).pal=wolf
        box:Get(0).pal=nil
        menu.IsVisible=function() return false end
        pc.bShowMouseCursor=false
        timers[300]()
        timers[900]()
        bindings[97]()
        assert(active==5,"stale Palbox prevented gameplay shortcuts")
    """)
