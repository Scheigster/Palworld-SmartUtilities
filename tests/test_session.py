import json
import pytest
from fake_engine import setup_host


@pytest.mark.parametrize("debug_unlock_all", [True, False])
def test_host_rides_then_restores_from_active_mirror(lua, tmp_path, debug_unlock_all):
    from test_mount_recall import enable_mount_actions
    from tool_host import inventory

    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.execute('require("config").hotkeys.smart={"G","ALT"}')
    if not debug_unlock_all:
        lua.execute('require("config").debug_unlock_all = false')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        assert(not bindings[96] and not bindings["96:2+1"])
        party:Get(5).pal,box:Get(0).pal=wolf,nil
    """)
    if not debug_unlock_all:
        lua.execute("""
            bindings[72]()
            assert(active==-1)
            assert(loadout:Num()==10)
            for i=6,9 do assert(loadout:Get(i):IsEmpty()) end
        """)
        return
    lua.execute("""
        local open=hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"]
        local close=hooks["/Script/CommonUI.CommonActivatableWidget:DeactivateWidget"]
        open(widget("WBP_InGameMainMenu_C"))
        assert(party:Num()==9)
        open(widget("WBP_Menu_PalList_C"))
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings[72]()
        assert(active==-1)
        close(widget("WBP_Menu_PalList_C"))
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings[72]()
        arena=obj({GetLocalPlayerSequencer=function()
            return obj({CurrentSequence=obj({GetFullName=function() return "BP_ArenaSequence_InBattle_C" end})})
        end})
        timers[900]()
        timers[50]()
        bindings[72]()
        assert(active==-1 and not riding)
        arena=nil
        timers[900]()
        bindings[72]()
        timers[50]()
        assert(riding and active==5 and selected==2)
        active,riding=-1,false
        box:Get(0).pal=wolf
    """)
    (tmp_path / "shared/SmartUtilities_state_store.json").write_text(
        json.dumps({"a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3"}}}})
    )
    enable_mount_actions(lua)
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff() riding=false return true end
        party=container(9)
        party:Get(0).pal=combat
        timers[900]()
        assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty() and party:Get(0).pal==combat)
        party:Get(7).pal=pal(12,"JetDragon")
        bindings["71:1"]()
        assert(active==-1)
        bindings["71:1"]()
        timers[300]()
        timers[50]()
        assert(active==7 and riding and selected==2)
        bindings[72]()
        timers[50]()
        assert(gesture.slot==7 and not riding)
        finish_return(mount,party:Get(7).pal)
        timers[50]()
        timers[50]()
        assert(active==5 and riding and selected==2)
        bindings["71:1"]()
        assert(active==5 and riding and gesture.slot==7)
        timers[300]()
        timers[50]()
        assert(gesture.slot==5)
        finish_return(mount,wolf)
        assert(active==-1 and not riding)
        party:Get(5).pal=pal(44,"Garm")
        party:Get(5).pal.TryGetIndividualParameter=function() return obj({SaveParameter={CharacterID="Garm",HP={Value=0}}}) end
        bindings[72]()
        assert(active==-1)
    """)


def setup_palbox(lua, tmp_path, *, unlocked=True, require_saddle=False, retiring=False):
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
                local slot=obj({SetAnchors=function() end,SetAlignment=function(_,v) child.alignment=v end,
                    SetAutoSize=function(_,v) child.auto_size=v end,
                    SetPosition=function(s,v) s.position=v self.position=v child.position=v end,
                    SetSize=function(_,v) self.size=v child.size=v end,
                    GetPosition=function(s) return {X=s.position.X,Y=s.position.Y} end,
                    SetZOrder=function() end})
                child.Slot=slot
                return slot
            end
            return w
        end
        local construct=StaticConstructObject
        function StaticConstructObject(class,...)
            if class and class==StaticFindObject("/Script/Engine.ObjectReferencer") then return construct(class,...) end
            local w=canvas()
            w.Font={}
            w.WidgetStyle={Font={},ColorAndOpacity={}}
            w.Background={OutlineSettings={}}
            w.Brush={OutlineSettings={}}
            function w:SetText(value) self.text=value end
            function w:SetHintText(value) self.hint=value end
            function w:GetText() return {ToString=function() return self.text or "" end} end
            function w:SetColorAndOpacity(value) self.tint=value end
            function w:SetFont(value)
                self.Font={FontObject=value.FontObject, Size=value.Size, TypefaceFontName=value.TypefaceFontName,
                    FontMaterial=value.FontMaterial, LetterSpacing=value.LetterSpacing}
            end
            function w:SetBrush(value) self.brush=value end
            function w:SetBrushColor(value) self.color=value end
            function w:SetPercent(value) self.percent=value end
            function w:SetBrushFromTexture(value) self.texture=value end
            function w:GetCachedGeometry() return self end
            function w:SetVisibility(value) self.visibility=value end
            function w:SetRenderTransformAngle(value) self.angle=value end
            function w:SetRenderTransformPivot(value) self.pivot=value end
            function w:SetRenderScale(value) self.scale=value end
            function w:SetRenderTranslation(value) self.translation=value end
            return w
        end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local lookup = StaticFindObject
        local teamClass, windowClass = obj({}), obj({})
        local saddle="T_itemicon_Essential_SkillUnlock_Saddle"
        saddle_texture=obj({})
        function check_crossed_saddle(icon)
            assert(icon.texture==saddle_texture and icon.visibility==3 and not icon.tint)
            for w in pairs(icon:GetParent().children) do
                if w.angle==-45 and w.color.R>w.color.G and w.position.X==icon.position.X
                    and w.position.Y==icon.position.Y+(icon.size.Y-w.size.Y)/2 and w.size.X==icon.size.X then
                    return
                end
            end
            error("missing red diagonal on saddle")
        end
        skill_icons={}
        for _,id in ipairs({"017","019","018","008"}) do
            local asset="T_icon_skill_pal_"..id
            skill_icons["/Game/Pal/Texture/UI/InGame/SkillIcon/"..asset.."."..asset]=obj({skill=id})
        end
        local layout=obj({GetMousePositionOnPlatform=function() return {X=1,Y=1} end})
        local slate=obj({IsUnderLocation=function(_,geometry) return geometry==under_mouse end})
        local teamName = "WBP_IngameMenu_PalBox_PalList"
        teamPath = "/Game/Pal/Blueprint/UI/UserInterface/IngameMenu/PalBox/"..teamName.."."..teamName.."_C:"
        boxPath = "/Game/Pal/Blueprint/UI/Thumbnails/Character/Base/WBP_PalCharacterSlotButtonBase.WBP_PalCharacterSlotButtonBase_C:"
        function StaticFindObject(path)
            if path..":"==teamPath then return teamClass end
            if path:find("/SkillIcon/") then return skill_icons[path] end
            if path=="/Game/Others/InventoryItemIcon/Texture/"..saddle.."."..saddle then return saddle_texture end
            if path:find("SlateBlueprintLibrary") then return slate end
            if path:find("WidgetLayoutLibrary") then return layout end
            if path=="/Game/Pal/Texture/UI/Main_Menu/T_btn_close.T_btn_close" then return close_texture end
            if path:find("WBP_PalCommonWindow_C") then return windowClass end
            if path:find("KismetInputLibrary") then
                return obj({
                    PointerEvent_GetEffectingButton=function(_,event) return {KeyName=event.key} end,
                    GetModifierKeysState=function() return {shift=shift_held} end,
                    ModifierKeysState_IsShiftDown=function(_,state) return state.shift == true end,
                })
            end
            return lookup(path)
        end
        team={}
        Key.ESCAPE=27
        left={key="LeftMouseButton"}
        function lib:IsDragDropping() return operation~=nil end
        function lib:GetDragDroppingContent() return operation end
        local create=lib.Create
        function lib:Create(_,cls)
            if cls==teamClass then
                local w=widget(teamName.."_C")
                function w:SetEnableDragDrop(enabled) self.bEnableDragDrop=enabled end
                function w:IsHovered() return self==hovered end
                function w:SetRenderOpacity(v)
                    self.opacity=v
                    team[self.TargetSlot:GetSlotIndex()]=self
                end
                function w:SetToolTipText(v) self.tooltip=v end
                return w
            end
            if cls==windowClass then
                window=widget("WBP_PalCommonWindow_C")
                return window
            end
            local w=create()
            function w:IsHovered() return self==hovered end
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
        close_texture=obj({})
        detail=obj({displays=0,clears=0})
        function detail:GetBindedHandle(out) out.targetHandle=self.handle end
        function detail:SetEmpty() self.handle=nil self.clears=self.clears+1 end
        screen.WBP_IngameMenu_PalBox_PalDetail=detail
        screen["Display Pal Detail"]=function(self,slot,kind)
            assert(self==screen and slot==(kind==0 and party or box):Get(slot:GetSlotIndex()))
            detail.kind=kind
            detail.handle=slot:GetHandle()
            detail.displays=detail.displays+1
            local hook=hooks[teamPath:gsub("_PalList","").."Display Pal Detail"]
            if hook then hook(self,slot,kind) end
        end
        function screen:OnHoveredPartySlot_Internal(slot)
            menu.CachedLastHoveredSlot=slot
            menu.enters=(menu.enters or 0)+1
            self["Display Pal Detail"](self,slot,0)
        end
        function screen:OnUnhoveredPartySlot_Internal()
            menu.CachedLastHoveredSlot=nil
            menu.exits=(menu.exits or 0)+1
            detail:SetEmpty()
        end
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
            assert(next(root.children))
            timers[16]()
            timers[16]()
            timers[900]()
            assert(next(root.children))
        end
        function close_box()
            hooks[storage.."Destruct"](menu)
            assert(not next(root.children) and not next(grid.children))
        end
        function press_role(index,key)
            local w=assert(team[index], "missing utility slot")
            local event={key=key or "LeftMouseButton"}
            hooks[teamPath.."OnPreviewMouseButtonDown"](w,{},event)
            hooks[teamPath.."OnMouseButtonUp"](w,{},event)
        end
        function drag_box()
            operation=obj({Payload=cell,DefaultDragVisual=obj({})})
            hooks[boxPath.."OnDragDetected"](cell,{},left,operation)
        end
        function drag_role(index)
            local w=assert(team[index])
            hooks[teamPath.."OnPreviewMouseButtonDown"](w,{}, {key="LeftMouseButton"})
            assert(w.bEnableDragDrop and not w.TargetSlot:IsEmpty())
            local icon=widget("WBP_PalCommonCharacterSlotButton_C")
            operation=obj({Payload=icon,DefaultDragVisual=icon})
            hooks[teamPath.."OnDragDetected"](w,{},left,operation)
            assert(operation.Payload~=icon and operation.DefaultDragVisual==icon)
        end
        function drop_box(target)
            visual.TargetSlot=target
            hooks[boxPath.."OnDrop"](cell,{},left,operation)
            operation=nil
        end
        function drop_role(index)
            local w=assert(team[index])
            assert(w.bEnableDragDrop==false,"vanilla would also click both slots")
            hooks[teamPath.."OnDrop"](w,{},left,operation)
            operation=nil
        end
        function corners(index, expected)
            hovered=team[index]
            timers[16]()
            local count, color=0,nil
            for w in pairs(next(root.children).children) do
                if w.visibility==3 and not w.angle and w.color and w.size and math.min(w.size.X,w.size.Y)==3
                    and math.max(w.color.R,w.color.G,w.color.B)>0.6 and w.color.A==1 then
                    count,color=count+1,w.color
                end
            end
            assert(count==(expected or 8),"unexpected number of Lua corner strokes: "..count)
            return color
        end
        function choose_ground()
            buttons.Alpaca=nil
            press_role(5)
            assert(window and buttons.Alpaca and not next(grid.children) and not buttons["+"])
            return buttons.Alpaca
        end
    """)
    if retiring:
        lua.execute('require("config").utility_pals=false; party:Get(5).pal,box:Get(0).pal=wolf,nil')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("timers[900](); open_box()")


@pytest.mark.parametrize("camp", [True, False])
def test_palbox_navigation_connects_the_last_preset_to_utility_slots(lua, tmp_path, camp):
    setup_palbox(lua, tmp_path)
    lua.globals().camp = camp
    lua.execute("""
        close_box()
        local function button()
            local b=obj({})
            function b:SetNavigationRuleExplicit(dir,target) self[dir]=target end
            function b:SetNavigationRuleBase(dir,rule) self[dir]=rule end
            return b
        end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create=lib.Create
        function lib:Create(...)
            local w=create(self,...)
            w.WBP_PalInvisibleButton=button()
            return w
        end
        local preset,batch,top=button(),button(),button()
        screen.WBP_IngameMenu_PalBox_PalList_0=obj({WBP_PalInvisibleButton=top})
        screen.WBP_CommonButton_Preset=obj({WBP_PalInvisibleButton=preset,IsVisible=function() return true end})
        screen.WBP_CommonButton_Preset_1=obj({WBP_PalInvisibleButton=batch,IsVisible=function() return camp end})
        screen.SizeBox_PresetButton_1=screen.WBP_CommonButton_Preset_1
        open_box()
        local last=camp and batch or preset
        local cursor=last[3]
        assert(top[2]==team[5].WBP_PalInvisibleButton, "Up from the first Pal skipped the utility row")
        for i=5,8 do
            assert(cursor==team[i].WBP_PalInvisibleButton and cursor[2]==last)
            assert(cursor[3]==top)
            cursor=cursor[1]
        end
        assert(team[8].WBP_PalInvisibleButton[0]==team[7].WBP_PalInvisibleButton)
        close_box()
        assert(last[3]==0 and top[2]==0)
        local other=button()
        top.Navigation=obj({Up={Rule=1}})
        top[2]=other
        open_box()
        assert(top[2]==other, "overrode an existing navigation rule")
        close_box()
        assert(top[2]==other)
    """)


def test_picker_routes_focus_across_pages_and_back_to_the_invoking_slot(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        require("SLib.input").gamepad=function() return true end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create=lib.Create
        function lib:Create(...)
            local w=create(self,...)
            w.ArrowHover=obj({SetVisibility=function() end})
            function w:SetVisibility(v) self.visibility=v end
            function w:SetRenderScale(v) self.scale=v end
            function w:SetNavigationRuleExplicit(dir,dest) self[dir]=dest end
            function w:SetNavigationRuleBase(dir,rule) self[dir]=rule end
            function w:SetUserFocus(player) assert(player==pc) focused=self end
            return w
        end
        local find,all,construct=StaticFindObject,FindAllOf,StaticConstructObject
        local dialogClass=obj({})
        local utility=obj({GetHUDService=function() return obj({}) end})
        function utility:DialogWithParameter(player,param)
            local art=obj({SetVisibility=function() end})
            local root=obj({GetChildAt=function() return art end})
            dialog=obj({Parameter=param,WidgetTree=obj({RootWidget=root}),WBP_CommonPopupWindow=art,
                IsVisible=function() return not dismissed end,GetOwningPlayer=function() return player end,
                OnCancelAction=function() dismissed=true end})
        end
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then return utility end
            if path=="/Script/Pal.PalDialogParameterDialog" then return dialogClass end
            return find(path)
        end
        function StaticConstructObject(cls,...)
            if cls==dialogClass then return obj({SetParameters=function() end}) end
            return construct(cls,...)
        end
        function FindAllOf(cls)
            if cls=="WBP_PalDialog_C" then return {dialog} end
            return all(cls)
        end
        box=container(8)
        for i=0,7 do box:Get(i).pal=pal(100+i,"Garm") end
        timers[300]()
        press_role(5)
        timers[16]()
        assert(dialog and focused and focused[2]==buttons.Name)
        local first=focused
        for i=1,6 do focused=focused[3] end
        assert(focused==buttons[">"] and first[1]==focused)
        click(focused)
        timers[16]()
        assert(focused~=first and focused[0]==buttons["<"])
        local filter=assert(buttons["Hide unsaddled mounts"])
        assert(buttons["<"][1]==filter)
        click(filter)
        timers[16]()
        assert(focused==buttons["Hide unsaddled mounts"] and focused[2]==buttons.Stamina)
        click(focused)
        timers[16]()
        assert(focused[2]==buttons.Name and focused[1]==buttons[">"])
        dialog:OnCancelAction()
        timers[16]()
        timers[50]()
        assert(focused==team[5] and party:Get(5):IsEmpty())
        dismissed=false
        press_role(5)
        timers[16]()
        click(focused)
        timers[300]()
        timers[16]()
        assert(dismissed and focused==team[5] and not party:Get(5):IsEmpty())
        close_box()
    """)


