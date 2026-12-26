import pytest
from tool_host import loan_loadout


def screen(lua, tmp_path, *, missing=False):
    loan_loadout(lua, tmp_path)
    lua.globals().missing = missing
    lua.execute("""
        pc.bShowMouseCursor=true
        local register=RegisterHook
        function RegisterHook(path,...)
            if path:find("WBP_PalItemSlotButtonBase_C:OnDragCancelled",1,true) then
                error("no UFunction with the specified name was found")
            end
            return register(path,...)
        end
        local find,lookup=FindAllOf,StaticFindObject
        page=widget("WBP_InventoryEquipment_C")
        page.IsVisible=function() return not hidden end
        local canvas=widget("CanvasPanel")
        page.WidgetTree=obj({RootWidget=canvas,GetOuter=function() return page end})
        labels,bars={},{}
        local function panel(w)
            w.SetVisibility=function() end
            w.SetRenderTransformPivot=function() end
            w.SetRenderScale=function(self,v) self.scale=v.X end
            w.AddChildToCanvas=function(self,child)
                child.parent=self
                child.layout=obj({SetAnchors=function() end,SetAlignment=function() end,
                    SetPosition=function(s,v) s.x,s.y=v.X,v.Y end,SetSize=function(s,v) s.w,s.h=v.X,v.Y end,
                    SetZOrder=function() end})
                if child.SetBrushColor then bars[#bars+1]=child end
                return child.layout
            end
            w.GetParent=function(self) return self.parent end
            w.RemoveFromParent=function(self) self.parent=nil end
            return w
        end
        function page:GetCachedGeometry() return {X=0,Y=0,w=2000,h=1133} end
        function canvas:GetOuter() return page.WidgetTree end
        panel(canvas)
        function canvas:GetCachedGeometry() return {X=0,Y=0,w=2000,h=1133} end
        local refs={}
        scale=1
        for i=1,5 do
            local w=widget("WBP_PalInGameMenuItemSlot_C")
            w.GetOuter=function() return page.WidgetTree end
            w.IsVisible=function() return true end
            w.GetParent=function() return canvas end
            w.GetCachedGeometry=function()
                return {X=1391*scale,Y=(154+161*(i-1))*scale,w=92*scale,h=92*scale}
            end
            refs[i]=w
        end
        scans,pages,reads,walks=0,0,0,0
        function canvas:GetChildrenCount() walks=walks+1 return missing and 0 or #refs end
        function canvas:GetChildAt(i) return refs[i+1] end
        local get=loadout.Get
        function loadout:Get(i) reads=reads+1 return get(self,i) end
        function FindAllOf(name)
            if name:find("WBP_PalInGameMenuItemSlot") then
                scans=scans+1
                if missing then return {} end
            end
            if name=="WBP_InventoryEquipment_C" then pages=pages+1 return {page} end
            if name=="WBP_PalInGameMenuItemSlot_C" then return refs end
            return find(name)
        end
        local slate=obj({GetLocalSize=function(_,g) return {X=g.w,Y=g.h} end,
            LocalToAbsolute=function(_,g,p) return {X=g.X+p.X,Y=g.Y+p.Y} end,
            AbsoluteToLocal=function(_,g,p) return p end})
        function StaticFindObject(path)
            if path:find("SlateBlueprintLibrary") then return slate end
            return lookup(path)
        end
        local construct=StaticConstructObject
        icons=0
        function StaticConstructObject(cls,outer,...)
            if outer~=page.WidgetTree then return construct(cls,outer,...) end
            return panel(obj({SetBrushFromTexture=function() icons=icons+1 end,
                SetBrushColor=function(self,value) self.color=value end,
                SetText=function(self,value) labels[value]=self end}))
        end
        timers[900]()
        function drop_on(slot,btn)
            local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
            local lift=obj({IsLift=function() return false end})
            local service=obj({GetLiftSlotModel=function() return lift end})
            local utility=obj({GetHUDService=function() return service end})
            local lookup=StaticFindObject
            function StaticFindObject(path)
                if path=="/Script/Pal.Default__PalUtility" then return utility end
                return lookup(path)
            end
            local w=obj({MyItemSlotWidget=obj({targetSlot=slot})})
            hooks[base.."OnDragDetected"](w)
            btn.IsHovered=function() return true end
            hooks[base.."OnDropCanceled_Internal"](w)
            btn.IsHovered=nil
            timers[40]()
            StaticFindObject=lookup
        end
    """)


