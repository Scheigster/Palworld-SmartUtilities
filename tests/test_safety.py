import pytest

from test_pickaxe import inventory, ready, start


@pytest.fixture
def host(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        require("UtilitySlots.hud_toast").show=function(s) message=s end
        function shrink()
            bindings["96:2+1"]()
            if timers[400] then timers[400]() end
        end
    """)
    return lua


@pytest.mark.parametrize("failure", [1, 3, 5, "wrong_slot"])
def test_failed_shrink_restores_every_slot_and_allows_retry(host, failure):
    host.globals().failure = failure
    host.execute("""
        local slots=party.SlotArray
        local original={table.unpack(slots)}
        local empty=slots.Empty
        function slots:Empty()
            empty(self)
            collect_slots(original)
        end
        setmetatable(slots,{__newindex=function(t,k,v)
            if k==failure then failure=nil error("interrupted write") end
            if k==3 and failure=="wrong_slot" then failure=nil v=original[1] end
            rawset(t,k,v)
        end})
        shrink()
        assert(party:Num()==9 and not message:find("Evacuation complete"))
        for i,slot in ipairs(original) do
            assert(slot:IsValid() and party:Get(i-1)==slot)
        end
        assert(party:Get(0).pal==combat and box:Get(0).pal==wolf)
        shrink()
        assert(party:Num()==5 and message:find("Evacuation complete"))
        for i=1,5 do assert(party:Get(i-1)==original[i]) end
    """)


def test_second_interruption_keeps_slots_alive_until_rollback_can_finish(host):
    host.execute("""
        local slots=party.SlotArray
        local original={table.unpack(slots)}
        local failures=2
        setmetatable(slots,{__newindex=function(t,k,v)
            if k==3 and failures>0 then failures=failures-1 error("write failed") end
            rawset(t,k,v)
        end})
        shrink()
        assert(failures==0 and not message:find("Evacuation complete"))
        collect_slots(original)
        timers[900]() timers[900]()
        for i,slot in ipairs(original) do
            assert(slot:IsValid() and party:Get(i-1)==slot)
        end
    """)


def test_tool_resize_rollback_preserves_native_slots_and_journal(host):
    host.execute("""
        prepare()
        local slots=loadout.ItemSlotArray
        local original={table.unpack(slots)}
        local fail=true
        setmetatable(slots,{__newindex=function(t,k,v)
            if k==2 and fail then fail=false error("write failed") end
            rawset(t,k,v)
        end})
        remove()
        assert(not fail and loadout:Num()==10)
        for i,slot in ipairs(original) do assert(loadout:Get(i-1)==slot) end
        remove()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick)
        shrink()
        assert(party:Num()==5)
    """)


@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("fault", ["unreadable_item", "missing_inventory", "short_grid", "journal"])
def test_safe_shrink_requires_verified_native_tools(host, tmp_path, when, fault):
    if when == "after":
        host.execute('bindings["96:2+1"]() assert(timers[400])')
    if fault == "journal":
        (tmp_path / f"tools-{'a' * 32}-0-0-0-1.json").write_text("invalid")
    elif fault == "missing_inventory":
        host.execute("pc.PlayerState.GetInventoryData=nil")
    elif fault == "short_grid":
        host.execute("loadout.ItemSlotArray[6]=nil")
    else:
        host.execute("""
            for i=6,9 do
                local s=slot(i)
                s.ContainerId=loadout:GetId()
                loadout.ItemSlotArray[i+1]=s
            end
            local cell=loadout:Get(9)
            cell.item=item("FishingRod_02_1",404)
            function cell:GetItemId() error("transient read failure") end
        """)
    host.execute("timers[400]()" if when == "after" else "shrink() assert(not timers[400])")
    host.execute("""
        assert(party:Num()==9 and party:Get(5).pal==wolf and box:Get(0):IsEmpty())
        assert(not message:find("Evacuation complete"))
    """)


@pytest.mark.parametrize("change", [
    "box=container(2)",
    "box.GetAddress=function() error('unavailable') end",
    "active=5",
    "riding=true",
    "function pc.BP_OtomoPalHolderComponent:GetSpawnedOtomoID() error('unknown') end",
    "local rider=pc.Pawn:GetComponentByClass() function rider:IsRiding() error('unknown') end",
])
def test_safe_shrink_rechecks_palbox_and_recall_before_any_swap(host, change):
    host.execute('original_box=box bindings["96:2+1"]() assert(timers[400])')
    host.execute(change)
    host.execute("""
        timers[400]()
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        assert(original_box:Get(0):IsEmpty() and box:Get(0):IsEmpty())
    """)


def test_unknown_spawned_pal_prevents_evacuation(host):
    host.execute("""
        active=5
        function pc.BP_OtomoPalHolderComponent:GetSpawnedOtomoID() error("unknown") end
        shrink()
        assert(active==5 and party:Num()==9 and party:Get(5).pal==wolf)
    """)


def test_safe_shrink_resets_size_before_next_world_load(host):
    host.execute("""
        local setting=FindAllOf("PalGameSetting")[1]
        assert(setting.OtomoSlotNum==9)
        box=container(4)
        party:Get(6).pal,party:Get(8).pal=pal(9,"WaterDragon"),pal(10,"Eagle")
        for i=1,4 do party:Get(i).pal=pal(20+i,"PinkCat") end
        local original={}
        for i=0,8 do original[i]=party:Get(i).pal end
        active,riding=5,true
        shrink()
        assert(not riding and active==-1 and party:Num()==5 and setting.OtomoSlotNum==5)
        for i=0,4 do assert(party:Get(i).pal==original[i]) end
        for i=0,3 do assert(box:Get(i).pal==original[i+5]) end
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        timers[900]()
        assert(party:Num()==5 and setting.OtomoSlotNum==5)
        before_load_map()
        assert(setting.OtomoSlotNum==9 and party:Num()==5)
        setting.OtomoSlotNum=12
        before_load_map()
        assert(setting.OtomoSlotNum==12)
    """)


def test_new_world_can_reuse_evacuated_party_address(host):
    host.execute("""
        shrink()
        local address=party:GetAddress()
        before_load_map()
        local game=FindFirstOf("PalGameInstance")
        function game:GetSelectedWorldSaveDirectoryName() return string.rep("b",32) end
        party=container(9)
        function party:GetAddress() return address end
        party:Get(5).pal=wolf
        box=container(2)
        timers[900]()
        bindings[97]()
        assert(active==5)
    """)


def test_input_error_and_stale_callback_keep_pending_transfer_locked(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",666)
        press("Two","LeftAlt")
        local first=timers[40]
        assert(exchanges==1 and first)
        local inv=require("UtilitySlots.inventory_ui")
        local original=inv.sample
        inv.sample=function() error("UI sampling failed") end
        sample()
        inv.sample=original
        remove()
        assert(exchanges==1 and timers[40]==first)
        step()
        local second=timers[40]
        assert(second and second~=first and selections==1)
        first()
        remove()
        assert(selections==1 and exchanges==1 and timers[40]==second)
        settle()
        press("Two","LeftAlt") settle()
        assert(exchanges==2 and loadout:Get(7).item==pick and index==1)
    """)


def test_failed_confirmation_releases_only_its_own_lock(host):
    host.execute("""
        bindings["96:2+1"]()
        local first=timers[400]
        local adapter=require("UtilitySlots.ue4ss_adapter")
        local get_context=adapter.get_context
        adapter.get_context=function() error("context unavailable") end
        first()
        adapter.get_context=get_context
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        bindings["96:2+1"]()
        local retry=timers[400]
        assert(retry~=first)
        first()
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        retry()
        assert(party:Num()==5 and box:Get(0).pal==wolf)
    """)


def test_restore_duplicate_instance_blocks_entire_plan_and_warns(host):
    host.execute("""
        shrink()
        local flyer=box:Get(1).pal
        box=container(3)
        box:Get(0).pal,box:Get(1).pal,box:Get(2).pal=wolf,flyer,pal(8,"Garm")
        party=container(9)
        party:Get(0).pal=combat
        timers[900]()
        assert(message:find("Unrecognized slots"))
        assert(party:Get(5):IsEmpty() and party:Get(7):IsEmpty())
        assert(box:Get(0).pal==wolf and box:Get(1).pal==flyer and box:Get(2).pal)
    """)
