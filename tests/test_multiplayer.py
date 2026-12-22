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
