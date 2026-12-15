import pytest


@pytest.fixture
def pouch(lua):
    lua.execute("""
        transfer = require("SmartUtility.pouch_transfer")
        function stack(n, id, limit)
            if n == 0 then return { count = 0 } end
            return { id = id or "PalSphere", count = n, limit = limit or 10 }
        end
        function snapshot()
            local child = {}
            for i = 1, 10 do child[i] = stack(0) end
            child[1] = stack(3)
            return { scope = "session:page:cursor:equipment", bag_size = 3,
                     bag = { stack(2), stack(7, "Fiber"), stack(9) }, child = child }
        end
        state = snapshot()
        calls = 0
        function reader() return state, function(from, to, n, swap)
            calls = calls + 1
            send(from, to, n, swap)
        end end
        function send(from, to, n)
            assert(from.area == "child" and from.index == 0 and to.area == "bag")
            local s = state.bag[to.index + 1]
            state.bag[to.index + 1] = stack(s.count + n)
            state.child[1] = stack(state.child[1].count - n)
        end
        gate = transfer.new(reader)
    """)
    return lua


def test_withdraw_in_full_bag_and_exact_partial_drop(pouch):
    pouch.execute("""
        local counts = transfer.counts(state)
        assert(counts.PalSphere == 14 and not counts.Fiber)
        local move = assert(gate:prepare("child", 0, 3, 2))
        assert(gate:commit(move) == 1 and state.bag[3].count == 10)
        assert(not gate:commit(move))
        assert(gate:commit(assert(gate:prepare("child", 0, 2))) == 2)
        assert(state.child[1].count == 0 and state.bag[1].count == 4 and calls == 2)
        state.bag[3] = stack(0)
        state.child[1] = stack(3)
        assert(gate:commit(assert(gate:prepare("child", 0, 1, 2))) == 1)
        assert(state.bag[3].count == 1)
    """)


def test_deposit_targets_only_the_matching_slot(pouch):
    pouch.execute("""
        assert(not gate:prepare("bag", 0, 1, 1))
        assert(not gate:prepare("bag", 1, 1))
        assert(not gate:prepare("bag", 0, 3))
        assert(not gate:prepare("bag", 0, 0.5))
        assert(not gate:prepare("child", 0, 1, 1))
        function send(from, to, n)
            assert(from.area == "bag" and from.index == 0 and to.area == "child" and to.index == 0 and n == 1)
            state.bag[1], state.child[1] = stack(1), stack(4)
            error("callback after movement")
        end
        assert(gate:commit(assert(gate:prepare("bag", 0, 1))) == 1 and calls == 1)
    """)


@pytest.mark.parametrize("change", [
    'state.scope = "changed pawn or cursor"', "state.child[1].count = 1",
    "state.bag[1] = stack(3)", "state.bag[1].limit = 9", "state.bag[3] = nil",
    "state.child[1].restricted = false",
    'state.child[4] = stack(3, "PalSphere")', "state.child[10] = nil",
])
def test_changed_or_unreadable_view_cancels_pending_move(pouch, change):
    pouch.execute(f"""
        local pending = assert(gate:prepare("child", 0, 1))
        assert(not gate:prepare("child", 0, 1))
        {change}
        assert(not gate:commit(pending) and calls == 0)
        state = snapshot()
        assert(not gate:commit(pending) and calls == 0)
        assert(gate:cancel(assert(gate:prepare("child", 0, 1))))
    """)


@pytest.mark.parametrize("effect", [
    'error("timeout")', 'state.bag[1] = stack(3)', 'state = nil',
    'state.bag[1], state.child[1], state.bag[3] = stack(3), stack(2), stack(8)',
])
def test_uncertain_reply_never_reissues(pouch, effect):
    pouch.execute(f"""
        function send() {effect} end
        local pending = assert(gate:prepare("child", 0, 1))
        assert(not gate:commit(pending))
        state = snapshot()
        assert(not gate:commit(pending) and not gate:prepare("child", 0, 1) and calls == 1)
    """)


@pytest.fixture
def equipment(pouch):
    pouch.execute("""
        function parent(key, slot)
            if not key then return {count=0,address=slot} end
            return {id="SmartUtility_SpherePouch",key=key,contents=key..":3",count=1,address=slot}
        end
        state.owner="solo:page"
        state.bag[1]=parent("B", "bag0")
        state.equipment=parent("A", "eq")
        function send(from,to,n,swap)
            local bag=from.area=="bag" and from or to
            local s=state.bag[bag.index+1]
            assert(n==1 and swap==(s.key~=nil and state.equipment.key~=nil))
            state.equipment,state.bag[bag.index+1]=parent(s.key,"eq"),parent(state.equipment.key,s.address)
            state.scope="changed equipment"
        end
    """)
    return pouch


def test_equipment_swap_in_full_bag_and_unequip_to_vacant_slot(equipment):
    equipment.execute("""
        assert(not gate:equip("equipment") and not gate:equip("bag",1))
        assert(not gate:equip("equipment",1))
        local ticket=assert(gate:equip("bag",0))
        assert(not gate:prepare("child",0,1))
        assert(gate:commit(ticket) and state.equipment.key=="B" and state.bag[1].key=="A")
        assert(not gate:commit(ticket))
        state.bag[3]=parent(nil,"bag2")
        assert(gate:commit(assert(gate:equip("equipment"))))
        assert(not state.equipment.key and state.bag[3].key=="B")
        assert(gate:commit(assert(gate:equip("bag",2))) and state.equipment.key=="B")
        assert(gate:commit(assert(gate:equip("equipment",0))) and state.equipment.key=="A")
        assert(calls==4)
    """)


@pytest.mark.parametrize("change", [
    'state.owner="other"', 'state.equipment.key="C"', 'state.bag[1].key="C"',
    'state.bag[1].contents="B:5"', 'state.equipment.address="other"', 'state.bag[1]=nil',
])
def test_equipment_checks_frozen_parents_and_contents(equipment, change):
    equipment.execute(f"""
        local t=assert(gate:equip("bag",0))
        {change}
        assert(not gate:commit(t) and calls==0)
    """)


def test_equipment_never_retries_an_unconfirmed_swap(equipment):
    equipment.execute("""
        function send() state.equipment.key="B" end
        local done,why=gate:commit(assert(gate:equip("bag",0)))
        assert(not done and why=="uncertain" and not gate:equip("bag",0) and calls==1)
    """)
