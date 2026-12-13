import pytest

from test_pickaxe import inventory, start


def setup_grapple(lua, tmp_path):
    start(lua, tmp_path)
    inventory(lua)
    lua.execute("""
        loadout:Get(index).item=item("GrapplingGun4",441)
        pc.Pawn.CharacterMovement=obj({IsGrappling=function() return false end})
        shooter=pc.Pawn.ShooterComponent
        requested,aimed,calls=false,false,0
        function shooter:IsRequestAiming() return requested end
        function shooter:IsAiming() return aimed end
        function shooter:SetRequestAiming(priority,value)
            assert(priority==0 and type(value)=="boolean")
            calls=calls+1
            requested=value
            if not ignore_request then aimed=value end
        end
        direct=0
        function shooter:SetAiming(priority,value)
            assert(priority==0 and type(value)=="boolean")
            direct=direct+1
            aimed=value
        end
        output=""
        function print(line) output=output..line end
        function hold()
            keys.NumPadFour=true
            sample() sample()
        end
        function release()
            keys.NumPadFour=false
            sample() sample()
        end
    """)


def test_hold_and_release_verify_native_aim_without_moving_items(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold()
        assert(requested and aimed and calls==1,output)
        assert(step())
        assert(output:find("held requested=true aiming=true",1,true),output)
        release()
        assert(not requested and not aimed and calls==2,output)
        settle()
        assert(output:find("released requested=false aiming=false",1,true),output)
        assert(swaps==0 and selections==0 and active==-1 and direct==0)
    """)


def test_request_alone_does_not_count_as_aiming(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        ignore_request=true
        hold()
        assert(requested and not aimed)
        assert(step() and aimed and direct==1,output)
        assert(step() and output:find("direct requested=true aiming=true",1,true),output)
        release()
        settle()
        assert(not requested and not aimed and direct==2 and calls==2)
    """)


def test_release_before_readback_does_not_reactivate_aim(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        ignore_request=true
        hold()
        release()
        settle()
        assert(direct==0 and calls==2 and not requested and not aimed)
    """)


def test_log_reveals_aim_that_dropped_before_release(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        hold() step()
        aimed=false
        release() settle()
        assert(output:find("end of hold requested=true aiming=false",1,true),output)
        assert(direct==0)
    """)


@pytest.mark.parametrize("condition", [
    "aimed=true", "requested=true", "shooter.IsAiming=nil", "riding=true",
    "pc.bShowMouseCursor=true", "loadout:Get(index).item=pick",
    "pc.Pawn.CharacterMovement.IsGrappling=function() return true end",
])
def test_probe_leaves_busy_or_unknown_states_untouched(lua, tmp_path, condition):
    setup_grapple(lua, tmp_path)
    lua.execute(condition)
    lua.execute("""
        hold() release() settle()
        assert(calls==0 and direct==0 and selections==0 and swaps==0,output)
    """)


@pytest.mark.parametrize("interrupt", [
    "index=4", "pc.bShowMouseCursor=true", "riding=true",
    "hooks['/Script/Engine.PlayerController:ClientRestart']()",
])
def test_interrupted_probe_clears_its_request_before_fallback(lua, tmp_path, interrupt):
    setup_grapple(lua, tmp_path)
    lua.execute("ignore_request=true hold() assert(requested)")
    lua.execute(interrupt)
    lua.execute("""
        sample() step() sample()
        assert(not requested and not aimed and calls==2 and direct==0,output)
        release()
        assert(calls==2)
    """)
