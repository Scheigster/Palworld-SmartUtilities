import json

import pytest
from test_session import setup_host


def test_remote_client_waits_for_both_pal_endpoints_without_replaying_rpc(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.remote=true
        ctx.connection="A"
        ctx.pair={request=function() return 1 end,result=function() return true end}
        local calls=0
        function ctx.net_container:RequestSwap_ToServer_Rep(from,to)
            calls=calls+1
            assert(from==box:Get(0) and to==party:Get(5))
        end
        local step={party=5,box=0,incoming="8-1-2-3"}
        local later,done
        a.transfer(ctx,step,5,function(_,read) later=read end,function(fresh,ok) done=ok end)
        assert(calls==1 and not done)
        later(ctx)
        party:Get(5).pal=wolf
        later(ctx)
        assert(done==nil and calls==1)
        box:Get(0).pal=nil
        later(ctx)
        assert(done and calls==1)
    """)


def test_remote_client_never_resizes_or_spawns_local_actors(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.remote=true
        assert(not a.remove_empty_party_slots(ctx,5))
        assert(party:Num()==9)
        local holder=ctx.holder
        function holder:SpawnOtomo() local_spawn=true end
        function holder:TryGetOtomoActorBySlotIndex() return nil end
        function pc:SetOtomoSlot(i) requested=i end
        function pc:ActivateCurrentOtomoNearThePlayer() activated=requested end
        assert(a.summon(ctx,5,5))
        assert(activated==5 and requested==2 and not local_spawn)
        party=container(5)
        ctx.otomo_container=party
        assert(not a.expand(ctx,9))
    """)


def test_pair_requires_live_matching_players_and_ack_on_every_connection(lua, tmp_path):
    lua.globals().folder = tmp_path.as_posix()
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",directory=folder}
        local server=pair.new(config,"server")
        local client=pair.new(config,"client")
        local ctx={world=config.world,player=config.player,party_guid="1-1-2-3",box_guid="5-2-2-3",
            controller_id=1,token=2,box_id=3}
        assert(not client:offer(1))
        assert(not server:announce(ctx,1))
        local offer=assert(client:offer(2))
        assert(not client:accept(ctx,offer,2))
        assert(server:announce(ctx,3))
        assert(client:accept(ctx,client:offer(3),3))
        ctx.box_guid="7-1-2-3"
        assert(not client:accept(ctx,offer,3))
        ctx.box_guid="5-2-2-3"
        ctx.controller_id=20
        assert(not server:announce(ctx,4))
        ctx.player="3-0-0-0"
        assert(not server:announce(ctx,5))
        assert(not client:offer(20))
        offer.version=99
        assert(not client:accept(ctx,offer,3))
    """)


def test_authority_prepares_only_eligible_missing_mount_actors(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        local cfg=require("config")
        cfg.progression="free"
        cfg.require_saddle=false
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        local h=ctx.holder
        local count=0
        function h:TryGetOtomoActorBySlotIndex() return nil end
        function h:SpawnOtomo(i) assert(i==5) count=count+1 end
        local pending={}
        a.prepare_mounts(ctx,cfg,pending)
        assert(count==0)
        ctx.role="server"
        a.prepare_mounts(ctx,cfg,pending)
        a.prepare_mounts(ctx,cfg,pending)
        assert(count==1)
        party:Get(5).pal=combat
        a.prepare_mounts(ctx,cfg,pending)
        assert(count==1)
    """)


