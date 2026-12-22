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


def pair_channels(lua):
    lua.execute("""
        key=string.rep("a",32)
        server_io={send=function(_,data) client_io.data=data return true end}
        client_io={send=function(_,data) server_io.data=data return true end}
        network={poll=function() end,channels={}}
    """)


def test_pair_requires_live_matching_players_and_ack_on_every_connection(lua, tmp_path):
    pair_channels(lua)
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",key=key}
        local server=pair.new(config,"server",server_io)
        local client=pair.new(config,"client",client_io)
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
    pair_channels(lua)
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",key=key}
        local server=pair.new(config,"server",server_io)
        local client=pair.new(config,"client",client_io)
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
        assert(client:result(id)==true and client:result(id)==nil)
        local new=pair.new(config,"client",client_io)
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
    pair_channels(lua)
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",key=key}
        local server,client=pair.new(config,"server",server_io),pair.new(config,"client",client_io)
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
    pair_channels(lua)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.role,ctx.remote="server",false
        ctx.party_guid,ctx.box_guid="1-1-2-3","5-2-2-3"
        ctx.loadout_guid,ctx.bag_guid="6-1-2-3","7-1-2-3"
        local cfg=require("config")
        local config={world=ctx.world,player=ctx.player,role="server",key=key,policy=require("SmartUtilities.multiplayer").policy(cfg)}
        local client=require("SmartUtilities.multiplayer").new(config,"client",client_io)
        function a.dedicated() return true end
        require("SLib.context").network_context=function() return ctx end
        local heartbeat
        function ExecuteInGameThreadWithDelay(_,fn) heartbeat=fn end
        local now=1
        function os.time() return now end
        network.channels[ctx.player]=server_io
        a.pair(config,cfg,print,network)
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


def test_server_aligns_only_stale_tool_selection_with_confirmed_empty_hands(lua, tmp_path):
    from test_direct_tools import direct_loadout
    direct_loadout(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.role="server"
        index=7
        loadout:Get(2).item=nil
        local state=assert(a.tool_snapshot(ctx))
        local hand={loadout=state.id,index=2,tool=state.selected}
        state.fishing,state.grappling=false,false
        local before=selections
        state.hand_actor="unknown"
        assert(not a.align_hand(state,hand))
        state.hand_actor="none"
        assert(not a.align_hand(state,{index=2,loadout=state.id}))
        assert(not a.align_hand(state,{index=2,loadout=state.id,tool="other"}))
        state.fishing=true
        assert(not a.align_hand(state,hand))
        state.fishing=false
        assert(not a.align_hand(state,{index=2,loadout="other"}))
        assert(not a.align_hand(state,{index=1,loadout=state.id}))
        assert(not a.align_hand(state,{index=6,loadout=state.id}))
        assert(selections==before and index==7)
        assert(a.align_hand(state,hand))
        assert(index==2 and selections==before+1)
        assert(not a.align_hand(state,hand))
        assert(selections==before+1)
    """)


def test_dedicated_arena_is_resolved_for_each_character_and_fails_closed(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.role="server"
        local find=StaticFindObject
        local arena=obj({IsInArenaByCharacter=function(_,pawn) return pawn==ctx.pawn end})
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then return arena end
            return find(path)
        end
        assert(a.is_in_arena(ctx))
        assert(not a.is_in_arena({role="server",pawn=obj({})}))
        arena.IsInArenaByCharacter=function() error("transition") end
        assert(a.is_in_arena(ctx))
    """)