def native_buttons(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        hidden=true timers[150]()
        base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local name="WBP_PalInGameMenuItemSlotButton"
        local path="/Game/Pal/Blueprint/UI/Thumbnails/Item/"..name.."."..name.."_C"
        local class,lookup=obj({}),StaticFindObject
        local lib=lookup("/Script/UMG.Default__WidgetBlueprintLibrary")
        local create=lib.Create
        function StaticFindObject(p)
            if p==path then return class end
            if p:find("KismetInputLibrary") then
                return obj({PointerEvent_GetEffectingButton=function(_,event) return {KeyName=event.key} end})
            end
            return lookup(p)
        end
        native={}
        function lib:Create(owner,cls,player)
            if cls~=class then return create(self,owner,cls,player) end
            assert(owner==pc and player==pc)
            local w=widget(name.."_C")
            w.MyItemSlotWidget=obj({})
            w.WBP_PalInvisibleButton=obj({})
            function w:Setup(slot)
                self.MyItemSlotWidget.targetSlot=slot
                native[slot.SlotIndex]=self
            end
            function w:SetToolTipText(value) self.tooltip=value end
            return w
        end
        backpack()
        bag:Get(0).item=item("Axe_Steal",701)
        hidden=false buttons={} timers[900]()
        function native_slot(slot)
            return obj({MyItemSlotWidget=obj({targetSlot=slot}),IsEnableQuickEquip=true})
        end
        right={key="RightMouseButton"}
        function bag_press(w)
            page.CurrentSlot=w
            hooks[base.."OnPreviewMouseButtonDown"](w,{},right)
        end
        function bag_release(w)
            -- The vanilla button tries to equip during mouse-up, before its post hook.
            if w.IsEnableQuickEquip then vanilla_equips=(vanilla_equips or 0)+1 end
            hooks[base.."OnMouseButtonUp"](w,{},right)
            assert(w.IsEnableQuickEquip, "button no longer handles vanilla equipment")
        end
        function focus_bag(slot,gamepad)
            require("SLib.input").gamepad=function() return gamepad end
            local w=native_slot(slot)
            page.CurrentSlot=w
            hooks[base.."On Hovered Internal"](w)
            return function()
                if gamepad then
                    assert(not w.IsEnableQuickEquip, "Y would equip a weapon")
                    hooks[base.."On Use or Move Slot Input Pad"](w)
                else
                    bag_press(w) bag_release(w)
                    assert(not vanilla_equips, "right click equipped a weapon")
                end
            end
        end
    """)


def watch_inventory(lua, tmp_path):
    lua.execute("""
        listeners={}
        function NotifyOnNewObject(path,fn) listeners[path]=fn end
    """)
    screen(lua, tmp_path)
    lua.execute("""
        hidden=true timers[150]()
        buttons={} hidden=false
        queue={}
        EngineTickAvailable=true
        EGameThreadMethod={EngineTick=42}
        function ExecuteInGameThread(fn, method)
            assert(method==42)
            queue[#queue+1]=fn
        end
        class="/Game/Pal/Blueprint/UI/UserInterface/MainMenu/InventoryEquipment/"
            .."WBP_InventoryEquipment.WBP_InventoryEquipment_C"
        created=assert(listeners[class])
    """)


def test_equipment_opens_before_periodic_poll(lua, tmp_path):
    watch_inventory(lua, tmp_path)
    lua.execute("""
        local before=pages
        for i,key in ipairs({"Head","Body","Shield","Glider"}) do
            page["WBP_ItemSlotButton_"..key]=page.WidgetTree.RootWidget:GetChildAt(i-1)
        end
        walks,reads=0,0
        created(page)
        created(page)
        assert(not buttons.Pickaxe and #queue==1)
        queue[1]()
        assert(buttons.Pickaxe and buttons.Grapple and buttons.Axe and buttons["Fishing rod"],
            "equipment visible without tool slots")
        assert(pages==before, "opening scanned all inventory pages")
        assert(walks==0 and reads<=12, "opening traversed the tree or read the loadout twice")
    """)


def test_equipment_tree_ready_one_frame_late(lua, tmp_path):
    watch_inventory(lua, tmp_path)
    lua.execute("""
        local tree=page.WidgetTree
        page.WidgetTree=nil
        created(page)
        queue[1]()
        assert(not buttons.Pickaxe)
        page.WidgetTree=tree
        assert(queue[2], "no retry before the 900 ms poll")()
        assert(buttons.Pickaxe and #queue==2)
    """)


def test_equipment_setup_precedes_first_tick_and_mouse_mode_change(lua, tmp_path):
    watch_inventory(lua, tmp_path)
    lua.execute("""
        ProcessEventAvailable=true
        EGameThreadMethod.ProcessEvent=0
        function ExecuteInGameThread(fn, method) queue[method]=fn end
        pc.bShowMouseCursor=false
        created(page)
        hooks[class..":Setup"](page)
        assert(not buttons.Pickaxe)
        assert(queue[0])()
        local first=assert(buttons.Pickaxe)
        local before=reads
        pc.bShowMouseCursor=true
        queue[42]()
        assert(buttons.Pickaxe==first and reads==before)
    """)


def test_equipment_reuses_discovered_rows_after_first_slate_layout(lua, tmp_path):
    watch_inventory(lua, tmp_path)
    lua.execute("""
        local canvas=page.WidgetTree.RootWidget
        local geometry=canvas.GetCachedGeometry
        function canvas:GetCachedGeometry() return {X=0,Y=0,w=0,h=0} end
        scale,walks=0,0
        created(page)
        queue[1]()
        assert(not buttons.Pickaxe)
        canvas.GetCachedGeometry=geometry
        scale=1
        queue[2]()
        assert(buttons.Pickaxe.parent.layout.y==315 and walks==1, "lost the equipment anchors")
    """)


def test_equipment_open_discarded_on_repossession_or_close(lua, tmp_path):
    watch_inventory(lua, tmp_path)
    lua.execute("""
        local old, before=pc.Pawn,reads
        created(page)
        pc.Pawn=obj({})
        queue[1]()
        pc.Pawn=old
        created(page)
        hidden=true
        queue[2]()
        assert(not buttons.Pickaxe and reads==before)
    """)


def test_left_click_without_a_hud_model_leaves_native_slots_alone(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local empty=assert(native[8])
        assert(empty.MyItemSlotWidget.targetSlot:IsEmpty() and icons==0)
        local click_slot=hooks[base.."OnClicked_Internal"]
        click_slot(empty)
        assert(not next(buttons) and native[8]==empty and swaps==0 and exchanges==0)
        local w=native_slot(bag:Get(0))
        bag_press(w)
        bag_release(w)
        timers[40]() timers[150]()
        local axe=assert(native[8])
        assert(axe.MyItemSlotWidget.targetSlot==loadout:Get(8) and not loadout:Get(8):IsEmpty())
        assert(axe.bShouldDisplayItemInfo and not axe.tooltip and not axe.IsEnableQuickEquip)
        assert(axe.parent.layout.w==92 and axe.layout.w==92)
        click_slot(empty)
        click_slot(axe)
        assert(not next(buttons) and native[8]==axe and swaps==1 and exchanges==0)
        assert(not loadout:Get(8):IsEmpty() and bag:Get(0):IsEmpty())
    """)


def test_french_tool_headings_keep_full_native_tooltips(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local inventory=require("SmartUtilities.inventory_ui")
        local ui=inventory.active_page()
        local lib=ui.widget_lib
        local create=lib.Create
        function lib:Create(...)
            local w=create(self,...)
            function w:SetToolTipText(value) self.tooltip=value end
            return w
        end
        labels,buttons={},{}
        local game=require("SmartUtilities.game_text")
        function StaticFindObject(path)
            return {IsValid=function() return true end, FindRow=function(_, id)
                if id=="ITEM_NAME_GrapplingGun_1" then
                    return {TextData={ToString=function() return "Pistolet-grappin" end}}
                end
            end}
        end
        game.refresh("fr", {})
        inventory.poll(ui.ctx,root,"fr",ui.keys,ui.submit,false)
        assert(labels.Grappin and not labels["Pistolet-grappin"])
        assert(buttons["Pistolet-grappin"].tooltip:find("Pistolet-grappin",1,true))
        assert(labels.Canne and not labels["Canne à pêche"])
        local rod=assert(buttons["Canne à pêche"])
        assert(rod.tooltip:find("Canne à pêche",1,true))
    """)


def test_native_sections_follow_each_equipment_row_and_release_on_close(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        hidden=true timers[150]()
        local host,rows,sections=obj({}),{},{}
        page.Canvas_EquipmentSlots=host
        for i,key in ipairs({"Head","Body","Shield","Glider"}) do
            rows[i]=widget("WBP_PalInGameMenuItemSlotButton_C")
            rows[i].GetCachedGeometry=function()
                return {X=1380,Y=150*i,w=76,h=76}
            end
            page["WBP_ItemSlotButton_"..key]=rows[i]
        end
        local pal=require("SLib.pal_ui")
        function pal.equipment_section(ui,ref,title,button)
            local i=button.MyItemSlotWidget.targetSlot.SlotIndex-5
            assert(ref==rows[i] and ui.page==page)
            local panel=obj({parent=host,GetParent=function(self) return self.parent end,
                RemoveFromParent=function(self) self.parent=nil end})
            sections[title]=panel
            return panel
        end
        hidden=false labels={} timers[900]()
        local first=assert(sections.Grapple)
        assert(sections.Pickaxe and sections.Axe and sections["Fishing rod"])
        assert(not labels.Grapple, "duplicated fallback title")
        local ui=require("SmartUtilities.inventory_ui").active_page()
        assert(math.abs(ui.cells[1].x-1278)<0.1, "drop bounds differ from the native section")
        timers[150]()
        assert(sections.Grapple==first and first.parent==host)
        hooks[base.."OnClicked_Internal"](native[8])
        assert(sections.Grapple==first and first.parent==host and not next(buttons))
        require("SmartUtilities.inventory_ui").poll(ui.ctx,root,"fr",ui.keys,ui.submit,false)
        assert(sections.Canne and sections.Pioche and sections.Grappin and sections.Hache)
        hidden=true timers[150]()
        for _,section in pairs(sections) do assert(not section.parent) end
    """)


def stored_axe(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        axe=bag:Get(0).item
        local w=native_slot(bag:Get(0))
        bag_press(w)
        bag_release(w)
        timers[40]() timers[150]()
        function pull()
            local w=native[8]
            assert(w.IsEnableDragDrop, "stored tool cannot start a Slate drag")
            local op=obj({Payload=w})
            hooks[base.."OnDragDetected"](w,{}, {}, {get=function() return op end})
            assert(op.Payload~=w, "vanilla drop would also click the target")
            return op
        end
        function release(op,slot)
            if slot then hooks[base.."OnDrop"](native_slot(slot),{}, {},op) end
            hooks[base.."OnDropCanceled_Internal"](native[8],op)
            sample()
        end
    """)


def test_native_tool_click_lifts_and_cancels_without_moving_the_item(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        local model=obj({calls=0})
        function model:IsLift() return self.SourceItemSlotId~=nil end
        function model:SelectItemSlot(id,kind)
            assert(not self:IsLift() and kind==0 and id.SlotIndex==8)
            self.calls=self.calls+1
            self.SourceItemSlotId=id
            self.SourceLiftItemInfo={Num=1,ItemId=axe}
        end
        function model:ResetLiftItem() self.SourceItemSlotId=nil end
        local service=obj({GetLiftSlotModel=function() return model end})
        local utility=obj({GetHUDService=function() return service end})
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then return utility end
            return lookup(path)
        end
        local select_slot=hooks[base.."OnClicked_Internal"]
        select_slot(native[7])
        assert(model.calls==0)
        select_slot(native[8])
        assert(model:IsLift() and model.calls==1)
        native[8].IsHovered=function() return true end
        keys.LeftMouseButton=true sample()
        keys.LeftMouseButton=false sample()
        assert(model:IsLift() and swaps==1 and exchanges==0)
        select_slot(native[8])
        assert(not model:IsLift() and loadout:Get(8).item==axe)
        local pending
        function ExecuteInGameThread(fn) pending=fn end
        select_slot(native[8])
        loadout:Get(8).item=item("Axe_Steal",702)
        pending()
        assert(not model:IsLift() and model.calls==1)
    """)


@pytest.mark.parametrize("gamepad", [False, True])
def test_quick_equip_returns_the_recorded_tool_after_native_removal(lua, tmp_path, gamepad):
    stored_axe(lua, tmp_path)
    lua.execute(
        """
        selector.spawnedWeaponsArray={}
        local weapon=loadout:Get(0).item
        bag:Get(2).item,loadout:Get(8).item=axe,nil
        for i=1,6 do timers[150]() end
        local equip=focus_bag(bag:Get(2),...)
        equip()
        assert(loadout:Get(8).item==axe and bag:Get(2):IsEmpty() and swaps==2)
        assert(loadout:Get(0).item==weapon and exchanges==0)
        timers[40]()
    """,
        gamepad,
    )


@pytest.mark.parametrize("first", ["bag", "weapon"])
def test_return_tools_after_looting_a_death_chest(lua, tmp_path, first):
    native_buttons(lua, tmp_path)
    lua.execute("""
        selector.spawnedWeaponsArray={}
        axe=bag:Get(0).item
        drop_on(loadout:Get(4),native[7])
        timers[150]()
        drop_on(bag:Get(0),native[8])
        timers[150]()
        assert(loadout:Get(7).item==pick and loadout:Get(8).item==axe)
        -- Take All can put some tools in native weapon slots and the rest in the bag.
        loadout:Get(4).item,loadout:Get(7).item=pick,nil
        bag:Get(0).item,loadout:Get(8).item=axe,nil
        for i=1,6 do timers[150]() end
        function return_axe()
            focus_bag(bag:Get(0),false)()
            assert(loadout:Get(8).item==axe and bag:Get(0):IsEmpty())
            timers[40]() timers[150]()
        end
        function return_pick()
            drop_on(loadout:Get(4),native[7])
            assert(loadout:Get(7).item==pick and loadout:Get(4):IsEmpty())
            timers[150]()
        end
    """)
    lua.execute("return_axe() return_pick()" if first == "bag" else "return_pick() return_axe()")
    lua.execute("assert(swaps==4 and exchanges==0 and selections==0)")


def test_drag_recovers_the_recorded_pickaxe_from_an_inactive_weapon_slot(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        selector.spawnedWeaponsArray={}
        drop_on(loadout:Get(4),native[7])
        timers[150]()
        assert(loadout:Get(7).item==pick)
        local rifle=loadout:Get(0).item
        bag:Get(2).item,loadout:Get(0).item,loadout:Get(7).item=rifle,pick,nil
        for i=1,6 do timers[150]() end
        drop_on(loadout:Get(0),native[7])
        assert(loadout:Get(7).item==pick and loadout:Get(0):IsEmpty())
        assert(bag:Get(2).item==rifle and swaps==2 and exchanges==0)
    """)


@pytest.mark.parametrize("gamepad", [False, True])
def test_quick_equip_replaces_a_lost_tool_in_a_verified_empty_slot(lua, tmp_path, gamepad):
    stored_axe(lua, tmp_path)
    lua.execute(
        """
        selector.spawnedWeaponsArray={}
        local other=item("Axe_Steal",702)
        bag:Get(2).item,loadout:Get(8).item=other,nil
        for i=1,6 do timers[150]() end
        focus_bag(bag:Get(2),...)()
        assert(loadout:Get(8).item==other and bag:Get(2):IsEmpty() and swaps==2 and exchanges==0)
        timers[40]()
    """,
        gamepad,
    )


@pytest.mark.parametrize("gamepad", [False, True])
def test_quick_equip_after_removal_does_not_wait_for_a_display_poll(lua, tmp_path, gamepad):
    stored_axe(lua, tmp_path)
    lua.execute(
        """
        local gamepad=...
        require("SLib.input").gamepad=function() return gamepad end
        local button=native[8]
        if gamepad then
            hooks[base.."On Use or Move Slot Input Pad"](button)
        else
            hooks[base.."OnPreviewMouseButtonDown"](button,{},right)
        end
        assert(bag:Get(0).item==axe and loadout:Get(8):IsEmpty())
        local equip=focus_bag(bag:Get(0),gamepad)
        timers[40]()
        sample()
        equip()
        assert(bag:Get(0):IsEmpty() and loadout:Get(8).item==axe and swaps==3)
        timers[40]()
    """,
        gamepad,
    )


@pytest.mark.parametrize("gamepad", [False, True])
def test_quick_equip_swaps_again_without_leaving_the_bag_button(lua, tmp_path, gamepad):
    stored_axe(lua, tmp_path)
    lua.execute(
        """
        local second=item("Axe_Steal",702)
        bag:Get(0).item=second
        for i=1,6 do timers[150]() end
        local equip=focus_bag(bag:Get(0),...)
        equip()
        assert(loadout:Get(8).item==second and bag:Get(0).item==axe)
        sample()
        timers[40]()
        sample()
        equip()
        assert(loadout:Get(8).item==axe and bag:Get(0).item==second and exchanges==2)
        timers[40]()
    """,
        gamepad,
    )


def test_controller_polling_never_recreates_missing_shared_directory(lua, tmp_path):
    native_buttons(lua, tmp_path)
    shared = tmp_path / "shared"
    shared.rename(tmp_path / "offline")
    lua.execute("""
        local find = FindFirstOf
        local hud = obj({IsAnyOverlayUIActive=function() return true end})
        function FindFirstOf(name)
            if name == "PalHUDService" then return hud end
            return find(name)
        end
        require("SLib.input").gamepad = function() return true end
        pc.bShowMouseCursor = false
        local launches, warnings = 0, 0
        os.execute = function() launches = launches + 1 return nil, "exit", 1 end
        print = function(line)
            if line:find("Inventory hidden", 1, true) then warnings = warnings + 1 end
        end
        for i = 1, 12 do timers[150]() end
        assert(launches == 0 and warnings == 1 and swaps == 0)
    """)
    assert not shared.exists()


def test_controller_quick_equip_and_remove_use_the_utility_slot(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        require("SLib.input").gamepad=function() return true end
        local hover=assert(hooks[base.."On Hovered Internal"])
        local use=assert(hooks[base.."On Use or Move Slot Input Pad"])
        local axe=bag:Get(0).item
        local w=native_slot(bag:Get(0))
        page.CurrentSlot=w
        hover(w)
        assert(not w.IsEnableQuickEquip)
        use(w)
        page.CurrentSlot=nil
        sample()
        assert(w.IsEnableQuickEquip and loadout:Get(8).item==axe and swaps==1)
        timers[40]() timers[150]()
        local button=native[8]
        local guide=assert(hooks["/Script/Pal.PalHUDService:ShowCommonItemInfo"])
        local data={RelativeWidget=button,TargetItemSlot=loadout:Get(8),IsEnableQuickEquip=false}
        guide(nil,data)
        assert(data.IsEnableQuickEquip and not button.IsEnableQuickEquip)
        data.RelativeWidget=w
        data.IsEnableQuickEquip=false
        guide(nil,data)
        assert(not data.IsEnableQuickEquip)
        function button:UnregisterAction() self.bound=false end
        function button:RegisterAction() self.bound=self.IsEnableQuickEquip end
        hover(button)
        assert(button.bound and not button.IsEnableQuickEquip)
        use(button)
        assert(loadout:Get(8):IsEmpty() and bag:Get(0).item==axe and swaps==2)
    """)


def test_controller_releases_quick_equip_on_sort_and_ignores_stale_actions(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        require("SLib.input").gamepad=function() return true end
        local hover=hooks[base.."On Hovered Internal"]
        local use=hooks[base.."On Use or Move Slot Input Pad"]
        local w=native_slot(bag:Get(0))
        page.CurrentSlot=w
        hover(w)
        assert(not w.IsEnableQuickEquip)
        local pending
        function ExecuteInGameThread(fn) pending=fn end
        use(w)
        bag:Get(0).item=item("Axe_Steal",703)
        sample()
        assert(w.IsEnableQuickEquip)
        pending()
        assert(swaps==0 and loadout:Get(8):IsEmpty())
    """)


def test_bag_right_click_preempts_equip_and_swaps_the_exact_instances(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local first=bag:Get(0).item
        local second=item("Axe_Steal",702)
        local w=native_slot(bag:Get(0))
        bag_press(w)
        bindings[2]()
        assert(not w.IsEnableQuickEquip and swaps==0)
        bag_release(w)
        assert(loadout:Get(8).item==first and bag:Get(0):IsEmpty() and swaps==1)
        timers[40]()
        bag:Get(2).item=second
        for i=1,6 do timers[150]() end
        w=native_slot(bag:Get(2))
        bag_press(w)
        bag_release(w)
        assert(not vanilla_equips and swaps==1 and exchanges==1)
        assert(bag:Get(2).item==first and loadout:Get(8).item==second)
        timers[40]()
        assert(selections==0 and index==1)
    """)


@pytest.mark.parametrize("gamepad", [False, True])
def test_quick_equip_resolves_the_live_item_after_sort_before_ui_refresh(lua, tmp_path, gamepad):
    native_buttons(lua, tmp_path)
    lua.execute(
        """
        local axe=bag:Get(0).item
        bag:Get(3).item,bag:Get(0).item=axe,nil
        local equip=focus_bag(bag:Get(3),...)
        sample()
        equip()
        assert(not vanilla_equips and swaps==1 and loadout:Get(8).item==axe)
    """,
        gamepad,
    )


def test_bag_right_click_leaves_other_items_and_quick_stack_alone(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        bag:Get(1).item=item("Wood",718)
        bag:Get(2).item=item("Axe_Schematic",719)
        for i=1,6 do timers[150]() end
        for _,slot in ipairs({bag:Get(1),bag:Get(2),bag:Get(3),loadout:Get(4)}) do
            local w=native_slot(slot)
            bag_press(w)
            bag_release(w)
        end
        local axe=native_slot(bag:Get(0))
        page.Canvas_QuickStack=obj({IsVisible=function() return true end})
        bag_press(axe)
        bag_release(axe)
        assert(vanilla_equips==5 and swaps==0 and exchanges==0)
    """)


def test_bag_right_click_cancels_on_leave_and_never_equips_a_sorted_replacement(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local w=native_slot(bag:Get(0))
        bag_press(w)
        hooks[base.."OnUnhovered_Internal"](w)
        assert(w.IsEnableQuickEquip and not vanilla_equips and swaps==0)
        bag_press(w)
        bag:Get(0).item=item("Axe_Steal",711)
        for i=1,6 do timers[150]() end
        bag_release(w)
        assert(not vanilla_equips and swaps==0 and exchanges==0 and loadout:Get(8):IsEmpty())
    """)


def test_reverse_drag_returns_to_the_exact_bag_slot_once(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        release(pull(),bag:Get(3))
        assert(swaps==2 and bag:Get(3).item==axe and loadout:Get(8):IsEmpty())
        assert(bag:Get(0):IsEmpty() and exchanges==0)
        timers[40]() timers[150]()
        assert(not native[8].IsEnableDragDrop)
    """)


def test_reverse_drag_rejects_bad_destinations_and_cancelled_gestures(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        bag:Get(1).item=item("Wood",723)
        bag:Get(2).item=item("Pickaxe_Steal",724)
        for i=1,6 do timers[150]() end
        release(pull(),nil)
        for _,target in ipairs({slot(0),bag:Get(1),bag:Get(2),loadout:Get(1),loadout:Get(5),loadout:Get(7)}) do
            release(pull(),target)
        end
        local cancelled=pull()
        bindings[27]()
        release(cancelled,bag:Get(3))
        local changed=pull()
        local other=item("Axe_Steal",725)
        bag:Get(3).item=other
        release(changed,bag:Get(3))
        assert(swaps==1 and exchanges==0 and loadout:Get(8).item==axe and bag:Get(3).item==other)
    """)


def test_quick_stack_interrupts_reverse_drag_and_restores_input(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        local toggle=hooks["/Game/Pal/Blueprint/UI/UserInterface/MainMenu/InventoryEquipment/WBP_InventoryEquipment."
            .."WBP_InventoryEquipment_C:ToggleQuickStackPanel"]
        local stacking=false
        page.Canvas_QuickStack=obj({IsVisible=function() return stacking end})
        local op=pull()
        stacking=true toggle(page)
        stacking=false toggle(page)
        assert(native[8].IsEnableDragDrop)
        release(op,bag:Get(3))
        assert(swaps==1 and loadout:Get(8).item==axe)
        release(pull(),bag:Get(2))
        assert(swaps==2 and bag:Get(2).item==axe)
    """)


def test_reverse_drag_rechecks_empty_target_after_dispatch(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        local run=ExecuteInGameThread
        function ExecuteInGameThread(fn) queued=fn end
        release(pull(),bag:Get(3))
        ExecuteInGameThread=run
        bag:Get(3).item=item("Wood",722)
        queued()
        assert(swaps==1 and exchanges==0 and loadout:Get(8).item==axe)
        assert(bag:Get(0):IsEmpty(), "must not redirect to another empty slot")
    """)


def test_reverse_drag_can_swap_matching_tools_or_use_an_empty_inactive_slot(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        local second=item("Axe_Stone",723)
        bag:Get(3).item=second
        loadout:Get(0).item=nil
        for i=1,6 do timers[150]() end
        release(pull(),bag:Get(3))
        assert(exchanges==1 and loadout:Get(8).item==second and bag:Get(3).item==axe)
        timers[40]() timers[150]()
        release(pull(),loadout:Get(0))
        assert(swaps==2 and loadout:Get(8):IsEmpty() and loadout:Get(0).item==second)
        timers[40]()
        assert(selections==0 and index==1)
    """)


def test_native_incoming_drop_uses_event_target_without_slate_coordinates(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        local second=item("Axe_Stone",723)
        bag:Get(3).item=second
        for i=1,6 do timers[150]() end
        local lookup=StaticFindObject
        local model=obj({IsLift=function() return false end})
        local service=obj({GetLiftSlotModel=function() return model end})
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then
                return obj({GetHUDService=function() return service end})
            end
            return lookup(path)
        end
        local w=native_slot(bag:Get(3))
        local op=obj({Payload=w})
        hooks[base.."OnDragDetected"](w,{}, {},op)
        assert(not native[8].IsEnableDragDrop and op.Payload==w)
        hooks[base.."OnDrop"](native[8],{}, {},op)
        hooks[base.."OnDropCanceled_Internal"](w,op)
        assert(exchanges==1 and bag:Get(3).item==axe and loadout:Get(8).item==second)
        timers[40]() timers[150]()
        assert(native[8].IsEnableDragDrop)
    """)


def test_fallback_reuses_equipment_art_and_marks_a_broken_tool(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local inventory=require("SmartUtilities.inventory_ui")
        local ui=inventory.active_page()
        local construct=StaticConstructObject
        local copies={}
        function StaticConstructObject(...)
            local w=construct(...)
            function w:SetBrush(brush) copies[brush]=self end
            function w:SetColorAndOpacity(color) self.tint=color end
            function w:SetVisibility(v) self.visibility=v end
            return w
        end
        local function art() return obj({Brush={},ColorAndOpacity={}}) end
        local repair=art()
        local ref=obj({Base=art(),FocusFrame=art(),OverlayRepair=obj({
            GetChildrenCount=function() return 1 end,GetChildAt=function() return repair end})})
        ui.equipment={obj({}),ref,obj({}),obj({})}
        for i,button in ipairs(ui.equipment) do
            function button:GetCachedGeometry() return {X=1380,Y=150*i,w=76,h=76} end
        end
        loadout:Get(7).TryGetDynamicItemData=function(_,out)
            out.OutDynamicItemData=obj({Durability=0,MaxDurability=120})
            return true
        end
        drop_on(loadout:Get(4),buttons.Pickaxe)
        buttons={}
        timers[150]()
        assert(copies[ref.Base.Brush] and copies[repair.Brush].visibility==3)
        local focus=assert(copies[ref.FocusFrame.Brush])
        assert(focus.visibility==1)
        buttons.Pickaxe.HasKeyboardFocus=function() return true end
        timers[150]()
        assert(focus.visibility==3 and swaps==1)
    """)


def test_fallback_durability_uses_the_instance_even_at_zero(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local dynamic=obj({Durability=30,MaxDurability=120})
        loadout:Get(7).TryGetDynamicItemData=function(_,out)
            out.OutDynamicItemData=dynamic
            return true
        end
        drop_on(loadout:Get(4),buttons.Pickaxe)
        local function check(expected)
            for i=1,6 do timers[150]() end
            for _,bar in ipairs(bars) do
                if bar.parent==labels.Pickaxe.parent and bar.layout.y==83 then
                    assert(bar.layout.w==expected, "wrong durability")
                    return
                end
            end
            error("missing durability bar")
        end
        check(22.5)
        dynamic.Durability=0
        check(0)
    """)


def test_inventory_withdraws_tool_after_silent_journal_rebuild(lua, tmp_path):
    from tool_host import enable_direct_selection

    screen(lua, tmp_path)
    enable_direct_selection(lua)
    lua.execute("""
        hidden=true timers[150]()
        pc.bShowMouseCursor=false
        backpack()
        loadout:Get(7).item,loadout:Get(4).item=pick,nil
    """)
    next((tmp_path / "shared").glob("SmartUtilities_tools-*.json")).unlink()
    lua.execute("""
        reload()
        buttons={} hidden=false pc.bShowMouseCursor=true
        timers[900]()
        buttons.Pickaxe.IsHovered=function() return true end
        keys.RightMouseButton=true sample() sample()
        timers[40]()
        assert(swaps==1 and bag:Get(0).item==pick and loadout:Get(7):IsEmpty())
    """)


def test_four_native_rows_resize_assign_detach_and_retire_clicks(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local btn=assert(buttons.Pickaxe)
        local panel=btn.parent
        assert(icons==0 and buttons.Grapple and buttons.Axe and buttons["Fishing rod"])
        assert(math.abs(panel.layout.x-1253)<5 and math.abs(panel.layout.y-315)<2)
        scale=0.8
        timers[150]()
        assert(math.abs(panel.layout.y-252)<2)
        click(btn)
        assert(btn.parent==panel and panel.parent and swaps==0)
        assert(not buttons["Pickaxe_Steal  ·  Loadout 5"])
        drop_on(loadout:Get(4),btn)
        assert(loadout:Get(7).item==pick)
        buttons={} timers[150]()
        assert(icons==1, "only the occupied tool slot should have an icon")
        hidden=true
        timers[150]()
        assert(not panel.parent)
        click(btn)
        assert(swaps==1)
    """)


def test_fallback_click_never_opens_an_inventory_menu(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        backpack()
        bag:Get(0).item=item("Axe_Steal",701)
        buttons={}
        for i=1,6 do timers[150]() end
        local function check()
            local count=0
            for _ in pairs(buttons) do count=count+1 end
            assert(count==4 and not buttons.Unequip and not buttons.Next)
        end
        click(buttons.Axe)
        check()
        assert(swaps==0 and loadout:Get(8):IsEmpty())
        drop_on(bag:Get(0),buttons.Axe)
        buttons={} timers[150]()
        click(buttons.Axe)
        check()
        assert(swaps==1 and not loadout:Get(8):IsEmpty())
        buttons.Axe.IsHovered=function() return true end
        keys.RightMouseButton=true sample() sample()
        timers[40]()
        assert(swaps==2 and bag:Get(0).item and loadout:Get(8):IsEmpty())
    """)


def test_detaching_page_retires_button_and_reopening_rebuilds(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local old=assert(buttons.Pickaxe)
        pc.bShowMouseCursor=false
        timers[150]()
        assert(not old.parent.parent)
        buttons={}
        pc.bShowMouseCursor=true
        timers[900]()
        assert(buttons.Pickaxe and buttons.Pickaxe~=old)
        click(old)
        assert(swaps==0 and loadout:Get(4).item==pick)
    """)


def test_missing_equipment_anchors_still_draw_once_without_repeated_scans(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        for i=1,10 do timers[150]() end
        assert(icons==0 and scans==0 and pages==1 and walks==1 and reads<=25,
            ("icons=%d, slot scans=%d, page scans=%d, tree walks=%d, reads=%d"):format(icons,scans,pages,walks,reads))
        local head=buttons.Grapple.parent.layout
        local rod=buttons["Fishing rod"].parent.layout
        assert(math.abs(head.x-1225)<6 and math.abs(head.y-231)<6 and math.abs(rod.y-652)<6)
    """)


def test_inner_inventory_canvas_rescales_without_recreating_buttons(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        local panel=buttons.Grapple.parent
        function page.WidgetTree.RootWidget:GetCachedGeometry()
            return {X=155,Y=135,w=1704*scale,h=890*scale}
        end
        timers[150]()
        assert(math.abs(panel.layout.x-1070)<2 and panel.layout.y==97.5)
        scale=0.7
        timers[150]()
        assert(math.abs(panel.layout.x-749)<2 and math.abs(panel.layout.y-67)<2)
        assert(buttons.Grapple.parent==panel and icons==0 and walks==1)
    """)


def test_overlay_root_without_canvas_keeps_tools_inside_inventory(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        hidden=true timers[150]()
        local root=page.WidgetTree.RootWidget
        root.GetClass=widget("Overlay").GetClass
        function root:AddChildToOverlay(w)
            w.parent=self
            w.GetCachedGeometry=self.GetCachedGeometry
            return obj({SetHorizontalAlignment=function() end,SetVerticalAlignment=function() end})
        end
        hidden=false buttons={} timers[900]()
        local host=assert(buttons.Grapple).parent.parent
        assert(host.parent==root)
        hidden=true timers[150]()
        assert(not host.parent)
    """)


def test_bag_assignment_frees_slot_while_menu_hides_held_actor(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        backpack()
        local tool=item("GrapplingGun4",551)
        bag:Get(1).item=tool
        function pc.Pawn.ShooterComponent:GetHasWeapon() return nil end
        buttons={}
        for i=1,6 do timers[150]() end
        local w=native_slot(bag:Get(1))
        bag_press(w)
        bag_release(w)
        assert(bag:Get(1):IsEmpty() and loadout:Get(6).item==tool and swaps==1)
        timers[40]()
        assert(selections==0 and index==1)
    """)


def lifted_tool(lua, tmp_path, *, missing=False, hide_actor=True):
    screen(lua, tmp_path, missing=missing)
    if hide_actor:
        lua.execute("function pc.Pawn.ShooterComponent:GetHasWeapon() return nil end")
    lua.execute("""
        backpack()
        tool=item("GrapplingGun4",551)
        bag:Get(0).item=tool
        buttons={}
        for i=1,6 do timers[150]() end
        lift=obj({SourceItemSlotId=bag:Get(0):GetSlotId(),SourceLiftItemInfo={Num=1,ItemId=tool},
            IsLift=function(s) return not s.reset end,
            ResetLiftItem=function(s) assert(not s.reset) s.reset=true end})
        local lookup=StaticFindObject
        local service=obj({GetLiftSlotModel=function() return lift end})
        local utility=obj({GetHUDService=function(_,owner) assert(owner==pc) return service end})
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then return utility end
            return lookup(path)
        end
        function drag(btn)
            keys.LeftMouseButton=true sample()
            btn.IsHovered=function() return true end
            keys.LeftMouseButton=false sample() sample()
            btn.IsHovered=nil
        end
    """)


def test_native_drop_moves_once_with_no_weapon_selected(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        index=-1
        drag(buttons.Grapple)
        click(buttons.Grapple)
        assert(lift.reset and swaps==1 and bag:Get(0):IsEmpty() and loadout:Get(6).item==tool)
        timers[40]()
        assert(selections==0 and index==-1 and not buttons.Unequip)
    """)


def test_native_click_to_place_replaces_and_returns_old_tool(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        click(buttons.Grapple)
        assert(lift.reset and swaps==1)
        timers[40]()
        local other=item("GrapplingGun4",552)
        bag:Get(0).item=other
        buttons={}
        for i=1,6 do timers[150]() end
        lift.reset=nil
        lift.SourceLiftItemInfo.ItemId=other
        drag(buttons.Grapple)
        assert(lift.reset and exchanges==1 and bag:Get(0).item==tool and loadout:Get(6).item==other)
        timers[40]()
    """)


def test_native_drop_refuses_foreign_wrong_or_stale_lift(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        drag(buttons.Axe)
        assert(not lift.reset and swaps==0 and exchanges==0)
        lift.SourceLiftItemInfo.Num=2
        drag(buttons.Grapple)
        lift.SourceLiftItemInfo.Num=1
        lift.SourceItemSlotId=slot(0):GetSlotId()
        drag(buttons.Grapple)
        lift.SourceItemSlotId=bag:Get(0):GetSlotId()
        lift.SourceLiftItemInfo.ItemId=item("GrapplingGun4",553)
        drag(buttons.Grapple)
        lift.SourceLiftItemInfo.ItemId=tool
        bag:Get(0).item=item("GrapplingGun4",554)
        drag(buttons.Grapple)
        assert(not lift.reset and swaps==0 and exchanges==0 and loadout:Get(6):IsEmpty())
    """)


def test_native_drop_uses_only_inactive_native_source(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        lift.SourceLiftItemInfo.ItemId=pick
        lift.SourceItemSlotId=loadout:Get(4):GetSlotId()
        index=4
        drag(buttons.Pickaxe)
        assert(not lift.reset and swaps==0)
        index=1
        for i=1,6 do timers[150]() end
        drag(buttons.Pickaxe)
        assert(lift.reset and swaps==1 and loadout:Get(4):IsEmpty() and loadout:Get(7).item==pick)
        timers[40]()
    """)


def test_slate_capture_finishes_over_geometry_without_controller_mouse_event(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local lib=StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        function lib:IsDragDropping() return dragging end
        local layout=StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
        local slate=StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary")
        function slate:IsUnderLocation(g,point) return g.target==point.X end
        function layout:GetMousePositionOnPlatform() return {X=7,Y=1} end
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path:find("WidgetLayoutLibrary") then return layout end
            return lookup(path)
        end
        hidden=true timers[150]()
        hidden=false buttons={} timers[900]()
        function buttons.Grapple:GetCachedGeometry() return {target=7} end
        dragging=true sample() sample()
        assert(swaps==0 and not lift.reset)
        dragging=false sample() sample()
        assert(swaps==1 and lift.reset and loadout:Get(6).item==tool)
    """)


def test_native_drop_does_not_move_if_cursor_changes_during_request(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local count=0
        function lift:IsLift()
            count=count+1
            if count==2 then self.SourceLiftItemInfo.ItemId=item("GrapplingGun4",555) end
            return true
        end
        drag(buttons.Grapple)
        assert(count>=2 and not lift.reset and swaps==0 and bag:Get(0).item==tool)
    """)


def test_escape_cancels_drop_and_active_actor_cannot_be_stored(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        keys.Escape=true
        drag(buttons.Grapple)
        keys.Escape=false
        assert(not lift.reset and swaps==0)
        local weapon=obj({GetItemId=function() return pick end})
        function pc.Pawn.ShooterComponent:GetHasWeapon() return weapon end
        lift.SourceLiftItemInfo.ItemId=pick
        lift.SourceItemSlotId=loadout:Get(4):GetSlotId()
        drag(buttons.Pickaxe)
        assert(not lift.reset and swaps==0 and loadout:Get(4).item==pick)
    """)


def test_right_mouse_binding_over_tool_with_controller_input_consumed(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        click(buttons.Grapple)
        timers[40]()
        buttons={} timers[150]()
        buttons.Grapple.IsHovered=function() return true end
        if bindings[2] then bindings[2]() end
        sample()
        assert(swaps==2 and bag:Get(0).item==tool and loadout:Get(6):IsEmpty(), "right click ignored")
    """)


def test_lift_cleared_on_release_before_next_poll(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        keys.LeftMouseButton=true sample()
        buttons.Grapple.IsHovered=function() return true end
        sample()
        lift.reset=true
        keys.LeftMouseButton=false sample()
        assert(swaps==1 and loadout:Get(6).item==tool and bag:Get(0):IsEmpty(), "drop ignored")
    """)


def test_tool_labels_and_focus_box_follow_native_size(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        for _, name in ipairs({"Grapple","Pickaxe","Axe","Fishing rod"}) do
            local panel=buttons[name].parent
            local label=labels[name]
            assert(label.layout.y+label.layout.h<0, "title inside slot")
            local right=panel.layout.x+label.layout.x+label.layout.w
            assert(1391-15-right>=12, "tool title crowds the equipment divider")
            local found=false
            for _,bar in ipairs(bars) do
                local b=bar.layout
                if bar.parent==label.parent and b.y<0 and b.x<label.layout.x and b.w<b.h
                    and bar.color and bar.color.B>bar.color.R then found=true end
            end
            assert(found,"missing cyan rule")
            assert(math.abs(panel.layout.w-92)<0.1 and panel.layout.h==panel.layout.w)
            assert((panel.scale or 1)==1)
        end
        scale=0.8 timers[150]()
        local panel=buttons.Pickaxe.parent
        assert(math.abs(panel.layout.w-73.6)<0.1 and (panel.scale or 1)==1)
        assert(math.abs(buttons.Pickaxe.layout.w-73.6)<0.1 and buttons.Pickaxe.layout.h==panel.layout.h)
    """)


def test_native_widget_drag_when_controller_and_lift_are_both_cleared(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        lift.reset=true
        local start=hooks[base.."OnDragDetected"]
        local finish=hooks[base.."OnDropCanceled_Internal"]
        if start then start(widget) end
        buttons.Grapple.IsHovered=function() return true end
        if finish then finish(widget) end
        sample()
        assert(swaps==1 and loadout:Get(6).item==tool and bag:Get(0):IsEmpty())
    """)


def test_drag_never_follows_a_replacement_or_an_escape(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        keys.LeftMouseButton=true sample()
        buttons.Grapple.IsHovered=function() return true end
        lift.reset=true keys.Escape=true sample()
        keys={} sample()
        assert(swaps==0)
        lift.reset=false keys.LeftMouseButton=true sample()
        bag:Get(0).item=item("GrapplingGun4",556)
        buttons={}
        for i=1,6 do timers[150]() end
        buttons.Grapple.IsHovered=function() return true end
        lift.reset=true keys.LeftMouseButton=false sample()
        assert(swaps==0 and loadout:Get(6):IsEmpty())
    """)


def test_escape_key_binding_cancels_native_capture_while_over_tool(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        hooks[base.."OnDragDetected"](widget)
        buttons.Grapple.IsHovered=function() return true end
        lift.reset=true
        if bindings[27] then bindings[27]() end
        hooks[base.."OnDropCanceled_Internal"](widget)
        sample()
        assert(swaps==0 and bag:Get(0).item==tool)
    """)


def test_native_drop_handoff_and_right_click_retire_with_page(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        local immediate=ExecuteInGameThread
        function ExecuteInGameThread(fn) queued=fn end
        hooks[base.."OnDragDetected"](widget)
        buttons.Grapple.IsHovered=function() return true end
        lift.reset=true
        hooks[base.."OnDropCanceled_Internal"](widget)
        assert(queued)
        hidden=true timers[150]()
        hidden=false buttons={} timers[900]()
        queued()
        assert(swaps==0 and bag:Get(0).item==tool)
        ExecuteInGameThread=immediate
        lift.reset=false
        click(buttons.Grapple)
        timers[40]()
        buttons={} timers[150]()
        function ExecuteInGameThread(fn) queued=fn end
        buttons.Grapple.IsHovered=function() return true end
        bindings[2]()
        hidden=true timers[150]()
        hidden=false buttons={} timers[900]()
        buttons.Grapple.IsHovered=function() return true end
        queued()
        assert(swaps==1 and loadout:Get(6).item==tool)
    """)


def test_slate_payload_without_live_lift_or_controller_click(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local lib=StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        local op=obj({Payload=obj({GetTargetSlot=function(_,out) out.targetSlot=bag:Get(0) end})})
        function lib:IsDragDropping() return dragging end
        function lib:GetDragDroppingContent() return op end
        lift.reset=true
        dragging=true sample()
        buttons.Grapple.IsHovered=function() return true end
        dragging=false sample()
        assert(swaps==1 and loadout:Get(6).item==tool)
        timers[40]()
        buttons={} timers[150]()
        assert(labels.Grapple.layout.y<0)
    """)


def test_left_click_after_cancelled_drag_does_not_assign_a_tool(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        lift.reset=true
        hooks[base.."OnDragDetected"](widget)
        require("SmartUtilities.inventory_ui").cancel_drag()
        local panel=buttons.Grapple.parent
        click(buttons.Grapple)
        assert(panel.parent and swaps==0 and bag:Get(0).item==tool)
    """)


def test_native_hover_wins_when_slate_platform_position_is_outside(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        click(buttons.Grapple)
        timers[40]()
        buttons={} timers[150]()
        local ui=require("SmartUtilities.inventory_ui").active_page()
        function ui.lib:GetMousePositionOnPlatform() return {X=0,Y=0} end
        function ui.slate:IsUnderLocation() return false end
        buttons.Grapple.GetCachedGeometry=function() return {} end
        buttons.Grapple.WBP_PalInvisibleButton=obj({IsHovered=function() return true end})
        bindings[2]()
        assert(swaps==2 and bag:Get(0).item==tool, "native hover lost to platform coordinates")
    """)


def test_drop_and_remove_use_viewport_position_during_mouse_capture(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local ui=require("SmartUtilities.inventory_ui").active_page()
        function ui.lib:GetViewportWidgetGeometry() return {X=80,Y=30} end
        function ui.lib:GetMousePositionOnViewport() return {X=1220,Y=140} end
        function ui.lib:GetMousePositionOnPlatform() return {X=0,Y=0} end
        function ui.slate:IsUnderLocation() return false end
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        hooks[base.."OnDragDetected"](widget)
        lift.reset=true
        hooks[base.."OnDropCanceled_Internal"](widget)
        assert(swaps==1 and loadout:Get(6).item==tool, "release missed the cell")
        timers[40]()
        buttons={} timers[150]()
        bindings[2]()
        assert(swaps==2 and bag:Get(0).item==tool)
    """)


def test_native_preview_mouse_removes_once_without_controller_or_keybind(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        click(buttons.Grapple)
        timers[40]()
        buttons={} timers[150]()
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path:find("KismetInputLibrary") then
                return obj({PointerEvent_GetEffectingButton=function(_,event) return {KeyName=event.key} end})
            end
            return lookup(path)
        end
        local preview=hooks["/Script/UMG.UserWidget:OnPreviewMouseButtonDown"]
        if preview then
            preview(buttons.Grapple,{}, {key="LeftMouseButton"})
            preview(page,{}, {key="RightMouseButton"})
            assert(swaps==1)
            preview(buttons.Grapple,{}, {key="RightMouseButton"})
        end
        assert(swaps==2 and bag:Get(0).item==tool, "right button event ignored")
        bindings[2]()
        assert(swaps==2)
    """)


def test_direct_equipment_buttons_follow_individual_rows_without_a_fifth_anchor(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        hidden=true timers[150]()
        local ys={63,242,413,597}
        for i,key in ipairs({"Head","Body","Shield","Glider"}) do
            local w=widget("WBP_PalInGameMenuItemSlotButton_C")
            function w:GetCachedGeometry()
                return {X=1380*scale,Y=ys[i]*scale,w=102*scale,h=102*scale}
            end
            page["WBP_ItemSlotButton_"..key]=w
        end
        hidden=false buttons={} timers[900]()
        local function check()
            for i,name in ipairs({"Grapple","Pickaxe","Axe","Fishing rod"}) do
                local slot=buttons[name].parent.layout
                assert(math.abs(slot.y-ys[i]*scale)<0.1, name.." y="..slot.y)
                assert(math.abs(slot.h-102*scale)<0.1)
            end
        end
        check()
        ys[3]=421
        scale=0.75
        timers[150]()
        check()
        assert(scans==0)
    """)


def test_viewport_fallback_matches_native_spacing_on_1440p_capture(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        function page.WidgetTree.RootWidget:GetCachedGeometry() return {X=0,Y=0,w=1920,h=1080} end
        timers[150]()
        local expected={63,242,413,597}
        for i,name in ipairs({"Grapple","Pickaxe","Axe","Fishing rod"}) do
            local y=buttons[name].parent.layout.y*4/3-230
            assert(math.abs(y-expected[i])<1.1, name.." y="..y)
        end
    """)


def test_native_release_keeps_original_target_before_slate_poll(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        local lib=StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        function lib:IsDragDropping() return dragging end
        hooks[base.."OnDragDetected"](widget)
        dragging=true sample()
        buttons.Grapple.IsHovered=function() return true end
        local run=ExecuteInGameThread
        function ExecuteInGameThread(fn) queued=fn end
        lift.reset=true
        hooks[base.."OnDropCanceled_Internal"](widget)
        buttons.Grapple.IsHovered=nil
        dragging=false sample()
        ExecuteInGameThread=run
        queued()
        assert(swaps==1 and loadout:Get(6).item==tool)
    """)


def test_drag_cancel_outside_cell_cannot_drop_after_cursor_moves(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        hooks[base.."OnDragDetected"](widget)
        lift.reset=true
        hooks[base.."OnDropCanceled_Internal"](widget)
        buttons.Grapple.IsHovered=function() return true end
        sample()
        assert(swaps==0 and bag:Get(0).item==tool)
    """)


def viewport_pickaxe(lua, tmp_path):
    lifted_tool(lua, tmp_path, missing=True)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local ui=require("SmartUtilities.inventory_ui").active_page()
        function ui.canvas:GetCachedGeometry() return {X=0,Y=0,w=1920,h=1080} end
        function ui.lib:GetViewportWidgetGeometry() return {X=0,Y=0} end
        function ui.slate:AbsoluteToLocal() return {X=0/0,Y=0/0} end
        for i=4,14 do
            local entry=slot(i)
            entry.ContainerId=bag:GetId()
            bag.SlotArray[i+1]=entry
        end
        for i=1,13 do bag:Get(i).item=item("Wood",800+i) end
        index=4
        bag:Get(14).item,loadout:Get(4).item=pick,nil
        lift.reset=true
        buttons={}
        for i=1,6 do timers[150]() end
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(14)})})
        function release_pickaxe()
            hooks[base.."OnDragDetected"](widget)
            hooks[base.."OnDropCanceled_Internal"](widget)
        end
        layout_lib=ui.lib
    """)


def test_pickaxe_drop_in_viewport_ignores_nan_slate_transform(lua, tmp_path):
    viewport_pickaxe(lua, tmp_path)
    lua.execute("""
        function layout_lib:GetMousePositionOnViewport() return {X=1227,Y=393} end
        release_pickaxe()
        assert(swaps==1 and loadout:Get(7).item==pick and bag:Get(14):IsEmpty(), "pickaxe drop missed")
        timers[40]()
        buttons={} timers[150]()
        buttons.Pickaxe.IsHovered=function() return true end
        bindings[2]()
        assert(swaps==2 and bag:Get(14).item==pick and loadout:Get(7):IsEmpty())
    """)


def test_drop_accepts_near_misses_without_extending_right_click(lua, tmp_path):
    viewport_pickaxe(lua, tmp_path)
    lua.execute("""
        -- Native tool bounds start at (1188,354), with a 76.8-unit side.
        function layout_lib:GetMousePositionOnViewport() return {X=1173,Y=338} end
        release_pickaxe()
        assert(swaps==1 and loadout:Get(7).item==pick)
        timers[40]() timers[150]()
        bindings[2]()
        assert(swaps==1 and loadout:Get(7).item==pick)
    """)


def test_pickaxe_drop_recovers_nonfinite_viewport_input_from_dpi_scaled_pixels(lua, tmp_path):
    viewport_pickaxe(lua, tmp_path)
    lua.execute("""
        function layout_lib:GetMousePositionOnViewport() return {X=0/0,Y=math.huge} end
        function layout_lib:GetViewportScale() return 4/3 end
        function pc:GetMousePosition(x,y)
            x.LocationX,y.LocationY=1636,524
            return true
        end
        release_pickaxe()
        assert(swaps==1 and loadout:Get(7).item==pick and bag:Get(14):IsEmpty())
    """)


def test_pickaxe_drop_does_not_guess_from_invalid_or_outside_pointer(lua, tmp_path):
    viewport_pickaxe(lua, tmp_path)
    lua.execute("""
        function layout_lib:GetMousePositionOnViewport() return {X=0/0,Y=393} end
        function layout_lib:GetViewportScale() return 0 end
        function pc:GetMousePosition(x,y) x.LocationX,y.LocationY=1227,393 return true end
        release_pickaxe()
        function layout_lib:GetViewportScale() return 1 end
        function pc:GetMousePosition(x,y) x.LocationX,y.LocationY=1227,393 return false end
        release_pickaxe()
        function layout_lib:GetMousePositionOnViewport() return {X=1227,Y=320} end
        function pc:GetMousePosition(x,y) x.LocationX,y.LocationY=1227,393 return true end
        release_pickaxe()
        assert(swaps==0 and bag:Get(14).item==pick and loadout:Get(7):IsEmpty())
    """)


def open_with_borrowed_pickaxe(lua, tmp_path):
    lifted_tool(lua, tmp_path, hide_actor=False)
    lua.execute("""
        lift.reset=true
        pc.bShowMouseCursor=false timers[150]()
        choose(7,4)
        press("Two","LeftAlt") settle()
        assert(index==4 and loadout:Get(4).item==pick and swaps==2)
        buttons={}
        pc.bShowMouseCursor=true timers[900]()
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        function release_on(button,source)
            local widget=obj({MyItemSlotWidget=obj({targetSlot=source})})
            hooks[base.."OnDragDetected"](widget)
            button.IsHovered=function() return true end
            hooks[base.."OnDropCanceled_Internal"](widget)
            button.IsHovered=nil
        end
    """)


def test_native_drag_and_removal_of_other_tool_during_borrow(lua, tmp_path):
    lua.execute('require("config").debug=true')
    open_with_borrowed_pickaxe(lua, tmp_path)
    lua.execute("""
        release_on(buttons.Grapple,bag:Get(0))
        assert(swaps==3 and loadout:Get(6).item==tool, "unrelated drag blocked")
        timers[40]() buttons={} timers[150]()
        buttons.Grapple.IsHovered=function() return true end
        bindings[2]()
        assert(swaps==4 and bag:Get(0).item==tool and loadout:Get(4).item==pick)
        buttons={} timers[40]() timers[150]()
        require("SLib.hud_toast").show=function(message) toast=message end
        buttons.Pickaxe.IsHovered=function() return true end
        bindings[2]()
        assert(toast and toast:find("Stow") and swaps==4, "missing feedback on borrowed tool")
        pc.bShowMouseCursor=false timers[150]()
        press("Two","LeftAlt") settle()
        assert(index==1 and loadout:Get(7).item==pick and loadout:Get(4):IsEmpty())
    """)


def test_menu_interrupts_switch_then_right_click_recovers_return(lua, tmp_path):
    open_with_borrowed_pickaxe(lua, tmp_path)
    lua.execute("""
        release_on(buttons.Grapple,bag:Get(0))
        timers[40]()
        pc.bShowMouseCursor=false timers[150]()
        press("One","LeftAlt")
        assert(step() and loadout:Get(7).item==pick and loadout:Get(4):IsEmpty())
        pc.bShowMouseCursor=true
        local moves=swaps
        timers[40]()
        assert(swaps==moves and loadout:Get(6).item==tool and index==1)
        local replacement=item("Other",712)
        loadout:Get(4).item=replacement
        buttons={} timers[900]()
        buttons.Pickaxe.IsHovered=function() return true end
        bindings[2]()
        timers[40]()
        assert(swaps==moves+1 and loadout:Get(7):IsEmpty() and bag:Get(0).item==pick)
        assert(loadout:Get(4).item==replacement and exchanges==0)
    """)


def test_native_redrop_after_manual_unequip_with_inventory_open(lua, tmp_path):
    open_with_borrowed_pickaxe(lua, tmp_path)
    lua.execute("""
        bag:Get(1).item,loadout:Get(4).item=pick,nil
        buttons={}
        for i=1,6 do timers[150]() end
        release_on(buttons.Pickaxe,bag:Get(1))
        assert(swaps==3 and loadout:Get(7).item==pick and bag:Get(1):IsEmpty())
        timers[40]() buttons={} timers[150]()
        buttons.Pickaxe.IsHovered=function() return true end
        bindings[2]()
        assert(swaps==4 and bag:Get(1).item==pick and loadout:Get(7):IsEmpty())
    """)


def test_quick_stack_suspends_tools_inside_visible_inventory(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        local stacking=false
        page.Canvas_QuickStack=obj({IsVisible=function() return stacking end})
        page.Canvas_EquipmentSlots=obj({IsVisible=function() return not stacking end})
        local old=buttons.Pickaxe
        local cell=buttons.Pickaxe.parent
        stacking=true
        click(old)
        assert(swaps==0, "queued selection reached the quick stack panel")
        timers[150]()
        assert(not cell.parent and page:IsVisible(), "overlay is still mounted")
        local count,opened=reads,pages
        for i=1,10 do timers[150]() end
        assert(reads==count and pages==opened, "hidden panel is still scanning")
        buttons={} stacking=false timers[150]()
        assert(buttons.Pickaxe and buttons.Pickaxe.parent.parent and buttons.Pickaxe~=old)
        click(old)
        assert(swaps==0)
    """)


