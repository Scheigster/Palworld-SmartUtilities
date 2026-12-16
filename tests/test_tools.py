import json

import pytest
from test_pickaxe import inventory, ready, start


@pytest.mark.parametrize("backup", [False, True])
def test_new_layout_is_ready_on_first_inventory_read_even_without_selection(lua, tmp_path, backup):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    path = tmp_path / f"tools-{'a' * 32}-0-0-0-1.json"
    if backup:
        path.with_suffix(".json.bak").write_text(json.dumps({"version": 1, "container": "40-1-2-3", "slots": {}}))
    lua.execute("""
        local locked=loadout:Get(5)
        index=-1
        timers[900]() timers[900]()
        assert(loadout:Num()==10 and swaps==0 and loadout:Get(4).item==pick)
        assert(loadout:Get(5)==locked and selections==0)
        for i=6,9 do assert(loadout:Get(i):IsEmpty() and loadout:Get(i).SlotIndex==i) end
    """)
    assert json.loads(path.read_text())["container"] == "40-1-2-3"


@pytest.mark.parametrize("record", [
    {"container": "41-1-2-3", "slots": {}},
    {"container": "40-1-2-3", "slots": {"7": "10-1-2-3/22-1-2-3"}},
    {"container": "40-1-2-3", "slots": {}, "edit": {"home": 7, "other": 4, "after": "pick"}},
])
def test_auto_creation_preserves_nonempty_or_foreign_journal(lua, tmp_path, record):
    start(lua, tmp_path)
    inventory(lua)
    path = tmp_path / f"tools-{'a' * 32}-0-0-0-1.json"
    original = json.dumps({"version": 1, **record})
    path.write_text(original)
    lua.execute("""
        timers[900]()
        evacuate()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick and swaps==0 and not timers[400])
    """)
    assert path.read_text() == original


def test_normal_tool_use_keeps_debug_details_out_of_the_log(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local logs={}
        print=function(s) logs[#logs+1]=s end
        press("Two","LeftAlt") settle()
        local text=table.concat(logs)
        assert(not text:find("Master shortcut") and not text:find("Tools readback") and not text:find("TryGetSlot"))
        report()
        assert(table.concat(logs):find("Tools slot 4: Pickaxe_Steal"))
    """)


@pytest.mark.parametrize("debug", [False, True])
def test_tool_shortcut_toasts_require_debug(lua, tmp_path, debug):
    lua.globals().debug_enabled = debug
    lua.execute('require("config").debug = debug_enabled')
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        require("SLib.hud_toast").show=function(message) toast=message end
        press("Two","LeftAlt") settle()
        assert(index==4 and loadout:Get(4).item==pick)
        if debug_enabled then assert(toast:find("In hand")) else assert(toast==nil,toast) end
        toast=nil
        press("Two","LeftAlt") settle()
        assert(index==1 and loadout:Get(7).item==pick)
        if debug_enabled then assert(toast:find("Tool stowed.",1,true)) else assert(toast==nil,toast) end
    """)


def test_switch_through_all_roles_and_restore_full_grid(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        local locked=loadout:Get(5)
        for i,name in ipairs({"GrapplingGun4","Pickaxe_Steal","Axe_Steal","FishingRod_02_1"}) do
            loadout:Get(4).item=item(name,110+i)
            choose(5+i,4)
            assert(loadout:Get(4):IsEmpty())
        end
        loadout:Get(4).item=item("Other",666)
        local before={}
        for i=0,9 do before[i]=loadout:Get(i).item end
        for i,key in ipairs({"One","Two","Three","Four","Four"}) do
            press(key,"LeftAlt") settle()
            if i<5 then
                assert(index==4 and loadout:Get(index).item==before[5+i])
                assert(loadout:Get(5+i).item==before[4])
            end
        end
        assert(index==1 and exchanges==8 and loadout:Get(5)==locked)
        for i=0,9 do assert(loadout:Get(i).item==before[i]) end
    """)


def test_bag_replacement_and_evacuation_reserve_space(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        local a,b=item("Axe_Steal",701),item("Axe_Steal",702)
        bag:Get(0).item=a
        bag:Get(1).item=b
        choose(8,-1)
        choose(8,-2)
        assert(loadout:Get(8).item==b and bag:Get(1).item==a)
        choose(7,4)
        loadout:Get(4).item=item("Other",703)
        bag:Get(2).item=item("Wood",704)
        bag:Get(3).item=item("Wood",705)
        evacuate() settle()
        assert(loadout:Num()==10 and loadout:Get(7).item==pick and loadout:Get(8).item==b)
        bag:Get(3).item=nil
        evacuate() settle()
        assert(loadout:Num()==6 and bag:Get(0).item==pick and bag:Get(3).item==b and bag:Get(1).item==a)
    """)
    assert not list(tmp_path.glob("tools-*"))


def test_custom_chord_short_press_and_no_smart_mount(lua, tmp_path):
    lua.execute('require("config").tool_keys.pickaxe="P"')
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        press("Two","LeftAlt") settle()
        assert(index==1)
        keys.LeftAlt=true sample()
        keys.P=true sample() sample()
        keys.P=false sample()
        keys.LeftAlt=false sample()
        settle()
        assert(index==4 and not timers[300])
        function pc:WasInputKeyJustPressed(key) return key.KeyName=="P" and quick end
        keys.LeftAlt=true sample()
        quick=true sample() sample()
        quick=false keys={} sample()
        settle()
        assert(index==1 and not timers[300])
    """)


@pytest.mark.parametrize("full", [False, True])
def test_switching_weapon_stows_tool_and_restores_the_original_slot(lua, tmp_path, full):
    ready(lua, tmp_path)
    lua.globals().full = full
    lua.execute("""
        choose(7,4)
        local displaced=full and item("Other",666) or nil
        loadout:Get(4).item=displaced
        press("Two","LeftAlt") settle()
        assert(index==4 and loadout:Get(4).item==pick)
        local manual=loadout:Get(0).item
        index=0
        for i=1,20 do sample() end
        settle()
        assert(index==0 and selections==1 and loadout:Get(0).item==manual)
        assert(loadout:Get(7).item==pick and loadout:Get(4).item==displaced)
        assert(exchanges==(full and 2 or 0) and swaps==(full and 1 or 3))
    """)
    assert "swap" not in json.loads(next(tmp_path.glob("tools-*.json")).read_text())


@pytest.mark.parametrize("scroll_before_poll", [False, True])
def test_scrolling_while_mounted_stows_axe_and_restores_displaced_weapon(lua, tmp_path, scroll_before_poll):
    ready(lua, tmp_path)
    lua.globals().scroll_before_poll = scroll_before_poll
    lua.execute("""
        local axe, displaced = item("Axe_Steal",701), item("Other",666)
        loadout:Get(4).item=axe
        choose(8,4)
        loadout:Get(4).item=displaced
        press("Three","LeftAlt") settle()
        assert(index==4 and loadout:Get(4).item==axe and loadout:Get(8).item==displaced)
        press("LeftAlt") timers[300]() timers[350]()
        assert(riding and active==5)
        local rider = pc.Pawn
        function pc:GetDefaultPlayerCharacter() return rider end
        function pc:IsRiding() return riding end
        pc.Pawn=obj({})
        hooks["/Script/Engine.PlayerController:ClientRestart"]()
        if scroll_before_poll then index=0 end
        timers[900]()
        index=0
        for i=1,20 do sample() end
        settle()
        assert(riding and index==0 and selections==1)
        assert(loadout:Get(4).item==displaced and loadout:Get(8).item==axe)
    """)
    assert "swap" not in json.loads(next(tmp_path.glob("tools-*.json")).read_text())


def test_mount_restart_waits_for_selector_and_confirmed_rider_hand(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        press("Two","LeftAlt") settle()
        press("LeftAlt") timers[300]() timers[350]()
        assert(riding)
        hooks["/Script/Engine.PlayerController:ClientRestart"]()
        local get_selector = pc.GetLoadoutSelectorComponent
        pc.GetLoadoutSelectorComponent=nil
        timers[900]()
        pc.GetLoadoutSelectorComponent=get_selector
        index=0
        local shooter=pc.Pawn.ShooterComponent
        local get_weapon=shooter.GetHasWeapon
        function shooter:GetHasWeapon() return nil end
        timers[900]()
        for i=1,20 do sample() end
        assert(loadout:Get(4).item==pick and swaps==2)
        shooter.GetHasWeapon=get_weapon
        for i=1,20 do sample() end
        settle()
        assert(riding and index==0 and swaps==3 and loadout:Get(7).item==pick)
    """)