def test_server_prepares_each_eligible_tool_once_per_selector(lua, tmp_path):
    from test_direct_tools import direct_loadout
    direct_loadout(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        local pending={}
        local state=assert(a.tool_snapshot(ctx))
        a.prepare_server_tools(state,pending)
        assert(not a.tool_actor_ready(state,7))
        ctx.role="server"
        state=assert(a.tool_snapshot(ctx))
        a.prepare_server_tools(state,pending)
        assert(a.tool_actor_ready(state,7))
        local actor=selector.spawnedWeaponsArray[8]
        a.prepare_server_tools(state,pending)
        assert(selector.spawnedWeaponsArray[8]==actor)
        selector.spawnedWeaponsArray[8]=nil
        a.prepare_server_tools(state,pending)
        assert(not a.tool_actor_ready(state,7))
    """)


def setup_authorized_camp(lua):
    from test_session import setup_worker_camp

    setup_worker_camp(lua)
    lua.execute("""
        local camp=pc.Pawn.InsideBaseCampCheckComponent:GetInsideBaseCampModel()
        campGuild={A=6,B=7,C=8,D=9}
        memberGuild=campGuild
        function camp:GetGroupIdBelongTo() return campGuild end
        pc.PlayerState.GuildBelongTo=obj({GetId=function() return memberGuild end})
    """)


def test_remote_worker_approval_binds_camp_terminal_and_container(lua, tmp_path):
    setup_host(lua, tmp_path)
    setup_authorized_camp(lua)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local cfg=require("config")
        cfg.progression,cfg.require_saddle="free",false
        local ctx=a.get_context()
        ctx.role="server"
        workers:Get(1).pal,box:Get(0).pal=wolf,nil
        function workers:GetId() return {A=9,B=2,C=3,D=4} end
        local q={party=5,worker=1,incoming="8-1-2-3"}
        assert(not a.authorize_transfer(ctx,cfg,q))
        q.workplace="1-2-3-4/5-6-7-8/9-2-3-4"
        assert(a.authorize_transfer(ctx,cfg,q))
        memberGuild={A=7,B=7,C=8,D=9}
        assert(not a.authorize_transfer(ctx,cfg,q))
        memberGuild=nil
        assert(not a.authorize_transfer(ctx,cfg,q))
        memberGuild=campGuild
        local guild=ctx.player_state.GuildBelongTo
        ctx.player_state.GuildBelongTo=nil
        assert(not a.authorize_transfer(ctx,cfg,q))
        ctx.player_state.GuildBelongTo=guild
        local player=ctx.player
        ctx.player="1-0-0-0"
        assert(not a.authorize_transfer(ctx,cfg,q))
        ctx.player=player
        pointId.A=11
        assert(not a.authorize_transfer(ctx,cfg,q))
        pointId.A=5
        function workers:GetId() return {A=10,B=2,C=3,D=4} end
        assert(not a.authorize_transfer(ctx,cfg,q))
    """)


