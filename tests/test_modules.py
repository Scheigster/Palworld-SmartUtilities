import pytest

from test_pickaxe import inventory, ready
from fake_engine import setup_host
from test_session import setup_palbox


@pytest.mark.parametrize("pals,tools", [(False, False), (False, True), (True, False)])
def test_modules_only_create_their_own_slots(lua, tmp_path, pals, tools):
    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.globals().pals, lua.globals().tools = pals, tools
    lua.execute("""
        local cfg=require("config")
        cfg.utility_pals,cfg.utility_tools=pals,tools
        dofile(main)
        timers[900]()
        assert(party:Num()==(pals and 9 or 5))
        assert(loadout:Num()==(tools and 10 or 6))
        assert((bindings[72]~=nil)==pals)
        assert((bindings[117]~=nil)==tools)
        assert(not bindings["69:2+4"])
        timers[900]()
        assert(party:Get(0).pal==combat)
    """)


def test_disabling_pals_leaves_occupants_for_manual_removal(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        require("config").utility_pals=false
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        local messages={}
        require("SLib.hud_toast").show=function(s) messages[#messages+1]=s end
        dofile(main)
        timers[900]()
        assert(party:Num()==9 and party:Get(5).pal==wolf and loadout:Num()==10)
        assert(#messages==1 and messages[1]:find("Palbox"))
        party:Get(5).pal,box:Get(0).pal=nil,wolf
        pc.bShowMouseCursor=true
        timers[900]()
        assert(party:Num()==9)
        pc.bShowMouseCursor=false
        timers[900]()
        assert(party:Num()==5 and box:Get(0).pal==wolf and loadout:Num()==10)
    """)


def test_disabled_tools_wait_for_manual_removal_and_resize_unlock(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local ctx=a.get_context()
        assert(tools.disable(root,ctx,a))
        assert(loadout:Num()==10 and loadout:Get(7).item==pick)
        choose(7)
        local inventory=require("SLib.inventory")
        local locked=inventory.resize_blocked
        inventory.resize_blocked=function() return true end
        local pending,issue=tools.disable(root,ctx,a)
        assert(pending and issue=="inventory_locked" and loadout:Num()==10)
        inventory.resize_blocked=locked
        assert(not tools.disable(root,ctx,a))
        assert(loadout:Num()==6 and loadout:Get(4).item==pick and party:Num()==9)
    """)
    assert not list((tmp_path / "shared").glob("SmartUtilities_tools-*.json"))


def test_disabled_palbox_only_allows_returns_and_disappears_after_closing(lua, tmp_path):
    setup_palbox(lua, tmp_path, retiring=True)
    lua.execute("""
        press_role(5)
        assert(not window)
        drag_box()
        drop_role(5)
        assert(not timers[400] and party:Get(5).pal==wolf)
        press_role(5,"RightMouseButton")
        timers[400]()
        assert(party:Num()==9 and box:Get(0).pal==wolf)
        close_box()
        pc.bShowMouseCursor=false
        timers[900]()
        assert(party:Num()==5)
        pc.bShowMouseCursor=true
        hooks[storage.."SetupInternal"](menu)
        timers[900]()
        assert(not next(root.children))
    """)


@pytest.mark.parametrize("failure", ["slot", "occupant", "movement", "journal"])
def test_unconfirmed_party_is_never_reduced(lua, tmp_path, failure):
    scripts = setup_host(lua, tmp_path)
    inventory(lua)
    lua.globals().main = (scripts / "main.lua").as_posix()
    if failure == "journal":
        (tmp_path / "shared/SmartUtilities_state_store.json").write_text("invalid")
    elif failure == "slot":
        lua.execute("party:Get(8).IsValid=function() return false end")
    elif failure == "occupant":
        lua.execute("party:Get(6).IsEmpty=function() error('unreadable') end")
    else:
        lua.execute("active=5")
    lua.execute("""
        require("config").utility_pals=false
        dofile(main)
        timers[900]()
        assert(party:Num()==9 and party:Get(0).pal==combat and loadout:Num()==10)
    """)


def test_native_party_does_not_restore_stale_assignments_after_disable(lua, tmp_path):
    import json

    scripts = setup_host(lua, tmp_path)
    lua.globals().main = (scripts / "main.lua").as_posix()
    path = tmp_path / "shared/SmartUtilities_state_store.json"
    path.write_text(json.dumps({"a" * 32: {"0-0-0-1": {"base": 5, "slots": {"ground_mount": "8-1-2-3"}}}}))
    lua.execute("""
        party=container(5)
        party:Get(0).pal=combat
        require("config").utility_pals=false
        dofile(main)
        timers[900]()
        assert(party:Num()==5 and box:Get(0).pal==wolf)
    """)
    assert not json.loads(path.read_text())["a" * 32]["0-0-0-1"]["slots"]