def test_auto_stow_resumes_a_confirmed_loan_after_client_restart(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        press("Two","LeftAlt") settle()
        reload()
        hooks["/Script/Engine.PlayerController:ClientRestart"]()
        timers[900]()
        assert(index==4 and loadout:Get(4).item==pick)
        index=3
        for i=1,20 do sample() end
        settle()
        assert(index==3 and selections==1 and loadout:Get(4):IsEmpty() and loadout:Get(7).item==pick)
    """)


def test_auto_stow_waits_for_a_safe_hand_and_allows_scrolling_during_readback(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        press("Two","LeftAlt") settle()
        local shooter=pc.Pawn.ShooterComponent
        local get=shooter.GetHasWeapon
        local held=obj({GetItemId=function() return pick end})
        function shooter:GetHasWeapon() return held end
        index=2
        for i=1,20 do sample() end
        assert(swaps==2 and loadout:Get(4).item==pick)
        shooter.GetHasWeapon=get
        grappling=true
        for i=1,20 do sample() end
        grappling=false pc.bShowMouseCursor=true
        for i=1,20 do sample() end
        assert(swaps==2)
        pc.bShowMouseCursor=false
        for i=1,20 do sample() end
        assert(swaps==3)
        index=0
        settle()
        for i=1,20 do sample() end
        assert(index==0 and selections==1 and swaps==3)
    """)
    assert "swap" not in json.loads(next(tmp_path.glob("tools-*.json")).read_text())


def test_auto_stow_does_not_repeat_an_unconfirmed_swap(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",666)
        press("Two","LeftAlt") settle()
        local requests=0
        function net:RequestSwap_ToServer() requests=requests+1 end
        index=2
        for i=1,40 do sample() settle() end
        assert(requests==1 and index==2 and selections==1)
        assert(loadout:Get(4).item==pick)
    """)
    assert json.loads(next(tmp_path.glob("tools-*.json")).read_text())["swap"]["index"] == 4


def test_auto_stow_catches_an_immediate_switch_after_selection(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        press("Two","LeftAlt")
        assert(step() and index==4)
        index=3
        settle()
        for i=1,20 do sample() end
        settle()
        assert(index==3 and selections==1 and loadout:Get(7).item==pick and loadout:Get(4):IsEmpty())
    """)


def test_quick_stow_after_reload_preserves_manual_choice(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        press("Two","LeftAlt") settle()
        assert(index==4)
        reload()
        index=0
        press("Two","LeftAlt") settle()
        assert(index==0 and loadout:Get(7).item==pick and loadout:Get(4):IsEmpty())
    """)


def test_late_move_or_missing_actor_never_repeats_request(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local move=net.RequestMove_ToServer
        local requests=0
        function net:RequestMove_ToServer(...)
            requests=requests+1
            local args={...}
            finish=function() move(self,table.unpack(args)) end
        end
        elapsed=0
        press("Two","LeftAlt")
        step() step()
        assert(elapsed==100 and selections==0 and requests==1)
        finish()
        net.RequestMove_ToServer=move
        local shooter=pc.Pawn.ShooterComponent
        local get=shooter.GetHasWeapon
        function shooter:GetHasWeapon() if index~=4 then return get(self) end end
        step()
        assert(elapsed==250 and index==4)
        settle()
        assert(selections==2 and index==1 and loadout:Get(7).item==pick and swaps==3)
    """)


def test_full_grid_only_inactive_slot_and_reload(lua, tmp_path):
    ready(lua, tmp_path, 6)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",21)
        index=5
        local old=loadout:Get(4).item
        press("Two","LeftAlt") settle()
        assert(index==4 and exchanges==1)
        reload()
        press("Two","LeftAlt") settle()
        assert(index==5 and loadout:Get(4).item==old and exchanges==2)
    """)


@pytest.mark.parametrize("change", [
    "loadout:Get(7).item=item('Other',667)",
    "loadout:Get(4).item=item('Pickaxe_Steal',668)",
    "loadout:Get(7).item=nil",
    "loadout:Get(7).IsEmpty=function() error('unreadable') end",
    "loadout.ItemSlotArray[10]=nil",
    "unlocked=4",
    "loadout:Get(2).item=pick",
])
def test_changed_pair_blocks_selection_return_and_removal(lua, tmp_path, change):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",666)
        press("Two","LeftAlt") settle()
        assert(exchanges==1 and index==4)
    """)
    lua.execute(change)
    lua.execute("""
        press("Two","LeftAlt") settle()
        evacuate() settle()
        assert(exchanges==1 and index==4 and swaps==1 and loadout:Num()>6)
    """)
    assert json.loads(next(tmp_path.glob("tools-*.json")).read_text())["swap"]["home"] == 7


