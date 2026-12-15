from test_inventory_ui import native_buttons


def test_native_pouch_uses_the_modifiers_canvas_when_slate_has_no_geometry(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local ui = require("SmartUtility.inventory_ui").active_page()
        local layout = require("SmartUtility.inventory_layout")
        local canvas = widget("CanvasPanel")
        page.Canvas_EquipmentSlots=canvas
        local zero={X=0,Y=0}
        local box=widget("VerticalBox")
        local pos={X=464,Y=536}
        box.Slot=obj({GetPosition=function()return pos end,GetSize=function()return {X=88,Y=109} end,
            GetAnchors=function()return {Minimum=zero,Maximum=zero} end,GetAlignment=function()return zero end})
        local title=obj({GetDesiredSize=function()return {X=109,Y=28} end})
        local pad={Left=0,Right=0,Top=0,Bottom=0}
        title.Slot=obj({Padding=pad})
        local size=obj({GetParent=function()return box end,GetDesiredSize=function()return {X=76,Y=76} end,
            Slot=obj({Padding=pad,HorizontalAlignment=3,VerticalAlignment=0})})
        function box:GetChildrenCount()return 2 end
        function box:GetChildAt(k)return k==0 and title or size end
        function box:GetParent()return canvas end
        page.WBP_ItemSlotButton_Modifier=obj({GetParent=function()return size end})
        local row=assert(layout.pouch_row(ui))
        assert(row.canvas==canvas and math.abs(row.x-374.16)<0.01 and row.y==564 and row.w==76)
        pos.Y=500
        assert(layout.pouch_row(ui).y==528)
        size.Slot.HorizontalAlignment=2
        assert(not layout.pouch_row(ui))
    """)


def test_pouch_anchor_tracks_modifier_at_two_scales_and_refuses_missing_row(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local layout = require("SmartUtility.inventory_layout")
        local ui = require("SmartUtility.inventory_ui").active_page()
        local anchor = widget("Modifier")
        function anchor:GetCachedGeometry()
            return {X=1380*scale,Y=777*scale,w=102*scale,h=102*scale}
        end
        page.WBP_ItemSlotButton_Modifier = anchor
        for _,factor in ipairs({1, 0.75}) do
            scale = factor
            local r = assert(layout.pouch_row(ui))
            assert(math.abs(r.x - (1380 - 1.34 * 102) * factor) < 0.01)
            assert(r.y == 777 * factor and r.w == 102 * factor)
        end
        page.WBP_ItemSlotButton_Modifier = nil
        assert(not layout.pouch_row(ui))
    """)


def test_pouch_grid_binds_real_slots_closes_on_quick_stack_and_retires_clicks(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local ui = require("SmartUtility.inventory_ui").active_page()
        local view = require("SmartUtility.pouch_ui").new()
        page.WBP_ItemSlotButton_Modifier = widget("Modifier")
        function page.WBP_ItemSlotButton_Modifier:GetCachedGeometry()
            return {X=1380,Y=777,w=102,h=102}
        end
        local slots = {}
        for i = 0, 9 do slots[i] = obj({SlotIndex=i, IsEmpty=function() return true end}) end
        local eq = obj({SlotIndex=0, IsEmpty=function() return false end})
        local data = {scope="A",equipment=eq,slots={}}
        for i=0,9 do data.slots[i+1]={slot=slots[i],empty=true} end
        assert(view:update(ui,data))
        local button = view.cells[1].button
        assert(button.MyItemSlotWidget.targetSlot == eq)
        assert(view:toggle(ui,data) and #view.cells == 11)
        for i = 0, 9 do
            local cell = view.cells[i+2]
            assert(cell.button.MyItemSlotWidget.targetSlot == slots[i])
            assert(cell.index == i and cell.area == "child" and not cell.button.IsEnableQuickEquip)
            if i>=5 then assert(cell.y > view.cells[i-3].y and cell.x == view.cells[i-3].x) end
        end
        local old = view.cells[2].button
        data.scope = "B"
        assert(view:update(ui,data) and #view.cells == 1 and not view:target(old))
        local saved=data.slots
        data.slots={}
        assert(view:toggle(ui,data) and not view.open)
        data.slots=saved
        assert(view:toggle(ui,data))
        page.Canvas_QuickStack=obj({IsVisible=function() return true end})
        assert(not view:update(ui,data) and #view.cells == 0 and not view:target(button))
    """)
