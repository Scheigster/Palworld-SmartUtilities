import pytest

from test_session import setup_host


def start(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute("""
        require("config").pickaxe_poc=true
        Key.F5,Key.F6,Key.NUM_EIGHT=116,117,104
        function LoopInGameThreadWithDelay(ms,fn) sample=fn end
        keys={}
        function pc:IsInputKeyDown(key) return keys[key.KeyName] or false end
        function press(key,modifier)
            if modifier then keys[modifier]=true sample() end
            keys[key]=true sample() sample()
            keys[key]=false sample()
            if modifier then keys[modifier]=false sample() end
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.execute("""
        party:Get(5).pal=wolf
        party:Get(7).pal=pal(12,"JetDragon")
        box:Get(0).pal=nil
    """)


@pytest.mark.parametrize("digit", ["One", "Two", "Three", "Four"])
@pytest.mark.parametrize("alt_first", [False, True])
def test_tool_chord_cancels_both_mounts(lua, tmp_path, digit, alt_first):
    start(lua, tmp_path)
    lua.globals().digit = digit
    lua.globals().first = "LeftAlt" if alt_first else digit
    lua.execute("""
        press("LeftAlt")
        assert(timers[300])
        keys.LeftAlt=true sample()
        keys[digit]=true sample()
        keys[first]=false sample()
        keys={} sample()
        timers[300]()
        assert(active==-1 and not riding)
    """)


def inventory(lua, unlocked=6):
    lua.globals().unlocked = unlocked
    lua.execute("""
        local function guid(n) return {A=n,B=1,C=2,D=3} end
        function item(name,n)
            return {StaticId=name, DynamicId={CreatedWorldId=guid(10),LocalIdInCreatedWorld=guid(n)}}
        end
        local cls=obj({})
        local function slot(i)
            return obj({SlotIndex=i,ContainerId={ID=guid(30)}, GetClass=function() return cls end,
                GetSlotId=function(s) return {SlotIndex=s.SlotIndex, ContainerId=s.ContainerId} end,
                GetItemId=function(s) return s.item end,
                GetStackCount=function(s) return s.item and 1 or 0 end,
                IsEmpty=function(s) return s.item==nil end})
        end
        loadout=container(6)
        loadout.ItemSlotArray=loadout.SlotArray
        function loadout:GetId() return {ID=guid(40)} end
        for i=0,5 do
            local s=slot(i)
            s.ContainerId=loadout:GetId()
            if i<unlocked then s.item=item("Other",100+i) end
            loadout.ItemSlotArray[i+1]=s
        end
        pick=item("Pickaxe_Steal",22)
        loadout:Get(4).item=pick
        local construct=StaticConstructObject
        function StaticConstructObject(c,outer,...)
            if c==cls and outer==loadout then return slot(-1) end
            return construct(c,outer,...)
        end
        local inv=obj({GetUnlockedWeaponSlotNum=function() return unlocked end})
        function inv:TryGetContainerFromInventoryType(kind,out)
            if kind~=3 then return false end
            out.OutContainer=loadout
            return true
        end
        function pc.PlayerState:GetInventoryData() return inv end
        index,swaps,selections=1,0,0
        selector=obj({GetNowSelectedIndex=function() return index end,
            GetNowSelectedItemSlot=function() return loadout:Get(index) end,
            SetWeaponLoadoutIndex=function(_,i) index=i selections=selections+1 end})
        function pc:GetLoadoutSelectorComponent() return selector end
        local actor=obj({GetItemId=function() return pick end, GetLoadoutSelectorIndex=function() return 6 end})
        function selector:GetWeaponList()
            return {ForEach=function(_,fn) fn(1,actor) end}
        end
        local weapon=obj({GetItemId=function() return loadout:Get(index).item end})
        pc.Pawn.ShooterComponent=obj({GetHasWeapon=function() return weapon end})
        net=obj({RequestMove_ToServer=function(_,request,b,froms)
            assert(#froms==1 and froms[1].Num==1)
            local a=froms[1].SlotId
            assert(request.A and a.ContainerId.ID.A==40 and b.ContainerId.ID.A==40)
            local x,y=loadout:Get(a.SlotIndex),loadout:Get(b.SlotIndex)
            assert(x.item==pick and y:IsEmpty())
            x.item,y.item=y.item,x.item
            swaps=swaps+1
        end})
        function pc.Transmitter:GetItem() return net end
        signature={"RequestID","To","Froms"}
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Pal.PalNetworkItemComponent:RequestMove_ToServer" then
                return obj({ForEachProperty=function(_,callback)
                    for _,name in ipairs(signature) do callback({GetFName=function() return name end}) end
                end})
            end
            return lookup(path)
        end
        function prepare() bindings["117:2"]() end
        function remove() bindings["116:2"]() end
        function report() bindings[117]() end
        elapsed=0
        function step()
            local next_ms
            for ms in pairs(timers) do
                if ms<=250 and (not next_ms or ms<next_ms) then next_ms=ms end
            end
            if not next_ms then return false end
            local callback=timers[next_ms]
            timers[next_ms]=nil
            elapsed=elapsed+next_ms
            callback()
            return true
        end
        function settle()
            for i=1,20 do if not step() then return end end
            error("selection never settled")
        end
        function reload()
            before_load_map()
            local copy=container(0)
            copy.ItemSlotArray=loadout.ItemSlotArray
            copy.Get,copy.Num,copy.GetId=loadout.Get,loadout.Num,loadout.GetId
            loadout=copy
            timers[900]()
        end
    """)


def test_prepare_creates_only_one_empty_slot_until_reload(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        report()
        assert(loadout:Num()==6)
        prepare()
        local extra=loadout:Get(6)
        assert(loadout:Num()==7 and extra:IsEmpty() and extra.SlotIndex==6 and extra.ContainerId.ID.A==40)
        prepare()
        assert(loadout:Num()==7 and extra:IsEmpty() and swaps==0 and loadout:Get(4).item==pick)
    """)


def test_native_transfer_then_alt_two_equips_and_returns(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        prepare()
        reload()
        prepare()
        assert(swaps==1 and loadout:Get(4):IsEmpty() and loadout:Get(6).item==pick)
        step()
        press("Two","LeftAlt")
        assert(index==6 and selections==1)
        step()
        press("Two","LeftAlt")
        step()
        assert(index==1 and selections==2 and active==-1 and not timers[300])
    """)


def test_five_unlocked_slots_allow_prepare_with_pickaxe_in_hand(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        local locked=loadout:Get(5)
        index=4
        prepare()
        assert(loadout:Num()==7 and loadout:Get(6):IsEmpty())
        assert(loadout:Get(4).item==pick and index==4 and swaps==0)
        reload()
        prepare()
        assert(swaps==0 and loadout:Get(4).item==pick)
        index=0
        prepare() step()
        assert(loadout:Get(6).item==pick and loadout:Get(4):IsEmpty())
        press("Two","LeftAlt") step()
        assert(index==6)
        press("Two","LeftAlt") step()
        assert(index==0)
        remove() step()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick)
        assert(loadout:Get(5)==locked and locked:IsEmpty() and unlocked==5)
    """)


def test_idle_grapple_can_transfer_select_and_stow_pickaxe(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        index=4
        prepare() reload()
        loadout:Get(3).item=item("GrapplingGun4",33)
        index=3
        pc.Pawn.CharacterMovement=obj({IsGrappling=function() return false end})
        prepare()
        assert(swaps==1 and loadout:Get(6).item==pick and loadout:Get(4):IsEmpty())
        step()
        bindings[104]() step()
        assert(index==6)
        press("Two","LeftAlt") step()
        assert(index==3)
        remove() step()
        assert(loadout:Num()==6 and loadout:Get(4).item==pick and loadout:Get(5):IsEmpty())
    """)


@pytest.mark.parametrize("unlocked", [5, 6])
def test_removal_waits_for_confirmed_return_and_respects_new_occupant(lua, tmp_path, unlocked):
    start(lua, tmp_path)
    inventory(lua, unlocked)
    lua.execute("""
        prepare() reload() prepare() step()
        local other=item("Other",444)
        loadout:Get(4).item=other
        remove()
        assert(swaps==1 and loadout:Get(6).item==pick)
        if unlocked==5 then assert(loadout:Get(5):IsEmpty()) end
        loadout:Get(3).item=nil
        remove()
        assert(swaps==2 and loadout:Num()==7)
        step()
        assert(loadout:Num()==6 and loadout:Get(3).item==pick and loadout:Get(4).item==other)
    """)
    assert not list(tmp_path.glob("pickaxe-*.json"))


@pytest.mark.parametrize(("condition", "hint"), [
    ("riding=true", "Dismount"),
    ("pc.Pawn.CharacterMovement=obj({IsGrappling=function() return true end})", "Wait for grappling"),
    ("pc.Pawn.CharacterMovement=obj({IsGrappling=function() error('unavailable') end})", "Grapple state unknown"),
    ("index=4", "Pickaxe in hand"),
    ("loadout:Get(3).item=item('FishingRod_02_1',33)", "fishing rod"),
    ("selector.GetNowSelectedItemSlot=function() return nil end", "Selection unavailable"),
])
def test_blocked_transfer_explains_actual_cause(lua, tmp_path, condition, hint):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        prepare() reload()
        require("UtilitySlots.hud_toast").show=function(message) toast=message end
        loadout:Get(3).item=item("GrapplingGun4",33)
        index=3
    """)
    lua.execute(condition)
    lua.execute("prepare() assert(swaps==0 and loadout:Get(4).item==pick)")
    assert hint in lua.globals().toast
    assert ("Dismount" in lua.globals().toast) == (condition == "riding=true")


def test_toggle_before_transfer_prompts_for_prepare(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.execute("""
        prepare() reload()
        require("UtilitySlots.hud_toast").show=function(message) toast=message end
        index=4
        bindings[104]()
        assert(swaps==0 and selections==0)
    """)
    assert "Ctrl+F6" in lua.globals().toast


def test_cancel_before_reload_preserves_six_original_slots(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        local original={table.unpack(loadout.ItemSlotArray)}
        prepare()
        remove()
        assert(loadout:Num()==6 and swaps==0)
        for i,s in ipairs(original) do assert(loadout:Get(i-1)==s) end
    """)


@pytest.mark.parametrize("change", [
    'signature={"RequestID","SlotA","PermissionA","SlotB","PermissionB"}',
    'loadout:Get(4).item=item("Pickaxe_Steal",333)',
    'loadout:Get(6).IsEmpty=function() error("unreadable") end',
    'loadout:Get(6).item=item("Other",444)',
    'loadout:Get(2).item=pick',
    'index=4',
    'pc.Pawn.ShooterComponent.GetHasWeapon=function() return obj({GetItemId=function() return pick end}) end',
    'pc.bShowMouseCursor=true',
    'riding=true',
    'loadout:Get(1).item=item("FishingRod_02_1",999)',
])
def test_unsafe_transfer_keeps_original_loadout(lua, tmp_path, change):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("prepare() reload()")
    lua.execute(change)
    lua.execute("""
        local original=loadout:Get(4).item
        prepare()
        assert(swaps==0 and loadout:Num()==7 and loadout:Get(4).item==original)
    """)


@pytest.mark.parametrize("registered", [False, True])
def test_native_manager_resolves_the_same_slot_before_transfer(lua, tmp_path, registered):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.globals().registered = registered
    lua.execute("""
        prepare() reload() index=2
        local lookup=StaticFindObject
        local manager=obj({TryGetSlot=function(_,id,out)
            if id.ContainerId.ID.A~=40 then return false end
            if id.SlotIndex==6 and not registered then return false end
            out.Slot=loadout:Get(id.SlotIndex)
            return true
        end})
        function StaticFindObject(path)
            if path=="/Script/Pal.Default__PalUtility" then
                return obj({GetItemContainerManager=function() return manager end})
            end
            return lookup(path)
        end
        prepare()
        if registered then
            assert(loadout:Get(6).item==pick and swaps==1)
        else
            assert(loadout:Get(4).item==pick and swaps==0)
        end
    """)
    report = (tmp_path / "pickaxe_poc.log").read_text(encoding="utf-8")
    assert f"source=true target={str(registered).lower()}" in report


@pytest.mark.parametrize("change", [
    "reload()",
    "pc.Pawn=obj({})",
    "loadout:Get(6).IsEmpty=function() return nil end",
    "loadout:Get(4).item=item('Pickaxe_Steal',555)",
    "loadout:Get(6).item=item('Other',666)",
    "index=6",
])
def test_unconfirmed_return_never_shrinks(lua, tmp_path, change):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("prepare() reload() prepare() step() remove()")
    lua.execute(change)
    lua.execute("step() assert(loadout:Num()==7)")
    assert list(tmp_path.glob("pickaxe-*.json"))


def test_pal_evacuation_requires_tool_cleanup_first(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        prepare()
        bindings["96:2+1"]()
        if timers[400] then timers[400]() end
        assert(party:Num()==9 and loadout:Num()==7)
        remove()
        assert(loadout:Num()==6)
    """)


def test_report_preserves_rejection_and_wrong_held_item_across_commands(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        prepare() reload()
        local move=net.RequestMove_ToServer
        net.RequestMove_ToServer=function() end
        prepare() step()
        assert(loadout:Get(4).item==pick and loadout:Get(6):IsEmpty())
        net.RequestMove_ToServer=move
        prepare() step()
        pc.Pawn.ShooterComponent.GetHasWeapon=function() return nil end
        bindings[104]() settle()
        assert(index==1 and selections==2 and loadout:Get(6).item==pick)
        report()
    """)
    report = (tmp_path / "pickaxe_poc.log").read_text(encoding="utf-8")
    assert "Transfer rejected" in report
    assert "Selection or held item mismatch" in report
    assert "size=7" in report


def missing_actor(lua, tmp_path, *, listed=False, unlocked=5):
    start(lua, tmp_path)
    inventory(lua, unlocked=unlocked)
    lua.execute("""
        index=2
        loadout:Get(2).item=item("Axe_Steal",30)
        prepare() reload() prepare() step()
        local shooter=pc.Pawn.ShooterComponent
        local held=shooter.GetHasWeapon
        function shooter:GetHasWeapon()
            if index~=6 then return held(self) end
        end
    """)
    if not listed:
        lua.execute("selector.GetWeaponList=nil")


def test_num8_missing_actor_never_leaves_empty_hands(lua, tmp_path):
    missing_actor(lua, tmp_path)
    lua.execute("""
        local shooter=pc.Pawn.ShooterComponent
        bindings[104]() settle()
        assert(shooter:GetHasWeapon(), "slot 7 selected but hand empty")
        assert(index==4 and shooter:GetHasWeapon():GetItemId()==pick and loadout:Get(6):IsEmpty())
        assert(selections==1, "the first toggle should skip the empty hand and axe detour")
        press("Two","LeftAlt") settle()
        assert(index==2 and loadout:Get(6).item==pick and loadout:Get(4):IsEmpty())
        assert(swaps==3 and loadout:Get(5):IsEmpty())
        local before=selections
        bindings[104]() settle()
        assert(index==4 and selections==before+1)
        index=0
        bindings[104]() settle()
        assert(index==0 and loadout:Get(6).item==pick and loadout:Get(4):IsEmpty())
    """)


def full_grid(lua, tmp_path, unlocked=5):
    missing_actor(lua, tmp_path, unlocked=unlocked)
    lua.execute("""
        loadout:Get(4).item=item("Other",666)
        original={}
        for i=0,6 do original[i]=loadout:Get(i).item end
        exchanges=0
        swap_signature={"RequestID","SlotA","SlotB"}
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Pal.PalNetworkItemComponent:RequestSwap_ToServer" then
                return obj({ForEachProperty=function(_,callback)
                    for _,name in ipairs(swap_signature) do callback({GetFName=function() return name end}) end
                end})
            end
            return lookup(path)
        end
        function net:RequestSwap_ToServer(request,a,b)
            assert(request.A and a.ContainerId.ID.A==40 and b.ContainerId.ID.A==40)
            assert(a.SlotIndex~=index and b.SlotIndex~=index)
            local x,y=loadout:Get(a.SlotIndex),loadout:Get(b.SlotIndex)
            assert(x.item==pick and y.item and y.item~=pick)
            x.item,y.item=y.item,x.item
            exchanges=exchanges+1
        end
    """)


@pytest.mark.parametrize("unlocked,selected", [(5, 2), (5, 4), (6, 2), (6, 4)])
def test_full_grid_round_trip_uses_one_inactive_slot(lua, tmp_path, unlocked, selected):
    full_grid(lua, tmp_path, unlocked)
    lua.globals().selected = selected
    lua.execute("""
        index=selected
        elapsed=0
        bindings[104]() settle()
        assert(index~=selected and index<unlocked and exchanges==1 and elapsed<=100)
        assert(pc.Pawn.ShooterComponent:GetHasWeapon():GetItemId()==pick)
        assert(loadout:Get(6).item==original[index] and loadout:Get(selected).item==original[selected])
        if selected~=4 then assert(index==4) end
        press("Two","LeftAlt") settle()
        assert(index==selected and exchanges==2 and swaps==1)
        for i=0,6 do assert(loadout:Get(i).item==original[i]) end
    """)
    assert not list(tmp_path.glob("*.swap"))


@pytest.mark.parametrize("manual", [False, True])
def test_full_grid_recovers_after_restart_and_keeps_manual_selection(lua, tmp_path, manual):
    full_grid(lua, tmp_path)
    lua.execute("bindings[104]() settle() assert(exchanges==1 and index==4)")
    assert list(tmp_path.glob("*.swap"))
    lua.globals().main_path = (tmp_path / "Scripts/main.lua").as_posix()
    lua.globals().manual = manual
    lua.execute("""
        package.loaded["UtilitySlots.pickaxe_poc"]=nil
        dofile(main_path) reload()
        if manual then index=0 end
        remove() settle()
        assert(loadout:Num()==7 and exchanges==1)
        bindings[104]() settle()
        assert(exchanges==2 and index==(manual and 0 or 2))
        for i=0,6 do assert(loadout:Get(i).item==original[i]) end
    """)
    assert not list(tmp_path.glob("*.swap"))


def test_full_grid_rejected_swap_never_selects_or_repeats(lua, tmp_path):
    full_grid(lua, tmp_path)
    lua.execute("""
        require("UtilitySlots.hud_toast").show=function(message) toast=message end
        local swap=net.RequestSwap_ToServer
        local calls=0
        net.RequestSwap_ToServer=function() calls=calls+1 end
        bindings[104]() settle()
        assert(calls==1 and selections==0 and index==2)
        for i=0,6 do assert(loadout:Get(i).item==original[i]) end
        assert(toast:find("Swap unconfirmed"))
        net.RequestSwap_ToServer=swap
        bindings[104]() settle()
        assert(exchanges==1 and index==4)
    """)


def test_full_grid_return_rejection_can_be_retried(lua, tmp_path):
    full_grid(lua, tmp_path)
    lua.execute("""
        bindings[104]() settle()
        local swap=net.RequestSwap_ToServer
        net.RequestSwap_ToServer=function() end
        bindings[104]() settle()
        assert(index==2 and exchanges==1 and loadout:Get(6).item==original[4])
        net.RequestSwap_ToServer=swap
        bindings[104]() settle()
        assert(exchanges==2 and index==2)
        for i=0,6 do assert(loadout:Get(i).item==original[i]) end
    """)


@pytest.mark.parametrize("change", [
    "loadout:Get(6).item=item('Other',667)",
    "loadout:Get(4).item=item('Pickaxe_Steal',668)",
    "loadout:Get(6).item=nil",
    "unlocked=4",
])
def test_full_grid_never_restores_a_different_pair(lua, tmp_path, change):
    full_grid(lua, tmp_path)
    lua.execute("bindings[104]() settle() index=2")
    lua.execute(change)
    lua.execute("bindings[104]() settle() remove() settle() assert(exchanges==1 and swaps==1 and loadout:Num()==7)")
    assert list(tmp_path.glob("*.swap"))


def test_full_grid_lost_seventh_slot_blocks_removal(lua, tmp_path):
    full_grid(lua, tmp_path)
    lua.execute("""
        bindings[104]() settle()
        index=2
        loadout.ItemSlotArray[7]=nil
        remove()
    """)
    assert list(tmp_path.glob("pickaxe-*.json"))


def test_full_grid_requires_both_ids_when_return_looks_complete(lua, tmp_path):
    full_grid(lua, tmp_path)
    lua.execute("""
        bindings[104]() settle()
        local swap=net.RequestSwap_ToServer
        function net:RequestSwap_ToServer(...)
            swap(self,...)
            loadout:Get(4).item=item("Other",667)
        end
        bindings[104]() settle()
        assert(index==2 and exchanges==2 and loadout:Get(6).item==pick)
        bindings[104]() settle()
        assert(exchanges==2 and index==2)
    """)
    assert list(tmp_path.glob("*.swap"))


@pytest.mark.parametrize("change", [
    'swap_signature={"RequestID","SlotA","PermissionA","SlotB","PermissionB"}',
    'os.rename=function() return nil,"cannot persist swap" end',
    '''local lookup=StaticFindObject
       function StaticFindObject(path)
           if path:find("RequestSwap_ToServer") then loadout:Get(4).item=item("Other",667) end
           return lookup(path)
       end''',
])
def test_full_grid_cancels_before_unsafe_request(lua, tmp_path, change):
    full_grid(lua, tmp_path)
    lua.execute(change)
    lua.execute("bindings[104]() settle() assert(exchanges==0 and selections==0 and loadout:Get(6).item==pick)")


def test_ready_pickaxe_and_return_each_confirm_within_100ms(lua, tmp_path):
    missing_actor(lua, tmp_path)
    lua.execute("""
        require("UtilitySlots.hud_toast").show=function(message) toast=message end
        elapsed=0
        bindings[104]() settle()
        assert(index==4 and toast:find("Pickaxe in hand"))
        assert(elapsed<=100, "equip waited "..elapsed.." ms")
        elapsed=0
        press("Two","LeftAlt") settle()
        assert(index==2 and loadout:Get(6).item==pick and toast:find("Pickaxe in slot 7"))
        assert(elapsed<=100, "stow waited "..elapsed.." ms")
    """)


def test_slow_move_waits_for_hand_without_resending(lua, tmp_path):
    missing_actor(lua, tmp_path)
    lua.execute("""
        local move,requests=net.RequestMove_ToServer,0
        function net:RequestMove_ToServer(request,to,froms)
            requests=requests+1
            finish=function() move(self,request,to,froms) end
        end
        bindings[104]() step()
        assert(index==2 and selections==0 and requests==1)
        finish()
        local shooter=pc.Pawn.ShooterComponent
        local held=shooter.GetHasWeapon
        shooter.GetHasWeapon=function() return nil end
        step()
        assert(index==2 and selections==0)
        shooter.GetHasWeapon=held
        settle()
        assert(index==4 and selections==1 and requests==1 and shooter:GetHasWeapon():GetItemId()==pick)
    """)


@pytest.mark.parametrize("change", ["index=0", "riding=true", "reload()"])
def test_missing_actor_interrupted_restore_never_moves(lua, tmp_path, change):
    missing_actor(lua, tmp_path, listed=True)
    lua.execute("bindings[104]() while index==6 do assert(step()) end assert(index==2)")
    lua.execute(change)
    lua.execute("settle() assert(swaps==1 and loadout:Get(6).item==pick and selections==2)")


def test_missing_actor_manual_selection_during_move_is_preserved(lua, tmp_path):
    missing_actor(lua, tmp_path)
    lua.execute("""
        bindings[104]()
        assert(swaps==2 and loadout:Get(4).item==pick)
        index=0
        settle()
        assert(index==0 and selections==0)
        bindings[104]() settle()
        assert(index==0 and swaps==3 and loadout:Get(6).item==pick)
    """)


def test_missing_actor_in_both_slots_restores_and_stows(lua, tmp_path):
    missing_actor(lua, tmp_path)
    lua.execute("""
        local shooter=pc.Pawn.ShooterComponent
        local get=shooter.GetHasWeapon
        function shooter:GetHasWeapon()
            if index~=4 then return get(self) end
        end
        bindings[104]() settle()
        assert(index==2 and swaps==3 and loadout:Get(6).item==pick)
    """)


@pytest.mark.parametrize("primary", [3, 4, None])
def test_late_or_explicit_equip_stays_in_seventh_slot(lua, tmp_path, primary):
    start(lua, tmp_path)
    inventory(lua, unlocked=5)
    lua.globals().primary = primary
    lua.execute("""
        prepare() reload() prepare() settle()
        local shooter=pc.Pawn.ShooterComponent
        local held=shooter:GetHasWeapon()
        local ready,attempts=false,0
        function selector:GetPrimaryInventoryType() return primary end
        function selector:TryEquipNowSelectedWeapon()
            attempts=attempts+1
            ready=true
            return true
        end
        function shooter:GetHasWeapon()
            if index~=6 or ready then return held end
        end
        bindings[104]() step()
        if primary~=3 then ready=true end
        settle()
        assert(index==6 and shooter:GetHasWeapon():GetItemId()==pick)
        assert(attempts==(primary==3 and 1 or 0) and swaps==1)
    """)


def test_removal_rejects_empty_slot_when_pickaxe_disappeared(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        prepare() reload() prepare() step()
        loadout:Get(6).item=nil
        remove()
        assert(loadout:Num()==7)
    """)
