import pytest


def test_main_starts_only_after_native_authorization_and_blocks_early_shrink(lua, tmp_path):
    from test_session import setup_host

    scripts = setup_host(lua, tmp_path)
    lab = tmp_path / "PouchLab"
    lab.mkdir()
    (lab / "owner.dll").touch()
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        local find=StaticFindObject
        local utility=obj({GetNetMode=function()return "Standalone" end,
                           GetOptionWorldSettings=function()return {bIsMultiplay=false}end})
        function StaticFindObject(name)
            if name=="/Script/Pal.Default__PalUtility" then return utility end
            return find(name)
        end
        local calls={}
        package.loadlib=function(file, symbol)
            if not file:find("/PouchLab/") then return end
            return function(arg)
                assert(arg==true)
                calls[symbol]=(calls[symbol] or 0)+1
                return symbol~="su_owner_available" or armed
            end
        end
        require("SmartUtility.pouch_inventory").configure=function(_,allow)
            assert(allow(require("SmartUtility.ue4ss_adapter").get_context()))
            return false
        end
        require("config").enable_tool_slots=false
        dofile(main)
        timers[900]()
        assert(calls.su_owner_available and not calls.su_guard_start)
        armed=true
        timers[900]()
        assert(calls.su_guard_start==1 and calls.su_gain_listen==1 and calls.su_weight_refresh==1)
        evacuate()
        assert(party:Num()==9 and not calls.su_guard_stop)
        before_load_map()
        assert(calls.su_guard_stop==1 and calls.su_gain_stop==1)
    """)


@pytest.fixture
def solo(lua):
    lua.execute("""
        adapter = require("SmartUtility.ue4ss_adapter")
        ctx={player="0-0-0-1",world="full",token="session",pawn_id="pawn",controller_id="pc",box_id="box",
             pc={HasAuthority=function() return true end}}
        mode, multiplayer="Standalone",false
        function StaticFindObject()
            return {IsValid=function()return true end, GetNetMode=function()return mode end,
                    GetOptionWorldSettings=function()return {bIsMultiplay=multiplayer} end}
        end
        function adapter.set_sphere_stock_reader(f) reader=f end
        function adapter.get_context()return ctx end
        local inventory=require("SmartUtility.pouch_inventory")
        inventory.configure=function(_,allow)
            assert(allow(ctx))
            return equipped
        end
        inventory.stock_reader=function(_,allow) return function()return allow(ctx) end end
        equipped=true
        local input=require("SmartUtility.pouch_input")
        input.solo=function(ready,updated)
            ui={ready=ready,changed=updated,close=function()closed=true end,busy=function(self)return self.drag end}
            return ui
        end
        events={}
        function call(module,action)
            local key=module.."."..action
            events[#events+1]=key
            return key~=refused
        end
        cfg={sphere_pouch_auto_store=true,sphere_pouch_consume_first=false,smart_spheres=false}
        runtime=require("SmartUtility.pouch_session").new(call,cfg,
            function(active)published=active end,function(reason)problem=reason end)
        function seen(key)
            for _,e in ipairs(events)do if e==key then return true end end
        end
    """)
    return lua


@pytest.mark.parametrize("bad", [
    'mode="ListenServer"', 'mode="Client"', 'multiplayer=true', 'multiplayer=nil',
    'ctx.player="guest"', 'ctx.pc.HasAuthority=function()return false end', 'ctx.world=nil',
])
def test_unsupported_sessions_do_not_start_hooks(solo, bad):
    solo.execute(bad + """
        assert(not runtime:sync(ctx))
        assert(#events==0 and not published and not reader)
    """)


def test_activation_binds_the_same_controller_and_applies_settings_after_drag(solo):
    solo.execute("""
        assert(runtime:sync(ctx)==ui and published and reader())
        assert(seen("ingredient.start") and seen("workshop.start"))
        assert(seen("gain.listen") and seen("gain.enable") and seen("capture.bag_first"))
        events={}
        ui.drag={}
        cfg.sphere_pouch_auto_store=false
        cfg.sphere_pouch_consume_first=true
        runtime:sync(ctx)
        assert(not seen("gain.disable") and not seen("capture.child_first"))
        ui.drag=nil
        runtime:sync(ctx)
        assert(seen("gain.disable") and seen("capture.child_first"))
        events={}
        equipped=false
        ui.changed(1)
        assert(seen("weight.refresh") and seen("cycle.refresh") and not reader)
        ctx.pawn_id="replacement"
        assert(not ui.ready(ctx))
        runtime:sync(nil)
        assert(closed and not published and seen("guard.stop") and seen("cycle.stop"))
    """)


def test_failed_module_rolls_back_only_started_hooks_and_blocks_reentry(solo):
    solo.execute("""
        refused="cycle.start"
        assert(not runtime:sync(ctx) and problem and not reader and not published)
        assert(not seen("guard.stop") and seen("weight.stop") and not seen("cycle.stop"))
        events={}
        assert(not runtime:sync(ctx) and #events==0)
        runtime:sync(nil)
        assert(seen("guard.stop"))
    """)


def test_refused_stop_remains_pending_until_the_session_ends(solo):
    solo.execute("""
        assert(runtime:sync(ctx)==ui)
        refused="cycle.stop"
        ui.changed(nil,"uncertain")
        assert(seen("cycle.stop") and not seen("guard.stop"))
        events={}
        refused=nil
        runtime:sync(nil)
        assert(seen("guard.stop") and seen("cycle.stop") and not seen("weight.stop"))
        events={}
        runtime:sync(nil)
        assert(#events==0)
    """)


def test_uncertain_transfer_rejects_later_input_and_restores_stock_reader(solo):
    solo.execute("""
        assert(runtime:sync(ctx)==ui)
        ui.changed(nil,"uncertain")
        assert(problem and not ui.ready(ctx) and not published and not reader)
        assert(not runtime:sync(ctx))
        assert(not seen("guard.stop"))
        runtime:sync(nil)
        assert(seen("guard.stop"))
    """)


@pytest.mark.parametrize("fault", ["wrong_item", "occupied", "different_slot", "stale_scope", "type_filter"])
def test_missing_permissions_are_only_added_to_verified_empty_slots(lua, fault):
    lua.globals().fault = fault
    lua.execute("""
        local inventory=require("SmartUtility.pouch_inventory")
        local catalogue=require("SmartUtility.sphere_selector").list
        local reads=0
        function FName(name)return {ToString=function()return name end}end
        local slots={}
        local function slot(i)
            return {Permission={PermissionTypeA={},PermissionTypeB={},PermissionItemStaticIds={}},
                IsEmpty=function()return true end,GetStackCount=function()return 0 end,
                IsValid=function()return true end,GetAddress=function()return i end}
        end
        for i=1,10 do slots[i]=slot(i) end
        inventory.read=function()
            reads=reads+1
            local view={equipment={key="A",contents="initial"},scope="one",child={}}
            if fault=="stale_scope" and reads>1 then view.scope="two" end
            local refs={slots={}}
            for i=1,10 do
                local s=slots[i]
                if fault=="different_slot" and reads>1 and i==1 then s=slot(11) end
                local names=s.Permission.PermissionItemStaticIds
                refs.slots[i]={slot=s,empty=not (fault=="occupied" and i==10)}
                view.child[i]={address=tostring(i),restricted=#names==1 and names[1]:ToString()==catalogue[i].id}
            end
            return view,nil,refs
        end
        local last=slots[10].Permission
        if fault=="wrong_item" then last.PermissionItemStaticIds[1]=FName("Fiber") end
        if fault=="type_filter" then last.PermissionTypeA[1]=1 end
        local adapter=require("SmartUtility.ue4ss_adapter")
        assert(not pcall(inventory.configure,adapter))
        assert(not slots[1].Permission.PermissionItemStaticIds[1])
        last.PermissionItemStaticIds,last.PermissionTypeA={},{}
        fault=nil
        assert(inventory.configure(adapter))
        for i,s in ipairs(slots)do assert(s.Permission.PermissionItemStaticIds[1]:ToString()==catalogue[i].id)end
        reads=0
        assert(inventory.configure(adapter) and reads==1)
    """)
