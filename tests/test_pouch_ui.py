from test_inventory_ui import native_buttons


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