def test_native_quick_stack_toggle_retires_pending_drag_without_waiting_for_poll(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local path="/Game/Pal/Blueprint/UI/UserInterface/MainMenu/InventoryEquipment/WBP_InventoryEquipment."
            .."WBP_InventoryEquipment_C:ToggleQuickStackPanel"
        local toggle=assert(hooks[path], "missing native toggle")
        local quick=1
        page.Canvas_QuickStack=obj({GetVisibility=function() return quick end})
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        local panel=buttons.Grapple.parent
        lift.reset=true
        hooks[base.."OnDragDetected"](widget)
        buttons.Grapple.IsHovered=function() return true end
        quick=0
        toggle(obj({get=function() return page end}))
        assert(not panel.parent)
        quick=1 buttons={}
        toggle(page)
        assert(buttons.Grapple and buttons.Grapple.parent.parent)
        buttons.Grapple.IsHovered=function() return true end
        hooks[base.."OnDropCanceled_Internal"](widget)
        assert(swaps==0 and bag:Get(0).item==tool)
    """)


def test_equipment_panel_hidden_without_quick_stack_suspends_fallback(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        local panel=buttons.Pickaxe.parent
        page.Canvas_EquipmentSlots=obj({IsVisible=function() return false end})
        timers[150]()
        assert(not panel.parent)
        page.Canvas_EquipmentSlots.IsVisible=function() return true end
        buttons={} timers[150]()
        assert(buttons.Pickaxe and buttons.Pickaxe.parent.parent)
    """)


