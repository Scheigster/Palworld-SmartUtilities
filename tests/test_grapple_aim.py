import json

import pytest
from tool_host import loan_loadout


def setup_grapple(lua, tmp_path, *, full=True, contextual=False, direct=False):
    if direct:
        from tool_host import direct_loadout

        direct_loadout(lua, tmp_path)
    elif contextual:
        from test_context_tools import setup_aim

        setup_aim(lua, tmp_path)
    else:
        loan_loadout(lua, tmp_path)
    lua.globals().full = full
    lua.execute("""
        grapple=item("GrapplingGun4",441)
        loadout:Get(3).item=grapple
        choose(6,3)
        if full then loadout:Get(3).item=item("Other",442) end
        shooter=pc.Pawn.ShooterComponent
        starts,ends,aimed=0,0,false
        function shooter:IsRequestAiming() return false end
        function shooter:IsAiming() return aimed end
        function shooter:StartAim()
            assert(loadout:Get(index).item==grapple and keys.LeftAlt)
            starts=starts+1
            aimed=true
        end
        function shooter:EndAim(all)
            assert(all==false)
            ends=ends+1
            aimed=false
        end
        weapon=shooter:GetHasWeapon()
        module=obj({ActionCharacter=pc.Pawn,GrapplingGunState=0})
        function module:IsGrapplingAction() return self.GrapplingGunState~=0 end
        objects.set("PalGrapplingGunModule",module)
        function begin_hold()
            keys.LeftAlt=true sample()
            assert(starts==ends)
            assert(timers[350],"missing hold timer")()
        end
        function hold()
            begin_hold()
            settle() sample() sample()
        end
        function release()
            keys.LeftAlt=false sample()
            settle() sample()
        end
        function remember()
            original=index
            before={}
            for i=0,9 do before[i]=loadout:Get(i).item end
        end
        function restored()
            assert(index==original and not aimed and active==-1 and not riding)
            for i=0,9 do assert(loadout:Get(i).item==before[i],"changed slot "..i) end
        end
        remember()
    """)


@pytest.mark.parametrize("full", [False, True])
def test_hold_borrows_then_restores_the_exact_items_on_release(lua, tmp_path, full):
    setup_grapple(lua, tmp_path, full=full)
    lua.execute("""
        begin_hold()
        assert(starts==0 and step() and starts==0)
        settle() sample() sample()
        assert(aimed and starts==1 and not timers[300])
        release()
        assert(ends==1 and not timers[300])
        restored()
    """)
    assert "swap" not in json.loads(next((tmp_path / "shared").glob("SmartUtilities_tools-*.json")).read_text())


@pytest.mark.parametrize("full", [False, True])
def test_release_waits_for_the_grapple_to_leave_the_hand(lua, tmp_path, full):
    setup_grapple(lua, tmp_path, full=full)
    lua.execute("""
        index=0
        remember()
        hold()
        local stale=obj({GetItemId=function() return grapple end})
        local logs={}
        print=function(s) logs[#logs+1]=s end
        elapsed=0
        function shooter:GetHasWeapon()
            if elapsed<=750 then return stale end
            return weapon
        end
        keys.LeftAlt=false sample()
        local moves=swaps+exchanges
        while elapsed<750 do
            assert(step(), "return stopped at "..elapsed.." ms")
            assert(index==original and selections==2 and swaps+exchanges==moves)
        end
        settle()
        restored()
        assert(selections==2 and swaps+exchanges==moves+1)
        assert(not table.concat(logs):find("Unconfirmed selection",1,true))
    """)
    assert "swap" not in json.loads(next((tmp_path / "shared").glob("SmartUtilities_tools-*.json")).read_text())