def test_host_worker_swap_checks_guild_and_obeys_guest_reservation(lua, tmp_path):
    setup_host(lua, tmp_path)
    setup_authorized_camp(lua)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local ctx=a.get_context()
        ctx.role="host"
        local now=10
        function os.time() return now end
        ctx.reserve_worker=require("SmartUtilities.multiplayer").worker_guard()
        workers:Get(1).pal,box:Get(0).pal=wolf,nil
        function workers:GetId() return {A=9,B=2,C=3,D=4} end
        local step={party=5,worker=1,incoming="8-1-2-3",
            worker_container_id=workers:GetAddress(),slot_address=workers:Get(1):GetAddress()}
        memberGuild=nil
        assert(not a.apply(ctx,{step},5))
        memberGuild=campGuild
        assert(ctx.reserve_worker(now,"1-2-3-4/5-6-7-8/9-2-3-4",1,step.incoming))
        assert(not a.apply(ctx,{step},5))
        assert(workers:Get(1).pal==wolf and not party:Get(5).pal)
        now=18
        assert(a.apply(ctx,{step},5))
        assert(not workers:Get(1).pal and party:Get(5).pal==wolf)
    """)


def test_multiple_profiles_do_not_share_identity_authority_or_settings(lua):
    lua.execute("""
        local pair=require("SmartUtilities.multiplayer")
        local uid,guest="2-0-0-0","3-0-0-0"
        local profiles={role="host",world=string.rep("B",32),player=uid,
            players={[uid]=string.rep("a",32),[guest]=string.rep("b",32)}}
        local users=pair.profiles(profiles)
        local function connect(player,number)
            local up,down={},{}
            function up:send(packet) down.data=packet return true end
            function down:send(packet) up.data=packet return true end
            local ctx={world=profiles.world,player=player,controller_id=number,token=number+10,box_id=number+20,
                party_guid=number.."-0-0-0",box_guid=(number+20).."-0-0-0"}
            local server=pair.new(users[player],"server",down)
            local client=pair.new(users[player],"client",up)
            assert(not server:announce(ctx,1))
            assert(not client:accept(ctx,assert(client:offer(1)),1))
            assert(server:announce(ctx,2))
            assert(client:accept(ctx,client:offer(2),2))
            return ctx,server,client
        end
        local a,sa,ca=connect(uid,1)
        local b,sb,cb=connect(guest,2)
        assert(not sa:announce(b,2))
        assert(not cb:accept(b,ca:offer(2),2))
        assert(not cb:request({party=5}))
        assert(not cb:accept(b,cb:offer(2),2))
        assert(sb:announce(b,2))
        assert(cb:accept(b,cb:offer(2),2))
        local move={party=5,other_party=0,incoming="wolf"}
        local id=assert(ca:request(move))
        assert(not ca:request(move))
        assert(ca:accept(a,ca:offer(2),2))
        assert(sb:announce(b,3,error))
        assert(sa:announce(a,3,function(q) return q.incoming=="wolf" end))
        assert(sa:announce(a,3,error))
        assert(not cb:result(id))
        assert(ca:accept(a,ca:offer(3),3))
        assert(ca:result(id) and not ca:result(id))
        local offer=ca:offer(3)
        offer.policy="incompatible"
        assert(not ca:accept(a,offer,3))
        profiles.players[guest]=profiles.players[uid]
        assert(not pcall(pair.profiles,profiles))
    """)


def test_older_server_save_restores_withdrawn_identity_without_another_move(lua, tmp_path):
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
        local confirm
        local before=swaps
        tools.run("tool_edit",ctx,root,a,print,print,function(_,fn) confirm=fn end,choice)
        confirm(ctx)
        assert(bag:Get(0).item==pick and not store.load(root,ctx).slots["7"])
        ctx.connection="reconnect"
        ctx.pair.request=error
        bag:Get(0).item=nil
        loadout:Get(7).item=item("Pickaxe_Steal",55)
        tools.resume(root,ctx,a,print)
        assert(not store.load(root,ctx).slots["7"])
        loadout:Get(7).item=pick
        bag:Get(0).item=item("Other",43)
        tools.resume(root,ctx,a,print)
        assert(not store.load(root,ctx).slots["7"])
        bag:Get(0).item=nil
        assert(tools.resume(root,ctx,a,error))
        assert(store.load(root,ctx).slots["7"]==choice.expected)
        assert(swaps==before+1)
    """)


