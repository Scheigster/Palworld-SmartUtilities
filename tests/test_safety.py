import pytest
from tool_host import inventory, loan_loadout, start


@pytest.fixture
def host(lua, tmp_path):
    lua.execute('require("config").debug=true')
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        require("SLib.hud_toast").show=function(s) message=s end
        function shrink()
            local a=require("SmartUtilities.ue4ss_adapter")
            party:Get(5).pal,party:Get(7).pal=nil,nil
            box:Get(0).pal=wolf
            return a.remove_empty_party_slots(a.get_context(),5)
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
        assert(not shrink())
        assert(party:Num()==9)
        for i,slot in ipairs(original) do
            assert(slot:IsValid() and party:Get(i-1)==slot)
        end
        assert(party:Get(0).pal==combat and box:Get(0).pal==wolf)
        assert(shrink() and party:Num()==5)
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
        assert(not shrink() and failures==0)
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
        disable_tools()
        assert(not fail and loadout:Num()==10)
        for i,slot in ipairs(original) do assert(loadout:Get(i-1)==slot) end
        disable_tools()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick)
        assert(party:Num()==9)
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
        disable_tools()
        if retry then
            timers[900]()
            assert(loadout:Num()==10 and loadout:Get(4).item==pick)
            disable_tools()
        end
        assert(loadout:Num()==6)
        for i=1,6 do assert(original[i]:IsValid() and original[i]==slots[i]) end
        assert(loadout:Get(4).item==pick)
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
        disable_tools()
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


@pytest.mark.parametrize(
    "change",
    [
        "pc.HasAuthority=function() return false end",
        "pc.IsLocalPlayerController=function() return false end",
        "pc.PlayerState.GetPlayerUId=function() return {A=0,B=0,C=0,D=0} end",
        "FindFirstOf('PalGameInstance').GetSelectedWorldSaveDirectoryName=function() return '' end",
        "FindFirstOf('PalGameInstance').GetSelectedWorldSaveDirectoryName=function() return string.rep('a',33) end",
    ],
)
def test_unidentified_player_cannot_start_a_session(host, change):
    host.execute(change)
    host.execute("""
        timers[900]()
        bindings[72]()
        assert(active==-1)
    """)


def test_input_error_and_stale_callback_keep_pending_transfer_locked(lua, tmp_path):
    loan_loadout(lua, tmp_path)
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
        press("Three","LeftAlt")
        assert(exchanges==1 and timers[40]==first)
        step()
        local second=timers[40]
        assert(second and second~=first and selections==1)
        first()
        press("Three","LeftAlt")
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
        local a=require("SmartUtilities.ue4ss_adapter")
        assert(not a.apply(a.get_context(),{{party=5,box=0,outgoing="8-1-2-3"}},5))
        assert(calls==1 and party:Get(5).pal==wolf and box:Get(0):IsEmpty())
        assert(reported)
    """)


def test_unreadable_tool_journal_is_reported_once_on_session_start(host, tmp_path):
    path = tmp_path / f"shared/SmartUtilities_tools-{'a' * 32}-0-0-0-1.json"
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


def test_restore_duplicate_instance_blocks_entire_plan_and_warns(host, tmp_path):
    import json

    path = tmp_path / "shared/SmartUtilities_state_store.json"
    path.write_text(
        json.dumps(
            {"a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3", "flying_mount": "12-1-2-3"}}}}
        )
    )
    host.execute("""
        local flyer=party:Get(7).pal
        box=container(3)
        box:Get(0).pal,box:Get(1).pal,box:Get(2).pal=wolf,flyer,pal(8,"Garm")
        party=container(9)
        party:Get(0).pal=combat
        timers[900]()
        assert(message:find("Unrecognized slots"))
        assert(party:Get(5):IsEmpty() and party:Get(7):IsEmpty())
        assert(box:Get(0).pal==wolf and box:Get(1).pal==flyer and box:Get(2).pal)
    """)


@pytest.mark.parametrize("field", ["controller_id", "token", "pawn_id", "box_id"])
def test_party_preview_requires_the_original_controller_and_containers(host, field):
    host.execute(
        """
        local a=require("SmartUtilities.ue4ss_adapter")
        local origin=assert(a.get_context())
        local pal={slot_index=0,stable_id="7-1-2-3"}
        assert(a.party_preview(origin,pal))
        origin[...]=-1
        assert(not a.party_preview(origin,pal))
    """,
        field,
    )
