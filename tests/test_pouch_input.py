import pytest

from test_inventory_ui import native_buttons


@pytest.fixture
def controls(lua, tmp_path):
    native_buttons(lua, tmp_path)
    lua.execute("""
        local inventory=require("SmartUtility.inventory_ui")
        local adapter=require("SmartUtility.ue4ss_adapter")
        local ui=inventory.active_page()
        page.WBP_ItemSlotButton_Modifier=widget("Modifier")
        function page.WBP_ItemSlotButton_Modifier:GetCachedGeometry()
            return {X=1380,Y=777,w=102,h=102}
        end
        local eq=obj({SlotIndex=0,IsEmpty=function() return false end})
        local bagSlot=bag:Get(0)
        local function stack(slot,count)
            local item={count=count,address=tostring(slot:GetAddress())}
            if count>0 then item.id="PalSphere" item.limit=20 end
            return item
        end
        local slots={}
        for i=1,10 do slots[i]=obj({SlotIndex=i-1,IsEmpty=function()return true end}) end
        n,m,requests=3,1,0
        function read(owner)
            assert(owner.page==page and not cursor)
            local data={equipment=eq,slots={},scope="page:A",contents=tostring(m)}
            local state={owner="page",scope=data.scope,bag_size=1,bag={stack(bagSlot,n)},child={},
                equipment={address=tostring(eq:GetAddress()),count=1,key="A",contents=data.contents,id="SmartUtility_SpherePouch"}}
            for i=1,10 do
                local amount=i==1 and m or 0
                data.slots[i]={slot=slots[i],empty=amount==0}
                state.child[i]=stack(slots[i],amount)
            end
            return state,function(from,to,amount)
                requests=requests+1
                assert(from.index==0 and to.index==0 and from.area~=to.area)
                if from.area=="bag" then amount=-amount end
                n,m=n+amount,m-amount
            end,data
        end
        controls=require("SmartUtility.pouch_input").new(read)
        adapter.tool_snapshot=function() return nil,"tools disabled" end
        function display()
            inventory.poll(ui.ctx,"","en",{},function()error("tool")end,false,function()end,controls)
        end
        function ExecuteInGameThread(fn) assert(not queued) queued=fn end
        function flush() local fn=assert(queued) queued=nil fn() end
        display()
        assert(#ui.cells==0 and #controls.grid.cells==1)
        function open()
            hooks[base.."OnClicked_Internal"](controls.grid.cells[1].button)
            assert(not controls.grid.open)
            flush()
            assert(controls.grid.open and #controls.grid.cells==11)
        end
        source=native_slot(bagSlot)
        function grab(w,amount)
            adapter.inventory_drag_amount=function(_,button,whole)
                assert(button==w)
                return amount or whole
            end
            local op=obj({Payload=w})
            hooks[base.."OnDragDetected"](w,{}, {}, op)
            return op
        end
        function drop(op,w) hooks[base.."OnDrop"](w,{}, {}, op) end
    """)
    return lua


def test_sphere_right_click_with_tools_disabled_uses_deferred_native_transfer(controls):
    controls.execute("""
        open()
        bag_press(source)
        assert(not source.IsEnableQuickEquip)
        bag_release(source)
        assert(requests==0 and not vanilla_equips)
        flush()
        assert(requests==1 and n==0 and m==4)
        local c=controls.grid.cells[2].button
        hooks[base.."OnPreviewMouseButtonDown"](c,{},right)
        hooks[base.."OnMouseButtonUp"](c,{},right)
        flush()
        assert(requests==2 and n==4 and m==0)
    """)


@pytest.mark.parametrize("interrupt", [
    "n=2", "cursor=true", "hidden=true", "require('SmartUtility.inventory_ui').close()",
    "page.Canvas_QuickStack=obj({IsVisible=function()return true end}) display()",
])
def test_stale_pouch_action_cannot_commit(controls, interrupt):
    controls.execute(f"""
        bag_press(source)
        bag_release(source)
        {interrupt}
        flush()
        assert(requests==0)
    """)