def test_idle_palbox_skips_party_details_but_detects_moves_and_failed_reads(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local reads=0
        local read=combat.TryGetIndividualParameter
        function combat:TryGetIndividualParameter()
            reads=reads+1
            return read(self)
        end
        for i=1,10 do timers[300]() end
        assert(reads>0 and reads<=2, reads)
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        timers[300]()
        hovered=team[5]
        timers[16]()
        assert(detail.handle==wolf)
        local get=party.Get
        function party:Get(i) if i~=5 then return get(self,i) end end
        timers[300]()
        assert(not next(root.children))
        party.Get=get
        timers[300]()
        assert(next(root.children))
        close_box()
    """)


def test_palbox_builds_in_batches_and_discards_unfinished_views(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        team={}
        hooks[storage.."SetupInternal"](menu)
        assert(not next(team))
        timers[16]()
        assert(team[5] and not team[8])
        close_box()
        timers[16]()
        assert(not team[8])
        team={}
        hooks[storage.."SetupInternal"](menu)
        timers[16]()
        local previous=box
        box=container(2)
        timers[16]()
        assert(not team[8] and not next(root.children))
        box=previous
        close_box()
        open_box()
        assert(team[5] and team[6] and team[7] and team[8])
    """)


def test_palbox_leaves_native_setup_frame_before_reading_the_party(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        ProcessEventAvailable,EngineTickAvailable=true,true
        EGameThreadMethod={ProcessEvent=0,EngineTick=1}
        local pending={}
        function ExecuteInGameThread(fn, method) pending[method]=fn end
        hooks[storage.."SetupInternal"](menu)
        assert(not pending[0] and not next(root.children))
        assert(pending[1])()
        assert(next(root.children))
    """)


def test_palbox_opens_before_periodic_poll(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local queue={}
        ProcessEventAvailable=true
        EGameThreadMethod={ProcessEvent=0}
        function ExecuteInGameThread(fn, method)
            assert(method==0)
            queue[#queue+1]=fn
        end
        local reads=0
        local get=box.Get
        function box:Get(i) reads=reads+1 return get(self,i) end
        hooks[storage.."SetupInternal"](menu)
        assert(not next(root.children) and #queue==1)
        queue[1]()
        assert(next(root.children), "Palbox visible without utility slots")
        assert(not timers[75] and reads==0, "redundant wake or Palbox scan")
    """)


