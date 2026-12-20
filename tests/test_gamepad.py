from conftest import REPO_ROOT
import pytest


@pytest.fixture
def sample(lua):
    new = lua.execute((REPO_ROOT / "tools/gamepad.lua").read_text())
    step = new()
    step(lua.table())
    return lambda **frame: step(lua.table_from(frame))


def test_short_and_long_lb_do_not_need_the_sphere_button(sample):
    assert sample(y=True) == "reserve"
    assert sample(y=True, lb=True, lb_ms=0) is None
    assert sample(lb=True, lb_ms=90) is None
    assert sample() == "mount"
    assert sample(y=True) == "reserve"
    assert sample(y=True, lb=True, lb_ms=140) is None
    assert sample(lb=True, lb_ms=380) == "air"
    assert sample(lb=True, lb_ms=400) is None
    assert sample() == "release"


def test_tool_tap_and_grapple_are_exclusive(sample):
    assert sample(y=True) == "reserve"
    assert sample() == "tool"
    assert sample(tap=True) == "missed"
    assert sample(y=True) == "reserve"
    assert sample(y=True, lt=True) == "grapple"
    assert sample(lt=True) is None
    assert sample() == "release"


@pytest.mark.parametrize("conflict", [
    {"wheel": True}, {"blocked": True}, {"rb": True}, {"lb": True, "lt": True},
])
def test_conflict_consumes_the_press_until_neutral(sample, conflict):
    assert sample(y=True) == "reserve"
    assert sample(y=True, **conflict) == "cancel"
    assert sample(y=True) is None
    assert sample() == "release"


def test_reversed_or_simultaneous_inputs_do_not_arm(sample):
    assert sample(lt=True) is None
    assert sample(y=True, lt=True) is None
    assert sample(y=True) is None
    assert sample() is None
    assert sample(y=True, lb=True, lb_ms=0) is None
    assert sample() is None


@pytest.mark.parametrize("hold", [True, False])
def test_sprint_mode_keeps_normal_sprint_and_double_click_calls_air(lua, hold):
    step = lua.execute((REPO_ROOT / "tools/gamepad.lua").read_text())()

    def frame(ms, down=False, **other):
        return step(lua.table_from(dict(ms=ms, ls=down, dash_hold=hold, **other)))

    frame(0)
    frame(20, True)
    assert frame(120) is None
    assert frame(430) == ("mount" if hold else None)
    frame(500, True)
    assert frame(860, True) == (None if hold else "mount")
    assert frame(900, True) is None
    assert frame(1040) is None
    assert frame(1400) is None
    frame(1500, True)
    frame(1580)
    frame(1790, True)
    assert frame(1830) == "air"
    assert frame(2300) is None


def test_sprint_cancels_pending_tap_in_menu_or_after_settings_change(lua):
    step = lua.execute((REPO_ROOT / "tools/gamepad.lua").read_text())()

    def frame(ms, down=False, hold=True, blocked=False):
        return step(lua.table_from(dict(ms=ms, ls=down, dash_hold=hold, blocked=blocked)))

    frame(0)
    frame(30, True)
    frame(110)
    frame(180, blocked=True)
    assert frame(450) is None
    frame(600, True)
    frame(660, True, hold=False)
    assert frame(1100, True, hold=False) is None
    frame(1150, hold=False)
    frame(1200)
    frame(1300, True)
    frame(1380)
    assert frame(1700, True) == "mount"
    frame(1780)
    assert frame(2100) == "mount"


def test_two_complete_stick_clicks_between_samples_still_call_air_once(lua):
    step = lua.execute((REPO_ROOT / "tools/gamepad.lua").read_text())()

    def frame(ms, click):
        return step(lua.table_from(dict(ms=ms, ls=False, ls_tap=click, dash_hold=True)))

    frame(0, False)
    assert frame(100, True) is None
    assert frame(116, True) is None
    assert frame(150, False) is None
    assert frame(310, True) == "air"
    assert frame(330, False) is None
    assert frame(700, False) is None


@pytest.mark.parametrize("hold", [True, False])
def test_playable_stick_calls_recalls_and_flies(lua, tmp_path, hold):
    from test_pickaxe import start

    (tmp_path / "gamepad-poc.enabled").touch()
    start(lua, tmp_path)
    lua.globals().dash_hold = hold
    lua.execute("""
        local find = FindFirstOf
        local options = obj({GetPadSettings=function() return {bIsDashHold=dash_hold} end})
        function FindFirstOf(n) if n=="PalOptionSubsystem" then return options end return find(n) end
        local now=0
        os.clock=function() return now/1000 end
        function stick(ms,down)
            now=now+ms
            keys.Gamepad_LeftThumbstick=down
            sample()
        end
        function mount_gesture()
            stick(20,true)
            if dash_hold then
                stick(80,false)
                stick(310,false)
            else
                stick(380,true)
                stick(10,false)
            end
        end
        stick(10,false)
        mount_gesture()
        assert(active==5 and not timers[300])
        timers[350]()
        assert(riding)
        mount_gesture()
        assert(active==-1 and not riding)
        stick(20,true) stick(80,false) stick(120,true) stick(80,false)
        assert(active==7)
    """)