@pytest.mark.parametrize("change", [
    "riding=true", "grappling=true", "fishing=true", "aiming=true",
    "pc.isOpenConstructionMenu=true", "pc.bShowMouseCursor=true", "pc.Pawn.IsDead=function() return true end",
    "selector.GetNowSelectedItemSlot=function() return nil end",
    "pc.Pawn.ShooterComponent.GetHasWeapon=function() return nil end",
    "signature={'RequestID','Froms','To'}",
    "os.rename=function() return nil end",
    "loadout:Get(4).IsEmpty=function() return nil end",
    "loadout:Get(7).item=item('Pickaxe_Steal',123)",
    ("local find=FindAllOf; function FindAllOf(n) if n=='EditableTextBox' then "
     "return {obj({HasKeyboardFocus=function() return true end})} end return find(n) end"),
])
def test_unsafe_start_never_moves(lua, tmp_path, change):
    ready(lua, tmp_path)
    lua.execute("choose(7,4)")
    lua.execute(change)
    lua.execute('press("Two","LeftAlt") settle() assert(swaps==1 and selections==0)')


@pytest.mark.parametrize("change", ["index=0", "riding=true", "reload()", "pc.Pawn=obj({})", "unlocked=6"])
def test_interrupted_borrow_never_overrides_selection(lua, tmp_path, change):
    ready(lua, tmp_path)
    lua.execute('choose(7,4) press("Two","LeftAlt")')
    lua.execute(change)
    lua.execute('settle() assert(swaps==2 and selections==0 and loadout:Get(4).item==pick)')