@pytest.mark.parametrize(
    "pick,axe,home",
    [
        (None, None, 7),
        ("Pickaxe_Steal", None, 8),
        ("Pickaxe_Steal", "Axe_Steal", 7),
        (None, "LaserMiningTool", 8),
        ("LaserMiningTool", "LaserMiningTool", 7),
    ],
)
def test_multicutter_right_click_prefers_existing_then_empty_then_pickaxe(lua, tmp_path, pick, axe, home):
    native_buttons(lua, tmp_path)
    lua.execute(
        """
        local pick,axe,home=...
        pc.bShowMouseCursor=false timers[150]()
        if pick then loadout:Get(4).item=item(pick,801) choose(7,4) end
        if axe then loadout:Get(4).item=item(axe,802) choose(8,4) end
        local cutter=item("LaserMiningTool",803)
        local old,other=loadout:Get(home).item,loadout:Get(15-home).item
        bag:Get(2).item=cutter
        pc.bShowMouseCursor=true timers[900]()
        local w=native_slot(bag:Get(2))
        bag_press(w) bag_release(w)
        assert(not vanilla_equips and loadout:Get(home).item==cutter)
        timers[40]()
        assert(bag:Get(2).item==old and loadout:Get(15-home).item==other)
    """,
        pick,
        axe,
        home,
    )