def test_full_party_refuses_duplicate_glider_in_storage_and_keeps_all_ids(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local cfg=require("config")
        cfg.progression,cfg.require_saddle="free",false
        local ctx=a.get_context()
        ctx.role="server"
        for i,species in ipairs({"PinkCat","PinkCat","PinkCat","PinkCat","PinkCat",
            "Garm","BlueDragon","HawkBird","Eagle"}) do
            party:Get(i-1).pal=pal(i,species)
        end
        box:Get(0).pal=pal(10,"Eagle")
        box:Get(1).pal=pal(11,"Eagle")
        local q={party=8,box=0,incoming="10-1-2-3",outgoing="9-1-2-3"}
        assert(a.authorize_transfer(ctx,cfg,q))
        box:Get(1).pal=box:Get(0).pal
        assert(not a.authorize_transfer(ctx,cfg,q))
        box:Get(1).pal=party:Get(8).pal
        assert(not a.authorize_transfer(ctx,cfg,q))
        box:Get(1).pal=pal(11,"Eagle")
        q.incoming=nil
        assert(not a.authorize_transfer(ctx,cfg,q))
        assert(not a.remove_empty_party_slots(ctx,5))
        local view=assert(a.snapshot(ctx,true))
        assert(#view.party==9 and #view.box==2)
        for i,p in ipairs(view.party) do assert(p.stable_id==i.."-1-2-3") end
    """)


def test_host_registers_only_its_own_world_and_acknowledged_guests(lua, tmp_path):
    setup_host(lua, tmp_path)
    pair_channels(lua)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local host=a.get_context()
        host.party_guid,host.box_guid="10-2-3-4","11-6-7-8"
        host.loadout_guid,host.bag_guid="12-2-3-4","13-6-7-8"
        local guest=setmetatable({player="1-0-0-0",controller_id=101,holder_id=102,token=103,box_id=104,pawn_id=105,
            loadout_guid="14-2-3-4",bag_guid="15-6-7-8",
            party_guid="1-2-3-4",box_guid="5-6-7-8",role="server"},{__index=host})
        host.role="host"
        local cfg=require("config")
        local config={world=host.world,role="host",player=host.player,
            players={[host.player]=key,[guest.player]=string.rep("b",32)}}
        local present, remote=true,obj({})
        function FindAllOf(name)
            if name=="PalPlayerController" then return {pc,remote} end
            return {}
        end
        require("SLib.context").network_context=function(controller,role)
            if controller==pc and role=="host" and present then return host end
            if controller==remote and role=="server" then return guest end
        end
        local owners,initialized
        package.loaded["SmartUtilities.combat"]={
            owners=function() return function(list) owners=list return true end end,
            open=function() initialized=true return function() end,nil,true end}
        local heartbeat
        function ExecuteInGameThreadWithDelay(_,fn) heartbeat=fn end
        local pair=require("SmartUtilities.multiplayer")
        local profile=pair.profiles(config)[guest.player]
        profile.policy=pair.policy(cfg)
        network.channels[guest.player]=server_io
        local client=pair.new(profile,"client",client_io)
        a.pair(config,cfg,error,network,"root")
        heartbeat()
        assert(initialized and a.get_context()==host and #owners==1 and owners[1][1]==host.controller_id)
        local now=os.time()
        client:accept(guest,assert(client:offer(now)),now)
        heartbeat()
        assert(#owners==2 and owners[2][1]==guest.controller_id)
        guest.party_guid=host.box_guid
        heartbeat()
        assert(not a.get_context() and #owners==0)
        guest.party_guid="1-2-3-4"
        heartbeat()
        assert(a.get_context()==host and #owners==1)
        host.bag_guid=nil
        assert(not a.get_context())
        host.bag_guid="13-6-7-8"
        present=false
        heartbeat()
        assert(not a.get_context() and #owners==0)
        present=true
        host.world=string.rep("C",32)
        heartbeat()
        assert(not a.get_context() and #owners==0)
    """)


def test_authority_excludes_shared_containers_even_for_an_unlisted_controller(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local world=string.rep("B",32)
        local function owner(i)
            return {world=world,player=i.."-0-0-0",party_guid=i.."-1-0-0",box_guid=i.."-2-0-0",
                role="server",controller_id=i,holder_id=i+10,token=i+20,box_id=i+30,pawn_id=i+40}
        end
        local one,two,other=owner(1),owner(2),owner(3)
        local config={world=world,role="server",players={}}
        local network={channels={},poll=function() end}
        local sent={}
        for i,ctx in ipairs({one,two}) do
            config.players[ctx.player]=string.rep(tostring(i),32)
            network.channels[ctx.player]={send=function(_,data) sent[i]=data.session return true end}
        end
        function FindAllOf(name) if name=="PalPlayerController" then return {one,two,other} end end
        require("SLib.context").network_context=function(pc,role) if role=="server" then return pc end end
        function a.dedicated() return true end
        local beat
        function ExecuteInGameThreadWithDelay(_,fn) beat=fn end
        a.pair(config,{},error,network)
        beat()
        local initial=assert(sent[1])
        for _,field in ipairs({"player","holder_id","token","box_id","pawn_id","controller_id","party_guid","box_guid"}) do
            sent,other={},owner(3)
            other[field]=one[field]
            beat()
            assert(not sent[1] and sent[2],field)
        end
        local function inventory(weapon, bag)
            return obj({TryGetContainerFromInventoryType=function(_,kind)
                return obj({GetId=function() return {A=kind==0 and bag or weapon,B=1,C=2,D=3} end})
            end})
        end
        other=owner(3)
        one.inv_data,other.inv_data=inventory(51,52),inventory(53,51)
        sent={}
        beat()
        assert(not sent[1] and sent[2])
        other.inv_data=inventory(53,54)
        beat()
        assert(sent[1] and sent[1]~=initial)
    """)


def test_party_status_retries_after_blueprint_load_without_duplicate_hooks(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local count,delayed,spawn=0
        local register=RegisterHook
        function RegisterHook(path,...)
            if path:find("WBP_PalStatus_C:Setup") then
                count=count+1
                if count==1 then error("Blueprint loading") end
            end
            return register(path,...)
        end
        function NotifyOnNewObject(_,fn) spawn=fn end
        a.install_party_menu_guard(require("config"),nil,print,function(_,fn) delayed=fn end)
        assert(count==1 and delayed)
        delayed()
        assert(count==2)
        spawn(widget("WBP_PalStatus_C"))
        assert(count==2)
    """)


def test_full_party_worker_round_trip_checks_each_endpoint_and_camp(lua, tmp_path):
    setup_host(lua, tmp_path)
    setup_authorized_camp(lua)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local cfg=require("config")
        cfg.progression,cfg.require_saddle="free",false
        local ctx=a.get_context()
        ctx.remote,ctx.connection=true,"connection"
        local server=setmetatable({role="server",remote=false},{__index=ctx})
        for i,species in ipairs({"PinkCat","PinkCat","PinkCat","PinkCat","PinkCat",
            "Garm","BlueDragon","HawkBird","Eagle"}) do
            party:Get(i-1).pal=pal(20+i,species)
        end
        box:Get(1).pal=pal(30,"Garm")
        function workers:GetId() return {A=9,B=2,C=3,D=4} end
        local worker=workers:Get(1)
        worker.pal=pal(31,"Alpaca")
        local calls,send=0,baseNet.RequestSwapWorkerSlot_ToServer
        function baseNet:RequestSwapWorkerSlot_ToServer(...)
            calls=calls+1
            return send(self,...)
        end
        local function swap(incoming,outgoing,change)
            local step={party=5,worker=1,worker_container_id=workers:GetAddress(),slot_address=worker:GetAddress(),
                incoming=incoming.."-1-2-3",outgoing=outgoing.."-1-2-3"}
            ctx.pair={request=function(_,query)
                assert(a.authorize_transfer(server,cfg,query))
                if change then pointId.A=11 end
                return 1
            end,result=function() return true end}
            local done
            a.transfer(ctx,step,5,function(_,fn) fn(ctx) end,function(_,ok) done=ok end)
            assert(done==not change)
        end
        swap(31,26,true)
        assert(calls==0)
        pointId.A=5
        swap(31,26,false)
        assert(calls==1 and worker.pal:GetIndividualID().InstanceId.A==26)
        swap(26,31,false)
        local state=assert(a.snapshot(server,true))
        for i,p in ipairs(state.party) do assert(p.stable_id==(20+i).."-1-2-3") end
        assert(calls==2 and #state.party==9 and #state.box==2)
        assert(worker.pal:GetIndividualID().InstanceId.A==31)
        assert(state.box[1].stable_id=="8-1-2-3" and state.box[2].stable_id=="30-1-2-3")
    """)


@pytest.mark.parametrize("slot,species,threshold", [
    (5, "Garm", 1), (6, "BlueDragon", 3), (7, "HawkBird", 4), (8, "Eagle", 2),
])
def test_server_checks_tower_flags_saddle_and_travel_before_assignment(lua, tmp_path, slot, species, threshold):
    setup_host(lua, tmp_path)
    lua.globals().slot, lua.globals().species, lua.globals().threshold = slot, species, threshold
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local cfg=require("config")
        cfg.progression,cfg.require_saddle="milestones",true
        local ctx=a.get_context()
        ctx.role="server"
        local q={party=slot,box=0,incoming="8-1-2-3"}
        box:Get(0).pal=pal(8,species)
        local flags,owned=threshold-1,{}
        ctx.player_state.RecordData=obj({TowerBossDefeatFlag={Items={ForEach=function(_,fn)
            for i=1,flags do fn(i,{Key="Tower"..i,Value=true}) end
            fn(90,{Key="Tower1",Value=flags>0})
            fn(91,{Key="Locked",Value=false})
        end}}})
        function a.essential_items(owner) assert(owner==ctx) return owned end
        assert(not a.authorize_transfer(ctx,cfg,q))
        flags=threshold
        assert(a.authorize_transfer(ctx,cfg,q)==(slot==8))
        owned["SkillUnlock_"..species]=true
        assert(a.authorize_transfer(ctx,cfg,q))
        function ctx.pawn:IsDead() return true end
        assert(not a.authorize_transfer(ctx,cfg,q))
    """)


def test_unconsumed_approval_dies_on_incompatible_offer_or_late_callback(lua):
    pair_channels(lua)
    lua.execute("""
        local protocol=require("SmartUtilities.multiplayer")
        local config={world=string.rep("A",32),player="2-0-0-0",policy="ok"}
        local server=protocol.new(config,"server",server_io)
        local client=protocol.new(config,"client",client_io)
        local ctx={world=config.world,player=config.player,party_guid="1-1-2-3",box_guid="5-2-2-3",
            controller_id=1,token=2,box_id=3}
        server:announce(ctx,1)
        client:accept(ctx,assert(client:offer(1)),1)
        assert(server:announce(ctx,2))
        assert(client:accept(ctx,client:offer(2),2))
        local step={party=5,box=0,incoming="wolf"}
        local id=assert(client:request(step))
        client:accept(ctx,client:offer(2),2)
        server:announce(ctx,3,function() return true end)
        local allowed=client:offer(3)
        assert(client:accept(ctx,allowed,3))
        allowed.policy="different"
        assert(not client:accept(ctx,allowed,3))
        allowed.policy="ok"
        client:accept(ctx,allowed,3)
        assert(client:result(id,3)==nil)
        server:announce(ctx,4)
        assert(client:accept(ctx,client:offer(4),4))
        id=assert(client:request(step))
        client:accept(ctx,client:offer(4),4)
        server:announce(ctx,5,function() return true end)
        assert(client:accept(ctx,client:offer(5),5))
        assert(client:result(id,9)==false)
        assert(client:result(id,9)==nil)
    """)


def test_server_serializes_worker_requests_across_players_and_reconnects(lua, tmp_path):
    setup_host(lua, tmp_path)
    setup_authorized_camp(lua)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local protocol=require("SmartUtilities.multiplayer")
        local cfg=require("config")
        cfg.progression,cfg.require_saddle="free",false
        local first=a.get_context()
        first.role="server"
        local second=setmetatable({player="1-0-0-0",otomo_container=container(9),
            player_state=obj({PlayerUId={A=1,B=0,C=0,D=0},GuildBelongTo=pc.PlayerState.GuildBelongTo}),
            palbox_container=container(2)},{__index=first})
        function workers:GetId() return {A=9,B=2,C=3,D=4} end
        local function query(index,id)
            return {party=5,worker=index,workplace="1-2-3-4/5-6-7-8/9-2-3-4",incoming=id.."-1-2-3"}
        end
        local now=10
        local reserve=protocol.worker_guard()
        local function check(ctx,q)
            return a.authorize_transfer(ctx,cfg,q,reserve,now)
        end
        workers:Get(1).pal,workers:Get(2).pal=pal(30,"Garm"),pal(31,"Garm")
        assert(not check(first,query(1,32)))
        assert(check(first,query(1,30)))
        assert(not check(second,query(1,30)))
        assert(check(second,query(2,31)))
        first.connection="new"
        now=14
        assert(not check(first,query(1,30)))
        workers:Get(3).pal,workers:Get(1).pal=workers:Get(1).pal,nil
        assert(not check(second,query(3,30)))
        now=18
        assert(check(second,query(3,30)))
        assert(not check(first,query(1,30)))
    """)


@pytest.mark.parametrize("other", [-1, 2])
def test_rejoin_finishes_observed_withdrawal_without_retry_or_user_input(lua, tmp_path, other):
    from test_pickaxe import ready

    ready(lua, tmp_path)
    lua.globals().other = other
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local store=require("SmartUtilities.tool_store")
        backpack()
        selector.spawnedWeaponsArray={}
        choose(7,4)
        local ctx=a.get_context()
        ctx.remote,ctx.connection=true,"first"
        ctx.pair={request=function() return 1 end,result=function() return true end}
        local dest=other<0 and bag:Get(0) or loadout:Get(other)
        dest.item=nil
        local s=assert(a.tool_snapshot(ctx,true))
        local choice={home=7,container=s.id,address=s.address,bag=s.bag_id,
            bag_address=s.bag_address,expected=s.items[7].id,target=other}
        local before=swaps
        tools.run("tool_edit",ctx,root,a,print,print,function() end,choice)
        assert(dest.item==pick and store.load(root,ctx).edit)
        ctx.connection="second"
        ctx.pair.request=error
        dest.item=nil
        tools.resume(root,ctx,a,print)
        assert(store.load(root,ctx).edit)
        dest.item=item("Pickaxe_Steal",90)
        tools.resume(root,ctx,a,print)
        assert(store.load(root,ctx).edit)
        dest.item=pick
        assert(tools.resume(root,ctx,a,error))
        local rec=store.load(root,ctx)
        assert(not rec.edit and not rec.slots["7"])
        assert(rec.withdrawn["7"].id==choice.expected and swaps==before+1)
    """)


