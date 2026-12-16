import pytest
from test_pickaxe import inventory, ready, start


@pytest.fixture
def host(lua, tmp_path):
    lua.execute('require("config").debug=true')
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        require("SLib.hud_toast").show=function(s) message=s end
        function shrink()
            evacuate()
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


def test_pin_failure_never_publishes_unrooted_tool_slots(host):
    host.execute("""
        local construct, count = StaticConstructObject, 0
        function StaticConstructObject(...)
            local result=construct(...)
            if result.ReferencedObjects then
                count=count+1
                if count==2 then return nil end
            end
            return result
        end
        timers[900]()
        assert(count==2 and loadout:Num()==6 and loadout:Get(4).item==pick)
    """)


def test_tool_resize_rollback_preserves_native_slots_and_journal(host):
    host.execute("""
        timers[900]()
        local slots=loadout.ItemSlotArray
        local original={table.unpack(slots)}
        local fail=true
        setmetatable(slots,{__newindex=function(t,k,v)
            if k==2 and fail then fail=false error("write failed") end
            rawset(t,k,v)
        end})
        evacuate()
        assert(not fail and loadout:Num()==10)
        for i,slot in ipairs(original) do assert(loadout:Get(i-1)==slot) end
        evacuate()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick)
        timers[400]()
        assert(party:Num()==5)
    """)


@pytest.mark.parametrize("failures", [0, 2])
def test_tool_removal_roots_native_items_until_resize_or_rollback_finishes(host, failures):
    host.globals().failures = failures
    host.execute("""
        timers[900]()
        local slots=loadout.ItemSlotArray
        local original={table.unpack(slots)}
        local empty=slots.Empty
        function slots:Empty()
            empty(self)
            collect_slots(original)
        end
        local retry=failures>0
        setmetatable(slots,{__newindex=function(t,k,v)
            if k==2 and failures>0 then failures=failures-1 error("interrupted write") end
            rawset(t,k,v)
        end})
        evacuate()
        if retry then
            timers[900]()
            assert(loadout:Num()==10 and loadout:Get(4).item==pick)
            evacuate()
        end
        assert(loadout:Num()==6)
        for i=1,6 do assert(original[i]:IsValid() and original[i]==slots[i]) end
        assert(loadout:Get(4).item==pick)
    """)


@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("fault", ["unreadable_item", "missing_inventory", "short_grid", "journal"])
def test_safe_shrink_requires_verified_native_tools(host, tmp_path, when, fault):
    if when == "after":
        host.execute('evacuate() assert(timers[400])')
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
    host.execute('original_box=box evacuate() assert(timers[400])')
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