def test_legacy_marker_can_only_restore_original_pair_then_remove(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    marker = tmp_path / ("pickaxe-" + "a" * 32 + "-0-0-0-1.json")
    data = {"container": "40-1-2-3", "origin": 4, "pick": "10-1-2-3/22-1-2-3"}
    marker.write_text(json.dumps(data))
    swap = marker.with_suffix(".json.swap")
    swap.write_text(json.dumps(dict(data, previous="10-1-2-3/101-1-2-3", displaced="10-1-2-3/666-1-2-3")))
    lua.execute("""
        local extra=slot(6)
        extra.ContainerId=loadout:GetId()
        extra.item=item("Other",666)
        loadout.ItemSlotArray[7]=extra
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path:find("RequestSwap_ToServer") then
                return obj({ForEachProperty=function(_,callback)
                    for _,name in ipairs({"RequestID","SlotA","SlotB"}) do
                        callback({GetFName=function() return name end})
                    end
                end})
            end
            return lookup(path)
        end
        function net:RequestSwap_ToServer(_,a,b)
            local x,y=endpoint(a),endpoint(b)
            x.item,y.item=y.item,x.item
        end
        local original=extra.item
        index=4
        timers[900]()
        assert(loadout:Num()==7 and index==4)
        evacuate() settle()
        assert(loadout:Get(4).item==pick and index==4 and extra.item==original)
        loadout:Get(3).item=nil
        evacuate() settle()
        assert(loadout:Num()==6 and loadout:Get(3).item==pick and loadout:Get(4).item==original and index==1)
    """)
    assert not marker.exists() and not swap.exists()


def test_repeat_digit_taps_while_holding_alt_never_mount(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        keys.LeftAlt=true sample()
        press("Two") settle()
        assert(index==4)
        press("Two") settle()
        keys={} sample()
        assert(index==1 and not timers[300] and active==-1)
    """)


@pytest.mark.parametrize("full", [False, True])
def test_one_confirmation_stows_and_evacuates_tools_before_recalling_pals(lua, tmp_path, full):
    ready(lua, tmp_path)
    lua.globals().full = full
    lua.execute("""
        choose(7,4)
        local old=full and item("Other",666) or nil
        loadout:Get(4).item=old
        press("Two","LeftAlt") settle()
        active=5
        if full then
            evacuate() settle()
            assert(active==5 and index==4 and exchanges==1 and not timers[400])
            backpack()
        end
        box:Get(1).pal=pal(99,"Garm")
        evacuate() settle()
        assert(active==5 and index==4 and loadout:Num()==10 and not timers[400])
        box:Get(1).pal=nil
        evacuate()
        assert(active==5 and not timers[400])
        settle()
        assert(index==1 and loadout:Num()==6 and active==-1)
        if full then assert(loadout:Get(4).item==old and bag:Get(0).item==pick)
        else assert(loadout:Get(4).item==pick) end
        timers[400]()
        assert(party:Num()==5 and box:Get(0).pal==wolf)
    """)
    assert not list(tmp_path.glob("tools-*"))
    assert json.loads((tmp_path / "state_store.json").read_text())["a"*32]["0-0-0-1"]["evacuated"]


def test_corrupt_mirror_is_preserved(lua, tmp_path):
    ready(lua, tmp_path)
    path = next(tmp_path.glob("tools-*.json"))
    path.write_text("invalid")
    lua.execute("evacuate() timers[900]() assert(loadout:Num()==10 and swaps==0)")
    assert path.read_text() == "invalid"


@pytest.mark.parametrize("damage", [
    {"last_swap": {"home": 10}},
    {"legacy": True},
    {"edit": {"home": 7, "other": 8}},
    {"slots": {"9": ""}},
    {"swap": False},
])
def test_inconsistent_tool_record_blocks_removal_and_is_preserved(lua, tmp_path, damage):
    ready(lua, tmp_path)
    path = next(tmp_path.glob("tools-*.json"))
    data = json.dumps({**json.loads(path.read_text()), **damage})
    path.write_text(data)
    lua.execute("evacuate() settle() assert(loadout:Num()==10 and swaps==0)")
    assert path.read_text() == data
    store = lua.eval('require("SmartUtilities.tool_store")')
    record, journal, err = store.load(tmp_path.as_posix(), lua.table(world="a" * 32, player="0-0-0-1"))
    assert not record and not journal and err


@pytest.mark.parametrize("change", [
    "swap_signature={'RequestID','SlotA','PermissionA','SlotB','PermissionB'}",
    """local lookup=StaticFindObject
       function StaticFindObject(path)
           if path:find("RequestSwap_ToServer") then loadout:Get(4).item=item("Other",667) end
           return lookup(path)
       end""",
    """local lookup=StaticFindObject
       function StaticFindObject(path)
           if path=="/Script/Pal.Default__PalUtility" then
               return obj({GetItemContainerManager=function()
                   return obj({TryGetSlot=function() return false end})
               end})
           end
           return lookup(path)
       end""",
])
def test_native_signature_and_endpoint_checks_precede_swap(lua, tmp_path, change):
    ready(lua, tmp_path)
    lua.execute('choose(7,4) loadout:Get(4).item=item("Other",666)')
    lua.execute(change)
    lua.execute('press("Two","LeftAlt") settle() assert(exchanges==0 and selections==0)')


def test_item_manager_read_failure_cancels_the_move(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then
                return obj({GetItemContainerManager=function()
                    return obj({TryGetSlot=function() error("unavailable") end})
                end})
            end
            return lookup(path)
        end
        choose(7,4)
        assert(swaps==0 and loadout:Get(4).item==pick and loadout:Get(7):IsEmpty())
    """)


def borrow_pickaxe_on_full_grid(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        for i,name in ipairs({"GrapplingGun4","Pickaxe_Steal","Axe_Steal","FishingRod_03_1"}) do
            bag:Get(i-1).item=item(name,800+i)
            choose(5+i,-i)
        end
        loadout:Get(4).item=item("Other",666)
        index=4
        previous=loadout:Get(4).item
        displaced=loadout:Get(3).item
        borrowed=loadout:Get(7).item
        press("Two","LeftAlt") settle()
        assert(index==3 and exchanges==1 and swaps==4 and loadout:Get(3).item==borrowed)
        active=5
    """)


@pytest.mark.parametrize("stale_until", [250, 750, 2000])
def test_full_grid_evacuation_waits_for_stable_hand_before_swap(lua, tmp_path, stale_until):
    borrow_pickaxe_on_full_grid(lua, tmp_path)
    lua.globals().stale_until = stale_until
    lua.execute("""
        local shooter=pc.Pawn.ShooterComponent
        local get=shooter.GetHasWeapon
        local stale=obj({GetItemId=function() return borrowed end})
        elapsed=0
        function shooter:GetHasWeapon()
            if elapsed<=stale_until then return stale end
            return get(self)
        end
        evacuate()
        while elapsed<=stale_until do
            assert(step(), "hand confirmation stopped at "..elapsed.." ms")
            assert(exchanges==1 and swaps==4 and not timers[400])
        end
        assert(index==4 and selections==2 and exchanges==1 and not timers[400])
        settle()
        assert(exchanges==2 and selections==2 and loadout:Get(3).item==displaced)
        assert(loadout:Num()==6 and swaps==8 and bag:Get(1).item==borrowed)
        timers[400]()
        assert(party:Num()==5)
    """)


@pytest.mark.parametrize("change", ["stuck", "selection", "displaced", "menu"])
def test_late_hand_evacuation_aborts_without_retrying_or_moving_items(lua, tmp_path, change):
    borrow_pickaxe_on_full_grid(lua, tmp_path)
    lua.globals().change = change
    lua.execute("""
        local shooter=pc.Pawn.ShooterComponent
        local get=shooter.GetHasWeapon
        local stale=obj({GetItemId=function() return borrowed end})
        function shooter:GetHasWeapon() return stale end
        elapsed=0
        evacuate()
        while elapsed<750 do assert(step()) end
        assert(index==4 and exchanges==1 and swaps==4)
        if change=="selection" then index=2 end
        if change=="displaced" then loadout:Get(7).item=item("Other",777) end
        if change=="menu" then pc.bShowMouseCursor=true end
        if change~="stuck" then shooter.GetHasWeapon=get end
        settle()
        if change=="stuck" then assert(elapsed>750 and elapsed<=3500)
        else assert(elapsed==1000) end
        assert(selections==2 and exchanges==1 and swaps==4 and not timers[400])
        assert(active==5 and party:Num()==9 and loadout:Num()==10 and loadout:Get(3).item==borrowed)
    """)
    record = json.loads(next(tmp_path.glob("tools-*.json")).read_text())
    assert record["swap"]["index"] == 3 and "edit" not in record


def test_full_grid_evacuation_rechecks_displaced_item_while_waiting(lua, tmp_path):
    borrow_pickaxe_on_full_grid(lua, tmp_path)
    lua.execute("""
        evacuate()
        assert(step() and index==4 and exchanges==1)
        local replacement=item("Other",777)
        loadout:Get(7).item=replacement
        settle()
        assert(exchanges==1 and selections==2 and swaps==4 and not timers[400])
        assert(loadout:Get(7).item==replacement and loadout:Get(3).item==borrowed and active==5)
    """)
    assert "swap" in json.loads(next(tmp_path.glob("tools-*.json")).read_text())


@pytest.mark.parametrize("failure", ["selection", "transfer"])
def test_full_grid_evacuation_stops_at_unconfirmed_stow(lua, tmp_path, failure):
    borrow_pickaxe_on_full_grid(lua, tmp_path)
    lua.globals().failure = failure
    lua.execute("""
        local logs={}
        print=function(s) logs[#logs+1]=s end
        requests=0
        if failure=="selection" then
            function selector:SetWeaponLoadoutIndex(i) assert(i==4) requests=requests+1 end
        else
            function net:RequestSwap_ToServer() requests=requests+1 end
        end
        evacuate() settle()
        assert(requests==1 and exchanges==1 and swaps==4 and not timers[400])
        assert(active==5 and party:Num()==9 and loadout:Num()==10 and loadout:Get(4).item==previous)
        assert(loadout:Get(3).item==borrowed and loadout:Get(7).item==displaced)
        output=table.concat(logs)
    """)
    journal = next(tmp_path.glob("tools-*.json"))
    record = json.loads(journal.read_text())
    assert record["swap"]["index"] == 3 and "edit" not in record
    assert f"Unconfirmed {failure}" in lua.globals().output
    lua.execute("""
        index=2
        for i=1,40 do sample() settle() end
        assert(requests==1 and swaps==4 and active==5 and not timers[400])
        if failure=="selection" then
            assert(exchanges==2 and loadout:Get(3).item==displaced and loadout:Get(7).item==borrowed)
        else
            assert(exchanges==1 and loadout:Get(3).item==borrowed and loadout:Get(7).item==displaced)
        end
    """)
    assert ("swap" in json.loads(journal.read_text())) == (failure == "transfer")


def test_failed_return_keeps_journal_for_manual_retry(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local old=item("Other",666)
        loadout:Get(4).item=old
        press("Two","LeftAlt") settle()
        local swap=net.RequestSwap_ToServer
        local count=0
        function net:RequestSwap_ToServer() count=count+1 end
        press("Two","LeftAlt") settle()
        assert(index==1 and count==1 and loadout:Get(7).item==old)
        net.RequestSwap_ToServer=swap
        press("Two","LeftAlt") settle()
        assert(index==1 and exchanges==2 and loadout:Get(4).item==old and loadout:Get(7).item==pick)
    """)


def test_older_native_save_mid_swap_recovers_exact_displaced_item(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local old=item("Other",666)
        loadout:Get(4).item=old
        press("Two","LeftAlt") settle()
        local a,b=loadout:Get(4).item,loadout:Get(7).item
        press("Two","LeftAlt") settle()
        assert(index==1 and exchanges==2)
        reload()
        loadout:Get(4).item,loadout:Get(7).item=a,b
        index=4
        press("Two","LeftAlt") settle()
        assert(index==1 and loadout:Get(4).item==old and loadout:Get(7).item==pick)
    """)


@pytest.mark.parametrize("debug", [False, True])
def test_diagnostic_toast_requires_debug_and_preserves_native_bindings(lua, tmp_path, debug):
    lua.globals().debug_enabled = debug
    lua.execute('require("config").debug = debug_enabled')
    ready(lua, tmp_path)
    lua.execute("""
        local find=FindFirstOf
        local mapping={MainKey={KeyName="LeftAlt"},SecondaryKey={KeyName="Three"}}
        local settings={MouseAndKeyboardActionMappings={ForEach=function(_,fn) fn("DirectAttackOrder",mapping) end}}
        function FindFirstOf(name)
            if name=="PalOptionSubsystem" then return obj({GetKeyConfigSettings=function() return settings end}) end
            return find(name)
        end
        require("SLib.hud_toast").show=function(message) toast=message end
        report()
        if debug_enabled then
            assert(toast:find("Loadout") and not toast:find("Keys shared") and not toast:find("DirectAttackOrder"))
        else
            assert(toast==nil,toast)
        end
        assert(mapping.MainKey.KeyName=="LeftAlt" and mapping.SecondaryKey.KeyName=="Three")
        assert(swaps==0 and selections==0)
    """)


@pytest.mark.parametrize(("home", "name"), [
    (6, "GrapplingGun4_Blueprint"), (7, "Pickaxe_Test"), (8, "Pickaxe_Steal"),
    (8, "Axe_Recipe"), (9, "FishingRod_02_1_Schematic"),
])
def test_role_rejects_wrong_family_or_nonplayable_item(lua, tmp_path, home, name):
    ready(lua, tmp_path)
    lua.globals().bad_name, lua.globals().home = name, home
    lua.execute("loadout:Get(4).item=item(bad_name,228) choose(home,4) assert(swaps==0)")


def test_physical_alt_digit_stops_smart_mount_when_unreal_misses_digit(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        keys.LeftAlt=true sample()
        bindings["50:1"]()
        keys={} sample()
        settle()
        if timers[300] then timers[300]() end
        assert(active==-1 and index==4 and not riding, "mount="..active.." selected="..index)
    """)


def test_alt_bind_is_shared_with_poll_and_ignores_altgr_and_menus(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        local alt_two=assert(bindings["50:1"])
        keys={RightAlt=true,LeftControl=true} alt_two() sample()
        keys={LeftAlt=true,LeftControl=true} sample() alt_two()
        keys={} sample()
        pc.bShowMouseCursor=true
        keys.LeftAlt=true sample() alt_two()
        keys={} sample()
        pc.bShowMouseCursor=false
        assert(index==1 and swaps==1 and not timers[300])
        keys={LeftAlt=true,Two=true} sample() settle()
        alt_two() sample() settle()
        assert(index==4 and swaps==2)
        keys={} sample()
        assert(not timers[300])
    """)


def test_deferred_physical_callback_cancels_pending_smart_release(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        keys.LeftAlt=true sample()
        local function immediate(fn) fn() end
        function ExecuteInGameThread(fn) queued=fn end
        bindings["50:1"]()
        ExecuteInGameThread=immediate
        keys={} sample()
        queued()
        settle()
        if timers[300] then timers[300]() end
        assert(active==-1 and index==4)
    """)


@pytest.mark.parametrize("key", [49, 50, 51, 52])
def test_unreal_missing_digit_empty_tool_never_summons(lua, tmp_path, key):
    ready(lua, tmp_path)
    lua.globals().physical = key
    lua.execute("""
        press("LeftAlt")
        keys.LeftAlt=true sample()
        bindings[physical..":1"]()
        keys={} sample()
        timers[300]()
        assert(active==-1 and not riding and swaps==0)
    """)


def interrupted_rod_return(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        index=0
        loadout:Get(3).item=nil
        loadout:Get(4).item=nil
        for i,name in ipairs({"GrapplingGun4","Pickaxe_Steal","Axe_Steal","FishingRod_02_1"}) do
            bag:Get(i-1).item=item(name,600+i)
            choose(5+i,-i)
        end
        rod=loadout:Get(9).item
        press("Four","LeftAlt") settle()
        press("Four","LeftAlt")
        assert(step() and index==0 and loadout:Get(9).item==rod and loadout:Get(3):IsEmpty())
        pc.bShowMouseCursor=true
        settle()
        replacement=item("Other",701)
        loadout:Get(3).item=replacement
        moves,selects=swaps,selections
    """)
    journal = next(tmp_path.glob("tools-*.json"))
    assert json.loads(journal.read_text())["swap"]["home"] == 9
    return journal


@pytest.mark.parametrize("home", [6, 7, 8, 9])
def test_reused_slot_after_interrupted_return_allows_one_removal(lua, tmp_path, home):
    journal = interrupted_rod_return(lua, tmp_path)
    lua.globals().home = home
    lua.execute("""
        local tool=loadout:Get(home).item
        choose(home,nil)
        assert(loadout:Get(3).item==replacement)
        assert(tool and bag:Get(0).item==tool and loadout:Get(home):IsEmpty(), "removal blocked")
        assert(swaps==moves+1 and selections==selects and exchanges==0)
    """)
    record = json.loads(journal.read_text())
    assert "swap" not in record and "edit" not in record
    assert set(record["slots"]) == {"6", "7", "8", "9"} - {str(home)}


def test_reused_slot_after_reload_report_then_borrow(lua, tmp_path):
    journal = interrupted_rod_return(lua, tmp_path)
    before = journal.read_bytes()
    lua.execute("""
        pc.bShowMouseCursor=false
        reload()
        report()
        assert(swaps==moves and selections==selects)
    """)
    assert journal.read_bytes() == before
    lua.execute("""
        local grapple=loadout:Get(6).item
        press("One","LeftAlt") settle()
        assert(index==4 and loadout:Get(4).item==grapple and loadout:Get(6):IsEmpty())
        assert(loadout:Get(3).item==replacement and loadout:Get(9).item==rod)
        assert(swaps==moves+1 and selections==selects+1 and exchanges==0)
    """)
    record = json.loads(journal.read_text())
    assert record["last_swap"] == json.loads(before)["swap"]
    assert record["swap"]["home"] == 6


@pytest.mark.parametrize("change", [
    "loadout:Get(9).item=item('FishingRod_02_1',705)",
    "rod.StaticId='Axe_Steal'",
    "loadout:Get(8).item=item('Axe_Steal',706)",
    "loadout:Get(8).item.StaticId='Pickaxe_Steal'",
    "unlocked=3",
    "os.rename=function() return nil end",
    "pc.Pawn.ShooterComponent.GetHasWeapon=function() return obj({GetItemId=function() return rod end}) end",
])
def test_unverified_reused_slot_keeps_pending_return(lua, tmp_path, change):
    journal = interrupted_rod_return(lua, tmp_path)
    before = journal.read_bytes()
    lua.execute(change)
    lua.execute("""
        choose(6,nil)
        assert(swaps==moves and selections==selects and exchanges==0)
        assert(loadout:Get(3).item==replacement and bag:Get(0):IsEmpty())
    """)
    assert journal.read_bytes() == before


@pytest.mark.parametrize("change", [
    "bag:Get(0).item=rod",
    "loadout:Get(3).IsEmpty=function() error('unreadable') end",
    "bag=nil",
])
def test_reused_slot_shortcut_requires_verified_inventory(lua, tmp_path, change):
    journal = interrupted_rod_return(lua, tmp_path)
    before = journal.read_bytes()
    lua.execute(change)
    lua.execute("""
        pc.bShowMouseCursor=false
        press("One","LeftAlt") settle()
        assert(swaps==moves and selections==selects and exchanges==0)
    """)
    assert journal.read_bytes() == before


def test_reused_slot_cannot_hide_missing_displaced_item(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        choose(7,4)
        loadout:Get(4).item=item("Other",710)
        press("Two","LeftAlt") settle()
        press("Two","LeftAlt")
        assert(step() and exchanges==2 and loadout:Get(7).item==pick)
        pc.bShowMouseCursor=true
        settle()
        loadout:Get(4).item=item("Other",711)
    """)
    journal = next(tmp_path.glob("tools-*.json"))
    before = journal.read_bytes()
    assert json.loads(before)["swap"]["displaced"]
    lua.execute("choose(7,nil) assert(swaps==1 and exchanges==2 and loadout:Get(7).item==pick)")
    assert journal.read_bytes() == before


def borrow_into_empty_third_slot(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        index=0
        grapple=item("GrapplingGun4",441)
        loadout:Get(2).item=grapple
        loadout:Get(3).item=nil
        choose(6,2)
        choose(7,4)
        press("One","LeftAlt") settle()
        press("One","LeftAlt") settle()
        press("Two","LeftAlt") settle()
        assert(index==2 and loadout:Get(2).item==pick and loadout:Get(7):IsEmpty())
        moves,selects=swaps,selections
    """)
    return next(tmp_path.glob("tools-*.json"))


@pytest.mark.parametrize("operation", ["remove_grapple", "reassign_pickaxe"])
def test_manual_bag_return_unblocks_next_edit(lua, tmp_path, operation):
    journal = borrow_into_empty_third_slot(lua, tmp_path)
    lua.execute("loadout:Get(2).item=nil bag:Get(1).item=pick")
    if operation == "remove_grapple":
        lua.execute("""
            choose(6,nil)
            assert(bag:Get(0).item==grapple and loadout:Get(6):IsEmpty(), "grapple still blocked")
            assert(bag:Get(1).item==pick and loadout:Get(7):IsEmpty())
        """)
        assert not json.loads(journal.read_text())["slots"]
    else:
        lua.execute("""
            index=0 reload()
            choose(7,-2)
            assert(loadout:Get(7).item==pick and bag:Get(1):IsEmpty(), "pickaxe still blocked")
            assert(loadout:Get(6).item==grapple)
        """)
        assert set(json.loads(journal.read_text())["slots"]) == {"6", "7"}
    lua.execute("assert(loadout:Get(2):IsEmpty() and swaps==moves+1 and selections==selects and exchanges==0)")
    assert "swap" not in json.loads(journal.read_text())


def test_redrop_same_borrowed_tool_from_bag(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        choose(7,4)
        press("Two","LeftAlt") settle()
        bag:Get(0).item,loadout:Get(4).item=loadout:Get(4).item,nil
        choose(7,-1)
        assert(loadout:Get(7).item==pick and bag:Get(0):IsEmpty(), "redrop rejected")
    """)


def test_manual_bag_return_report_is_read_only_then_shortcut_recovers(lua, tmp_path):
    lua.execute('require("config").debug=true')
    journal = borrow_into_empty_third_slot(lua, tmp_path)
    before = journal.read_bytes()
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
        index=0
        loadout:Get(2).item=nil
        bag:Get(1).item=pick
        report()
        assert(toast:find("bag slot 2") and swaps==moves and selections==selects)
    """)
    assert journal.read_bytes() == before
    lua.execute("""
        press("One","LeftAlt") settle()
        assert(index==2 and loadout:Get(2).item==grapple and bag:Get(1).item==pick)
        assert(swaps==moves+1 and selections==selects+1)
    """)
    record = json.loads(journal.read_text())
    assert record["swap"]["home"] == 6 and set(record["slots"]) == {"6"}


@pytest.mark.parametrize("change", [
    "bag:Get(1).item=item('Pickaxe_Steal',991)",
    "bag:Get(1).item.StaticId='Axe_Steal'",
    "loadout:Get(2).item=item('Other',992)",
    "loadout:Get(7).item=item('Pickaxe_Steal',993)",
    "loadout:Get(6).item=item('GrapplingGun4',994)",
    "unlocked=2",
    "os.rename=function() return nil end",
])
def test_unverified_manual_return_keeps_entire_journal(lua, tmp_path, change):
    journal = borrow_into_empty_third_slot(lua, tmp_path)
    before = journal.read_bytes()
    lua.execute("index=0 loadout:Get(2).item=nil bag:Get(1).item=pick")
    lua.execute(change)
    lua.execute("""
        choose(6,nil)
        press("One","LeftAlt") settle()
        assert(swaps==moves and selections==selects and exchanges==0)
    """)
    assert journal.read_bytes() == before


def test_manual_return_cannot_abandon_displaced_item(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        choose(7,4)
        displaced=item("Other",995)
        loadout:Get(4).item=displaced
        press("Two","LeftAlt") settle()
        index=1
        loadout:Get(4).item=nil
        bag:Get(0).item=pick
        choose(7,-1)
        evacuate() settle()
        assert(loadout:Num()==10 and bag:Get(0).item==pick and loadout:Get(7).item==displaced)
        assert(swaps==1 and exchanges==1)
    """)
    assert json.loads(next(tmp_path.glob("tools-*.json")).read_text())["swap"]["displaced"]


def test_full_grid_other_assignment_preserves_both_endpoints_and_previous_tool(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        local old,previous=item("Other",1001),item("FishingRod_2",1002)
        loadout:Get(1).item=previous
        choose(7,4)
        loadout:Get(4).item=old
        press("Two","LeftAlt") settle()
        assert(index==4 and loadout:Get(7).item==old)
        choose(9,1)
        choose(7,nil)
        assert(loadout:Get(1).item==previous and loadout:Get(7).item==old and swaps==1)
        local axe=item("Axe_Steal",1003)
        bag:Get(1).item=axe
        choose(8,-2)
        assert(loadout:Get(8).item==axe and bag:Get(1):IsEmpty())
        reload()
        press("Two","LeftAlt") settle()
        assert(index==1 and loadout:Get(1).item==previous and loadout:Get(4).item==old)
        assert(loadout:Get(7).item==pick and exchanges==2 and swaps==2)
    """)


def test_interrupted_unrelated_edit_and_native_return_reconcile_together(lua, tmp_path):
    journal = borrow_into_empty_third_slot(lua, tmp_path)
    lua.execute("""
        local save=require("SmartUtilities.tool_store").save
        require("SmartUtilities.tool_store").save=function(path,rec)
            if rec.edit then return save(path,rec) end
            return false
        end
        choose(6,nil)
        require("SmartUtilities.tool_store").save=save
        assert(bag:Get(0).item==grapple)
    """)
    assert json.loads(journal.read_text())["edit"]["home"] == 6
    lua.execute("""
        loadout:Get(2).item=nil
        bag:Get(1).item=pick
        index=0 reload()
        choose(7,-2)
        assert(loadout:Get(7).item==pick and bag:Get(0).item==grapple)
        assert(swaps==moves+2 and selections==selects)
    """)
    record = json.loads(journal.read_text())
    assert "edit" not in record and "swap" not in record and set(record["slots"]) == {"7"}


def test_f6_only_guides_manual_recovery_when_original_is_missing(lua, tmp_path):
    lua.execute('require("config").debug=true')
    journal = borrow_into_empty_third_slot(lua, tmp_path)
    before = journal.read_bytes()
    lua.execute("""
        local t=require("SmartUtilities.i18n").t
        require("SLib.hud_toast").show=function(message) toast=message end
        loadout:Get(2).item=nil
        index=0 reload()
        bag:Get(1).item=item("Pickaxe_Steal",1021)
        report()
        assert(toast:find("loadout slot 3") and t("fr","tool_missing",3):find("case d’arme 3"))
        bag:Get(1).item=pick
        loadout:Get(6).item=item("GrapplingGun4",1022)
        toast=nil
        report()
        assert(toast:find("Loadout") and not toast:find("bag slot 2")
            and not toast:find("loadout slot 3"), "unrelated mismatch")
        loadout:Get(6).item=grapple
        report()
        assert(toast:find("bag slot 2") and t("fr","tool_bag_return",2):find("sac, case 2"))
        assert(swaps==moves and selections==selects)
    """)
    assert journal.read_bytes() == before


def test_alt_four_protects_rod_before_native_orders_and_releases_plain_four(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        local rod=item("FishingRod_02_1",400)
        loadout:Get(4).item=rod
        choose(9,4)
        local muted,changes=false,0
        function pc:SetDisablePartnerInstructionsFlag(name,value)
            assert(name=="SmartUtilities" and type(value)=="boolean")
            muted,changes=value,changes+1
        end
        for i=1,2 do
            keys.LeftAlt=true sample() sample()
            assert(muted, "native order wheel gets Four before UE4SS")
            bindings["52:1"]()
            settle()
            assert(muted and changes==2*i-1)
            keys={} sample()
            assert(not muted and changes==2*i, "plain Four still blocked")
            if i==1 then assert(index==4 and loadout:Get(4).item==rod) end
        end
        assert(index==1 and loadout:Get(9).item==rod and swaps==3 and not timers[300])
    """)


def test_live_key_table_refresh_and_reserved_modifiers_do_not_block_plain_orders(lua, tmp_path):
    lua.execute('require("config").debug = true')
    ready(lua, tmp_path)
    lua.execute("""
        local find=FindFirstOf
        local order={MainKey={KeyName="P"},SecondaryKey={KeyName="None"}}
        local settings={MouseAndKeyboardActionMappings={PartnerPalInstructions=order}}
        function FindFirstOf(name)
            if name=="PalOptionSubsystem" then return obj({GetKeyConfigSettings=function() return settings end}) end
            return find(name)
        end
        local calls=0
        function pc:SetDisablePartnerInstructionsFlag(name,value)
            assert(name=="SmartUtilities")
            calls=calls+1
            muted=value
        end
        report()
        keys.LeftAlt=true sample()
        assert(calls==0, "unrelated binding muted")
        keys.Tab=true sample()
        keys={} sample()
        order.SecondaryKey.KeyName="Four"
        require("SLib.hud_toast").show=function(message) toast=message end
        report()
        assert(toast:find("Loadout") and not toast:find("Keys shared"))
        keys={LeftControl=true,RightAlt=true,LeftAlt=true} sample()
        keys={} sample()
        pc.bShowMouseCursor=true keys.LeftAlt=true sample()
        keys={} sample() pc.bShowMouseCursor=false
        assert(calls==0)
        keys.LeftAlt=true sample()
        assert(muted)
        keys.Tab=true sample()
        assert(not muted)
        keys={} sample()
        keys.LeftAlt=true sample()
        assert(muted)
        before_load_map()
        assert(not muted and calls==4)
    """)


def test_alt_four_cannot_open_orders_during_confirmation_or_leave_flag_after_input_loss(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        loadout:Get(4).item=item("FishingRod_02_1",402)
        choose(9,4)
        function pc:SetDisablePartnerInstructionsFlag(name,value) muted=value end
        press("Four","LeftAlt")
        assert(swaps==2 and timers[40] and not muted)
        keys.LeftAlt=true sample()
        assert(muted, "wheel unprotected during transfer")
        bindings["52:1"]()
        settle()
        assert(swaps==2 and index==4)
        pc.IsInputKeyDown=function() return nil end
        sample()
        assert(not muted)
    """)


def test_azerty_order_wheel_does_not_consume_physical_alt_four(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        local rod=item("FishingRod_02_1",404)
        loadout:Get(4).item=rod
        choose(9,4)
        local find=FindFirstOf
        local order={MainKey={KeyName="Apostrophe"},SecondaryKey={KeyName="None"}}
        local attack={MainKey={KeyName="LeftAlt"},SecondaryKey={KeyName="None"}}
        local settings={MouseAndKeyboardActionMappings={PartnerPalInstructions=order,DirectAttackOrder=attack}}
        function FindFirstOf(name)
            if name=="PalOptionSubsystem" then return obj({GetKeyConfigSettings=function() return settings end}) end
            return find(name)
        end
        local guarded=false
        function pc:SetDisablePartnerInstructionsFlag(name,value)
            assert(name=="SmartUtilities")
            guarded=value
        end
        report()
        for i=1,2 do
            keys.LeftAlt=true sample()
            keys.Apostrophe=true
            assert(guarded, "AZERTY order wheel opened before physical Alt+4")
            sample()
            bindings["52:1"]()
            sample()
            keys.Apostrophe=false sample()
            keys.LeftAlt=false sample()
            settle()
            assert(not guarded, "plain Four still blocked")
            if i==1 then assert(index==4 and loadout:Get(4).item==rod) end
        end
        press("Apostrophe")
        assert(order.MainKey.KeyName=="Apostrophe" and not guarded)
        assert(index==1 and loadout:Get(9).item==rod and swaps==3 and selections==2 and not timers[300])
        order.MainKey.KeyName="P"
        report()
        keys.LeftAlt=true sample()
        assert(not guarded, "Pal orders still reserved after remapping the wheel")
    """)


def test_tool_slots_remain_rooted_until_evacuation(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        local extra={loadout:Get(6),loadout:Get(7),loadout:Get(8),loadout:Get(9)}
        collect_slots(extra)
        for _,cell in ipairs(extra) do assert(cell:IsValid()) end
        choose(7,4)
        press("Two","LeftAlt") settle()
        assert(index==4 and loadout:Get(4).item==pick)
        evacuate() settle()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick)
        collect_slots(extra)
        for _,cell in ipairs(extra) do assert(not cell:IsValid()) end
    """)


def test_disabling_automatic_creation_keeps_native_slots_and_allows_evacuation(lua, tmp_path):
    lua.execute('require("config").enable_tool_slots=false')
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        timers[900]()
        assert(loadout:Num()==6 and not bindings["117:2"] and not bindings["116:2"])
        evacuate() timers[400]()
        assert(party:Num()==5 and loadout:Num()==6)
    """)
    assert not list(tmp_path.glob("tools-*"))


