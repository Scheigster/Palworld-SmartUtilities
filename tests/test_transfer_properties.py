"""Exercise the actual tool controller and the SLib stack transfer contract offline."""

from pathlib import Path
from tempfile import TemporaryDirectory

from conftest import new_runtime
from hypothesis import example, given, settings
from hypothesis import strategies as st
from tool_host import ready
import pytest

actions = st.lists(st.sampled_from(["reload", "withdraw", 0, 1, 2, 3]), min_size=1, max_size=12)


@pytest.mark.parametrize("direct", [True, False])
@settings(max_examples=50, deadline=None, print_blob=True)
@given(actions)
@example([0, 1, "reload", "withdraw", 3, 0, "withdraw"])
def test_tool_edits_preserve_inventory(direct, sequence):
    lua = new_runtime()
    with TemporaryDirectory() as folder:
        ready(lua, Path(folder), direct=direct)
        lua.execute("""
            backpack()
            for i=0,3 do bag:Get(i).item=item("Pickaxe_Steal",700+i) end
            function identity(slot)
                return slot.item and slot.item.DynamicId.LocalIdInCreatedWorld.A or 0
            end
        """)
        bag = [700, 701, 702, 703]
        home = 0
        requests = 0
        for action in sequence:
            if action == "reload":
                lua.execute("reload()")
            elif action == "withdraw":
                lua.execute("choose(7)")
                if home:
                    bag[bag.index(0)], home = home, 0
                    requests += 1
            else:
                lua.execute("choose(7, ...)", -1 - action)
                if bag[action]:
                    home, bag[action] = bag[action], home
                    requests += 1
            assert lua.eval("identity(loadout:Get(7))") == home
            assert [lua.execute("return identity(bag:Get(...))", i) for i in range(4)] == bag
            assert lua.eval("swaps + exchanges") == requests
            assert lua.eval("loadout:Get(4).item == pick and index == 1")


@st.composite
def stacks(draw):
    capacity = draw(st.integers(1, 9999))
    source = draw(st.integers(1, capacity))
    target = draw(st.integers(0, capacity))
    amount = draw(st.integers(1, source))
    return capacity, source, target, amount


@settings(max_examples=120, deadline=None, print_blob=True)
@given(stacks(), st.sampled_from(["ok", "stale", "lost", "accepted", "delayed"]))
@example((4, 4, 1, 4), "ok")
@example((10, 4, 9, 3), "accepted")
@example((10, 4, 10, 1), "ok")
@example((10, 4, 0, 4), "delayed")
@example((10, 4, 0, 4), "stale")
@example((10, 4, 0, 4), "lost")
def test_stack_transfer_readback(case, reply):
    capacity, source, target, amount = case
    lua = new_runtime()
    calls, moved, reason, left, right = lua.execute(
        """
        local limit, source, target, amount, reply = ...
        local a = {id="ore", address=1, count=source, limit=limit}
        local b = {id=target>0 and "ore" or nil, address=2, count=target, limit=limit}
        local view = {scope="player", bag={a}, box={b}}
        local calls, apply = 0
        local function send(from, to, n)
            calls = calls + 1
            if reply == "lost" then error("no response") end
            apply = function()
                local x, y = view[from.area][from.index+1], view[to.area][to.index+1]
                x.count, y.count = x.count-n, y.count+n
                y.id = x.id
                if x.count == 0 then x.id = nil end
            end
            if reply ~= "delayed" then apply() end
            if reply == "accepted" then error("listener failed after acceptance") end
        end
        local gate = require("SLib.item_transfer").new(function() return view, send end)
        local function prepare() return gate:prepare(view, "bag", 0, "box", 0, amount) end
        local ticket = prepare()
        assert((ticket ~= nil) == (target < limit))
        local moved, reason
        if ticket then
            if reply == "stale" then view.scope = "other" end
            if reply == "delayed" then
                assert(gate:dispatch(ticket))
                local count, status = gate:confirm(ticket, true)
                assert(not count and status == "pending" and not prepare())
                apply()
                moved, reason = gate:confirm(ticket)
            else
                moved, reason = gate:commit(ticket)
            end
            assert(not gate:commit(ticket))
            if reply == "lost" then assert(not prepare()) end
        end
        return calls, moved, reason, a.count, b.count
    """,
        *case,
        reply,
    )
    sent = target < capacity and reply != "stale"
    expected = min(amount, capacity - target) if sent and reply != "lost" else 0
    assert calls == int(sent)
    assert moved == (expected or None)
    assert reason == ("uncertain" if sent and reply == "lost" else None)
    assert (left, right) == (source - expected, target + expected)
    assert left + right == source + target
    assert 0 <= left <= capacity and 0 <= right <= capacity


@pytest.mark.parametrize("direct", [True, False])
@settings(max_examples=24, deadline=None, print_blob=True)
@given(st.integers(0, 3), st.sampled_from(["stale", "lost", "accepted"]), st.booleans())
def test_tool_request_is_never_replayed(direct, slot, reply, replace):
    lua = new_runtime()
    with TemporaryDirectory() as folder:
        ready(lua, Path(folder), direct=direct)
        calls, equipped, stored = lua.execute(
            """
            local slot, reply, replace = ...
            backpack()
            local source = bag:Get(slot)
            source.item = item("Pickaxe_Steal", 700)
            if replace then choose(7, 4) end
            local adapter = require("SmartUtilities.ue4ss_adapter")
            local move = adapter.move_tool
            function adapter.move_tool(...)
                if reply == "stale" then source.item = item("Pickaxe_Steal", 701) end
                return move(...)
            end
            local calls = 0
            local function intercept(send)
                return function(...)
                    calls = calls + 1
                    if reply ~= "lost" then send(...) end
                    error("request outcome unknown")
                end
            end
            net.RequestMove_ToServer = intercept(net.RequestMove_ToServer)
            net.RequestSwap_ToServer = intercept(net.RequestSwap_ToServer)
            choose(7, -slot-1)
            reload()
            settle()
            local function id(entry)
                return entry.item and entry.item.DynamicId.LocalIdInCreatedWorld.A or 0
            end
            return calls, id(loadout:Get(7)), id(bag:Get(slot))
        """,
            slot,
            reply,
            replace,
        )
        previous = 22 if replace else 0
        assert calls == int(reply != "stale")
        assert equipped == (700 if reply == "accepted" else previous)
        assert stored == {"stale": 701, "lost": 700, "accepted": previous}[reply]
