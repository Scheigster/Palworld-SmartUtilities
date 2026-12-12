from test_pickaxe import ready


def screen(lua, tmp_path, *, missing=False):
    ready(lua, tmp_path)
    lua.globals().missing = missing
    lua.execute("""
        pc.bShowMouseCursor=true
        local find,lookup=FindAllOf,StaticFindObject
        page=widget("WBP_InventoryEquipment_C")
        page.IsVisible=function() return not hidden end
        local canvas=widget("CanvasPanel")
        page.WidgetTree=obj({RootWidget=canvas,GetOuter=function() return page end})
        local function panel(w)
            w.SetVisibility=function() end
            w.SetRenderTransformPivot=function() end
            w.SetRenderScale=function(self,v) self.scale=v.X end
            w.AddChildToCanvas=function(self,child)
                child.parent=self
                child.layout=obj({SetAnchors=function() end,SetAlignment=function() end,
                    SetPosition=function(s,v) s.x,s.y=v.X,v.Y end,SetSize=function() end,
                    SetZOrder=function() end})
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
            return panel(obj({SetBrushFromTexture=function() icons=icons+1 end}))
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
        assert(math.abs(panel.layout.x-1083)<2 and panel.layout.y==96)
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