def test_unreadable_amount_leaves_the_native_payload_untouched(controls):
    controls.execute("""
        open()
        local outgoing=controls.grid.cells[2].button
        local op=obj({Payload=outgoing})
        require("SmartUtility.ue4ss_adapter").inventory_drag_amount=function() return nil end
        assert(not controls:start(outgoing,op))
        assert(not controls.drag and op.Payload==outgoing)
    """)


def test_pouch_drag_routes_the_chosen_amount_and_disarms_vanilla_drop(controls):
    controls.execute("""
        open()
        local op=grab(source,1)
        assert(op.Payload==source and not controls.grid.cells[2].button.IsEnableDragDrop)
        drop(op,controls.grid.cells[2].button)
        drop(op,controls.grid.cells[2].button)
        assert(requests==0)
        flush()
        assert(requests==1 and n==2 and m==2)
        local outgoing=controls.grid.cells[2].button
        op=grab(outgoing)
        assert(op.Payload~=outgoing)
        drop(op,source)
        flush()
        assert(requests==2 and n==4 and m==0)
    """)


def test_pouch_drag_never_retargets_or_replays_a_cancelled_transfer(controls):
    controls.execute("""
        open()
        local op=grab(source)
        drop(op,controls.grid.cells[3].button)
        drop(op,controls.grid.cells[2].button)
        assert(not queued)
        op=grab(source)
        require("SmartUtility.inventory_ui").cancel_drag()
        drop(op,controls.grid.cells[2].button)
        assert(not queued)
        op=grab(source)
        n=4
        drop(op,controls.grid.cells[2].button)
        assert(not queued and requests==0)
    """)


def test_native_drag_amount_uses_the_button_selection_and_fails_closed(lua):
    lua.execute("""
        local adapter=require("SmartUtility.ue4ss_adapter")
        local function live(t)
            t.IsValid=function()return true end
            return t
        end
        local model=live({IsLift=function()return false end})
        adapter.tool_lift=function()return nil,model end
        local button=live({GetDisplayDragItemNum=function(_,out)out.DisplayNum=selected end})
        for _,n in ipairs({1,3,7}) do
            selected=n
            assert(adapter.inventory_drag_amount({},button,7)==n)
        end
        for _,n in ipairs({0,8,2.5}) do
            selected=n
            assert(not adapter.inventory_drag_amount({},button,7))
        end
        button.GetDisplayDragItemNum=nil
        assert(not adapter.inventory_drag_amount({},button,7))
    """)


def test_native_lift_must_match_both_pouch_guids(lua):
    lua.execute("""
        local adapter=require("SmartUtility.ue4ss_adapter")
        local function guid(n)return {A=0,B=0,C=0,D=n} end
        local function pouch(world,id)
            return {StaticId={ToString=function()return "SmartUtility_SpherePouch" end},
                DynamicId={CreatedWorldId=guid(world),LocalIdInCreatedWorld=guid(id)}}
        end
        local key={ContainerId={ID=guid(5)},SlotIndex=7}
        local slot={IsValid=function()return true end,GetItemId=function()return pouch(0,20)end,
            GetSlotId=function()return key end,GetStackCount=function()return 1 end}
        local model={IsValid=slot.IsValid,IsLift=function()return true end,SourceItemSlotId=key,
            SourceLiftItemInfo={Num=1,ItemId=pouch(0,20)}}
        adapter.tool_lift=function()return false,model end
        assert(adapter.inventory_drag_amount({},slot,1)==1)
        model.SourceLiftItemInfo.ItemId=pouch(0,21)
        assert(not adapter.inventory_drag_amount({},slot,1))
        model.SourceLiftItemInfo.ItemId=pouch(1,20)
        assert(not adapter.inventory_drag_amount({},slot,1))
    """)