def test_palbox_open_drops_stale_views_and_retries_only_an_unready_screen(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local queue={}
        function ExecuteInGameThread(fn) queue[#queue+1]=fn end
        local open=hooks[storage.."SetupInternal"]
        open(menu)
        close_box()
        open(menu)
        queue[1]()
        assert(not next(root.children))
        screen.IsVisible=function() return false end
        queue[#queue]()
        assert(not next(root.children))
        screen.IsVisible=function() return true end
        assert(timers[75])()
        assert(next(root.children))
    """)


def test_palbox_open_rechecks_the_storage_container(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        local queue={}
        function ExecuteInGameThread(fn) queue[#queue+1]=fn end
        hooks[storage.."SetupInternal"](menu)
        box=container(2)
        queue[1]()
        assert(not next(root.children) and not timers[75])
    """)


def test_palbox_utility_hover_delegates_actions_to_party_slot_until_exit(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        party:Get(5).pal,box:Get(1).pal=alpaca,nil
        timers[300]()
        hovered=team[5]
        timers[16]()
        timers[16]()
        assert(menu.CachedLastHoveredSlot==party:Get(5) and menu.enters==1)
        assert(detail.handle==alpaca and detail.displays==1)
        press_role(5,"RightMouseButton")
        assert(not timers[400] and party:Get(5).pal==alpaca,"duplicate move outside vanilla")
        hovered=team[6]
        timers[16]()
        assert(not menu.CachedLastHoveredSlot and menu.exits==1 and detail.clears==1)
        hovered=team[5]
        timers[16]()
        screen:OnHoveredPartySlot_Internal(party:Get(0))
        hovered=nil
        timers[16]()
        assert(menu.CachedLastHoveredSlot==party:Get(0) and menu.exits==1 and detail.handle==combat)
        close_box()
    """)


def test_palbox_preserves_preview_and_right_click_if_party_event_has_no_listener(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        function screen:OnHoveredPartySlot_Internal() end
        party:Get(5).pal,box:Get(1).pal=alpaca,nil
        timers[300]()
        hovered=team[5]
        timers[16]()
        assert(detail.handle==alpaca and not menu.CachedLastHoveredSlot)
        press_role(5,"RightMouseButton")
        assert(not window and not buttons.Return)
        timers[400]()
        assert(party:Get(5):IsEmpty() and box:Get(1).pal==alpaca and box:Get(0).pal==wolf)
        close_box()
    """)


def test_palbox_full_right_click_and_incompatible_reverse_drop_do_not_recall(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local old=pal(18,"Garm")
        party:Get(5).pal,box:Get(1).pal,active=old,pal(20,"Eagle"),5
        timers[300]()
        press_role(5,"RightMouseButton")
        assert(not timers[400] and active==5 and party:Get(5).pal==old)
        timers[300]()
        drag_role(5)
        drop_box(box:Get(1))
        assert(not timers[400] and active==5 and party:Get(5).pal==old)
        close_box()
    """)


def test_palbox_rechecks_native_target_after_dispatch_and_before_swap(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        party:Get(5).pal,box:Get(1).pal=alpaca,nil
        timers[300]()
        local dispatch,queued=ExecuteInGameThread,{}
        function ExecuteInGameThread(fn) queued[#queued+1]=fn end
        drag_role(5)
        drop_box(box:Get(1))
        visual.TargetSlot=box:Get(0)
        assert(#queued==1)
        queued[1]()
        assert(not timers[400] and party:Get(5).pal==alpaca)
        ExecuteInGameThread=dispatch
        timers[16]()
        drag_role(5)
        drop_box(box:Get(1))
        local other=pal(18,"Garm")
        box:Get(1).pal=other
        timers[400]()
        assert(party:Get(5).pal==alpaca and box:Get(1).pal==other)
        close_box()
    """)


def test_palbox_drag_feedback_matches_drop_and_only_swaps_compatible_pals(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local old=pal(22,"Garm")
        party:Get(5).pal=old
        timers[300]()
        corners(5,0) -- The native team button already shows blue focus corners.
        drag_box()
        local green=corners(5)
        assert(green.G>green.R and green.G>green.B)
        local red=corners(7)
        assert(red.R>red.G and red.R>red.B)
        drop_role(7)
        assert(not timers[400] and party:Get(7):IsEmpty() and box:Get(1).pal==alpaca)
        drag_box()
        drop_role(5)
        assert(timers[400] and party:Get(5).pal==old)
        timers[400]()
        assert(party:Get(5).pal==alpaca and box:Get(1).pal==old and box:Get(0).pal==wolf)
        assert(not window)
        close_box()
    """)


@pytest.mark.parametrize("base_palbox", [False, True])
def test_palbox_drag_feedback_without_slate_hover_or_cached_geometry(lua, tmp_path, base_palbox):
    setup_palbox(lua, tmp_path)
    lua.globals().base_palbox = base_palbox
    lua.execute("""
        local lookup = StaticFindObject
        if base_palbox then
            screen.SizeBox_PresetButton_1=obj({IsVisible=function() return true end})
        end
        local pointer={X=250,Y=base_palbox and 864 or 785}
        local layout=obj({GetMousePositionOnViewport=function() return pointer end,
            GetViewportSize=function() return {X=1920,Y=1080} end,
            GetViewportScale=function() return 1 end})
        function StaticFindObject(path)
            if path:find("WidgetLayoutLibrary") then return layout end
            return lookup(path)
        end
        timers[300]()
        drag_box()
        local green=corners(nil)
        assert(green.G>green.R and green.G>green.B)
        pointer.X=426
        local red=corners(5) -- A stale Slate hover must not win over the cursor.
        assert(red.R>red.G and red.R>red.B)
        pointer.Y=base_palbox and 730 or 900
        corners(5,0)
        assert(not timers[400] and party:Get(5):IsEmpty())
        close_box()
    """)


def test_palbox_drag_converts_controller_pixels_to_scaled_canvas(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lookup = StaticFindObject
        local layout=obj({GetMousePositionOnViewport=function() return {X=0/0,Y=math.huge} end,
            GetViewportSize=function() return {X=1440,Y=810} end,
            GetViewportScale=function() return 1.5 end,
            GetViewportWidgetGeometry=function() return {} end})
        local slate=obj({LocalToAbsolute=function(_,_,p) return {X=p.X+100,Y=p.Y+200} end,
            AbsoluteToLocal=function(_,_,p) return {X=p.X-300,Y=p.Y-200} end})
        function root:GetCachedGeometry() return {} end
        function StaticFindObject(path)
            if path:find("WidgetLayoutLibrary") then return layout end
            if path:find("SlateBlueprintLibrary") then return slate end
            return lookup(path)
        end
        function pc:GetMousePosition(x,y) x.LocationX,y.LocationY=490,590 return true end
        timers[300]()
        drag_box()
        local green=corners(nil)
        assert(green.G>green.R)
        function slate:AbsoluteToLocal() return {X=0/0,Y=0/0} end
        function pc:GetMousePosition(x,y) x.LocationX,y.LocationY=320,590 return true end
        local red=corners(nil)
        assert(red.R>red.G)
        operation=nil
        corners(nil,0)
        close_box()
    """)


def test_palbox_highlight_copies_the_box_frame_without_rebinding_the_slot(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local brush={}
        cell.FocusedFrame=obj({Brush=brush,ColorAndOpacity={}})
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        timers[300]()
        hovered=team[5]
        timers[16]()
        local frame
        for w in pairs(next(root.children).children) do
            if w.brush==brush and w.visibility==3 then frame=w end
        end
        assert(frame and frame.tint.B>frame.tint.R and detail.handle==wolf)
        hovered=nil
        timers[16]()
        assert(frame.visibility==1)
        drag_box()
        hovered=team[5]
        timers[16]()
        assert(frame.visibility==3 and frame.tint.G>frame.tint.B)
        assert(visual.TargetSlot==box:Get(1))
        close_box()
    """)


def test_palbox_drag_tracks_live_operation_when_drag_flag_flickers(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        drag_box()
        function lib:IsDragDropping() return false end
        local green=corners(5)
        assert(green.G>green.R)
        function lib:IsDragDropping() return true end
        local red=corners(7)
        assert(red.R>red.G)
        bindings[27]()
        corners(5,0)
        drop_role(5)
        assert(party:Get(5):IsEmpty())
        close_box()
    """)


def test_palbox_slate_payload_and_geometry_when_drag_out_parameter_is_missing(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lookup = StaticFindObject
        local layout = obj({GetMousePositionOnPlatform=function() return {X=310,Y=570} end})
        local slate = obj({IsUnderLocation=function(_,g,point)
            return g==team[5] and point.X==310 and point.Y==570
        end})
        function StaticFindObject(path)
            if path:find("SlateBlueprintLibrary") then return slate end
            if path:find("WidgetLayoutLibrary") then return layout end
            return lookup(path)
        end
        timers[300]()
        for _,w in pairs(team) do function w:GetCachedGeometry() return self end end
        operation=obj({Payload=cell,DefaultDragVisual=obj({})})
        hooks[boxPath.."OnDragDetected"](cell,{},left,nil)
        local color=corners(nil)
        assert(color.G>color.R and color.G>color.B)
        drop_role(5)
        assert(party:Get(5).pal==alpaca and box:Get(1):IsEmpty())
        timers[300]()
        local w=team[5]
        hooks[teamPath.."OnPreviewMouseButtonDown"](w,{}, {key="LeftMouseButton"})
        local visual=obj({WBP_PalCommonCharacterSlot=obj({TargetSlot=party:Get(5)})})
        operation=obj({Payload=visual,DefaultDragVisual=visual})
        hooks[teamPath.."OnDragDetected"](w,{},left,nil)
        timers[16]()
        assert(operation.Payload~=visual and operation.DefaultDragVisual==visual)
        drop_box(box:Get(1))
        timers[400]()
        assert(box:Get(1).pal==alpaca)
        close_box()
    """)


def test_palbox_drag_between_combat_and_utility_slots(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local mount=pal(15,"Garm")
        party:Get(0).pal=mount
        timers[300]()
        local row=obj({TargetSlot=party:Get(0)})
        local icon=obj({WBP_PalCommonCharacterSlot=obj({TargetSlot=row.TargetSlot})})
        operation=obj({Payload=icon,DefaultDragVisual=icon})
        hooks[teamPath.."OnDragDetected"](row,{},left,nil)
        local green=corners(5)
        assert(green.G>green.R and operation.Payload==icon)
        drop_role(5)
        timers[400]()
        assert(party:Get(0):IsEmpty() and party:Get(5).pal==mount)
        timers[300]()
        drag_role(5)
        hooks[teamPath.."OnDrop"](row,{},left,operation)
        timers[400]()
        assert(party:Get(0).pal==mount and party:Get(5):IsEmpty())
        assert(box:Get(0).pal==wolf and box:Get(1).pal==alpaca)
        close_box()
    """)


@pytest.mark.parametrize("scenario", ["swap", "wrong_icon", "changed"])
def test_palbox_drag_from_combat_checks_source_and_payload(lua, tmp_path, scenario):
    setup_palbox(lua, tmp_path)
    lua.globals().scenario = scenario
    lua.execute("""
        local mount,old=pal(15,"Garm"),pal(16,"Alpaca")
        party:Get(4).pal,party:Get(5).pal=mount,old
        timers[300]()
        local row=obj({TargetSlot=party:Get(4)})
        local slot=scenario=="wrong_icon" and box:Get(1) or row.TargetSlot
        local icon=obj({WBP_PalCommonCharacterSlot=obj({TargetSlot=slot})})
        operation=obj({Payload=icon,DefaultDragVisual=icon})
        hooks[teamPath.."OnDragDetected"](row,{},left,operation)
        if scenario=="changed" then row.TargetSlot=party:Get(0) end
        drop_role(5)
        if scenario=="swap" then
            timers[400]()
            assert(party:Get(4).pal==old and party:Get(5).pal==mount)
        else
            assert(not timers[400] and party:Get(4).pal==mount and party:Get(5).pal==old)
        end
        close_box()
    """)


@pytest.mark.parametrize("scenario", ["swap", "incompatible", "changed", "respawned"])
def test_palbox_drop_on_occupied_combat_slot(lua, tmp_path, scenario):
    setup_palbox(lua, tmp_path)
    lua.globals().scenario = scenario
    lua.execute("""
        local mount,old=pal(15,"Garm"),pal(16,"Alpaca")
        party:Get(5).pal=old
        if scenario~="incompatible" then party:Get(0).pal=mount end
        active,riding=0,true
        timers[300]()
        drag_role(5)
        hooks[teamPath.."OnDrop"](obj({TargetSlot=party:Get(0)}),{},left,operation)
        if scenario=="incompatible" then
            assert(not timers[400] and active==0 and riding)
            assert(party:Get(0).pal==combat and party:Get(5).pal==old)
        else
            assert(active==-1 and not riding)
            if scenario=="changed" then party:Get(0).pal=combat end
            if scenario=="respawned" then active=0 end
            timers[400]()
            if scenario=="swap" then
                assert(party:Get(0).pal==old and party:Get(5).pal==mount)
            else
                assert(party:Get(5).pal==old)
                assert(party:Get(0).pal==(scenario=="changed" and combat or mount))
            end
        end
        close_box()
    """)


def test_palbox_hybrid_swap_validates_both_roles_and_updates_both_slots(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local hybrid,flyer=pal(15,"IceHorse"),pal(16,"HawkBird")
        party:Get(5).pal,party:Get(7).pal=hybrid,flyer
        timers[300]()
        drag_role(5)
        local red=corners(7)
        assert(red.R>red.G)
        drop_role(7)
        assert(not timers[400] and party:Get(5).pal==hybrid and party:Get(7).pal==flyer)
        local second=pal(17,"BlackGriffon")
        party:Get(7).pal=second
        timers[300]()
        drag_role(5)
        local green=corners(7)
        assert(green.G>green.R)
        drop_role(7)
        timers[400]()
        assert(party:Get(5).pal==second and party:Get(7).pal==hybrid)
        assert(party:Get(0).pal==combat and box:Get(1).pal==alpaca and box:Get(0).pal==wolf)
        close_box()
    """)
    saved = next(iter(json.loads((tmp_path / "shared/SmartUtilities_state_store.json").read_text()).values()))
    assert next(iter(saved.values()))["slots"] == {"ground_mount": "17-1-2-3", "flying_mount": "15-1-2-3"}


def setup_worker_camp(lua):
    lua.execute("""
        workers=container(4)
        campId,pointId={A=1,B=2,C=3,D=4},{A=5,B=6,C=7,D=8}
        local camp=obj({WorkerDirector=obj({CharacterContainer=workers}),
            GetId=function() return campId end,
            GetOwnerMapObjectInstanceId=function() return pointId end})
        pc.Pawn.InsideBaseCampCheckComponent=obj({GetInsideBaseCampModel=function() return camp end})
        function set_workers(container) camp.WorkerDirector.CharacterContainer=container end
        local net=pc.Transmitter:GetCharacterContainer()
        function net:GetOwner() return pc.Transmitter end
        baseNet=obj({})
        function pc.Transmitter:GetBaseCamp() return baseNet end
        function baseNet:RequestSwapWorkerSlot_ToServer(base,from,to,point)
            assert(base==campId and point==pointId)
            from.pal,to.pal=to.pal,from.pal
        end
    """)


def setup_base_palbox(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    setup_worker_camp(lua)


def test_palbox_base_pal_round_trip_with_full_storage(lua, tmp_path):
    setup_base_palbox(lua, tmp_path)
    lua.execute("""
        local worker=pal(12,"Garm")
        local slot=workers:Get(3)
        slot.pal=worker
        visual.TargetSlot=slot
        drag_box()
        local red=corners(7)
        assert(red.R>red.G and red.R>red.B)
        local green=corners(5)
        assert(green.G>green.R and green.G>green.B)
        drop_role(5)
        assert(slot:IsEmpty() and party:Get(5).pal==worker)
        timers[300]()
        drag_role(5)
        drop_box(slot)
        timers[400]()
        assert(slot.pal==worker and party:Get(5):IsEmpty())
        assert(box:Get(0).pal==wolf and box:Get(1).pal==alpaca)
        close_box()
    """)


@pytest.mark.parametrize("source", ["compatible", "incompatible", "duplicate", "foreign", "unreadable"])
def test_palbox_validates_base_pal_before_recalling_mount(lua, tmp_path, source):
    setup_base_palbox(lua, tmp_path)
    lua.globals().source = source
    lua.execute("""
        local mount=pal(12,"Garm")
        local worker=source=="duplicate" and wolf or pal(13,source=="incompatible" and "Eagle" or "Alpaca")
        local slot=workers:Get(0)
        if source=="foreign" then slot=container(4):Get(0) end
        if source=="unreadable" then function slot:GetHandle() return nil end end
        slot.pal,party:Get(5).pal,active=worker,mount,5
        timers[300]()
        visual.TargetSlot=slot
        drag_box()
        drop_role(5)
        if source=="compatible" then
            timers[400]()
            assert(slot.pal==mount and party:Get(5).pal==worker)
        else
            assert(not timers[400] and active==5 and slot.pal==worker and party:Get(5).pal==mount)
        end
        assert(box:Get(0).pal==wolf and box:Get(1).pal==alpaca)
        close_box()
    """)


@pytest.mark.parametrize("rebind", ["box", "base", "slot"])
def test_palbox_rejects_rebound_empty_worker_cell_before_recall(lua, tmp_path, rebind):
    setup_base_palbox(lua, tmp_path)
    lua.globals().rebind = rebind
    lua.execute("""
        party:Get(5).pal,box:Get(1).pal,active=alpaca,nil,5
        timers[300]()
        local dispatch,queued=ExecuteInGameThread,{}
        function ExecuteInGameThread(fn) queued[#queued+1]=fn end
        drag_role(5)
        drop_box(workers:Get(1))
        assert(#queued==1)
        if rebind=="box" then
            visual.TargetSlot=box:Get(1)
        elseif rebind=="base" then
            local replacement=container(4)
            set_workers(replacement)
            visual.TargetSlot=replacement:Get(1)
        else
            workers.SlotArray[2]=container(4):Get(1)
            visual.TargetSlot=workers:Get(1)
        end
        queued[1]()
        assert(not timers[400] and active==5 and party:Get(5).pal==alpaca)
        ExecuteInGameThread=dispatch
        close_box()
    """)


@pytest.mark.parametrize("change", ["none", "base", "slot", "occupant", "unreadable"])
def test_palbox_swaps_only_with_original_worker_after_recall(lua, tmp_path, change):
    setup_base_palbox(lua, tmp_path)
    lua.globals().change = change
    lua.execute("""
        local mount,worker=pal(12,"Garm"),pal(13,"Alpaca")
        local original=workers:Get(1)
        original.pal,party:Get(5).pal,active=worker,mount,5
        timers[300]()
        drag_role(5)
        drop_box(original)
        assert(timers[400] and active==-1)
        local replacement=container(4)
        replacement:Get(1).pal=worker
        if change=="base" then set_workers(replacement)
        elseif change=="slot" then workers.SlotArray[2]=replacement:Get(1)
        elseif change=="occupant" then original.pal=pal(14,"Alpaca")
        elseif change=="unreadable" then function original:IsEmpty() error("stale worker") end end
        local before=original.pal
        timers[400]()
        if change=="none" then
            assert(party:Get(5).pal==worker and original.pal==mount)
        else
            assert(party:Get(5).pal==mount and original.pal==before and replacement:Get(1).pal==worker)
        end
        assert(box:Get(0).pal==wolf and box:Get(1).pal==alpaca)
        close_box()
    """)


def test_palbox_drag_from_utility_swaps_or_returns_to_the_exact_box_cell(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local old=pal(11,"Garm")
        party:Get(5).pal=old
        box:Get(0).pal=nil
        timers[300]()
        shift_held=true
        drag_role(5)
        hooks[teamPath.."OnMouseButtonUp"](team[5],{},left)
        assert(not window)
        shift_held=false
        drop_box(box:Get(1))
        timers[400]()
        assert(party:Get(5).pal==alpaca and box:Get(1).pal==old)
        box:Get(1).pal=nil
        timers[300]()
        drag_role(5)
        drop_box(box:Get(1))
        timers[400]()
        assert(party:Get(5):IsEmpty() and box:Get(1).pal==alpaca and box:Get(0):IsEmpty())
        assert(not window)
        close_box()
    """)


@pytest.mark.parametrize("cancel", ["escape", "rebound", "unknown", "outside", "reopen", "different_op"])
def test_palbox_cancelled_or_stale_drag_never_starts_a_transfer(lua, tmp_path, cancel):
    setup_palbox(lua, tmp_path)
    lua.globals().cancel = cancel
    lua.execute("""
        drag_box()
        if cancel=="escape" then bindings[27]()
        elseif cancel=="rebound" then visual.TargetSlot=box:Get(0)
        elseif cancel=="unknown" then box:Get(1).IsEmpty=function() error("unknown") end
        elseif cancel=="outside" then
            local old=operation
            operation=nil timers[16]() operation=old
        elseif cancel=="reopen" then close_box() open_box()
        elseif cancel=="different_op" then operation=obj({Payload=cell}) end
        drop_role(5)
        assert(party:Get(5):IsEmpty() and box:Get(0).pal==wolf and box:Get(1).pal==alpaca)
        assert(not timers[400])
        close_box()
    """)


def test_palbox_picker_previews_live_slot_after_sort_and_yields_to_native_hover(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local choice=choose_ground()
        box:Get(0).pal,box:Get(1).pal=alpaca,wolf
        assert(visual.TargetSlot:GetHandle()==wolf)
        local get, reads=box.Get,0
        function box:Get(i) reads=reads+1 return get(self,i) end
        hovered=choice
        timers[16]()
        assert(detail.handle==alpaca and detail.displays==1)
        local initial=reads
        for i=1,20 do timers[16]() end
        assert(reads==initial and detail.displays==1)
        hovered=nil
        timers[16]()
        assert(not detail.handle and detail.clears==1)
        hovered=buttons.Garm
        timers[16]()
        assert(detail.handle==wolf)
        detail.handle=alpaca -- Another widget may bind the detail panel directly.
        hovered=cell
        timers[16]()
        assert(detail.handle==alpaca and detail.clears==1)
        box:Get(1).pal=pal(123,"Garm")
        hovered=buttons.Garm
        timers[16]()
        assert(detail.handle==alpaca and detail.displays==2)
        close_box()
    """)


def test_palbox_native_hover_of_same_pal_retains_detail_on_picker_exit(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        hovered=choose_ground()
        timers[16]()
        assert(detail.handle==alpaca)
        hovered=cell
        screen["Display Pal Detail"](screen,box:Get(1),1)
        timers[16]()
        assert(detail.handle==alpaca and detail.clears==0)
        close_box()
    """)


def test_palbox_picker_uses_inner_button_and_direct_binding_when_needed(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        screen["Display Pal Detail"]=nil
        function detail:BindFromHandle(pal) self.handle=pal end
        local choice=choose_ground()
        choice.WBP_PalInvisibleButton=obj({IsHovered=function() return true end})
        timers[16]()
        assert(detail.handle==alpaca)
        close_box()
        assert(not detail.handle)
    """)


@pytest.mark.parametrize("native_brush", [False, True])
def test_palbox_picker_close_icon_only_dismisses_picker(lua, tmp_path, native_brush):
    setup_palbox(lua, tmp_path)
    lua.globals().native_brush = native_brush
    lua.execute("""
        if native_brush then
            screen.Close=obj({Brush={ResourceObject=close_texture}})
        end
        local choice=choose_ground()
        local popup=window:GetParent()
        local icon
        for w in pairs(popup.children) do
            assert(w.text~="Close","unexpected text caption")
            if w.texture==close_texture or (native_brush and w.brush==screen.Close.Brush) then icon=w end
        end
        assert(icon and icon.visibility==3 and buttons.Close.tooltip=="Close")
        hovered=choice
        timers[16]()
        assert(detail.handle==alpaca)
        click(buttons.Close)
        assert(not detail.handle and next(root.children) and pc.bShowMouseCursor)
        click(choice)
        assert(party:Get(5):IsEmpty() and box:Get(1).pal==alpaca)
        assert(choose_ground()~=choice)
        close_box()
    """)


def test_picker_uses_passive_close_art_and_restores_role_focus(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create,find=lib.Create,StaticFindObject
        local cls=obj({})
        local art=obj({WBP_PalInvisibleButton=obj({})})
        function art:SetVisibility(v) self.visibility=v end
        function art:AnmEvent_Hover() self.hot=true end
        function art:AnmEvent_Unhover() self.hot=false end
        function StaticFindObject(path)
            if path:find("WBP_Menu_btn_C") then return cls end
            return find(path)
        end
        function lib:Create(pc,cl,...)
            if cl==cls then return art end
            local w=create(self,pc,cl,...)
            function w:SetUserFocus(player) focused=self end
            return w
        end
        choose_ground()
        hovered=buttons.Close
        timers[16]()
        assert(art.visibility==3 and art.hot)
        hovered=nil
        timers[16]()
        assert(not art.hot)
        click(buttons.Close)
        timers[50]()
        assert(focused==team[5])
        choose_ground()
        click(buttons.Close)
        local pending=timers[50]
        focused=nil
        choose_ground()
        pending()
        assert(not focused, "a previous close stole focus from the reopened picker")
        close_box()
    """)


def test_expedition_keeps_preview_and_picker_without_swapping(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lookup = StaticFindObject
        local ban,cave=obj({}),obj({})
        function StaticFindObject(path)
            if path:find("T_icon_Ban_L.T_icon_Ban_L",1,true) then return ban end
            if path:find("T_icon_dungeon_S.T_icon_dungeon_S",1,true) then return cave end
            return lookup(path)
        end
        function alpaca:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Alpaca"},IsAssignedToExpedition=function() return true end})
        end
        choose_ground()
        local search
        for w in pairs(window:GetParent().children) do if w.hint then search=w end end
        search:SetText("alp")
        timers[300]()
        local choice=buttons.Alpaca
        local panel=choice:GetParent()
        local strike,badge
        for w in pairs(panel.children) do
            if w.texture==ban then strike=w end
            if w.texture==cave then badge=w end
        end
        assert(strike and badge and badge.position.X>strike.position.X and badge.position.Y>strike.position.Y)
        hovered=choice
        timers[16]()
        assert(detail.handle==alpaca)
        click(choice)
        timers[300]()
        assert(party:Get(5):IsEmpty() and choice:GetParent()==panel and detail.handle==alpaca)
        assert(search:GetText():ToString()=="alp")
        search:SetText("")
        timers[300]()
        click(buttons.Garm)
        assert(party:Get(5).pal==wolf)
        close_box()
    """)


def test_picker_stays_open_if_expedition_starts_during_recall(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local old=pal(17,"Alpaca")
        party:Get(5).pal=old
        timers[300]()
        local choice=choose_ground()
        click(choice)
        function alpaca:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Alpaca",
                MapObjectConcreteInstanceIdAssignedToExpedition={A=1,B=0,C=0,D=0}}})
        end
        timers[400]()
        buttons={}
        timers[300]()
        assert(party:Get(5).pal==old and box:Get(1).pal==alpaca)
        assert(buttons.Garm and buttons.Close)
        click(buttons.Garm)
        timers[400]()
        timers[300]()
        assert(party:Get(5).pal==wolf)
        assert(choose_ground())
        close_box()
    """)


def test_palbox_picker_lists_the_whole_box_and_selects_by_identity(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        assert(not bindings[96])
        local choice=choose_ground()
        assert(buttons.Garm and buttons.Close and not buttons.Return)
        local popup=window:GetParent()
        assert(popup.visibility==0)
        local labels,bars={},0
        for w in pairs(popup.children) do
            if w.text then labels[w.text]=w end
            for child in pairs(w.children or {}) do if child.percent then bars=bars+1 end end
        end
        assert(labels.Speed and labels.Stamina and labels.Name and not labels.Attack and bars==4)
        local title=assert(labels["Choose a Pal"])
        local icon
        for w in pairs(popup.children) do
            if w.texture and w.texture.skill=="017" then icon=w end
        end
        assert(icon and icon.position.X+icon.size.X<=title.position.X and icon.visibility==3)
        assert(labels.Stamina.Font.TypefaceFontName=="Palbox")
        box:Get(0).pal,box:Get(1).pal=alpaca,wolf
        click(choice)
        assert(party:Get(5).pal==alpaca and box:Get(1).pal==wolf and box:Get(0):IsEmpty())
        local get, reads=box.Get,0
        function box:Get(i) reads=reads+1 return get(self,i) end
        timers[300]()
        timers[300]()
        assert(reads==0, "confirmed assignment should not rescan the Palbox")
        assert(not next(grid.children) and pc.bShowMouseCursor)
        close_box()
        assert(pc.bShowMouseCursor)
    """)


@pytest.mark.parametrize("unlocked", [True, False])
@pytest.mark.parametrize("shift_held", [True, False])
def test_palbox_click_on_occupied_slot_waits_for_release(lua, tmp_path, unlocked, shift_held):
    setup_palbox(lua, tmp_path, unlocked=unlocked)
    lua.globals().unlocked = unlocked
    lua.globals().shift_held = shift_held
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        timers[300]()
        local w=assert(team[5])
        local dispatch,pending=ExecuteInGameThread,{}
        function ExecuteInGameThread(fn) pending[#pending+1]=fn end
        hooks[teamPath.."OnPreviewMouseButtonDown"](w,{},left)
        assert(w.bEnableDragDrop and #pending==0)
        hooks[teamPath.."OnMouseButtonUp"](w,{},left)
        assert(not w.bEnableDragDrop and not window, "the mouse hook must defer opening the picker")
        ExecuteInGameThread=dispatch
        for _,fn in ipairs(pending) do fn() end
        assert((window ~= nil) == unlocked)
        assert((buttons.Alpaca ~= nil) == unlocked)
        assert(party:Get(5).pal==wolf and box:Get(1).pal==alpaca)
        close_box()
    """)


def test_picker_suspends_palbox_cancel_only_while_editing(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local enabled, transitions = true, 0
        function menu:ClearCancelAction() enabled=false transitions=transitions+1 end
        function menu:ResetCancelAction() enabled=true transitions=transitions+1 end
        choose_ground()
        local search
        for w in pairs(window:GetParent().children) do if w.hint then search=w end end
        local focus=false
        function search:HasKeyboardFocus() return focus end
        function search:IsHovered() return true end
        timers[16]()
        assert(enabled and transitions==0)
        focus=true
        timers[16]()
        search:SetText("a")
        timers[300]()
        search:SetText("")
        timers[16]()
        assert(not enabled and transitions==1)
        focus=false
        timers[16]()
        assert(enabled and transitions==2)
        focus=true
        timers[16]()
        click(buttons.Close)
        assert(enabled and transitions==4)
        close_box()
    """)


def test_palbox_search_retires_stale_clicks_and_preserves_input(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local old=choose_ground()
        local popup=window:GetParent()
        local search
        for w in pairs(popup.children) do if w.hint then search=w end end
        assert(search and search.hint=="Search")
        local ink=search.WidgetStyle.ColorAndOpacity.SpecifiedColor
        assert(ink and ink.R>0.8 and ink.G>0.8 and ink.B>0.8)
        assert(search.WidgetStyle.Font.Size==12)
        assert(search.WidgetStyle.Font.FontObject==native_title.Font.FontObject)
        local focused=false
        function search:HasKeyboardFocus() return focused end
        local function focused_border()
            timers[16]()
            for w in pairs(popup.children) do
                if w.color and w.position.X<=search.position.X and w.position.Y<=search.position.Y and w.position.Y>=28
                    and w.color.B>0.8 and w.color.R<0.1 then return true end
            end
        end
        focused=true
        assert(focused_border())
        focused=false
        assert(not focused_border())
        local backdrop=false
        local dark=false
        for w in pairs(popup.children) do
            if w.color and w.color.A>=0.95 and w.position.X<=0 and w.position.Y<=0
                and w.size.X>=popup.size.X and w.size.Y>=popup.size.Y then backdrop=true end
            if w.color and w.position.X<=search.position.X and w.position.Y<=search.position.Y
                and w.position.Y+w.size.Y>=search.position.Y+search.size.Y
                and w.position.X+w.size.X>=search.position.X+search.size.X then
                if w.color.R<0.05 and w.color.G<0.05 and w.color.B<0.05 then dark=true end
            end
        end
        assert(backdrop and dark, "the native grid must not show through the search panel")
        search:SetText("gAR")
        buttons={}
        timers[300]()
        assert(buttons.Garm and not buttons.Alpaca and search:GetParent()==popup)
        click(old)
        assert(party:Get(5):IsEmpty())
        click(buttons.Garm)
        assert(party:Get(5).pal==wolf)
        close_box()
    """)


@pytest.mark.parametrize("require_saddle", [True, False])
def test_picker_filters_missing_gear_across_mounts_and_keeps_search(lua, tmp_path, require_saddle):
    setup_palbox(lua, tmp_path, require_saddle=require_saddle)
    lua.execute("""
        native_gear.Alpaca=false
        local key="Hide unsaddled mounts"
        choose_ground()
        assert(buttons.Garm and buttons[key])
        local search
        for w in pairs(window:GetParent().children) do if w.hint then search=w end end
        search:SetText("garm")
        timers[300]()
        local function toggle()
            local filter=assert(buttons[key])
            buttons={}
            click(filter)
            assert(buttons[key] and search.text=="garm")
        end
        toggle()
        assert(not buttons.Alpaca and not buttons.Garm)
        toggle()
        assert(buttons.Garm and not buttons.Alpaca)
        toggle()
        search:SetText("")
        timers[300]()
        assert(buttons.Alpaca and not buttons.Garm)
        close_box()
        box:Get(0).pal=pal(120,"Serpent")
        box:Get(1).pal=pal(121,"JetDragon")
        open_box()
        press_role(6)
        assert(buttons[key] and not buttons.Serpent)
        press_role(7)
        assert(buttons[key] and not buttons.JetDragon)
        box:Get(1).pal=pal(122,"Eagle")
        buttons={}
        press_role(8)
        assert(not buttons[key] and buttons.Eagle)
    """)
    prefs = tmp_path / "shared/SmartUtilities_picker.json"
    assert json.loads(prefs.read_text())["hide_unsaddled"] is True


def test_picker_loads_saved_saddle_filter_on_both_tabs(lua, tmp_path):
    prefs = tmp_path / "shared/SmartUtilities_picker.json"
    prefs.parent.mkdir(exist_ok=True)
    prefs.write_text('{"hide_unsaddled":true}')
    setup_palbox(lua, tmp_path)
    lua.execute("""
        press_role(5)
        assert(not buttons.Garm and not buttons.Alpaca)
        click(buttons.Passives)
        assert(not buttons.Garm and not buttons.Alpaca)
        click(buttons["Hide unsaddled mounts"])
        assert(buttons.Garm and buttons.Alpaca)
    """)
    assert json.loads(prefs.read_text())["hide_unsaddled"] is False


def test_picker_preserves_unreadable_preferences_and_filters_for_the_session(lua, tmp_path):
    prefs = tmp_path / "shared/SmartUtilities_picker.json"
    prefs.parent.mkdir(exist_ok=True)
    prefs.write_text("invalid")
    setup_palbox(lua, tmp_path)
    lua.execute("""
        choose_ground()
        local old=buttons["Hide unsaddled mounts"]
        buttons={}
        click(old)
        assert(not buttons.Alpaca and not buttons.Garm)
        click(old)
        close_box()
        open_box()
        press_role(5)
        assert(buttons["Hide unsaddled mounts"] and not buttons.Alpaca and not buttons.Garm)
    """)
    assert prefs.read_text() == "invalid"


def test_picker_header_clicks_sort_all_pages_and_keep_the_filter(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path:find("DT_PalMonsterParameter_Common") then
                return obj({FindRow=function(_,id)
                    if id=="Garm" then return {RideSprintSpeed=900,Stamina=100} end
                    if id=="Alpaca" then return {RideSprintSpeed=500,Stamina=200} end
                end})
            end
            return lookup(path)
        end
        box=container(8)
        for i=0,7 do
            local species=i==7 and "Alpaca" or "Garm"
            local p=pal(100+i,species)
            function p:TryGetIndividualParameter()
                return obj({SaveParameter={CharacterID=species,NickName=i==0 and "Other" or "Pal "..i,Level=50}})
            end
            box:Get(i).pal=p
        end
        timers[300]()
        press_role(5)
        local search
        for w in pairs(window:GetParent().children) do if w.hint then search=w end end
        search:SetText("Pal")
        timers[300]()
        local name, speed, stamina=buttons.Name,buttons.Speed,buttons.Stamina
        click(buttons[">"])
        local stale=buttons["Pal 7"]
        local function first(button, expected)
            buttons={}
            click(button)
            assert(buttons[expected] and buttons[expected].position.Y==64 and not buttons.Other)
            assert(search:GetParent()==window:GetParent() and search.text=="Pal")
        end
        first(stamina,"Pal 7")
        first(stamina,"Pal 1")
        first(name,"Pal 1")
        first(name,"Pal 7")
        first(speed,"Pal 1")
        first(speed,"Pal 7")
        click(stale)
        assert(party:Get(5):IsEmpty())
        click(buttons["Pal 7"])
        assert(party:Get(5).pal and box:Get(7):IsEmpty())
    """)


def test_picker_distinguishes_empty_and_unreadable_passives_and_reopens_on_stats(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        function wolf:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Garm",PassiveSkillList={ForEach=function() end}}})
        end
        choose_ground()
        click(buttons.Passives)
        local empty,unknown=0,0
        for w in pairs(buttons.Garm:GetParent().children) do
            if w.text=="No passives" then empty=empty+1 end
            if w.text=="—" then unknown=unknown+1 end
            assert(not w.percent)
        end
        assert(empty==1 and unknown==1)
        local stale=buttons.Passives
        click(buttons.Close)
        choose_ground()
        click(stale)
        local bars=0
        for w in pairs(buttons.Garm:GetParent().children) do if w.percent then bars=bars+1 end end
        assert(bars==4)
        close_box()
    """)


def test_picker_switches_to_native_passives_without_losing_filter_sort_or_page(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local lib,lookup=StaticFindObject("WidgetBlueprintLibrary"),StaticFindObject
        local create,skillClass=lib.Create,obj({})
        function StaticFindObject(path)
            if path:find("WBP_MainMenu_Pal_Skill_Passive_C") then return skillClass end
            return lookup(path)
        end
        function lib:Create(owner,cls,...)
            if cls~=skillClass then return create(self,owner,cls,...) end
            local w=StaticConstructObject()
            function w:SetClipping(value) self.clipping=value end
            function w:SetPassiveSkill(id) self.skill=id end
            return w
        end
        box=container(8)
        for i=0,7 do
            local p=pal(100+i,"Garm")
            function p:TryGetIndividualParameter()
                return obj({SaveParameter={CharacterID="Garm",NickName=i==7 and "Other" or "Wolf "..(6-i),
                    PassiveSkillList={ForEach=function(_,fn)
                        fn(1,"Legend")
                        if i==0 then fn(2,"Runner") fn(3,"Cold") fn(4,"Serenity") end
                    end}}})
            end
            box:Get(i).pal=p
        end
        timers[300]()
        press_role(5)
        local popup,search=window:GetParent()
        for w in pairs(popup.children) do if w.hint then search=w end end
        search:SetText("Wolf")
        click(buttons.Name)
        click(buttons[">"])
        local old=buttons["Wolf 6"]
        local function check(passives)
            local panel=buttons["Wolf 6"]:GetParent()
            local bars,skills=0,{}
            for w in pairs(panel.children) do
                if w.percent then bars=bars+1 end
                if w.skill then
                    assert(w.visibility==3 and not skills[w.skill])
                    skills[w.skill]=w.position
                end
            end
            assert(buttons["Wolf 6"].position.Y==64 and search:GetParent()==popup and search.text=="Wolf")
            if passives then
                assert(bars==0 and skills.Legend.X<skills.Runner.X and skills.Cold.X<skills.Serenity.X)
                assert(skills.Legend.Y==skills.Runner.Y and skills.Cold.Y==skills.Serenity.Y)
                assert(skills.Legend.Y<skills.Cold.Y)
            else
                assert(bars==2 and not next(skills))
            end
        end
        check(false)
        click(assert(buttons.Passives))
        check(true)
        click(old)
        assert(party:Get(5):IsEmpty())
        click(buttons.Stats)
        check(false)
        click(buttons.Passives)
        check(true)
        local target=box:Get(0).pal
        click(buttons["Wolf 6"])
        assert(party:Get(5).pal==target)
        close_box()
    """)


@pytest.mark.parametrize("base", [False, True])
def test_palbox_picker_pages_retire_choices_and_exclude_other_roles(lua, tmp_path, base):
    setup_palbox(lua, tmp_path)
    lua.globals().base = base
    lua.execute("""
        screen.Canvas_PalCamp=obj({IsVisible=function() return base end})
        box=container(8)
        for i=0,6 do
            local p=pal(100+i,"Garm")
            function p:TryGetIndividualParameter()
                return obj({SaveParameter={CharacterID="Garm",NickName="Wolf "..i,Level=50}})
            end
            box:Get(i).pal=p
        end
        box:Get(7).pal=pal(111,"Eagle")
        timers[300]()
        press_role(5)
        assert(buttons["Wolf 4"] and not buttons["Wolf 6"] and not buttons.Eagle)
        local popup=window:GetParent()
        local top=716+popup.Slot:GetPosition().Y+(popup.translation and popup.translation.Y or 0)
        assert(top+(base and 210 or 270)==540)
        assert((buttons["Wolf 5"]==nil)==base)
        local first=buttons["Wolf 0"]
        hovered=first
        timers[16]()
        assert(detail.handle==box:Get(0).pal)
        assert(not buttons[">"].tooltip)
        click(buttons[">"])
        assert(buttons["Wolf 5"] and buttons["Wolf 6"])
        assert(not detail.handle)
        click(first)
        assert(party:Get(5):IsEmpty() and buttons["<"])
        assert(not buttons["<"].tooltip)
        local last=box:Get(6).pal
        hovered=buttons["Wolf 6"]
        timers[16]()
        assert(detail.handle==last)
        hovered=buttons["<"]
        timers[16]()
        assert(not detail.handle)
        click(buttons["Wolf 6"])
        assert(party:Get(5).pal==last and box:Get(6):IsEmpty())
        close_box()
    """)


def test_locked_portraits_follow_tower_progress_and_leave_input_to_the_slot(lua, tmp_path):
    setup_palbox(lua, tmp_path, unlocked=False)
    lua.execute("""
        local function marks(expected)
            local panel=assert(next(root.children))
            local count,icons=0,0
            for w in pairs(panel.children) do
                assert(w.text~="Locked slot")
                if w.texture and w.texture.skill then
                    local left=({["017"]=17,["019"]=105,["018"]=193,["008"]=281})[w.texture.skill]
                    assert((w.tint.R<0.6)==(expected[left] or false))
                    icons=icons+1
                end
                if w.angle==-45 and w.color.R==w.color.G then
                    assert(w.visibility==3 and w.size.X==72 and w.size.Y==1.5)
                    assert(w.position.Y+w.size.Y/2==75)
                    assert(expected[w.position.X])
                    count=count+1
                end
            end
            assert(icons==4)
            return count
        end
        assert(marks({[17]=true,[105]=true,[193]=true,[281]=true})==4)
        local record=obj({TowerBossDefeatFlag={Items={ForEach=function(_,fn)
            fn(1,{Key="A",Value=true}) fn(2,{Key="B",Value=true})
        end}}})
        function pc.PlayerState:GetRecordData() return record end
        party:Get(6).pal,box:Get(0).pal=wolf,nil
        timers[300]()
        assert(marks({[105]=true,[193]=true})==2)
        press_role(6)
        assert(not window)
        close_box()
        assert(not next(root.children))
    """)


@pytest.mark.parametrize("reason", ["locked", "identity mismatch"])
def test_party_readbacks_skip_inventory_and_keep_independent_arena_checks(lua, tmp_path, reason):
    settings = tmp_path / "shared/SmartUtilities_user.lua"
    settings.parent.mkdir()
    settings.write_text('return {language="en", progression="milestones", require_saddle=false}')
    setup_palbox(lua, tmp_path)
    lua.execute("""
        pc.PlayerState.RecordData = obj({TowerBossDefeatFlag={Items={ForEach=function(_, fn)
            fn(1, {Key="A", Value=true})
        end}}})
        close_box()
        open_box()
        local find = FindFirstOf
        scans, arenas = 0, 0
        function FindFirstOf(name)
            if name == "BP_PalArenaWorldSubsystem_C" then arenas = arenas + 1 end
            return find(name)
        end
        local items = {ForEach=function() scans = scans + 1 end}
        local inv = obj({GetContainerFromInventoryType=function() return obj({ItemSlotArray=items}) end})
        function pc.PlayerState:GetInventoryData() return inv end
        local net = pc.Transmitter:GetCharacterContainer()
        local swap = net.RequestSwap_ToServer_Rep
        local before_scans, before_arenas
        function net:RequestSwap_ToServer_Rep(a, b)
            before_scans, before_arenas = scans, arenas
            scans, arenas = 0, 0
            swap(self, a, b)
        end
        press_role(5)
        scans, arenas = 0, 0
        click(buttons.Garm)
        assert(party:Get(5).pal == wolf and box:Get(0):IsEmpty())
        assert(before_scans > 0 and before_arenas >= 2)
        assert(scans == 0 and arenas == 0, scans .. "/" .. arenas)
        close_box()
        pc.bShowMouseCursor = false
    """)
    journal = tmp_path / "shared/SmartUtilities_state_store.json"
    saved = journal.read_bytes()
    assert json.loads(saved)["a" * 32]["0-0-0-1"]["slots"] == {"ground_mount": "8-1-2-3"}
    settings.write_text('return {language="en", progression="milestones", require_saddle=true}')
    lua.globals().reason = reason
    lua.execute("""
        if reason == "locked" then
            pc.PlayerState.RecordData = nil
        else
            party:Get(5).pal, box:Get(1).pal = alpaca, wolf
        end
        local messages = {}
        print = function(s) messages[#messages+1] = s end
        scans, arenas = 0, 0
        timers[300]()
        assert(table.concat(messages):find("reason=" .. reason))
        assert(scans == 0 and arenas == 1, scans .. "/" .. arenas)
    """)
    assert journal.read_bytes() == saved


def test_palbox_locked_slots_only_allow_return(lua, tmp_path):
    setup_palbox(lua, tmp_path, unlocked=False)
    lua.execute("""
        assert(not buttons.Ground and not buttons.Glider and not next(grid.children))
        party:Get(5).pal,box:Get(1).pal=alpaca,nil
        timers[300]()
        press_role(5)
        assert(not window and not buttons.Return)
        press_role(5,"RightMouseButton")
        timers[400]()
        assert(box:Get(1).pal==alpaca and party:Get(5):IsEmpty())
        close_box()
    """)


def test_missing_saddle_allows_picker_and_drag_assignment(lua, tmp_path):
    setup_palbox(lua, tmp_path, require_saddle=True)
    lua.execute("""
        press_role(5)
        assert(window and buttons.Close and buttons.Garm and buttons.Alpaca)
        local function check_badges()
            local badges=0
            for w in pairs(buttons.Garm:GetParent().children) do
                if w.texture==saddle_texture then
                    check_crossed_saddle(w)
                    assert(w.position.X==18 and (w.position.Y==96 or w.position.Y==166))
                    badges=badges+1
                end
            end
            assert(badges==2)
        end
        check_badges()
        hovered=buttons.Garm
        timers[16]()
        local hint
        for w in pairs(hovered:GetParent().children) do
            if w.text=="Missing saddle" and w.visibility==3 then hint=w end
        end
        assert(hint)
        assert(detail.handle==wolf and party:Get(5):IsEmpty() and box:Get(0).pal==wolf)
        hovered=nil
        timers[16]()
        assert(hint.text=="" or hint.visibility==1)
        click(buttons.Passives)
        check_badges()
        assert(not next(grid.children))
        click(buttons.Garm)
        assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty())
        timers[300]()
        drag_box()
        local green=corners(5)
        assert(green.G>green.R and green.G>green.B)
        drop_role(5)
        timers[400]()
        assert(party:Get(5).pal==alpaca and box:Get(1).pal==wolf)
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
        click(buttons.Close)
        click(previous)
        assert(party:Get(5):IsEmpty())
        local choice=choose_ground()
        party:Get(5).pal=pal(14,"Garm")
        click(choice)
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


def test_palbox_batch_change_keeps_the_picker_centered(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local shown, height = true, 0
        screen.SizeBox_PresetButton_1=obj({
            IsVisible=function() return shown end,
            GetDesiredSize=function() return {X=194.5,Y=height} end,
            Slot=obj({Padding={Top=0,Bottom=9}})
        })
        timers[300]()
        assert(root.position.Y==765, "the base action ends at 746, before the utility header")
        choose_ground()
        local popup=window:GetParent()
        local function picker_top()
            return root.position.Y + popup.Slot:GetPosition().Y + (popup.translation and popup.translation.Y or 0)
        end
        assert(picker_top()==270)
        height=44
        timers[300]()
        assert(root.position.Y==769 and picker_top()==270)
        shown=false
        timers[300]()
        assert(root.position.Y==716 and picker_top()==270)
        -- Outside a base in 1.1 the wrapper is visible but its only button is collapsed.
        height,shown=0,true
        screen.WBP_CommonButton_Preset_1=obj({IsVisible=function() return false end})
        timers[300]()
        assert(root.position.Y==716 and picker_top()==270)
        assert(window:GetParent()==popup, "moving the utility row must preserve the open search")
        close_box()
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
        local popup=window:GetParent()
        viewport.X,viewport.Y=1280,960
        timers[300]()
        local top=popup.Slot:GetPosition().Y+(popup.translation and popup.translation.Y or 0)
        assert(root.position.Y+(top+270)*0.5==360)
        close_box()
    """)


def test_palbox_roles_and_choices_share_native_preview_without_tooltips(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        native_gear.Alpaca=false
        party:Get(5).pal=pal(14,"Garm")
        timers[300]()
        local panel=next(root.children)
        local labels, portrait={},nil
        for widget in pairs(panel.children) do
            if widget.text then labels[widget.text]=widget end
            if widget.texture and widget.texture~=saddle_texture and not widget.texture.skill then portrait=widget end
        end
        local title=assert(labels["Utility Pals"])
        assert(title.Font.Size==12 and title.Font.LetterSpacing==120 and title.Font.TypefaceFontName=="Medium")
        assert(title.tint.SpecifiedColor.R>0.93 and title.tint.SpecifiedColor.G==1)
        assert(portrait and portrait.brush.DrawAs==4 and portrait.visibility==3)
        assert(not labels.Garm and not team[5].tooltip)
        assert(team[5].opacity<0.004)
        hovered=team[5]
        timers[16]()
        timers[16]()
        assert(detail.handle==party:Get(5).pal and detail.kind==0 and detail.displays==1)
        hovered=team[6]
        timers[16]()
        assert(not detail.handle)
        hovered=choose_ground()
        assert(not hovered.tooltip)
        timers[16]()
        assert(detail.handle==alpaca and detail.kind==1)
        hovered=team[5]
        timers[16]()
        assert(detail.handle==party:Get(5).pal and detail.kind==0)
        hovered=nil
        timers[16]()
        party:Get(5).pal=pal(15,"Alpaca")
        hovered=team[5]
        timers[16]()
        assert(not detail.handle)
        assert(not buttons.Return)
        close_box()
    """)


@pytest.mark.parametrize("native_portrait", [False, True])
def test_palbox_favorite_tracks_native_icon_without_interrupting_hover(lua, tmp_path, native_portrait):
    setup_palbox(lua, tmp_path)
    if native_portrait:
        lua.execute("""
            local native=require("SLib.pal_ui")
            function native.character_slot()
                return obj({OnUpdateFavorite_Binded=function() end})
            end
        """)
    lua.execute("""
        local find,locks=StaticFindObject,{}
        for i=1,3 do
            local name="T_icon_PalLock"..(i==1 and "" or "_"..i)
            locks["/Game/Pal/Texture/UI/Main_Menu/"..name.."."..name]=obj({index=i})
        end
        function StaticFindObject(path) return locks[path] or find(path) end
        local index=1
        local param=wolf:TryGetIndividualParameter()
        function param:GetFavoriteIndex() return index end
        function wolf:TryGetIndividualParameter() return param end
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        timers[300]()
        hovered=team[5]
        timers[16]()
        for _,value in ipairs({1,2,3,0}) do
            index=value
            timers[300]()
            timers[16]()
            local lock,saddle
            for w in pairs(next(root.children).children) do
                if w.texture and w.texture.index then assert(not lock) lock=w end
                if w.texture==saddle_texture then saddle=w end
            end
            assert((lock and lock.texture.index or 0)==index,"wrong favorite mark")
            assert(saddle and hovered==team[5] and menu.enters==1 and not menu.exits)
            if lock then
                assert(lock.visibility==3 and lock.tint.R==1 and lock.tint.G>0.7 and lock.tint.B<0.05)
                assert(lock.position.X==73 and lock.position.Y==36 and lock.size.X==20)
                assert(lock.position.X>saddle.position.X+saddle.size.X)
            end
        end
        close_box()
        assert(menu.exits==1 and not menu.CachedLastHoveredSlot)
    """)


def test_palbox_shows_partner_skill_icons_under_each_role(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local function icons()
            local found={}
            for w in pairs(next(root.children).children) do
                assert(w.text~="Ground" and w.text~="Water" and w.text~="Air" and w.text~="Glider")
                if w.texture and w.texture.skill then
                    assert(w.visibility==3 and w.size.X==w.size.Y)
                    assert(math.abs(w.position.Y+w.size.Y/2-148)<=1)
                    local i=math.floor(w.position.X/88)+1
                    assert(not found[i] and math.abs(w.position.X+w.size.X/2-(53+(i-1)*88))<=2)
                    found[i]=w
                end
            end
            for i,id in ipairs({"017","019","018","008"}) do
                assert(found[i] and found[i].texture.skill==id)
            end
            return found
        end
        local initial=icons()
        choose_ground()
        local selected=icons()
        assert(selected[1].tint.R==0 and selected[1].tint.B>0.9)
        assert(selected[2].tint.R==initial[1].tint.R and selected[2].tint.R>0.8)
        close_box()
    """)


def test_palbox_centers_fallback_role_title_and_empty_cross_on_portrait(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        for path,texture in pairs(skill_icons) do
            if texture.skill=="017" then skill_icons[path]=nil end
        end
        local warnings=0
        local original=print
        print=function(s) if s:find("ground_mount") then warnings=warnings+1 end end
        open_box()
        local panel=next(root.children)
        local circle,title,horizontal,vertical,water
        for w in pairs(panel.children) do
            if w.texture and w.texture.skill=="019" then water=w end
            if w.position.X<88 then
                if w.size.X==72 and w.size.Y==72 then circle=w end
                if w.text=="Ground" then title=w end
                if w.size.X==16 and w.size.Y==3 then horizontal=w end
                if w.size.X==3 and w.size.Y==16 then vertical=w end
            end
        end
        local x,y=circle.position.X+36,circle.position.Y+36
        assert(title.auto_size and title.alignment.X==0.5 and title.alignment.Y==0.5)
        assert(title.Font.TypefaceFontName=="Palbox" and native_title.Font.Size==14)
        assert(title.position.X==x and title.position.Y>y+36)
        assert(horizontal and vertical)
        for _,w in ipairs({horizontal,vertical}) do
            assert(w.position.X+w.size.X/2==x and w.position.Y+w.size.Y/2==y)
        end
        assert(water)
        choose_ground()
        print=original
        assert(warnings==1)
        close_box()
    """)


def test_palbox_missing_saddle_uses_crossed_icon_until_exact_variant_is_owned(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local gear="SkillUnlock_IceHorse"
        local items={ForEach=function(_,fn)
            fn(1,obj({GetStackCount=function() return 1 end,
                GetItemId=function() return {StaticId=gear} end}))
        end}
        function pc.PlayerState:GetInventoryData()
            return obj({GetContainerFromInventoryType=function() return obj({ItemSlotArray=items}) end})
        end
        party:Get(7).pal=pal(14,"BOSS_IceHorse_Dark")
        party:Get(8).pal=pal(15,"Eagle")
        timers[300]()
        local function badge()
            local found
            for w in pairs(next(root.children).children) do
                if w.texture==saddle_texture then assert(not found) found=w end
            end
            return found
        end
        local icon=assert(badge(),"missing saddle badge")
        check_crossed_saddle(icon)
        assert(icon.position.X==189 and icon.position.Y==87 and icon.size.X==24)
        local function hint_visible()
            for w in pairs(next(root.children).children) do
                if w.visibility==3 then
                    for child in pairs(w.children or {}) do
                        if child.text=="Missing saddle" and child.visibility==3 then
                            assert(w.Slot:GetPosition().Y+26<=34, "hint overlaps slots or recovery")
                            return true
                        end
                    end
                end
            end
        end
        hovered=team[7]
        timers[16]()
        assert(not hovered.tooltip and detail.handle==party:Get(7).pal)
        under_mouse=icon
        timers[16]()
        assert(hint_visible() and detail.displays==1)
        under_mouse=nil
        timers[16]()
        assert(not hint_visible() and detail.displays==1)
        local layout=StaticFindObject("WidgetLayoutLibrary")
        layout.GetMousePositionOnPlatform=nil
        layout.GetMousePositionOnViewport=function() return {X=400,Y=815} end
        timers[16]()
        assert(hint_visible())
        layout.GetMousePositionOnViewport=function() return {X=425,Y=790} end
        timers[16]()
        assert(not hint_visible())
        gear="SkillUnlock_IceHorse_Dark"
        timers[300]()
        assert(not badge())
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
            slot.GetPosition=function() return {X=root.position.X,Y=root.position.Y} end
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
        panel.Slot.GetPosition=function() return {X=0,Y=0} end
        timers[300]()
        assert(next(root.children)==panel and not next(grid.children))
        assert(panel.translation.X==200 and panel.translation.Y==716)
        timers[300]()
        assert(next(root.children)==panel)
        click(buttons.Alpaca)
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
        hovered=previous
        timers[16]()
        assert(detail.handle==alpaca)
        menu.IsVisible=function() return false end
        timers[300]()
        assert(not next(grid.children) and not detail.handle)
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


@pytest.mark.parametrize("party_menu", [True, False])
def test_utility_header_matches_the_native_party_column(lua, tmp_path, party_menu):
    setup_palbox(lua, tmp_path)
    lua.globals().party_menu = party_menu
    lua.execute("""
        close_box()
        local function node(name, ...)
            local children={...}
            return obj({GetFName=function() return {ToString=function() return name end} end,
                GetChildrenCount=function() return #children end,
                GetChildAt=function(_,i) return children[i+1] end})
        end
        local title=node(party_menu and "Text_OtomoPalTitle" or "BP_PalTextBlock_C_115")
        title.ColorAndOpacity={SpecifiedColor={R=1,G=1,B=1,A=1},ColorUseRule=0}
        title.Font={FontObject=obj({}), FontMaterial=obj({}), TypefaceFontName="Medium",
            Size=party_menu and 14 or 12, LetterSpacing=120}
        local frame=node(party_menu and "ListHeadBase_1" or "HeadFrame")
        frame.Brush,frame.ColorAndOpacity={}, {R=1,G=1,B=1,A=party_menu and 0.5 or 0.2}
        local head=node(party_menu and "TextHead" or "PalListHead",frame,title)
        if party_menu then
            local status=widget("WBP_PalStatus_C")
            status.WidgetTree=screen.WidgetTree
            local list=widget("WBP_MainMenu_Pal_00_C")
            list.WidgetTree=obj({RootWidget=node("CanvasPanel_0",head)})
            status.WBP_MainMenu_Pal_00=list
            function status:IsVisible() return true end
            function list:IsVisible() return true end
            list.isShowStatusWithList=false
            status.displayHandles={combat}
            hooks["/Game/Pal/Blueprint/UI/PalStatus/WBP_PalStatus.WBP_PalStatus_C:Setup"](status)
            timers[1]()
        else
            local tree=node("CanvasPanel_0",node("PalList",node("CanvasPanel_2",head)))
            root.GetChildrenCount,root.GetChildAt=tree.GetChildrenCount,tree.GetChildAt
            local slate=StaticFindObject("SlateBlueprintLibrary")
            function slate:GetLocalSize(g) return g end
            function slate:LocalToAbsolute(g,p) return {X=g.left+p.X,Y=g.top+p.Y} end
            function slate:AbsoluteToLocal(_,p) return p end
            function root:GetCachedGeometry() return {} end
            function head:GetCachedGeometry() return {left=250,top=130,X=370,Y=28} end
            function screen.WBP_IngameMenu_PalBox_PalList_4:GetCachedGeometry()
                return {left=264,top=552,X=348,Y=80}
            end
            open_box()
            assert(root.position.X==250 and root.position.Y==716 and next(root.children).scale.X==1)
            screen.SizeBox_PresetButton_1=obj({IsVisible=function() return true end})
            function head:GetCachedGeometry() return {left=250,top=65,X=185,Y=14} end
            function screen.WBP_IngameMenu_PalBox_PalList_4:GetCachedGeometry()
                return {left=257,top=276,X=174,Y=40}
            end
            timers[300]()
            assert(root.position.Y==382.5 and next(root.children).scale.X==0.5)
        end
        local text, edge, marks=nil,nil,{}
        for w in pairs(next(root.children).children) do
            if w.text=="Utility Pals" then text=w end
            if w.brush==frame.Brush then edge=w end
            if w.size.X==6 then marks[w.position.X..","..w.position.Y]=w end
        end
        assert(text.Font.FontObject==title.Font.FontObject and text.Font.FontMaterial==title.Font.FontMaterial)
        assert(text.tint==title.ColorAndOpacity)
        assert(text.Font.Size==title.Font.Size and text.Font.LetterSpacing==120)
        assert(text.position.X==(party_menu and 12 or 14) and text.position.Y==(party_menu and 16 or 14))
        assert(text.alignment.Y==0.5 and text.auto_size)
        assert(edge and edge.size.Y==(party_menu and 32 or 28) and edge.color.A==frame.ColorAndOpacity.A)
        if party_menu then
            -- The bottom of the native party list already marks the top of the utility row.
            for _,mark in pairs(marks) do assert(mark.position.Y==172) end
            for _,key in ipairs({"10,172","444,172"}) do
                local mark=assert(marks[key])
                assert(mark.size.Y==2 and mark.color.R==1 and mark.color.G==1 and mark.color.B==1 and mark.color.A==1)
            end
        else
            for _,key in ipairs({"2,34","362,34","2,159","362,159"}) do
                local mark=assert(marks[key])
                assert(mark.size.Y==3 and math.abs(mark.color.A-0.3)<0.001)
            end
        end
    """)


def test_team_empty_slots_are_inert_and_closed_status_cannot_reopen(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        buttons={}
        local path="/Game/Pal/Blueprint/UI/PalStatus/WBP_PalStatus.WBP_PalStatus_C:"
        local status=widget("WBP_PalStatus_C")
        status.WidgetTree=screen.WidgetTree
        local list=widget("WBP_MainMenu_Pal_00_C")
        status.WBP_MainMenu_Pal_00=list
        function status:IsVisible() return true end
        function list:IsVisible() return true end
        list.isShowStatusWithList=false
        status.displayHandles={combat}
        hooks[path.."Setup"](status)
        hooks[path.."Destruct"](status)
        timers[1]()
        assert(not next(root.children))
        hooks[path.."Setup"](status)
        timers[1]()
        local panel=assert(next(root.children))
        assert(root.position.X==148 and root.position.Y==800)
        assert(root.size.X==460 and root.size.Y==174 and panel.scale.X==1)
        local layout=StaticFindObject("WidgetLayoutLibrary")
        function layout:GetViewportSize() return {X=3440,Y=1440} end
        function layout:GetViewportScale() return 4/3 end
        timers[300]()
        assert(root.position.X==478 and root.position.Y==800)
        local roles={}
        for w in pairs(panel.children) do
            if w.text then roles[w.text]=w end
            if w.texture and w.texture.skill then roles[w.texture.skill]=w end
            assert(w.texture~=saddle_texture)
        end
        local title=assert(roles["Utility Pals"])
        assert(title.Font.Size==14 and title.Font.LetterSpacing==120 and title.Font.TypefaceFontName=="Medium")
        local cyan=title.tint.SpecifiedColor
        assert(cyan.R<0.4 and cyan.G>0.85 and cyan.B==1)
        assert(roles["017"] and roles["019"] and roles["018"] and roles["008"])
        assert(not roles["+"] and not roles["No Pal assigned"])
        assert(not next(buttons))
        pc.bShowMouseCursor=false
        timers[300]()
        assert(not next(root.children))
    """)


@pytest.mark.parametrize("full_team", [False, True])
@pytest.mark.parametrize("quick_click", [False, True])
def test_team_utility_slots_open_read_only_details_in_the_party_tab(lua, tmp_path, full_team, quick_click):
    setup_palbox(lua, tmp_path)
    lua.globals().full_team = full_team
    lua.globals().quick_click = quick_click
    lua.execute("""
        close_box()
        buttons={}
        local status=widget("WBP_PalStatus_C")
        status.WidgetTree=screen.WidgetTree
        local list=widget("WBP_MainMenu_Pal_00_C")
        status.WBP_MainMenu_Pal_00=list
        list.isShowStatusWithList=false
        list.Canvas_DropGuide=obj({GetCachedGeometry=function() return {} end})
        local pad,focused=true,nil
        require("SLib.input").gamepad=function() return pad end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create=lib.Create
        function lib:Create(...)
            local w=create(self,...)
            w.WBP_PalInvisibleButton=obj({SetUserFocus=function(_,player)
                assert(player==pc)
                focused=w
            end})
            return w
        end
        local find=StaticFindObject
        local hud=obj({})
        local slate=obj({GetLocalSize=function() return {X=386,Y=46} end,
            LocalToAbsolute=function(_,_,p) return {X=186+p.X,Y=(full_team and 722 or 242)+p.Y} end,
            AbsoluteToLocal=function(_,_,p) return p end})
        function root:GetCachedGeometry() return {} end
        function StaticFindObject(path)
            if path:find("SlateBlueprintLibrary") then return slate end
            if path:find("Default__PalUtility") then return obj({GetHUDService=function() return hud end}) end
            return find(path)
        end
        function hud:CreateDispatchParameterForK2Node() return obj({}) end
        function hud:ShowCommonUI() popup=true end
        list["Is Lock"]=false
        function list:SetLockEdit(locked) self["Is Lock"]=locked end
        function list:ListToStatus(handle)
            self.isShowStatusWithList=true
            opened=handle
        end
        status["Setup Input Action"]=function(self) self.detailActions=true end
        local path="/Game/Pal/Blueprint/UI/PalStatus/WBP_PalStatus.WBP_PalStatus_C:"
        function status:IsVisible() return true end
        function list:IsVisible() return true end
        function status:Setup(handles)
            self.displayHandles=handles
            hooks[path.."Setup"](self,handles)
        end
        function status:HoveredAnyPalPanel_Internal(handle)
            self.LastHoveredPalHandle=handle
            self.model,self.drop,self.calls=handle,true,(self.calls or 0)+1
        end
        function status:UnhoveredAnyPalPanel_Internal() self.drop=false end
        local mount=pal(88,"Garm")
        party:Get(5).pal=mount
        local handles={combat}
        if full_team then
            for i=1,4 do party:Get(i).pal=pal(20+i,"PinkCat") table.insert(handles,party:Get(i).pal) end
        end
        table.insert(handles,mount)
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](list)
        status:Setup(handles)
        timers[1]()
        assert(#status.displayHandles==(full_team and 5 or 1))
        local panel=assert(next(root.children),"missing team panel")
        local badge
        for w in pairs(panel.children) do if w.texture==saddle_texture then badge=w end end
        check_crossed_saddle(badge)
        assert(root.position.X==148 and root.position.Y==(full_team and 800 or 320))
        assert(root.size.X==460 and panel.scale.X==1)
        assert(buttons.Ground.position.X==21 and buttons.Ground.position.Y==44)
        assert(badge.position.X==25 and badge.position.Y==97)
        hovered=assert(buttons.Ground)
        if quick_click then
            status:HoveredAnyPalPanel_Internal(combat)
        else
            timers[16]()
            timers[16]()
            assert(status.calls==1 and status.model==mount and not status.drop)
        end
        for w in pairs(panel.children) do
            if w.visibility==3 and w.color then
                assert(not (w.color.R==0 and w.color.B>0.8), "extra blue outline over native focus")
            end
        end
        local pending
        function ExecuteInGameThread(fn) pending=fn end
        click(hovered)
        assert(not opened and not popup)
        pending()
        assert(not popup, "a second detail window overlays the Party model")
        assert(list.isShowStatusWithList and opened==mount and status.model==mount)
        assert(status.calls==(quick_click and 2 or 1))
        assert(list["Is Lock"] and status.detailActions and not status.drop)
        assert(#status.displayHandles==(full_team and 5 or 1) and status.displayHandles[1]==combat)
        assert(not window and not hovered.tooltip)
        timers[16]()
        assert(not next(root.children))
        local other=widget("WBP_PalStatus_C")
        other.WBP_MainMenu_Pal_00=widget("WBP_MainMenu_Pal_00_C")
        hooks[path.."BackToList"](other)
        assert(list["Is Lock"])
        list.isShowStatusWithList=false
        status.detailActions=false
        focused=combat
        hooks[path.."BackToList"](status)
        assert(not list["Is Lock"], "combat Pals must remain editable")
        timers[16]()
        timers[16]()
        assert(focused==buttons.Ground and focused~=hovered, "restore focus to the rebuilt utility button")
        focused=combat
        timers[16]()
        assert(focused==combat, "do not override subsequent navigation")
        hovered=assert(buttons.Ground)
        opened=nil
        local set_lock=list.SetLockEdit
        function list:SetLockEdit(locked)
            set_lock(self,locked)
            if locked then error("widget interrupted while locking") end
        end
        click(hovered)
        pending()
        assert(not opened and not list["Is Lock"])
        list.SetLockEdit=set_lock
        local transition=list.ListToStatus
        list.ListToStatus=function() end
        click(hovered)
        pending()
        assert(not list["Is Lock"] and not status.detailActions)
        list.ListToStatus=transition
        list:SetLockEdit(true)
        click(hovered)
        pending()
        assert(opened==mount)
        list.isShowStatusWithList=false
        status.detailActions=false
        hooks[path.."BackToList"](status)
        assert(list["Is Lock"], "preserve a lock owned by the game")
        pad=false
        timers[300]()
        timers[16]()
        assert(focused==combat, "switching to mouse must cancel focus restoration")
        hovered=assert(buttons.Ground)
        pad=true
        list:SetLockEdit(false)
        opened=nil
        click(hovered)
        pending()
        assert(opened==mount)
        party:Get(5).pal=wolf
        list.isShowStatusWithList=false
        status.detailActions=false
        hooks[path.."BackToList"](status)
        timers[300]()
        timers[16]()
        assert(focused==combat, "do not focus a replacement Pal")
        party:Get(5).pal=mount
        timers[300]()
        hovered=assert(buttons.Ground)
        opened=nil
        click(hovered)
        status.WBP_MainMenu_Pal_00=widget("WBP_MainMenu_Pal_00_C")
        pending()
        assert(not opened and not list["Is Lock"])
        status.WBP_MainMenu_Pal_00=list
        click(hovered)
        party:Get(5).pal=wolf
        pending()
        assert(not opened)
        party:Get(5).pal=mount
        local pawn=pc.Pawn
        click(hovered)
        pc.Pawn=obj({})
        pending()
        assert(not opened)
        pc.Pawn=pawn
        click(hovered)
        list.isShowStatusWithList=true
        pending()
        assert(not opened)
        timers[16]()
        assert(not next(root.children))
        list.isShowStatusWithList=false
        timers[300]()
        hovered=assert(buttons.Ground)
        assert(next(root.children))
        click(hovered)
        local action=pending
        hooks[path.."Destruct"](status)
        action()
        pending()
        assert(not opened and not next(root.children))
        assert(party:Num()==9 and party:Get(5).pal==mount and box:Get(0).pal==wolf)
    """)


@pytest.mark.parametrize("combat_slots, padded", [([0, 1, 2, 3, 4], False), ([0, 3], False), ([0, 3], True)])
def test_team_status_displays_only_combat_pals_without_changing_saved_slots(lua, tmp_path, combat_slots, padded):
    scripts = setup_host(lua, tmp_path)
    lua.globals().combat_slots = lua.table_from(combat_slots)
    lua.globals().padded = padded
    lua.execute("""
        local find=StaticFindObject
        function StaticFindObject(path)
            if not path:find("WBP_PalStatus_C:Setup") then return find(path) end
        end
        function NotifyOnNewObject(path, fn)
            if path=="/Script/Pal.PalUserWidget" then new_widget=fn end
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        for _,i in ipairs(combat_slots) do party:Get(i).pal=pal(20+i,"PinkCat") end
        for i=5,8 do party:Get(i).pal=pal(20+i,"Eagle") end
        local expected, handles = {}, {}
        for i=0,8 do
            expected[i]=party:Get(i).pal
            if expected[i] or padded then table.insert(handles,expected[i] or false) end
        end
        local function check_save()
            assert(party:Num()==9)
            for i=0,8 do assert(party:Get(i).pal==expected[i]) end
        end
        local status=widget("WBP_PalStatus_C")
        local path="/Game/Pal/Blueprint/UI/PalStatus/WBP_PalStatus.WBP_PalStatus_C:Setup"
        function status:Setup(list)
            check_save()
            self.displayHandles=list
            -- WBP_PalStatus.Setup skips initialization above five handles.
            if #list<=5 then self.rendered=list end
            if hooks[path] then hooks[path](self,list) end
        end
        new_widget(status)
        new_widget(widget("WBP_MainMenu_Pal_00_C"))
        status:Setup(handles)
        local function flush()
            for ms,fn in pairs(timers) do
                if ms<900 then timers[ms]=nil fn() end
            end
        end
        flush()
        check_save()
        assert(status.rendered, "team status still shows placeholders")
        assert(#status.rendered==#combat_slots)
        for n,i in ipairs(combat_slots) do assert(status.rendered[n]==expected[i]) end
        status.rendered=nil
        status:Setup(handles)
        pc.Pawn=obj({})
        flush()
        assert(not status.rendered, "delayed setup crossed a pawn change")
        status:Setup({expected[5]})
        flush()
        assert(#status.rendered==1 and status.rendered[1]==expected[5])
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


def test_team_menu_skips_idle_hooks_and_restores_only_on_owner_or_main_close(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        local open=hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"]
        local close=hooks["/Script/CommonUI.CommonActivatableWidget:DeactivateWidget"]
        local owner=widget("WBP_Menu_PalList_C")
        local other=widget("Other")
        local unwraps,classes=0,0
        local get_class=other.GetClass
        function other:GetClass() classes=classes+1 return get_class(self) end
        local param={get=function() unwraps=unwraps+1 return other end}
        local original={}
        for i=5,8 do original[i]=party:Get(i) end
        for _,last in ipairs({owner,widget("WBP_InGameMainMenu_C")}) do
            unwraps,classes=0,0
            close(param)
            open(owner)
            open(param)
            assert(party:Num()==5 and unwraps==0 and classes==0)
            close(param)
            close({IsValid=function() return false end})
            assert(party:Num()==5 and unwraps==1 and classes==1)
            close(last)
            assert(party:Num()==9)
            for i=5,8 do assert(party:Get(i)==original[i]) end
        end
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
        assert(not require("SmartUtilities.ue4ss_adapter").menu_stashed({token=party:GetAddress()}))
    """)


def test_smart_mount_recovers_after_restart_during_team_menu(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute('require("config").hotkeys.smart={"G","ALT"}')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        party:Get(5).pal=wolf
        box:Get(0).pal=nil
        pc.bShowMouseCursor=true
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](widget("WBP_Menu_PalList_C"))
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings["71:1"]()
        assert(not timers[300])
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        pc.bShowMouseCursor=false
        for i=1,10 do timers[900]() end
        bindings["71:1"]()
        assert(timers[300],"Smart Mount stopped accepting input after ClientRestart")
        timers[300]()
        assert(active==5 and party:Get(5).pal==wolf)
    """)


def test_hidden_team_page_cannot_keep_occupied_party_blocked(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        local page=widget("WBP_Menu_PalList_C")
        function page:IsActivated() return true end
        function page:IsVisible() return false end
        hooks["/Script/CommonUI.CommonActivatableWidget:ActivateWidget"](page)
        local adapter=require("SmartUtilities.ue4ss_adapter")
        assert(adapter.menu_stashed(adapter.get_context()))
        pc.bShowMouseCursor=false
        for i=1,3 do timers[900]() end
        assert(not adapter.menu_stashed(adapter.get_context()), "hidden team page still blocks HUD")
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        open_box()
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
        bindings[72]()
        assert(active==-1 and party:Num()==9 and party:Get(5).pal==wolf)
        activePage=false
        pc.bShowMouseCursor=true
        for i=1,3 do timers[900]() end
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        pc.bShowMouseCursor=false
        for i=1,3 do timers[900]() end
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings[72]()
        assert(active==5)
    """)


@pytest.mark.parametrize("leave_menu", ["close", "load_map"])
def test_team_menu_keeps_empty_slots_alive_through_unreal_gc(lua, tmp_path, leave_menu):
    scripts = setup_host(lua, tmp_path)
    lua.globals().leave_menu = leave_menu
    lua.execute('require("config").hotkeys.smart={"G","ALT"}')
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
                bindings["71:1"]()
                assert(not timers[300], "Wait for a fresh session after a map change")
                timers[900]()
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
        bindings["71:1"]()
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
        bindings[72]()
        assert(active==5 and ground.pal==wolf)
    """)


def test_lost_poll_during_transition_recovers_palbox_and_hud(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        close_box()
        pc.bShowMouseCursor=false
        function pc.Pawn:IsDead() return true end
        timers[300]()
        local lost=assert(timers[900])
        timers[900]=nil
        function pc.Pawn:IsDead() return false end
        local hud=require("SmartUtilities.deployed_hud")
        local context
        function hud.sample(ctx) context=ctx end
        for i=1,200 do timers[16]() end
        assert(context and context.pawn==pc.Pawn, "mount HUD still suspended")
        local recovered=assert(timers[900])
        lost()
        assert(timers[900]==recovered)
        open_box()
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
        bindings[72]()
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
        timers[50]()
        assert(active==5 and riding)
        tap()
        assert(riding)
        timers[300]()
        assert(active==-1 and not riding)
        tap()
        tap()
        timers[300]()
        timers[50]()
        assert(active==7 and riding)
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        timers[900]()
        tap()
        assert(riding)
        timers[300]()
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
        bindings[72]()
        assert(active==5,"stale Palbox prevented gameplay shortcuts")
    """)


def test_palbox_known_mount_without_saddle_does_not_prompt_evacuation(lua, tmp_path):
    setup_palbox(lua, tmp_path, require_saddle=True)
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        party:Get(8).pal=pal(15,"Eagle")
        timers[300]()
        press_role(8,"RightMouseButton")
        timers[400]()
        timers[300]()
        assert(party:Get(5).pal==wolf and party:Get(8):IsEmpty())
        local badge
        for w in pairs(next(root.children).children) do
            if w.texture==saddle_texture then badge=w end
            assert(not w.text or not w.text:find("Unrecognized slots"), w.text)
        end
        assert(badge, "missing saddle must remain visible")
    """)


def test_picker_reads_passives_only_for_eligible_pals_once_per_opening(lua, tmp_path):
    setup_palbox(lua, tmp_path)
    lua.execute("""
        local reads = {}
        local function count(handle, species)
            reads[species] = 0
            function handle:TryGetIndividualParameter()
                return obj({SaveParameter={CharacterID=species, PassiveSkillList={
                    ForEach=function() reads[species]=reads[species]+1 end}}})
            end
        end
        count(wolf, "Garm")
        local bird = pal(30, "Eagle")
        count(bird, "Eagle")
        box = container(3)
        box:Get(0).pal,box:Get(1).pal,box:Get(2).pal=wolf,bird,pal(31,"Alpaca")
        close_box()
        timers[900]()
        open_box()
        choose_ground()
        click(buttons.Passives)
        for i=1,10 do timers[300]() end
        assert(reads.Garm==1 and reads.Eagle==0)
        close_box()
    """)
