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


def test_native_right_click_is_observed_even_when_aim_started_before_polling(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        requested,aimed=true,true
        keys.RightMouseButton=true
        sample() sample()
        assert(step() and output:find("RMB held requested=true aiming=true",1,true),output)
        keys.RightMouseButton=false
        sample()
        assert(aimed and requested)
        requested,aimed=false,false
        settle()
        assert(output:find("RMB released requested=false aiming=false",1,true),output)
        assert(calls==0 and direct==0 and swaps==0 and selections==0)
        hold() step() release() settle()
        assert(output:find("Num4 held requested=true aiming=true",1,true),output)
    """)


def test_reticle_visibility_and_camera_are_compared_on_both_paths(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        local hud=widget("WBP_PalAim_C")
        function hud:GetOwningPlayer() return pc end
        function hud:IsVisible() return shown end
        function hud:GetRenderOpacity() return shown and 1 or 0 end
        pc.PlayerCameraManager=obj({GetFOVAngle=function() return shown and 65 or 90 end})
        local other=widget("WBP_Reticle_Pal_C")
        function other:GetOwningPlayer() return obj({}) end
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_PalAim_C" then return {hud} end
            if name=="WBP_Reticle_Pal_C" then return {other} end
            return find(name)
        end
        keys.RightMouseButton=true
        sample()
        shown=true
        step()
        assert(output:find("RMB held requested=false aiming=false fov=65",1,true),output)
        assert(output:find("RMB held WBP_PalAim_C visible=true opacity=1",1,true),output)
        assert(not output:find("WBP_Reticle_Pal_C",1,true))
        assert(calls==0 and direct==0)
        shown=false
        keys.RightMouseButton=false
        sample() settle()
        hold() step() release() settle()
        assert(output:find("Num4 held WBP_PalAim_C visible=false opacity=0",1,true),output)
    """)


def test_events_before_first_sample_and_after_release_have_the_right_source(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        local function param(value) return {get=function() return value end} end
        local path="/Script/Pal.PalShooterComponent:"
        local ui="/Script/Pal.PalUIAimReticleBase:"
        local hud=widget("WBP_PalAim_C")
        hooks[path.."EndAim"](param(shooter),param(false))
        sample()
        assert(output=="")
        hooks[path.."StartAim"](param(obj({})))
        hooks[path.."SetAiming"](param(shooter),param(0),param(true))
        hooks[ui.."ActivateReticle"](param(hud))
        keys.RightMouseButton=true
        sample()
        assert(not output:find("StartAim",1,true),output)
        assert(output:find("RMB event SetAiming priority=0 value=true",1,true),output)
        assert(output:find("RMB event ActivateReticle widget="..hud:GetAddress(),1,true),output)
        keys.RightMouseButton=false
        sample()
        hooks[ui.."DeactivateReticle"](param(hud))
        sample() settle()
        assert(output:find("RMB event DeactivateReticle",1,true),output)
        hold()
        hooks[path.."SetRequestAiming"](param(shooter),param(0),param(false))
        release() settle()
        assert(output:find("Num4 event SetRequestAiming priority=0 value=false",1,true),output)
    """)


def test_visible_hud_can_hide_a_nested_reticle(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        local hud=widget("WBP_PalAim_C")
        function hud:IsVisible() return true end
        local dot=obj({GetFName=function() return "AimDot" end,
            IsVisible=function() return keys.RightMouseButton==true end,
            GetRenderOpacity=function() return 1 end})
        local root=obj({GetChildrenCount=function() return 1 end,
            GetChildAt=function(_,i) assert(i==0) return dot end})
        hud.WidgetTree=obj({RootWidget=root})
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_PalAim_C" then return {hud} end
            return find(name)
        end
        keys.RightMouseButton=true sample() step()
        assert(output:find("AimDot=true/1",1,true),output)
        keys.RightMouseButton=false sample() settle()
        output=""
        hold() step() release() settle()
        assert(output:find("AimDot=false/1",1,true),output)
    """)


def test_native_observation_stops_on_restart_without_clearing_player_aim(lua, tmp_path):
    setup_grapple(lua, tmp_path)
    lua.execute("""
        requested,aimed=true,true
        keys.RightMouseButton=true sample()
        assert(output:find("RMB pressed",1,true),output)
        output=""
        hooks["/Script/Engine.PlayerController:ClientRestart"]()
        keys.RightMouseButton=false
        sample() settle()
        assert(aimed and requested and direct==0 and calls==0)
        assert(not output:find("Grapple aim",1,true),output)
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