@pytest.mark.parametrize("home", [6, 7, 8, 9])
def test_multicutter_drag_uses_the_drop_cell_and_allows_reverse_exchange(lua, tmp_path, home):
    native_buttons(lua, tmp_path)
    lua.execute(
        """
        local home=...
        local lookup=StaticFindObject
        local model=obj({IsLift=function() return false end})
        local service=obj({GetLiftSlotModel=function() return model end})
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then
                return obj({GetHUDService=function() return service end})
            end
            return lookup(path)
        end
        local cutter=item("LaserMiningTool",810)
        local other=item(home==7 and "Pickaxe_Steal" or "Axe_Steal",811)
        bag:Get(1).item=cutter bag:Get(2).item=other
        for i=1,6 do timers[150]() end
        local w=native_slot(bag:Get(1))
        local op=obj({Payload=w})
        hooks[base.."OnDragDetected"](w,{}, {},op)
        hooks[base.."OnDrop"](native[home],{}, {},op)
        hooks[base.."OnDropCanceled_Internal"](w,op)
        if home==6 or home==9 then
            assert(bag:Get(1).item==cutter and swaps==0 and exchanges==0)
            return
        end
        assert(loadout:Get(home).item==cutter and swaps==1)
        timers[40]() timers[150]()
        local source=native[home]
        op=obj({Payload=source})
        hooks[base.."OnDragDetected"](source,{}, {},op)
        hooks[base.."OnDrop"](native_slot(bag:Get(2)),{}, {},op)
        hooks[base.."OnDropCanceled_Internal"](source,op)
        assert(exchanges==1 and bag:Get(2).item==cutter and loadout:Get(home).item==other)
    """,
        home,
    )