def test_unarmed_player_can_evacuate_stored_tools_to_bag(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        choose(7,4)
        index=-1
        function pc.Pawn.ShooterComponent:GetHasWeapon() return nil end
        evacuate() settle()
        assert(loadout:Num()==6 and bag:Get(0).item==pick and selections==0)
        timers[400]()
        assert(party:Num()==5)
    """)


def test_multicutter_is_a_single_tool_with_two_compatible_homes(lua):
    lua.execute("""
        local slots=require("SmartUtilities.tool_slots")
        assert(slots.kind("LaserMiningTool")=="multicutter" and slots.is_tool("laserminingtool"))
        for _,id in ipairs({"LaserMiningTool_2","LaserMiningTool_Test","Recipe_LaserMiningTool",
            "Blueprint_FishingRod_01_2","Axe_Schematic","MetalDetector","FishingRod_Old"}) do
            assert(not slots.is_tool(id),id)
        end
        for _,key in ipairs({"pickaxe","axe","rod","grapple"}) do
            local compatible=key=="pickaxe" or key=="axe"
            assert(slots.accepts(key,"LaserMiningTool")==compatible)
            assert(slots.covers("LaserMiningTool",key)==compatible)
        end
        assert(slots.kind("GrapplingGun5")=="grapple")
        for _,id in ipairs({"01_1","01_2","02_1","02_2","03_1","03_2"}) do
            assert(slots.kind("FishingRod_"..id)=="rod")
        end
    """)


@pytest.mark.parametrize("home,key,other", [(7, "Two", "Three"), (8, "Three", "Two")])
def test_multicutter_shortcuts_preserve_physical_home_across_reloads(lua, tmp_path, home, key, other):
    ready(lua, tmp_path)
    lua.execute("""
        local home,key,other=...
        backpack()
        cutter=item("LaserMiningTool",711)
        bag:Get(0).item=cutter
        choose(home,-1)
        assert(loadout:Get(home).item==cutter)
        reload()
        require("SLib.hud_toast").show=function(message) toast=message end
        press(other,"LeftAlt") settle()
        assert(index==1 and toast==nil,toast)
        press(key,"LeftAlt") settle()
        assert(loadout:Get(index).item==cutter)
        press(key,"LeftAlt") settle()
        assert(index==1 and loadout:Get(home).item==cutter)
        loadout:Get(4).item=nil
        press(key,"LeftAlt") settle()
        assert(loadout:Get(4).item==cutter)
        index=1 bag:Get(1).item=cutter loadout:Get(4).item=nil
        reload()
        choose(home,-2)
        assert(loadout:Get(home).item==cutter and bag:Get(1):IsEmpty())
    """, home, key, other)
    record = json.loads(next(tmp_path.glob("tools-*.json")).read_text())
    assert record["version"] == 1 and set(record["slots"]) == {str(home)} and "swap" not in record


def test_two_multicutters_survive_replacement_reload_and_evacuation(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        backpack()
        local a,b,axe=item("LaserMiningTool",710),item("LaserMiningTool",711),item("Axe_Steal",712)
        choose(7,4)
        loadout:Get(4).item=axe choose(8,4)
        bag:Get(0).item=a bag:Get(1).item=b
        choose(7,-1) choose(8,-2)
        reload()
        assert(loadout:Get(7).item==a and loadout:Get(8).item==b and loadout:Num()==10)
        press("Three","LeftAlt") settle()
        assert(loadout:Get(index).item==b and loadout:Get(7).item==a)
        evacuate() settle()
        assert(loadout:Num()==6 and bag:Get(0).item==pick and bag:Get(1).item==axe)
        assert(bag:Get(2).item==a and bag:Get(3).item==b)
    """)
    assert not list(tmp_path.glob("tools-*"))