def test_empty_extension_on_rejoin_requires_a_fresh_matching_server_hand(lua, tmp_path):
    from test_direct_tools import direct_loadout
    direct_loadout(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local slots=require("SmartUtilities.tool_slots")
        local ctx=a.get_context()
        ctx.remote,ctx.pair=true,{ready=true}
        local s=assert(a.tool_snapshot(ctx))
        local initial,moves=selections,swaps
        s.grappling,s.riding,s.fishing=false,false,false
        local native=assert(slots.server_hand(s,10))
        assert(native.index==1 and native.item==s.held)
        s.held=nil
        assert(not slots.server_hand(s,10))
        index=8
        local sample=a.tool_snapshot
        local held="BP_ThrowWeapon_Dummy_C test"
        function a.tool_snapshot(...)
            local snap=assert(sample(...))
            snap.grappling,snap.riding,snap.fishing=false,false,false
            snap.hand_actor=held
            return snap
        end
        function os.time() return 11 end
        local function resume() return tools.resume(root,ctx,a,error) end
        assert(not resume())
        ctx.pair.weapon=native
        for field,bad in pairs({time=8,index=7,item="wrong",loadout="other",empty=0}) do
            local value=native[field]
            native[field]=bad
            assert(not resume())
            native[field]=value
        end
        held="Unknown actor"
        assert(not resume() and selections==initial)
        function os.time() return 19 end
        local warning
        assert(tools.resume(root,ctx,a,function(key) warning=key end))
        assert(warning=="tool_recovery" and selections==initial)
        ctx.pair={ready=true,weapon=native}
        native.time=19
        held="BP_ThrowWeapon_Dummy_C test"
        assert(resume() and index==1 and selections==initial+1 and swaps==moves)
    """)