def test_refused_swap_never_retries_or_updates_journal(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.remote=true
        ctx.connection="A"
        ctx.pair={request=function() return 1 end,result=function() return true end}
        local calls=0
        function ctx.net_container:RequestSwap_ToServer_Rep() calls=calls+1 end
        local later,done
        a.transfer(ctx,{party=5,box=0,incoming="8-1-2-3"},5,
            function(_,read) later=read end,function(fresh,ok) done=ok end)
        for i=1,10 do later(ctx) end
        assert(done==false and calls==1 and box:Get(0).pal==wolf and not party:Get(5).pal)
    """)


def test_unconfigured_dedicated_server_does_not_run_solo_startup(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute("""
        local find=StaticFindObject
        function StaticFindObject(path)
            if path:find("KismetSystemLibrary") then
                return obj({IsDedicatedServer=function() return true end})
            end
            return find(path)
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    assert lua.eval('FindAllOf("PalGameSetting")[1].OtomoSlotNum') == 5
    assert lua.eval("next(bindings)==nil")

def test_reconnecting_client_cannot_reuse_previous_approval(lua, tmp_path):
    lua.globals().folder = tmp_path.as_posix()
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",directory=folder}
        local server=pair.new(config,"server")
        local client=pair.new(config,"client")
        local ctx={world=config.world,player=config.player,party_guid="1-1-2-3",box_guid="5-2-2-3",
            controller_id=1,token=2,box_id=3}
        assert(not server:announce(ctx,1))
        assert(not client:accept(ctx,client:offer(1),1))
        assert(server:announce(ctx,2))
        assert(client:accept(ctx,client:offer(2),2))
        local step={party=5,box=0,incoming="wolf"}
        local id=assert(client:request(step))
        assert(client:accept(ctx,client:offer(2),2))
        assert(server:announce(ctx,3,function(q) return q.incoming=="wolf" and q.box==0 end))
        assert(client:accept(ctx,client:offer(3),3))
        assert(client:result(id)==true)
        local new=pair.new(config,"client")
        assert(not new:accept(ctx,new:offer(3),3))
        assert(server:announce(ctx,4))
        assert(new:accept(ctx,new:offer(4),4))
        assert(not new:result(id))
        ctx.controller_id=20
        assert(not new:accept(ctx,new:offer(4),4))
    """)


def test_server_checks_claimed_box_vacancy_and_role(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local cfg=require("config")
        cfg.progression="free"
        cfg.require_saddle=false
        local ctx=a.get_context()
        ctx.role="server"
        local step={party=5,box=0,incoming="8-1-2-3"}
        assert(a.authorize_transfer(ctx,cfg,step))
        step.party=6
        assert(not a.authorize_transfer(ctx,cfg,step))
        step.party=5
        party:Get(5).pal=wolf
        assert(not a.authorize_transfer(ctx,cfg,{party=5,box=0,outgoing=step.incoming}))
        box:Get(0).pal=nil
        assert(a.authorize_transfer(ctx,cfg,{party=5,box=0,outgoing=step.incoming}))
        assert(not a.authorize_transfer(ctx,cfg,{party=5,box=-1,outgoing=step.incoming}))
    """)

def test_denial_requests_fresh_box_page_without_sending_swap(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.remote=true
        ctx.connection="A"
        ctx.pair={request=function() return 1 end,result=function() return false end}
        local calls, page, confirmed=0
        local storage=obj({GetPageIndexByDataIndex=function(_,i) assert(i==0) return 0 end})
        function ctx.player_state:GetPalStorage() return storage end
        function ctx.player_state:RequestPalBoxSyncPage_ToServer(i) page=i end
        function ctx.net_container:RequestSwap_ToServer_Rep() calls=calls+1 end
        a.transfer(ctx,{party=5,box=0,incoming="8-1-2-3"},5,error,
            function(_,ok) confirmed=ok end)
        assert(calls==0 and page==0 and confirmed==false)
    """)


def test_late_approval_from_a_lost_connection_cannot_send_a_swap(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.remote=true
        ctx.connection="A"
        ctx.pair={request=function() return 1 end,result=function() end}
        local calls, pending, confirmed=0
        function ctx.net_container:RequestSwap_ToServer_Rep() calls=calls+1 end
        a.transfer(ctx,{party=5,box=0,incoming="8-1-2-3"},5,
            function(_,fn) pending=fn end,function(_,ok) confirmed=ok end)
        assert(calls==0 and pending)
        ctx.connection="B"
        ctx.pair.result=function() return true end
        pending(ctx)
        assert(calls==0 and confirmed==false)
    """)

