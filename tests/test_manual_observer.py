from pathlib import Path


def start(lua, mode="inventory"):
    lua.execute("""
        lines, hooks = {}, {}
        print = function(line) lines[#lines+1] = line end
        function RegisterHook(path, callback) hooks[path:match(":(.+)")] = callback end
        function RegisterLoadMapPreHook(callback) leave = callback end
        function ExecuteInGameThreadWithDelay(_, callback) tick = callback end
        function object(id)
            return {IsValid=function() return true end, GetAddress=function() return id end}
        end
        net = object(71)
        ctx = {world="TEST", player="p", token=1, controller_id=2, pawn_id=3, box_id=4,
            pc={bShowMouseCursor=true}, pawn={}}
        items = {[6]={name="GrapplingGun", id="a"}, [-2]={name="Axe", id="b"}}
        adapter = {
            get_context=function() return ctx end,
            item_channel=function() return net end,
            tool_snapshot=function() return {items=items, size=10, bag_size=2, bag_id="bag", id="gear"} end,
            tool_lift=function() return nil, {IsLift=function() return false end} end,
        }
        package.loaded["SmartUtilities.ue4ss_adapter"] = adapter
        function output() return table.concat(lines) end
    """)
    lua.execute(Path("tools/manual_observer.lua").read_text(encoding="utf-8"), "TEST", mode)


def test_local_requests_and_tool_identities_are_scoped_to_the_test_copy(lua):
    start(lua)
    lua.execute("""
        tick()
        hooks.RequestSwap_ToServer(object(12))
        hooks.RequestSwap_ToServer(net)
        items[6], items[-2] = items[-2], items[6]
        tick()
        leave()
        ctx.world = "OTHER"
        tick()
        hooks.RequestSwap_ToServer(net)
    """)
    log = lua.eval("output()")
    assert log.count("rpc=RequestSwap_ToServer") == 1
    assert "bag[1]=Axe/b" in log and "gear[6]=GrapplingGun/a" in log
    assert "bag[1]=GrapplingGun/a" in log and "gear[6]=Axe/b" in log


def test_quick_equip_off_is_distinct_from_an_unreadable_button(lua):
    start(lua)
    lua.execute("""
        button = object(11)
        require("SLib.inventory_layout").find_page = function() return {CurrentSlot=button} end
        button.IsEnableQuickEquip = false
        tick()
        button.IsEnableQuickEquip = true
        tick()
    """)
    assert "hover=11 quick=false" in lua.eval("output()")
    assert "hover=11 quick=true" in lua.eval("output()")


def test_last_exotic_keeps_both_readers_after_auto_switch_and_flags_failed_reads(lua):
    start(lua, "exotic")
    lua.execute("""
        selected, count = "PalSphere_Exotic", 1
        ctx.pc.bShowMouseCursor = false
        weapon = object(2)
        weapon.GetFullName = function() return "BP_PalSphere_Exotic_C_12" end
        ctx.pawn.ShooterComponent = {IsAiming=function() return count == 1 end,
            GetHasWeapon=function() return weapon end}
        adapter.current_sphere = function() return selected end
        adapter.sphere_inventory = function() return {counts={PalSphere_Exotic=count}} end
        package.loaded["SLib.sphere_stock"] = {reader=function() return function() end end}
        package.loaded["SpherePouch.stock"] = function() return {PalSphere_Exotic=count} end
        shots = {}
        function FindAllOf(class) return shots end
        tick()
        selected, count = "PalSphere_Giga", nil
        package.loaded["SpherePouch.stock"] = function() return nil end
        tick()
        package.loaded["SpherePouch.stock"] = function() return {} end
        shots[1] = object(99)
        tick()
    """)
    log = lua.eval("output()")
    assert "selected=PalSphere_Exotic aim=true held=BP_PalSphere_Exotic_C_12" in log
    assert "pouch=1 smart=1" in log
    assert "unavailable=" in log
    assert log.count("pouch=0 smart=0 shots=99") == 1