@pytest.mark.parametrize("scroll", [False, True])
def test_stalled_release_leaves_the_loan_for_safe_auto_stow(lua, tmp_path, scroll):
    setup_grapple(lua, tmp_path)
    lua.globals().scroll = scroll
    lua.execute("""
        hold()
        local stale=obj({GetItemId=function() return grapple end})
        local logs={}
        print=function(s) logs[#logs+1]=s end
        function shooter:GetHasWeapon() return stale end
        elapsed=0
        keys.LeftAlt=false sample()
        while elapsed<750 do assert(step()) end
        if scroll then
            index=2
            original=index
        end
        settle()
        assert(elapsed>750 and elapsed<=3000)
        assert(not table.concat(logs):find("Unconfirmed selection",1,true))
        assert(index==original and selections==2 and exchanges==1)
        assert(loadout:Get(4).item==grapple)
    """)
    journal = next((tmp_path / "shared").glob("SmartUtilities_tools-*.json"))
    assert json.loads(journal.read_text())["swap"]["index"] == 4
    lua.execute("""
        function shooter:GetHasWeapon() return weapon end
        for i=1,24 do sample() settle() end
        restored()
        assert(selections==2 and exchanges==2)
    """)
    assert "swap" not in json.loads(journal.read_text())


@pytest.mark.parametrize("release_alt", [True, False])
def test_native_click_waits_for_cable_and_pull_then_stows_once(lua, tmp_path, release_alt):
    setup_grapple(lua, tmp_path)
    lua.globals().release_alt = release_alt
    lua.execute("""
        hold()
        keys.LeftMouseButton=true sample()
        keys.LeftMouseButton=false
        if release_alt then keys.LeftAlt=false end
        sample()
        assert(loadout:Get(index).item==grapple and selections==1)
        module.GrapplingGunState=1
        sample()
        if timers[500] then timers[500]() end
        for i=1,10 do sample() end
        assert(loadout:Get(index).item==grapple and selections==1)
        module.GrapplingGunState=2 sample()
        grappling=true module.GrapplingGunState=0 sample()
        assert(loadout:Get(index).item==grapple and selections==1)
        grappling=false
        sample() settle()
        assert(ends==1 and selections==2)
        restored()
        release()
        assert(not timers[300] and starts==1 and ends==1)
    """)


def test_missed_click_without_module_never_leaves_a_loan(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        objects.set("PalGrapplingGunModule")
        hold()
        keys.LeftMouseButton=true
        keys.LeftAlt=false
        sample()
        keys.LeftMouseButton=false sample()
        assert(selections==1)
        timers[500]() sample() settle()
        restored()
    """)


@pytest.mark.parametrize("steps", [0, 1, 2])
def test_release_during_draw_never_starts_aim(lua, tmp_path, steps):
    setup_grapple(lua, tmp_path)
    lua.globals().steps = steps
    lua.execute("""
        begin_hold()
        for i=1,steps do assert(step()) end
        release() settle()
        assert(starts==0 and ends==0 and not timers[300])
        restored()
    """)


def test_hold_over_a_resource_restores_the_previous_utility_tool(lua, tmp_path):
    setup_grapple(lua, tmp_path, contextual=True)
    lua.execute("""
        press("Two","LeftAlt") settle()
        assert(loadout:Get(index).item==pick)
        remember()
        target=tree
        hold()
        assert(aimed)
        release()
        restored()
        press("Two","LeftAlt") settle()
        assert(index==1 and loadout:Get(7).item==pick)
    """)


def test_manually_drawn_grapple_is_not_borrowed_or_stowed_again(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        press("One","LeftAlt") settle()
        assert(loadout:Get(index).item==grapple)
        remember()
        hold() assert(aimed)
        release() restored()
        assert(selections==1 and exchanges==1)
        press("One","LeftAlt") settle()
        assert(index==1)
    """)


@pytest.mark.parametrize("already_aiming", [False, True])
@pytest.mark.parametrize("direct", [False, True])
def test_keyboard_hold_restores_borrowed_grapple_with_native_aim(lua, tmp_path, already_aiming, direct):
    setup_grapple(lua, tmp_path, direct=direct)
    lua.globals().aimed = already_aiming
    lua.execute("""
        function shooter:IsRequestAiming() return true end
        hold()
        assert(aimed and loadout:Get(index).item==grapple)
        release()
        restored()
    """)