def test_fallback_multicutter_drag_preserves_headings_and_uses_its_texture(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local find=StaticFindObject
        function StaticFindObject(path)
            if path:find("T_itemicon_Weapon_LaserMiningTool",1,true) then texture=true end
            return find(path)
        end
        local cutter=item("LaserMiningTool",812)
        loadout:Get(4).item=cutter
        buttons={}
        for i=1,6 do timers[150]() end
        drop_on(loadout:Get(4),buttons.Axe)
        labels={} timers[150]()
        assert(loadout:Get(8).item==cutter and texture)
        assert(labels.Pickaxe and labels.Axe and not labels.Multicutter)
    """)


def test_quick_stack_restores_reserved_bag_button_and_cancels_the_press(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local w=native_slot(bag:Get(0))
        bag_press(w)
        assert(not w.IsEnableQuickEquip)
        page.Canvas_QuickStack=obj({IsVisible=function() return true end})
        timers[150]()
        assert(w.IsEnableQuickEquip)
        page.Canvas_QuickStack=nil
        timers[150]()
        bag_release(w)
        assert(swaps==0 and exchanges==0)
    """)


def test_replaced_drag_operation_cannot_fall_back_to_hover(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local w=native_slot(bag:Get(0))
        local lookup=StaticFindObject
        local model=obj({IsLift=function() return false end})
        local service=obj({GetLiftSlotModel=function() return model end})
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then
                return obj({GetHUDService=function() return service end})
            end
            return lookup(path)
        end
        local original=obj({Payload=w})
        local replacement=obj({Payload=w})
        native[8].IsHovered=function() return true end
        hooks[base.."OnDragDetected"](w,{}, {},original)
        hooks[base.."OnDrop"](native[8],{}, {},replacement)
        hooks[base.."OnDropCanceled_Internal"](w,original)
        assert(swaps==0 and loadout:Get(8):IsEmpty())
    """)


def test_quick_equip_respects_another_mods_equipment_row(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local inventory=require("SmartUtilities.inventory_ui")
        local ctx=inventory.active_page().ctx
        inventory.close()
        local peer=require("SLib.inventory").session("Peer",ctx)
        assert(peer:claim("Shield"))
        timers[150]()
        local ui=inventory.active_page()
        assert(#ui.cells==4 and ui.columns[3]==2)
        local secondary=ui.by_row[3]
        assert(secondary.x+ui.rows[3].w < ui.by_row[2].x)
        assert(secondary.slot.x==secondary.x and secondary.btn==native[8])
        local w=native_slot(bag:Get(0))
        bag_press(w)
        assert(w.IsEnableQuickEquip and not ui.quick)
        peer:close()
        for i=1,6 do timers[150]() end
        assert(#ui.cells==4 and ui.by_row[3].role.key=="axe")
        assert(ui.columns[3]==1 and ui.by_row[3].x==ui.by_row[2].x)
        assert(not secondary.panel.parent)
        bag_press(w)
        assert(not w.IsEnableQuickEquip and ui.quick)
        inventory.close()
        assert(w.IsEnableQuickEquip)
    """)