def test_discard_abandoned_proposal_before_another_heartbeat(lua, tmp_path):
    lua.globals().folder = tmp_path.as_posix()
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",directory=folder}
        local server,client=pair.new(config,"server"),pair.new(config,"client")
        local ctx={world=config.world,player=config.player,party_guid="1-1-2-3",box_guid="5-2-2-3",
            controller_id=1,token=2,box_id=3}
        server:announce(ctx,1)
        client:accept(ctx,client:offer(1),1)
        assert(server:announce(ctx,2))
        assert(client:accept(ctx,client:offer(2),2))
        local id=assert(client:request({party=5,box=0,incoming="wolf"}))
        for now=3,7 do
            assert(server:announce(ctx,now,function() return true end))
            assert(client:accept(ctx,client:offer(now),now))
        end
        assert(server:announce(ctx,8,error))
        assert(client:accept(ctx,client:offer(8),8))
        assert(client:result(id)==nil)
    """)


def test_restore_only_the_journalled_tool_from_the_same_bag(lua, tmp_path):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local cfg=require("config")
        local ctx=a.get_context()
        backpack()
        selector.spawnedWeaponsArray={}
        choose(7,4)
        bag:Get(1).item,loadout:Get(7).item=pick,nil
        local before=swaps
        local server=setmetatable({role="server",remote=false},{__index=ctx})
        ctx.remote=true
        ctx.connection="A"
        local query,approved
        ctx.pair={request=function(_,step) query=step return 1 end,
            result=function() return approved end}
        local pending
        local function later(_,fn) pending=fn end
        local function run() tools.restore_remote(root,ctx,a,print,later) end
        run()
        assert(query and query.home==7 and query.other==-2 and swaps==before)
        assert(a.authorize_transfer(server,cfg,query))
        local original=query.bag
        query.bag="foreign"
        assert(not a.authorize_transfer(server,cfg,query))
        query.bag=original
        bag:Get(1).item=item("Pickaxe_Steal",55)
        assert(not a.authorize_transfer(server,cfg,query))
        approved=true
        pending(ctx)
        assert(swaps==before)
        bag:Get(1).item=pick
        approved=false
        run()
        assert(swaps==before)
        approved=true
        run()
        assert(swaps==before+1 and loadout:Get(7).item==pick and bag:Get(1):IsEmpty())
        pending(ctx)
        run()
        assert(swaps==before+1)
    """)


def test_remote_retirement_waits_for_server_without_resizing(lua, tmp_path):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local ctx=a.get_context()
        ctx.remote=true
        choose(7,4)
        local pending,issue=tools.disable(root,ctx,a)
        assert(pending and not issue and loadout:Num()==10)
        choose(7,nil)
        pending,issue=tools.disable(root,ctx,a)
        assert(pending and not issue and loadout:Num()==10)
        assert(a.resize_tools(a.tool_snapshot(a.get_context()),6))
        assert(not tools.disable(root,ctx,a))
    """)


def test_paired_server_enforces_and_restores_order_on_peer_loss(lua, tmp_path):
    from test_combat import start_host

    start_host(lua, tmp_path)
    lua.globals().folder = tmp_path.as_posix()
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.role,ctx.remote="server",false
        ctx.party_guid,ctx.box_guid="1-1-2-3","5-2-2-3"
        local cfg=require("config")
        local config={world=ctx.world,player=ctx.player,role="server",directory=folder}
        local client=require("SmartUtilities.multiplayer").new(config,"client")
        function a.dedicated() return true end
        require("SLib.context").network_context=function() return ctx end
        local heartbeat
        function ExecuteInGameThreadWithDelay(_,fn) heartbeat=fn end
        local now=1
        function os.time() return now end
        a.pair(config,cfg,print)
        active=5
        heartbeat()
        assert(order==1)
        client:accept(ctx,assert(client:offer(now)),now)
        heartbeat()
        assert(order==2)
        active=-1
        heartbeat()
        assert(order==1)
        active=5
        heartbeat()
        assert(order==2)
        now=10
        heartbeat()
        assert(order==1)
    """)