def test_grapple_inputs_and_aim_state_are_logged_without_debug(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        local logs={}
        print=function(s) logs[#logs+1]=s end
        function shooter:IsRequestAiming() return true end
        keys.RightMouseButton=true
        hold()
        press("Two") settle()
        release()
        press("One","LeftAlt") settle()
        keys.LeftAlt=true sample()
        press("LeftShift")
        release()
        local text=table.concat(logs)
        assert(text:find("input=LeftAlt right_mouse=true",1,true))
        assert(text:find("requested=true aiming=false",1,true))
        assert(text:find("LeftAlt+Two action=pickaxe",1,true))
        assert(text:find("LeftAlt+One action=grapple",1,true))
        assert(text:find("LeftAlt+LeftShift action=reserved",1,true))
    """)


def test_quick_taps_and_the_second_hold_cancel_only_the_pending_mount(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        press("LeftAlt")
        local first=timers[350]
        local summon=timers[300]
        keys.LeftAlt=true sample()
        first() summon()
        assert(active==-1 and selections==0)
        timers[350]() settle() sample()
        assert(aimed)
        release() restored()
        press("LeftAlt") press("LeftAlt")
        assert(active==7)
    """)


@pytest.mark.parametrize(
    "blocked",
    [
        "riding=true",
        "function pc.Pawn:IsSwimming() return true end",
        "loadout:Get(6).item=nil",
        "press('One','LeftAlt') settle() aimed=true",
    ],
)
def test_unavailable_grapple_does_not_replace_manual_aim_or_mount_actions(lua, tmp_path, blocked):
    setup_grapple(lua, tmp_path)
    lua.execute(blocked)
    lua.execute("""
        local mounted,manual=riding,aimed
        hold() release()
        assert(starts==0 and ends==0 and aimed==manual)
        if mounted then assert(not riding)
        elseif not manual and not pc.Pawn.IsSwimming then assert(timers[300]) end
    """)


def test_airborne_hold_and_manual_override_while_drawing(lua, tmp_path):
    setup_grapple(lua, tmp_path, contextual=True)
    lua.execute("""
        function pc.Pawn.CharacterMovement:IsFalling() return true end
        hold() assert(aimed) release() restored()
        begin_hold()
        keys.Two=true sample()
        keys.Two=false sample()
        release() settle()
        assert(loadout:Get(index).item==pick and loadout:Get(6).item==grapple)
        assert(starts==1 and ends==1 and active==-1)
    """)


def test_manual_switch_keeps_the_players_selection(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold()
        index=0
        for i=1,12 do sample() end
        release()
        assert(index==0 and ends==1 and loadout:Get(6).item==grapple)
        assert(exchanges==2)
    """)


def test_menu_while_aiming_defers_return_and_never_resumes_aim(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold()
        pc.bShowMouseCursor=true
        for i=1,10 do sample() end
        assert(not aimed and ends==1 and selections==1)
        pc.bShowMouseCursor=false
        for i=1,12 do sample() end
        release()
        assert(starts==1)
        restored()
    """)


def test_missed_selection_readback_in_menu_still_returns_only_the_loan(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        begin_hold() step()
        pc.bShowMouseCursor=true
        release()
        assert(starts==0 and selections==1 and loadout:Get(index).item==grapple)
        pc.bShowMouseCursor=false
        for i=1,12 do sample() end
        settle()
        restored()
    """)


def test_empty_manual_override_does_not_strand_the_grapple(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold()
        press("Three")
        release()
        restored()
    """)


def test_held_weapon_disappears_during_pull_and_returns_before_landing(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold()
        grappling=true sample()
        function shooter:GetHasWeapon() return nil end
        keys.LeftAlt=false sample()
        assert(selections==1)
        function shooter:GetHasWeapon() return weapon end
        grappling=false
        for i=1,10 do sample() end
        settle()
        restored()
    """)


def test_failed_aim_and_reserved_shortcut_restore_without_a_mount(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        local start=shooter.StartAim
        shooter.StartAim=nil
        hold() release()
        assert(starts==0 and ends==0)
        restored()
        shooter.StartAim=start
        hold()
        keys.Tab=true sample()
        keys.Tab=false release()
        assert(starts==1 and ends==1 and not timers[300])
        restored()
    """)


def test_timeout_respects_unpolled_release_and_explicit_chords(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        keys.LeftAlt=true sample()
        keys.LeftAlt=false
        timers[350]() sample()
        assert(starts==0 and selections==0)
        keys.LeftAlt=true sample()
        keys.One=true
        timers[350]() sample()
        keys.One=false release()
        assert(starts==0 and selections==1 and loadout:Get(index).item==grapple)
    """)


@pytest.mark.parametrize("setting", ["false", "475"])
def test_configured_threshold_and_disabled_hold_preserve_taps(lua, tmp_path, setting):
    lua.execute(f'require("config").grapple_hold_ms={setting}')
    setup_grapple(lua, tmp_path)
    lua.execute("""
        keys.NumPadFour=true sample()
        keys.NumPadFour=false sample()
        keys.LeftAlt=true sample()
        assert(not timers[350] and starts==0)
    """)
    if setting == "false":
        lua.execute("release() restored() assert(timers[300])")
    else:
        lua.execute("timers[475]() settle() sample() assert(aimed) release() restored()")


def test_active_cable_is_not_returned_when_movement_read_temporarily_fails(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold()
        grappling=true sample()
        local movement=pc.Pawn.CharacterMovement
        pc.Pawn.CharacterMovement=nil
        keys.LeftAlt=false sample()
        assert(selections==1)
        pc.Pawn.CharacterMovement=movement
        grappling=false
        for i=1,12 do sample() end
        settle() restored()
    """)


def test_grapple_returns_to_the_borrowed_multicutter_from_the_axe_slot(lua, tmp_path):
    setup_grapple(lua, tmp_path, contextual=True)
    lua.execute("""
        local cutter=item("LaserMiningTool",814)
        loadout:Get(4).item=cutter choose(8,4)
        press("Three","LeftAlt") settle()
        assert(loadout:Get(index).item==cutter)
        remember()
        hold()
        assert(aimed and loadout:Get(index).item==grapple)
        release()
        restored()
        press("Three","LeftAlt") settle()
        assert(index==1 and loadout:Get(8).item==cutter and loadout:Get(7).item==pick)
    """)


@pytest.mark.parametrize("released", [True, False])
def test_delayed_draw_returns_once_on_release_or_unknown_rider(lua, released):
    lua.execute(
        """
        local released=...
        local press,ready,returns={allowed=true},nil,0
        local snapshot={size=10,unlocked=5,index=0,selected="gun",held="gun",riding=false,grappling=false,
            items={[0]={name="Gun",id="gun"},[6]={name="GrapplingGun",id="hook"}}}
        local fresh={}
        local engine={
            get_context=function() return fresh end,
            tool_snapshot=function() return snapshot end,
            swimming=function() return false end,
            is_player_riding=function(ctx) assert(ctx==fresh) return nil end,
            held=function() return false end,
            end_grapple_aim=function(aim) assert(not aim) end,
        }
        local hold=require("SmartUtilities.grapple_hold").new(engine,{
            log=function() end, blocked=function() end,
            draw=function(_,request,done)
                assert(request.previous=="gun" and request.id=="hook")
                ready=done
                return true
            end,
            restore=function(ctx,request)
                assert(ctx==fresh and request.previous=="gun")
                returns=returns+1
            end,
        })
        assert(hold.begin({},press,"LeftAlt"))
        press.allowed=not released
        ready()
        hold.sample(nil,press)
        hold.sample(nil,press)
        assert(returns==1 and not hold.active())
    """,
        released,
    )
