import shutil
import sys
import time

import pytest
from lupa.lua54 import LuaRuntime

from conftest import SCRIPTS_DIR, SLIB


@pytest.mark.skipif(sys.platform != "win32", reason="Windows loopback transport")
def test_loopback_routes_authenticated_frames_and_drops_old_connections(tmp_path):
    def endpoint(role):
        folder = tmp_path / role / "Scripts/SmartUtilities"
        folder.mkdir(parents=True)
        shutil.copy(SCRIPTS_DIR / "SmartUtilities/Peer.dll", folder)
        runtime = LuaRuntime(unpack_returned_tuples=True)
        runtime.globals().root = (tmp_path / role).as_posix()
        runtime.globals().libs = f"{SLIB.as_posix()}/Scripts/?.lua;{SCRIPTS_DIR.as_posix()}/?.lua;"
        runtime.globals().module = (SCRIPTS_DIR / "SmartUtilities/peer.lua").as_posix()
        runtime.execute("""
            package.path=libs..package.path
            protocol=require("SmartUtilities.multiplayer")
            net=assert(loadfile(module))().open(root,root:match("server$")~=nil)
            function tick() net:poll() end
        """)
        return runtime

    def wait(condition):
        for _ in range(100):
            for r in peers:
                r.eval("tick")()
            if condition():
                return
            time.sleep(.01)
        pytest.fail("No matching loopback frame")

    server, alice, bob = peers = [endpoint(n) for n in ("server", "a", "b")]
    try:
        wait(lambda: all(r.eval("net:connected(1)") for r in (alice, bob)))
        for r, msg in ((alice, "a"), (bob, "b")):
            r.execute(f'assert(net:send(1,"{msg}",string.rep("{msg}",32)))')
        wait(lambda: server.eval("net:ready(1) and net:ready(2)"))
        server.execute("""
            local a=net:receive(1,string.rep("a",32)) and 1 or 2
            if a==2 then assert(net:receive(2,string.rep("a",32))=="a") end
            assert(not net:receive(3-a,string.rep("a",32)))
            assert(net:send(a,"reply",string.rep("a",32)))
        """)
        wait(lambda: alice.eval("net:ready(1)"))
        alice.execute('assert(net:receive(1,string.rep("a",32))=="reply")')
        assert not bob.eval("net:ready(1)")
        for r in peers:
            r.execute("net:close()")
        for r, role in zip(peers, ("server", "a", "b")):
            r.globals().role = role
            r.execute("""
                local server=role=="server"
                local profiles={a={player="a",key=string.rep("a",32)},b={player="b",key=string.rep("b",32)}}
                net=assert(loadfile(module))().open(root,server)
                router=protocol.network(net,server and profiles or {[role]=profiles[role]},server)
                function tick() router:poll() end
            """)
        wait(lambda: server.eval("router.channels.a and router.channels.b"))
        server.execute("""
            old=router.channels.a
            assert(router.channels.b:send({answer=42}))
        """)
        wait(lambda: bob.eval("router.channels.b.data"))
        assert bob.eval("router.channels.b.data.answer") == 42
        assert not alice.eval("router.channels.a.data")
        alice.execute("net:drop(1)")
        wait(lambda: server.eval("router.channels.a and router.channels.a~=old"))
        assert not server.eval("router.channels.a.data")
        assert not server.eval("old:send({answer=99})")
        for r in peers:
            r.execute("""
                function session(key)
                    local i=key=="a" and 1 or 2
                    local ctx={world=string.rep("A",32),player=i.."-0-0-0",controller_id=i,
                        token=i+10,box_id=i+20,party_guid=i.."-1-0-0",box_guid=i.."-2-0-0"}
                    local p=protocol.new(ctx,role=="server" and "server" or "client",router.channels[key])
                    return p,ctx
                end
            """)
        server.execute("""
            first,x=session("a")
            second,y=session("b")
            reserve=protocol.worker_guard()
            function validate(q)
                return reserve(10,q.workplace,q.worker,q.incoming,q.outgoing)
            end
            assert(not first:announce(x,10) and not second:announce(y,10))
        """)
        for r in (alice, bob):
            r.execute("client,ctx=session(role)")
        wait(lambda: all(r.eval("client:offer(10)") for r in (alice, bob)))
        for r in (alice, bob):
            r.execute("assert(not client:accept(ctx,client:offer(10),10))")
        wait(lambda: server.eval("first.channel.data and second.channel.data"))
        server.execute("assert(first:announce(x,10) and second:announce(y,10))")
        wait(lambda: all(r.eval("client:offer(10).ready") for r in (alice, bob)))
        for r in (alice, bob):
            r.execute("""
                assert(client:accept(ctx,client:offer(10),10))
                request={worker=0,workplace="camp/terminal/workers",party=5,incoming="wolf"}
                id=assert(client:request(request))
                assert(client:accept(ctx,client:offer(10),10))
            """)
        wait(lambda: server.eval("first.channel.data.proposal and second.channel.data.proposal"))
        server.execute("assert(first:announce(x,10,validate) and second:announce(y,10,validate))")
        wait(lambda: all(r.eval("client:offer(10).answer") for r in (alice, bob)))
        for r in (alice, bob):
            r.execute("assert(client:accept(ctx,client:offer(10),10))")
        assert alice.eval("client.answer.allowed")
        assert bob.eval("client:result(id,10)") is False
        alice.execute("net:drop(1)")
        wait(lambda: alice.eval("client.channel~=router.channels.a"))
        assert not alice.eval("client:result(id,10)")
        assert not alice.eval("client:request(request)")
        assert not alice.eval("client:offer(10)")
        assert bob.eval("client:request(request)")
    finally:
        for r in peers:
            r.execute("net:close()")
