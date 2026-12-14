import pytest

from test_session import setup_host


def setup_recall(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute("""
        function LoopInGameThreadWithDelay(ms,fn) sample=fn end
        function tap()
            keys.LeftAlt=true sample()
            keys.LeftAlt=false sample()
        end
        player,holder=pc.Pawn,pc.BP_OtomoPalHolderComponent
        mount=holder:TryGetOtomoActorBySlotIndex(5)
        function wolf:TryGetIndividualActor() return mount end
        function pc:GetDefaultPlayerCharacter() return player end
        actions=obj({})
        function player:GetActionComponent() return actions end
        function actions:PlayActionByType(target,kind)
            gestures=gestures+1
            gesture={pawn=pc.Pawn,target=target,kind=kind,riding=riding,slot=active}
            return obj({})
        end
        function holder:InactiveActor() forced=true end
        function check_gesture()
            assert(gestures==1 and gesture.kind==68, "missing player recall action")
            assert(gesture.pawn==player and not gesture.riding and gesture.target==mount)
            assert(gesture.slot==5 and active==5 and selected==2 and not forced,
                "the native action must finish the recall")
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        timers[900]()
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        gestures,active=0,5
    """)


def test_alt_on_foot_plays_recall_on_the_player_for_the_deployed_mount(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        tap()
        timers[300]()
        check_gesture()
    """)


def test_queued_recall_is_not_cut_short_or_restarted(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        local play=actions.PlayActionByType
        function actions:PlayActionByType(target,kind)
            play(self,target,kind)
            queued=kind
        end
        function actions:IsActiveActionType(kind,include_queue)
            return include_queue and queued==kind
        end
        tap() timers[300]()
        check_gesture()
        tap() timers[300]()
        check_gesture()
    """)


def start_dismount(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip)
            animated=not skip
            return true
        end
        function pc:IsRiding() return riding end
        pc.Pawn,riding=mount,true
        timers[900]()
        tap()
        assert(animated and gestures==0 and active==5 and not forced, "wait for dismount")
        function advance()
            local callback=assert(timers[50])
            timers[50]=nil
            callback()
        end
    """)


def test_alt_in_saddle_waits_for_the_rider_to_regain_control(lua, tmp_path):
    start_dismount(lua, tmp_path)
    lua.execute("""
        advance()
        assert(gestures==0 and active==5 and not forced)
        riding,pc.Pawn=false,player
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        advance()
        check_gesture()
    """)


def test_busy_player_can_finish_recall_after_dismount(lua, tmp_path):
    start_dismount(lua, tmp_path)
    lua.execute("""
        riding,pc.Pawn=false,player
        local play=actions.PlayActionByType
        function actions:PlayActionByType() return nil end
        advance()
        assert(active==5 and not forced)
        actions.PlayActionByType=play
        advance()
        check_gesture()
    """)


def test_rejected_action_falls_back_without_blocking_shortcuts(lua, tmp_path):
    start_dismount(lua, tmp_path)
    lua.execute("""
        riding,pc.Pawn=false,player
        function actions:PlayActionByType() return nil end
        timers[900]()
        for i=1,30 do advance() end
        assert(forced and active==-1 and not timers[50])
        bindings[72]()
        assert(active==5)
    """)


@pytest.mark.parametrize("change", [
    'party:Get(5).pal=pal(9,"Garm")',
    "active=0",
    "pc.Pawn=obj({GetComponentByClass=player.GetComponentByClass})",
    "party=container(9) party:Get(5).pal=wolf",
    "pc.bShowMouseCursor=true",
])
def test_dismount_never_finishes_a_stale_recall(lua, tmp_path, change):
    start_dismount(lua, tmp_path)
    lua.execute("riding,pc.Pawn=false,player")
    lua.execute(change)
    lua.execute("""
        local before=active
        advance()
        assert(not timers[50] and gestures==0 and active==before and not forced)
    """)