def test_remote_auto_mount_waits_for_the_replicated_actor_to_settle(lua, tmp_path):
    from test_mount_recall import setup_recall

    setup_recall(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local get=a.get_context
        function a.get_context()
            local ctx=get()
            ctx.remote,ctx.connection=true,"test"
            return ctx
        end
        active=-1
        local calls=0
        function a.try_ride(ctx,index,id)
            assert(index==5 and id=="8-1-2-3")
            calls=calls+1
        end
        bindings[72]()
        assert(active==5)
        for i=1,6 do advance() assert(calls==0) end
        advance()
        assert(calls==1)
    """)


def test_remote_tool_edits_require_live_server_approval_even_for_withdrawals(lua, tmp_path):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local cfg=require("config")
        backpack()
        selector.spawnedWeaponsArray={}
        local ctx=a.get_context()
        local server=setmetatable({role="server",remote=false},{__index=ctx})
        local request,answer,pending
        ctx.remote,ctx.connection=true,"session"
        ctx.pair={request=function(_,step) request=step return 1 end,
            result=function() return answer end}
        local function later(_,fn) pending=fn end
        local function run(source,target)
            local s=a.tool_snapshot(ctx,true)
            local choice={home=7,container=s.id,address=s.address,bag=s.bag_id,
                bag_address=s.bag_address,expected=s.items[7].id,source=source,
                target=target,id=source and s.items[source].id}
            tools.run("tool_edit",ctx,root,a,print,print,later,choice)
        end
        local before=swaps
        run(4)
        assert(request and request.home==7 and request.other==4 and swaps==before)
        assert(a.authorize_transfer(server,cfg,request))
        cfg.utility_tools=false
        assert(not a.authorize_transfer(server,cfg,request))
        cfg.utility_tools=true
        answer=false
        pending(ctx)
        assert(swaps==before)
        answer=nil
        run(4)
        loadout:Get(4).item=item("Pickaxe_Steal",31)
        assert(not a.authorize_transfer(server,cfg,request))
        answer=true
        pending(ctx)
        assert(swaps==before)
        loadout:Get(4).item=pick
        run(4)
        pending(ctx)
        assert(swaps==before+1 and loadout:Get(7).item==pick)
        cfg.utility_tools=false
        answer=nil
        run(nil,-1)
        assert(request.outgoing and not request.incoming and request.other==-1)
        assert(a.authorize_transfer(server,cfg,request))
        bag:Get(0).item=item("Other",65)
        assert(not a.authorize_transfer(server,cfg,request))
        bag:Get(0).item=nil
        answer=true
        pending(ctx)
        pending(ctx)
        assert(swaps==before+2 and bag:Get(0).item==pick)
    """)


