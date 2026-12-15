import pytest


@pytest.fixture
def audit(lua):
    lua.execute("""
        plan = require("tools.pouch_evacuation").plan
        local zero = string.rep("0",32)
        a,b = string.rep("1",32),string.rep("2",32)
        function parent(id,n)
            local piles={}
            for i=1,10 do piles[i]={count=0} end
            piles[4]={id="PalSphere_Tera",count=n,limit=10,restricted=true}
            return {key=zero..id,piles=piles,count=1,id="SmartUtility_SpherePouch"}
        end
        view={world="world",common="bag",owner="session",bag_size=4,equipment=parent(a,3),
            bag={{id="PalSphere_Tera",count=9,limit=10},parent(b,7),{count=0},{count=0}}}
        saved={world="world",common="bag",children={[a]={},[b]={}},totals={PalSphere_Tera=19}}
    """)
    return lua


def test_plan_reserves_space_for_the_pouch_and_every_stack(audit):
    audit.execute("""
        local moves=assert(plan(view,saved))
        assert(#moves==5)
        assert(moves[1].amount==1 and moves[1].target==0)
        assert(moves[2].amount==2 and moves[2].target==2)
        assert(moves[3].area=="bag" and moves[3].index==1)
        assert(moves[4].amount==7 and moves[4].target==2)
        assert(moves[5].area=="equipment" and moves[5].index==3)
        assert(view.bag[1].count==9 and view.bag[3].count==0)
        view.equipment,view.bag[4]={count=0},view.equipment
        assert(plan(view,saved))
    """)


@pytest.mark.parametrize("change", [
    'view.bag[4]={id="Fiber",count=1}', 'view.world="other"', 'view.common="other"',
    'view.bag[2].key=view.equipment.key', 'view.bag[2].piles[4].restricted=false',
    'view.equipment.piles[1]=nil', 'saved.children[b]=nil', 'saved.children.extra={}',
    'saved.totals.PalSphere_Tera=18', 'view.bag[3]=nil', 'view.bag[1].limit=8',
])
def test_refuse_before_any_move_on_incomplete_audit(audit, change):
    audit.execute(change + "\nassert(not pcall(plan,view,saved))")


def test_drain_rechecks_each_move_and_stops_before_an_unconfirmed_swap(audit):
    audit.execute("""
        local drain=require("tools.pouch_evacuation").drain
        local calls=0
        local function read()
            view.child=view.equipment.piles
            view.scope=view.equipment.key
            view.equipment.address="eq"
            for i,s in ipairs(view.bag) do s.address="bag"..i end
            view.equipment.contents=tostring(view.child[4].count)
            view.bag[2].contents="7"
            return view,function(from,to,n)
                calls=calls+1
                if from.area=="bag" then return end
                assert(from.area=="child" and from.index==3)
                local dest=view.bag[to.index+1]
                dest.id,dest.count,dest.limit=from.id,dest.count+n,10
                local source=view.child[4]
                source.count=source.count-n
                if source.count==0 then source.id=nil end
            end
        end
        assert(not pcall(drain,read,saved))
        assert(calls==3 and view.bag[1].count==10 and view.bag[3].count==2)
        assert(view.equipment.piles[4].count==0 and view.bag[2].piles[4].count==7)
    """)