def pad_controls(lua):
    lua.execute("""
        local y,lt="Gamepad_FaceButton_Top","Gamepad_LeftTrigger"
        local shooter=pc.Pawn.ShooterComponent
        function shooter:SetDisableChangeWeaponFlag(tag,on) swap_guard=on end
        function pc:SetDisableAimInputFlag(tag,on) aim_guard=on end
        function pc:SetDisableSelectingBulletFlag(tag,on) palette_guard=on end
        local find=FindAllOf
        local palette=obj({GetOwningPlayer=function() return pc end,IsActivated=function() return wheel==true end})
        function FindAllOf(n)
            if n=="WBP_Ingame_WeaponChange_C" then return {palette} end
            return find(n)
        end
        function controls(top,trigger)
            keys[y],keys[lt]=top,trigger
            sample()
        end
        controls(false,false)
    """)


def test_playable_y_only_reserves_a_ready_tool(lua, tmp_path):
    from test_context_tools import setup_prompt

    (tmp_path / "gamepad-poc.enabled").touch()
    setup_prompt(lua, tmp_path)
    pad_controls(lua)
    lua.execute("""
        controls(true,false)
        assert(not swap_guard)
        controls(false,false)
        assert(active==-1 and not aim_guard)
        target=rock frames()
        controls(true,false)
        assert(swap_guard)
        wheel=true controls(true,false)
        wheel=false controls(false,false) settle()
        assert(not swap_guard and loadout:Get(index).item~=pick)
        frames()
        controls(true,false) controls(false,false) settle()
        assert(loadout:Get(index).item==pick and not swap_guard and active==-1)
        controls(true,false)
        assert(not swap_guard)
        controls(false,false)
    """)


def test_playable_grapple_follows_lt_and_returns_after_rt(lua, tmp_path):
    from test_grapple_aim import setup_grapple

    (tmp_path / "gamepad-poc.enabled").touch()
    setup_grapple(lua, tmp_path)
    pad_controls(lua)
    lua.execute("""
        function shooter:StartAim()
            assert(loadout:Get(index).item==grapple and keys.Gamepad_LeftTrigger)
            starts=starts+1
            aimed=true
        end
        controls(true,false)
        controls(true,true)
        controls(false,true)
        settle() sample() sample()
        assert(aimed and starts==1)
        controls(false,false)
        settle() sample()
        restored()
        assert(not swap_guard and not aim_guard and not palette_guard)

        controls(true,false) controls(true,true)
        settle() sample() sample()
        keys.Gamepad_RightTrigger=true
        controls(false,true)
        keys.Gamepad_RightTrigger=false
        controls(false,false)
        assert(aimed and timers[500])
        module.GrapplingGunState=1 sample()
        module.GrapplingGunState=0 sample()
        settle() sample()
        restored()
        assert(ends==2)
    """)


@pytest.mark.parametrize("gesture", [
    "aimed=true controls(true,true)",
    "aimed=true controls(false,true) assert(aimed and not aim_guard) controls(true,true)",
    "controls(true,false) wheel=true controls(true,false) controls(true,true) wheel=false",
    "controls(true,false) controls(false,true)",
], ids=["simultaneous", "aim-first", "palette", "release-at-trigger"])
def test_grapple_chord_takes_over_aim_and_restores_weapon(lua, tmp_path, gesture):
    from test_grapple_aim import setup_grapple

    (tmp_path / "gamepad-poc.enabled").touch()
    setup_grapple(lua, tmp_path)
    pad_controls(lua)
    lua.execute("""
        function shooter:StartAim()
            assert(loadout:Get(index).item==grapple and keys.Gamepad_LeftTrigger)
            starts=starts+1
            aimed=true
        end
    """)
    lua.execute(gesture)
    lua.execute("""
        controls(false,true) settle() sample() sample()
        assert(loadout:Get(index).item==grapple and aimed)
        assert(swap_guard and palette_guard and aim_guard)
        controls(false,false) settle() sample()
        restored()
        assert(not swap_guard and not palette_guard and not aim_guard)
    """)


def test_playable_y_selects_the_riders_rod(lua, tmp_path):
    from test_context_tools import setup_fishing

    (tmp_path / "gamepad-poc.enabled").touch()
    setup_fishing(lua, tmp_path)
    pad_controls(lua)
    lua.execute("""
        local rider=pc.Pawn
        function pc:GetDefaultPlayerCharacter() return rider end
        function pc:IsRiding() return true end
        pc.Pawn=obj({GetWorld=rider.GetWorld,K2_GetActorLocation=rider.K2_GetActorLocation,
            CharacterMovement=obj({IsFalling=function() return false end,IsFlying=function() return true end})})
        riding,active=true,6
        hooks["/Script/Engine.PlayerController:ClientRestart"]()
        timers[900]()
        target=widget("BP_SimpleWater_C")
        frames()
        controls(true,false)
        assert(swap_guard and not aim_guard)
        controls(false,false) settle()
        assert(riding and active==6 and loadout:Get(index).item==rod and not swap_guard)
    """)
