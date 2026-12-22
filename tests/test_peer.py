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
    finally:
        for r in peers:
            r.execute("net:close()")