@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("change", [
    "party.SlotArray[10]=container(1):Get(0)",
    "pc.BP_OtomoPalHolderComponent.GetMaxOtomoNum=function() return 6 end",
    "pc.BP_OtomoPalHolderComponent.GetMaxOtomoNum=function() error('unavailable') end",
])
def test_evacuation_refuses_a_changed_party_layout(host, when, change):
    if when == "after":
        host.execute("evacuate() assert(timers[400])")
    host.execute(change)
    host.execute("local n=party:Num(); " + ("timers[400]()" if when == "after" else "shrink()") + """
        assert(party:Num()==n and party:Get(5).pal==wolf and box:Get(0):IsEmpty())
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


@pytest.mark.parametrize("size", [5, 9])
def test_evacuated_save_stays_native_even_if_game_recreates_empty_party_slots(host, size):
    host.globals().size = size
    host.execute("""
        timers[900]()
        assert(loadout:Num()==10)
        shrink()
        assert(loadout:Num()==6 and party:Num()==5)
        before_load_map()
        party=container(size)
        party:Get(0).pal=combat
        timers[900]() timers[900]()
        assert(party:Num()==5 and loadout:Num()==6 and box:Get(0).pal==wolf)
        assert(FindAllOf("PalGameSetting")[1].OtomoSlotNum==5)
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
        bindings[72]()
        assert(active==5)
    """)


def test_map_change_cancels_pending_evacuation_even_when_addresses_are_reused(host):
    host.execute("""
        evacuate()
        local delayed=assert(timers[400])
        before_load_map()
        timers[900]()
        delayed()
        assert(party:Num()==9 and party:Get(5).pal==wolf and box:Get(0):IsEmpty())
    """)


@pytest.mark.parametrize("change", [
    "party:Get(0).pal=wolf",
    "box:Get(1).pal=wolf; party:Get(7).pal=nil",
    "party:Get(5).GetSlotIndex=function() return 0 end",
    "box:Get(0).GetSlotIndex=function() return 1 end",
])
def test_ambiguous_evacuation_keeps_deployed_mount_and_slots_untouched(host, change):
    host.execute("active,riding=5,true")
    host.execute(change)
    host.execute("""
        shrink()
        assert(party:Num()==9 and active==5 and riding)
        assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty())
    """)


@pytest.mark.parametrize("spawned", [-1, 5])
def test_delayed_ground_summon_does_not_follow_a_replaced_pal(host, spawned):
    host.globals().spawned = spawned
    host.execute("""
        press("LeftAlt")
        party:Get(5).pal=pal(77,"Garm")
        active=spawned
        timers[300]()
        assert(active==spawned and not riding)
    """)


@pytest.mark.parametrize("transition", ["world", "pawn", "map"])
def test_interrupted_tool_resize_does_not_cross_a_session_boundary(host, transition):
    host.globals().transition = transition
    host.execute("""
        timers[900]()
        local slots=loadout.ItemSlotArray
        local original={table.unpack(slots)}
        local failures=2
        setmetatable(slots,{__newindex=function(t,k,v)
            if k==2 and failures>0 then failures=failures-1 error("interrupted write") end
            rawset(t,k,v)
        end})
        evacuate()
        assert(#slots==1 and failures==0)
        if transition=="map" then
            before_load_map()
            assert(#slots==10 and loadout:Get(4).item==pick)
        else
            if transition=="world" then
                FindFirstOf("PalGameInstance").GetSelectedWorldSaveDirectoryName=function() return string.rep("b",32) end
            else
                pc.Pawn=obj({})
            end
            timers[900]()
            assert(#slots==1)
            collect_slots(original)
            assert(not original[10]:IsValid())
        end
    """)


def test_remote_restart_does_not_cancel_local_transfer(host):
    host.execute("""
        evacuate()
        local delayed=assert(timers[400])
        hooks["/Script/Engine.PlayerController:ClientRestart"](obj({IsLocalPlayerController=function() return false end}))
        delayed()
        assert(party:Num()==5 and box:Get(0).pal==wolf)
    """)


@pytest.mark.parametrize("owner", ["pc", "obj({})", "nil"])
def test_network_fallback_requires_the_local_controller(host, owner):
    host.execute(f"""
        local net=pc.Transmitter:GetCharacterContainer()
        pc.Transmitter=nil
        function net:GetOwner() return {owner} end
        local find=FindAllOf
        function FindAllOf(name)
            if name=="PalNetworkCharacterContainerComponent" then return {{net}} end
            return find(name)
        end
    """)
    assert host.eval('require("SmartUtilities.ue4ss_adapter").get_context() ~= nil') == (owner == "pc")


@pytest.mark.parametrize("change", [
    "pc.HasAuthority=function() return false end",
    "pc.IsLocalPlayerController=function() return false end",
    "pc.PlayerState.GetPlayerUId=function() return {A=0,B=0,C=0,D=0} end",
    "FindFirstOf('PalGameInstance').GetSelectedWorldSaveDirectoryName=function() return '' end",
    "FindFirstOf('PalGameInstance').GetSelectedWorldSaveDirectoryName=function() return string.rep('a',33) end",
])
def test_unidentified_player_cannot_start_a_session(host, change):
    host.execute(change)
    host.execute("""
        timers[900]()
        bindings[72]()
        assert(active==-1)
    """)


def test_input_error_and_stale_callback_keep_pending_transfer_locked(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",666)
        press("Two","LeftAlt")
        local first=timers[40]
        assert(exchanges==1 and first)
        local inv=require("SmartUtilities.inventory_ui")
        local original=inv.sample
        inv.sample=function() error("UI sampling failed") end
        sample()
        inv.sample=original
        evacuate()
        assert(exchanges==1 and timers[40]==first)
        step()
        local second=timers[40]
        assert(second and second~=first and selections==1)
        first()
        evacuate()
        assert(selections==1 and exchanges==1 and timers[40]==second)
        settle()
        press("Two","LeftAlt") settle()
        assert(exchanges==2 and loadout:Get(7).item==pick and index==1)
    """)


def test_failed_native_swap_reports_the_engine_error_without_retrying(host):
    host.execute("""
        local calls,reported=0,false
        function print(line) if line:find("transfer rejected") then reported=true end end
        pc.Transmitter:GetCharacterContainer().RequestSwap_ToServer_Rep=function()
            calls=calls+1
            error("transfer rejected")
        end
        shrink()
        assert(calls==1 and party:Get(5).pal==wolf and box:Get(0):IsEmpty())
        assert(reported)
    """)


def test_unreadable_tool_journal_is_reported_once_on_session_start(host, tmp_path):
    path = tmp_path / f"tools-{'a' * 32}-0-0-0-1.json"
    path.write_text("invalid")
    host.execute("""
        local errors=0
        function print(line) if line:find("Tool journal") then errors=errors+1 end end
        reload()
        timers[900]()
        timers[900]()
        assert(errors==1 and swaps==0)
    """)
    assert path.read_text() == "invalid"


def test_failed_confirmation_releases_only_its_own_lock(host):
    host.execute("""
        evacuate()
        local first=timers[400]
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local get_context=adapter.get_context
        adapter.get_context=function() error("context unavailable") end
        first()
        adapter.get_context=get_context
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        evacuate()
        local retry=timers[400]
        assert(retry~=first)
        first()
        assert(party:Num()==9 and party:Get(5).pal==wolf)
        retry()
        assert(party:Num()==5 and box:Get(0).pal==wolf)
    """)


def test_restore_duplicate_instance_blocks_entire_plan_and_warns(host, tmp_path):
    import json

    host.execute("shrink()")
    path = tmp_path / "state_store.json"
    data = json.loads(path.read_text())
    data["a"*32]["0-0-0-1"]["evacuated"] = False
    path.write_text(json.dumps(data))
    host.execute("""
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


@pytest.mark.parametrize("change", ["box=container(2)", "before_load_map()", "pc.Pawn=obj({})"])
def test_changed_owner_or_palbox_stops_evacuation_before_next_tool(lua, tmp_path, change):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        bag:Get(0).item=item("Axe_Steal",701)
        choose(8,-1)
        choose(7,4)
        active=5
        evacuate()
        assert(swaps==3 and active==5 and not timers[400])
    """)
    lua.execute(change)
    lua.execute("""
        settle()
        assert(swaps==3 and active==5 and not timers[400])
        assert(loadout:Num()==10 and loadout:Get(8).item and party:Get(5).pal==wolf)
    """)


def test_evacuated_mirror_allows_retry_if_native_save_predates_pal_returns(host):
    host.execute("""
        shrink()
        before_load_map()
        party=container(9)
        party:Get(0).pal=combat
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        timers[900]()
        assert(party:Num()==9 and party:Get(5).pal==wolf and loadout:Num()==6)
        assert(box:Get(1).pal and party:Get(7):IsEmpty())
        timers[400]=nil
        shrink()
        assert(party:Num()==5 and box:Get(0).pal==wolf and loadout:Num()==6)
    """)


def test_inventory_resize_lock_prevents_evacuating_until_release(host):
    host.execute("""
        local shared = {}
        ModRef = {GetSharedVariable=function(_, k) return shared[k] end,
                  SetSharedVariable=function(_, k, v) shared[k]=v end}
        local api = require("SLib.inventory")
        api.block_resize(true)
        shrink()
        assert(party:Num()==9 and message:find("blocking inventory resizing"))
        api.block_resize(false)
        shrink()
        assert(party:Num()==5)
    """)