def test_other_mod_operation_blocks_drag_and_quick_equip_until_released(lua, tmp_path):
    stored_axe(lua, tmp_path)
    lua.execute("""
        local ui=require("SmartUtilities.inventory_ui").active_page()
        local api=require("SLib.inventory")
        local peer=api.session("Peer",ui.ctx)
        bag:Get(0).item=item("Axe_Steal",730)
        for i=1,6 do timers[150]() end
        assert(peer:begin())
        local w=native_slot(bag:Get(0))
        bag_press(w)
        assert(w.IsEnableQuickEquip)
        local op=pull()
        release(op,bag:Get(1))
        assert(swaps==1 and loadout:Get(8).item==axe)
        peer:finish()
        op=pull()
        assert(not peer:begin())
        release(op,bag:Get(1))
        assert(swaps==2 and not peer:begin())
        timers[40]()
        assert(peer:begin())
        peer:close()
    """)


def test_unreadable_bag_item_is_not_a_tool(lua, tmp_path):
    loan_loadout(lua, tmp_path)
    lua.execute("""
        backpack()
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local entry = bag:Get(0)
        entry.item = item("Pickaxe_Steal", 999)
        local state = assert(adapter.tool_snapshot(adapter.get_context(), true))
        local button = obj({MyItemSlotWidget=obj({targetSlot=entry})})
        assert(adapter.bag_tool(button, state) == -1)
        function entry:GetItemId() return nil end
        assert(select("#", adapter.bag_tool(button, state)) == 3)
        assert(not adapter.bag_tool(button, state))
    """)