def test_retirement_recognizes_only_the_exact_tool_already_back_in_bag(lua, tmp_path):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local store=require("SmartUtilities.tool_store")
        local ctx=a.get_context()
        backpack()
        selector.spawnedWeaponsArray={}
        choose(7,4)
        ctx.remote=true
        local before=swaps
        loadout:Get(7).item=nil
        bag:Get(1).item=item("Pickaxe_Steal",55)
        local pending,issue=tools.disable(root,ctx,a)
        assert(pending and issue=="remove_failed" and store.load(root,ctx).slots["7"])
        bag:Get(1).item=pick
        pending,issue=tools.disable(root,ctx,a)
        assert(pending and not issue and swaps==before and not store.load(root,ctx).slots["7"])
        assert(a.resize_tools(a.tool_snapshot(a.get_context()),6))
        assert(not tools.disable(root,ctx,a))
    """)


@pytest.mark.parametrize("role,retire", [("server", False), ("client", False), ("server", True), ("client", True)])
def test_pairing_uses_saved_gameplay_settings_and_multiplayer_overrides(lua, tmp_path, role, retire):
    root = tmp_path / "SmartUtilities"
    scripts = setup_host(lua, root)
    shared = root.parent / "shared"
    shared.mkdir()
    (shared / "SmartUtilities_user.lua").write_text(
        'return {utility_pals=false,utility_tools=true,require_saddle=true,progression="milestones"}'
    )
    (root / "multiplayer.json").write_text(json.dumps({
        "role": role, "progression": "free", "retire": retire,
    }))
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        function a.pair(profile,cfg)
            paired={pals=cfg.utility_pals,tools=cfg.utility_tools,saddle=cfg.require_saddle,
                mode=cfg.progression}
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    assert lua.eval('paired.saddle and paired.mode=="free" and not paired.pals')
    assert lua.eval("paired.tools") is (not retire)


def test_last_withdrawal_survives_server_shrink_before_confirmation(lua, tmp_path):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local store=require("SmartUtilities.tool_store")
        backpack()
        selector.spawnedWeaponsArray={}
        choose(7,4)
        local ctx=a.get_context()
        ctx.remote,ctx.connection=true,"session"
        ctx.pair={request=function() return 1 end,result=function() return true end}
        local s=a.tool_snapshot(ctx,true)
        local choice={home=7,container=s.id,address=s.address,bag=s.bag_id,
            bag_address=s.bag_address,expected=s.items[7].id,target=-1}
        local confirm,notice
        local before=swaps
        tools.run("tool_edit",ctx,root,a,function(key) notice=key end,print,
            function(_,fn) confirm=fn end,choice)
        assert(bag:Get(0).item==pick and store.load(root,ctx).edit)
        assert(a.resize_tools(a.tool_snapshot(a.get_context()),6))
        local rec,path=store.load(root,ctx)
        confirm(ctx)
        assert(notice=="updated" and not store.load(root,ctx).edit)
        assert(not tools.disable(root,ctx,a))
        -- A disconnect may skip the entire confirmation callback.
        assert(store.save(path,rec))
        ctx.connection="reconnect"
        bag:Get(0).item=item("Pickaxe_Steal",55)
        assert(tools.disable(root,ctx,a) and store.load(root,ctx).edit)
        bag:Get(0).item=pick
        local id=bag.GetId
        function bag:GetId() return {ID={A=444,B=1,C=2,D=3}} end
        assert(tools.disable(root,ctx,a) and store.load(root,ctx).edit)
        bag.GetId=id
        assert(not tools.disable(root,ctx,a) and not store.load(root,ctx))
        assert(swaps==before+1)
    """)


def test_reconnect_retries_missing_bag_then_item_without_replaying_move(lua, tmp_path):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local get=a.get_context
        backpack()
        selector.spawnedWeaponsArray={}
        choose(7,4)
        loadout:Get(7).item=nil
        local saved_bag=bag
        bag=nil
        local requests=0
        local pair={request=function() requests=requests+1 return requests end,result=function() return true end}
        function a.get_context()
            local ctx=get()
            ctx.remote,ctx.connection,ctx.pair=true,"new",pair
            return ctx
        end
        before_load_map()
        timers[900]()
        bag=saved_bag
        timers[900]()
        assert(requests==0)
        local moves=0
        function a.move_tool() moves=moves+1 return true end
        bag:Get(1).item=pick
        timers[900]()
        assert(requests==1 and moves==1)
        for _,ms in ipairs({50,100,150,300,500,1000}) do timers[ms]() end
        timers[900]()
        timers[900]()
        assert(requests==1 and moves==1)
    """)
