from test_pickaxe import ready


def screen(lua, tmp_path, *, missing=False):
    ready(lua, tmp_path)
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
    """)


def test_four_native_rows_resize_assign_detach_and_retire_clicks(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        local btn=assert(buttons.Pickaxe)
        local panel=btn.parent
        assert(icons==4 and buttons.Grapple and buttons.Axe and buttons["Fishing rod"])
        assert(math.abs(panel.layout.x-1268)<5 and math.abs(panel.layout.y-315)<2)
        scale=0.8
        timers[150]()
        assert(math.abs(panel.layout.y-252)<2)
        click(btn)
        local option=assert(buttons["Pickaxe_Steal  ·  Loadout 5"])
        click(option)
        assert(loadout:Get(7).item==pick)
        timers[40]()
        hidden=true
        timers[150]()
        assert(not panel.parent)
        click(option)
        assert(swaps==1)
    """)


def test_sort_rejects_stale_candidate_and_right_click_returns_to_bag(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        backpack()
        local a,b=item("Axe_Steal",701),item("Axe_Steal",702)
        bag:Get(0).item=a
        bag:Get(1).item=b
        buttons={}
        for i=1,6 do timers[150]() end
        click(buttons.Axe)
        bag:Get(0).item,bag:Get(1).item=b,a
        click(assert(buttons["Axe_Steal  ·  Bag 1"]))
        assert(swaps==0 and loadout:Get(8):IsEmpty())
        buttons={}
        timers[150]()
        click(buttons.Axe)
        click(assert(buttons["Axe_Steal  ·  Bag 2"]))
        assert(swaps==1 and loadout:Get(8).item==a)
        timers[40]()
        buttons={}
        timers[150]()
        buttons.Axe.IsHovered=function() return true end
        keys.RightMouseButton=true sample() sample()
        timers[40]()
        assert(swaps==2 and bag:Get(1).item==a and loadout:Get(8):IsEmpty())
    """)


def test_detaching_page_retires_selection_and_reopening_rebuilds(lua, tmp_path):
    screen(lua, tmp_path)
    lua.execute("""
        click(buttons.Pickaxe)
        local old=assert(buttons["Pickaxe_Steal  ·  Loadout 5"])
        pc.bShowMouseCursor=false
        timers[150]()
        assert(not old.parent.parent)
        buttons={}
        pc.bShowMouseCursor=true
        timers[900]()
        assert(buttons.Pickaxe and not buttons["Pickaxe_Steal  ·  Loadout 5"])
        click(old)
        assert(swaps==0 and loadout:Get(4).item==pick)
    """)


def test_missing_equipment_anchors_still_draw_once_without_repeated_scans(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        for i=1,10 do timers[150]() end
        assert(icons==4 and scans==0 and pages==1 and walks==1 and reads<=25,
            ("icons=%d, slot scans=%d, page scans=%d, tree walks=%d, reads=%d"):format(icons,scans,pages,walks,reads))
        local head=buttons.Grapple.parent.layout
        local rod=buttons["Fishing rod"].parent.layout
        assert(math.abs(head.x-1238)<6 and math.abs(head.y-231)<6 and math.abs(rod.y-652)<6)
    """)


def test_inner_inventory_canvas_rescales_without_recreating_buttons(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        local panel=buttons.Grapple.parent
        function page.WidgetTree.RootWidget:GetCachedGeometry()
            return {X=155,Y=135,w=1704*scale,h=890*scale}
        end
        timers[150]()
        assert(math.abs(panel.layout.x-1083)<2 and panel.layout.y==97.5)
        scale=0.7
        timers[150]()
        assert(math.abs(panel.layout.x-758)<2 and math.abs(panel.layout.y-67)<2)
        assert(buttons.Grapple.parent==panel and icons==4 and walks==1)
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
    screen(lua, tmp_path)
    lua.execute("""
        backpack()
        local tool=item("GrapplingGun4",551)
        bag:Get(1).item=tool
        function pc.Pawn.ShooterComponent:GetHasWeapon() return nil end
        buttons={}
        for i=1,6 do timers[150]() end
        click(buttons.Grapple)
        click(assert(buttons["GrapplingGun4  ·  Bag 2"]))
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
        assert(selections==0 and index==-1 and not buttons["GrapplingGun4  ·  Bag 1"])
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


def test_picker_assignment_after_lost_release_does_not_eat_right_click(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        local base="/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:"
        local widget=obj({MyItemSlotWidget=obj({targetSlot=bag:Get(0)})})
        lift.reset=true
        hooks[base.."OnDragDetected"](widget)
        hooks[base.."OnDragDetected"](widget)
        click(buttons.Grapple)
        click(assert(buttons["GrapplingGun4  ·  Bag 1"]))
        timers[40]()
        buttons={} timers[150]()
        buttons.Grapple.IsHovered=function() return true end
        bindings[2]()
        assert(swaps==2 and bag:Get(0).item==tool, "lost release swallowed right click")
    """)


def test_native_hover_wins_when_slate_platform_position_is_outside(lua, tmp_path):
    lifted_tool(lua, tmp_path)
    lua.execute("""
        click(buttons.Grapple)
        timers[40]()
        buttons={} timers[150]()
        local ui=require("UtilitySlots.inventory_ui").active_page()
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
        local ui=require("UtilitySlots.inventory_ui").active_page()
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
        local ui=require("UtilitySlots.inventory_ui").active_page()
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
    open_with_borrowed_pickaxe(lua, tmp_path)
    lua.execute("""
        release_on(buttons.Grapple,bag:Get(0))
        assert(swaps==3 and loadout:Get(6).item==tool, "unrelated drag blocked")
        timers[40]() buttons={} timers[150]()
        buttons.Grapple.IsHovered=function() return true end
        bindings[2]()
        assert(swaps==4 and bag:Get(0).item==tool and loadout:Get(4).item==pick)
        timers[40]() buttons={} timers[150]()
        require("UtilitySlots.hud_toast").show=function(message) toast=message end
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


def test_quick_stack_suspends_tools_and_picker_inside_visible_inventory(lua, tmp_path):
    screen(lua, tmp_path, missing=True)
    lua.execute("""
        local stacking=false
        page.Canvas_QuickStack=obj({IsVisible=function() return stacking end})
        page.Canvas_EquipmentSlots=obj({IsVisible=function() return not stacking end})
        click(buttons.Pickaxe)
        local old=assert(buttons["Pickaxe_Steal  ·  Loadout 5"])
        local cell=buttons.Pickaxe.parent
        stacking=true
        click(old)
        assert(swaps==0, "queued selection reached the quick stack panel")
        timers[150]()
        assert(not cell.parent and not old.parent.parent and page:IsVisible(), "overlay is still mounted")
        local count,opened=reads,pages
        for i=1,10 do timers[150]() end
        assert(reads==count and pages==opened, "hidden panel is still scanning")
        buttons={} stacking=false timers[150]()
        assert(buttons.Pickaxe and buttons.Pickaxe.parent.parent and not buttons["Pickaxe_Steal  ·  Loadout 5"])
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
