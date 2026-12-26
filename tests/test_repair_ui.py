import pytest
from tool_host import ready


def open_bench(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local function noop() end
        local function panel(...)
            local p=obj({children={...}, Slot=obj({Padding={Left=6,Top=4,Right=6,Bottom=4}}),
                GetParent=function(self) return self.parent end,
                GetChildAt=function(self,i) return self.children[i+1] end,
                GetChildrenCount=function(self) return #self.children end,
                GetDesiredSize=function() return {X=76,Y=76} end,
                SetText=function(self,t) self.text=t end, SetFont=noop,SetColorAndOpacity=noop,
                SetVisibility=noop,SetBrush=noop,SetRenderOpacity=noop,GetRenderOpacity=function() return 1 end,
                SetHeightOverride=function(self,h) self.height=h end,
                SetWidthOverride=function(self,w) self.width=w end,SetStretch=noop})
            function p:AddChild(child)
                table.insert(self.children,child)
                child.parent=self
                return obj({SetPadding=noop,SetHorizontalAlignment=noop,SetVerticalAlignment=noop})
            end
            p.AddChildToHorizontalBox,p.AddChildToVerticalBox=p.AddChild,p.AddChild
            function p:RemoveFromParent()
                for i,v in ipairs(self.parent.children) do
                    if v==self then table.remove(self.parent.children,i) break end
                end
                self.parent=nil
            end
            for _,child in ipairs(p.children) do child.parent=p end
            return p
        end
        local image,label=panel(),panel()
        local weapon,shield=panel(),panel()
        column=panel(panel(panel(image,label),panel(panel(weapon))),panel(),panel(panel(),panel(shield)))
        if width_override ~= nil then
            local ref=weapon:GetParent()
            ref.WidthOverride=width_override
            function ref:GetDesiredSize() return {X=0,Y=0} end
        end
        function StaticConstructObject() return panel() end
        local lib=StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        function lib:Create()
            local w=panel()
            w.MyItemSlotWidget=obj({})
            function w:Setup(slot) self.MyItemSlotWidget.targetSlot=slot end
            return w
        end
        local function visible() return not closed end
        local function owner() return pc end
        page=obj({WidgetTree=obj({}),WBP_ItemSlotButton_Weapon_00=weapon,WBP_ItemSlotButton_Shield=shield,
            IsVisible=visible,GetOwningPlayer=owner,OnUpdateItemDurability=noop})
        function page:OnClickedSlot_Internal(button) selected_slot=button.MyItemSlotWidget.targetSlot end
        bench=obj({WBP_IngameMenu_Repair=page,IsActivated=visible,IsVisible=visible,GetOwningPlayer=owner})
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_RepairEquipment_C" then return {bench} end
            return find(name)
        end
        local function hook(suffix)
            for path,fn in pairs(hooks) do if path:sub(-#suffix)==suffix then return fn end end
            error("missing hook "..suffix)
        end
        function refresh() hook("WBP_RepairEquipment_C:RefreshRepairable")(bench) end
        function click_tool(btn) hook("WBP_PalItemSlotButtonBase_C:OnClicked_Internal")(btn) end
        function tools()
            local buttons={}
            local function walk(v)
                if v.MyItemSlotWidget then table.insert(buttons,v) end
                for _,child in ipairs(v.children) do walk(child) end
            end
            walk(column)
            return buttons
        end
        refresh()
    """)


def test_bench_uses_dynamic_maxima_and_only_falls_back_to_static_durability(lua, tmp_path):
    open_bench(lua, tmp_path)
    lua.execute("""
        local lookups,weights,updates=0,0,{}
        local data=obj({Durability=300,Rarity=4,GetWorldScaledWeight=function()
            weights=weights+1
            return 7
        end})
        local manager=obj({GetStaticItemData=function() return data end})
        local find=FindFirstOf
        function FindFirstOf(name)
            if name=="PalItemIDManager" then lookups=lookups+1 return manager end
            return find(name)
        end
        for i,name in ipairs({"GrapplingGun","Pickaxe_Steal","Axe_Tier_03","FishingRod_2"}) do
            local slot=loadout:Get(i+5)
            slot.item=item(name,900+i)
            slot.DynamicItemData=obj({Durability=i-1,MaxDurability=120})
        end
        function page:OnUpdateItemDurability(max,current,button)
            updates[button.MyItemSlotWidget.targetSlot.SlotIndex]={max,current}
        end
        refresh()
        for i=6,9 do assert(updates[i][1]==120 and updates[i][2]==i-6) end
        assert(lookups==0 and weights==0)
        loadout:Get(6).DynamicItemData.MaxDurability=0
        loadout:Get(7).DynamicItemData.MaxDurability=nil
        loadout:Get(8).item=nil
        updates={}
        refresh()
        assert(updates[6][1]==300 and updates[6][2]==0)
        assert(updates[7][1]==300 and updates[7][2]==1)
        assert(updates[8][1]==0 and updates[8][2]==0)
        assert(lookups==2 and weights==0)
        local a=require("SmartUtilities.ue4ss_adapter")
        local info=a.tool_details(a.get_context(),{container=loadout},9)
        assert(info.max==120 and info.durability==3 and info.weight==7 and info.rarity==4)
    """)


def test_bench_selects_equipped_pick_without_transfer(lua, tmp_path):
    open_bench(lua, tmp_path)
    lua.execute("""
        refresh()
        local buttons=tools()
        assert(#buttons==4 and #column.children==4)
        for i,button in ipairs(buttons) do
            assert(button.MyItemSlotWidget.targetSlot==loadout:Get(5+i))
            assert(button.IsEnableDragDrop==false and button.IsEnableQuickEquip==false)
        end
        local moves=swaps
        click_tool(buttons[2])
        assert(selected_slot==loadout:Get(7) and selected_slot.item==pick)
        assert(moves==swaps and exchanges==0)
    """)


@pytest.mark.parametrize(("override", "side"), [(80, 60), (0, 57)])
def test_bench_opens_before_weapon_slots_are_measured(lua, tmp_path, override, side):
    lua.globals().width_override = override
    lua.globals().side = side
    open_bench(lua, tmp_path)
    lua.execute("""
        local buttons=tools()
        assert(#buttons==4)
        for _,button in ipairs(buttons) do
            local box=button:GetParent():GetParent()
            assert(box.width==side and box.height==side)
        end
        refresh()
        assert(#tools()==4)
        click_tool(buttons[2])
        assert(selected_slot==loadout:Get(7) and selected_slot.item==pick)
    """)


def test_deferred_click_ignores_replaced_tool_and_stale_menu(lua, tmp_path):
    open_bench(lua, tmp_path)
    lua.execute("""
        local run=ExecuteInGameThread
        function ExecuteInGameThread(fn) queued=fn end
        click_tool(tools()[2])
        local select=assert(queued)
        ExecuteInGameThread=run
        loadout:Get(7).item=item("Pickaxe_Steal",901)
        refresh()
        select()
        assert(not selected_slot)
        hooks["/Script/Pal.PalUserWidgetStackableUI:OnClose"](bench)
        assert(#tools()==0)
        refresh()
        select()
        assert(not selected_slot and #tools()==4)
    """)


def test_bench_drops_section_on_unreadable_loadout(lua, tmp_path):
    open_bench(lua, tmp_path)
    lua.execute("""
        loadout:Get(8).GetSlotId=function() error("unreadable") end
        refresh()
        assert(#column.children==3 and #tools()==0 and not selected_slot)
    """)
