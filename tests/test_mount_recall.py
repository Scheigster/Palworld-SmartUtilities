import pytest
from fake_engine import setup_host


def setup_recall(lua, tmp_path, *, hook_available=True, direct=False):
    scripts = setup_host(lua, tmp_path)
    if direct:
        lua.execute('require("config").hotkeys.ground_mount=nil')
    if not hook_available:
        lua.execute("""
            local register=RegisterHook
            function RegisterHook(path,...)
                if path:find("ThrowPalByOutSide") then error("hook unavailable") end
                return register(path,...)
            end
        """)
    lua.execute("""
        function LoopInGameThreadWithDelay(ms,fn) sample=fn end
        function press_alt()
            keys.LeftAlt=true sample()
            keys.LeftAlt=false sample()
        end
        function tap()
            press_alt()
            if timers[300] then clock.advance(300) end
        end
        function chord(key)
            keys.LeftAlt,keys[key]=true,true
            sample()
            keys.LeftAlt,keys[key]=false,false
            sample()
        end
        function advance()
            assert(timers[50])
            clock.advance(50)
        end
    """)
    enable_mount_actions(lua)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua')")
    lua.execute("""
        clock.advance(900)
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        anubis=pal(9,"Anubis")
        party:Get(2).pal=anubis
        active=5
    """)


def enable_mount_actions(lua):
    lua.execute("""
        gestures=0
        player,holder=pc.Pawn,pc.BP_OtomoPalHolderComponent
        mount=holder:TryGetOtomoActorBySlotIndex(5)
        function wolf:TryGetIndividualActor() return mount end
        function mount_pal(id,species)
            local p=pal(id,species)
            p.actor=obj({GetComponentByClass=function() return obj({}) end})
            function p:TryGetIndividualActor() return self.actor end
            return p
        end
        function holder:TryGetOtomoActorBySlotIndex(index)
            local p=party:Get(index).pal
            return p and p.actor or mount
        end
        function pc:GetDefaultPlayerCharacter() return player end
        actions=obj({})
        function player:GetActionComponent() return actions end
        function actions:PlayActionByType(target,kind)
            gestures=gestures+1
            gesture={pawn=pc.Pawn,target=target,kind=kind,riding=riding,slot=active}
            return obj({})
        end
        function holder:InactiveActor() forced=true end
        function holder:GetOtomoIndividualHandle(index) return party:Get(index):GetHandle() end
        function finish_return(actor,handle,controller)
            active=-1
            local previous={get=function() return handle end,set=function(_,value) handle=value end}
            local hook=hooks["/Script/Pal.PalPlayerController:ThrowPalByOutSide"]
            if hook then hook(controller or pc,actor,previous) end
            local current=holder:GetOtomoIndividualHandle(selected)
            if current and current~=handle then pc:ActivateCurrentOtomoNearThePlayer() end
        end
        function check_gesture()
            assert(gestures==1 and gesture.kind==68, "missing player recall action")
            assert(gesture.pawn==player and not gesture.riding and gesture.target==mount)
            assert(gesture.slot==5 and active==5 and selected==2 and not forced,
                "the native action must finish the recall")
        end
    """)


@pytest.mark.parametrize("index", [6, 7])
def test_alt_recalls_deployed_mount_before_checking_knocked_out_ground_pal(lua, tmp_path, index):
    setup_recall(lua, tmp_path)
    lua.globals().index = index
    lua.execute("""
        function wolf:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="Garm", HP={Value=0}}})
        end
        local deployed=pal(10,"IceHorse")
        party:Get(index).pal,active=deployed,index
        tap()
        assert(gestures==1 and gesture.slot==index and gesture.target==mount)
        finish_return(mount,deployed)
        assert(active==-1 and selected==2)
    """)


def test_alt_on_foot_plays_recall_on_the_player_for_the_deployed_mount(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        tap()
        check_gesture()
        finish_return(mount,wolf)
        assert(active==-1 and selected==2, "Alt must leave Anubis in the party")
        finish_return(mount,wolf)
        assert(active==2, "a later vanilla return must still allow switching Pals")
    """)


def test_only_the_local_utility_recall_skips_the_follow_up_summon(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        tap()
        finish_return(mount,wolf,obj({}))
        assert(active==2, "another controller must be unaffected")
        finish_return(obj({}),combat)
        assert(active==2, "E must still switch combat Pals")
        selected=0
        finish_return(mount,wolf)
        assert(active==-1 and selected==0, "keep the new selection without summoning it")
    """)


def test_old_controller_cannot_consume_the_new_controllers_return(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        tap()
        local old=pc
        pc=obj(setmetatable({}, {__index=old}))
        finish_return(mount,wolf,old)
        assert(active==2)
    """)


@pytest.mark.parametrize("cancel", ["timers[3000]()", "before_load_map()"])
def test_cancelled_gesture_does_not_affect_later_vanilla_returns(lua, tmp_path, cancel):
    setup_recall(lua, tmp_path)
    lua.execute("tap()")
    lua.execute(cancel)
    lua.execute("""
        finish_return(mount,wolf)
        assert(active==2)
    """)


@pytest.mark.parametrize("change", ["before_load_map()", "active=5", "active=2", 'party:Get(5).pal=pal(10,"Garm")'])
def test_pending_ground_summon_cannot_summon_or_recall_a_replacement(lua, tmp_path, change):
    setup_recall(lua, tmp_path)
    lua.execute("active=-1; press_alt()")
    lua.execute(change)
    lua.execute("""
        local before=active
        clock.advance(300)
        assert(gestures==0 and active==before and not forced)
    """)


@pytest.mark.parametrize("selection", ['"unreadable"', "1.5", "0/0"])
def test_invalid_selection_never_reaches_native_slot_lookup(lua, tmp_path, selection):
    setup_recall(lua, tmp_path)
    lua.execute("tap()")
    lua.execute(f"function holder:GetSelectedOtomoID() return {selection} end")
    lua.execute("""
        local lookup=holder.GetOtomoIndividualHandle
        function holder:GetOtomoIndividualHandle(index)
            if not math.tointeger(index) then invalid_lookup=true end
            return lookup(self,index)
        end
        finish_return(mount,wolf)
        assert(not invalid_lookup and active==2)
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
        tap()
        check_gesture()
        tap()
        check_gesture()
        finish_return(mount,wolf)
        assert(active==-1 and selected==2)
    """)


@pytest.mark.parametrize("possessed_mount", [False, True])
def test_missing_hook_uses_the_direct_recall_without_waiting_for_an_animation(lua, tmp_path, possessed_mount):
    setup_recall(lua, tmp_path, hook_available=False)
    lua.globals().possessed_mount = possessed_mount
    lua.execute("""
        riding=true
        if possessed_mount then pc.Pawn=mount end
        function pc:IsRiding() return riding end
        function mount:GetComponentByClass() return nil end
        function player:GetComponentByClass()
            return obj({IsRiding=function() return riding end, GetOff=function(_,skip)
                if skip then riding=false end
                return true
            end})
        end
        timers[900]()
        tap()
        assert(not riding and active==-1 and gestures==0 and not timers[50])
    """)


def test_invalidated_actions_are_not_queried_after_play(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        function actions:PlayActionByType() self.IsValid=function() return false end end
        function actions:IsActiveActionType()
            if not self:IsValid() then invalid_read=true end
            return false
        end
        tap()
        assert(not invalid_read and active==-1)
    """)


def start_dismount(lua, tmp_path, *, switch=False):
    setup_recall(lua, tmp_path, direct=switch)
    lua.globals().switch = switch
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip)
            animated=not skip
            return true
        end
        function pc:IsRiding() return riding end
        if switch then
            party:Get(7).pal=mount_pal(12,"JetDragon")
            active=-1
            chord("One")
            timers[50]()
            assert(active==5 and riding)
        end
        pc.Pawn,riding=mount,true
        timers[900]()
        if switch then chord("Three") else tap() end
        assert(animated and gestures==0 and active==5 and not forced, "wait for dismount")
    """)


def test_direct_switch_waits_for_possession_and_animated_return(lua, tmp_path):
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        for i=1,10 do advance() end
        assert(gestures==0 and active==5 and not forced)
        riding,pc.Pawn=false,player
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        advance()
        check_gesture()
        for i=1,10 do advance() end
        check_gesture()
        finish_return(mount,wolf)
        assert(active==-1 and selected==2)
        advance()
        assert(active==7 and selected==2 and not riding)
        advance()
        assert(riding and active==7 and not forced)
    """)


def test_switch_waits_for_the_requested_actor_and_ride_marker(lua, tmp_path):
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        riding,pc.Pawn=false,player
        advance()
        check_gesture()
        finish_return(mount,wolf)
        local summons,rides=0,0
        function pc:ActivateCurrentOtomoNearThePlayer() summons=summons+1 end
        function holder:TryGetOtomoActorBySlotIndex(index)
            if index==7 then return flyer end
            return mount
        end
        local rider=player:GetComponentByClass()
        function rider:Ride(target) rides=rides+1 ridden=target end
        advance()
        for i=1,10 do advance() end
        assert(summons==1 and rides==0)
        active=7
        advance()
        flyer=mount
        advance()
        assert(rides==0, "the previous actor is still in the holder")
        flyer=obj({GetComponentByClass=function() return marker end})
        party:Get(7).pal.actor=flyer
        advance()
        assert(rides==0)
        marker=obj({})
        advance()
        assert(rides==1 and ridden==marker and not timers[50] and summons==1)
    """)


@pytest.mark.parametrize(
    "change",
    [
        "before_load_map()",
        'party:Get(5).pal=pal(90,"Garm")',
        'party:Get(7).pal=pal(90,"JetDragon")',
        "party=container(9) party:Get(5).pal=wolf party:Get(7).pal=pal(12,'JetDragon')",
        "pc.BP_OtomoPalHolderComponent=obj(setmetatable({}, {__index=holder}))",
        "pc.Pawn=obj({GetComponentByClass=player.GetComponentByClass})",
        "pc.bShowMouseCursor=true",
        "active=2",
        "active=nil",
    ],
)
def test_switch_cancels_if_the_return_no_longer_matches(lua, tmp_path, change):
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        riding,pc.Pawn=false,player
        advance()
        check_gesture()
        finish_return(mount,wolf)
        function pc:ActivateCurrentOtomoNearThePlayer() summoned=true end
    """)
    lua.execute(change)
    lua.execute("""
        advance()
        assert(not summoned and not riding and not forced and not timers[50])
    """)


def test_changed_target_during_dismount_leaves_original_pal_out(lua, tmp_path):
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        riding,pc.Pawn=false,player
        party:Get(7).pal=pal(90,"JetDragon")
        advance()
        assert(active==5 and not forced and gestures==0 and not timers[50])
    """)


def test_switch_survives_restart_after_control_has_already_returned(lua, tmp_path):
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        riding,pc.Pawn=false,player
        advance()
        check_gesture()
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        finish_return(mount,wolf)
        advance()
        advance()
        assert(active==7 and riding and not forced)
    """)


def test_unrelated_restart_cancels_even_if_the_rider_returns_before_polling(lua, tmp_path):
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        riding,pc.Pawn=false,player
        advance()
        check_gesture()
        pc.Pawn=obj({GetComponentByClass=player.GetComponentByClass})
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        pc.Pawn=player
        finish_return(mount,wolf)
        advance()
        assert(active==-1 and not riding and not timers[50])
    """)


@pytest.mark.parametrize("source,target", [(5, 6), (5, 7), (6, 5), (6, 7), (7, 5), (7, 6)])
@pytest.mark.parametrize("auto_mount", [True, False])
@pytest.mark.parametrize("mounted", [True, False])
def test_direct_chords_switch_deployed_mounts(lua, tmp_path, source, target, auto_mount, mounted):
    lua.execute('require("config").auto_mount=...', auto_mount)
    setup_recall(lua, tmp_path, direct=True)
    lua.execute(
        """
        local source,target,auto_mount,mounted=...
        local names={[5]="One",[6]="Two",[7]="Three"}
        party:Get(6).pal=mount_pal(11,"Serpent")
        party:Get(7).pal=mount_pal(12,"JetDragon")
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip) animated=not skip return true end
        active,riding=source,mounted
        chord(names[target])
        if riding then
            assert(animated and gestures==0)
            riding=false
            advance()
        end
        assert(gestures==1 and gesture.slot==source and not forced)
        active=-1
        advance()
        assert(active==-1, "wait for native end of action")
        finish_return(gesture.target,party:Get(source).pal)
        active=source
        advance()
        assert(active==source, "wait for holder to clear")
        active=-1
        advance()
        advance()
        assert(active==target and riding==auto_mount and selected==2 and not timers[50])
    """,
        source,
        target,
        auto_mount,
        mounted,
    )


def test_same_chord_recalls_and_invalid_destination_does_not_dismount(lua, tmp_path):
    setup_recall(lua, tmp_path, direct=True)
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff() dismounted=true return true end
        riding=true
        chord("Three")
        assert(not dismounted and gestures==0 and active==5 and not forced)
        local flyer=mount_pal(12,"JetDragon")
        party:Get(7).pal=flyer
        function flyer:TryGetIndividualParameter()
            return obj({SaveParameter={CharacterID="JetDragon", HP={Value=0}}})
        end
        chord("Three")
        assert(not dismounted and gestures==0 and active==5 and not forced)
        riding=false
        chord("One")
        check_gesture()
        finish_return(mount,wolf)
        assert(active==-1 and selected==2 and not timers[50])
    """)


@pytest.mark.parametrize("hook_available", [True, False])
def test_unavailable_animation_never_forces_a_switch(lua, tmp_path, hook_available):
    setup_recall(lua, tmp_path, hook_available=hook_available, direct=True)
    lua.execute("""
        party:Get(7).pal=mount_pal(12,"JetDragon")
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip) if skip then riding=false end return false end
        riding=true
        chord("Three")
        assert(riding and active==5 and not forced and not timers[50])
    """)


@pytest.mark.parametrize("hook_expired", [False, True])
def test_expired_switch_releases_shortcuts_and_never_resumes(lua, tmp_path, hook_expired):
    lua.globals().hook_expired = hook_expired
    start_dismount(lua, tmp_path, switch=True)
    lua.execute("""
        riding,pc.Pawn=false,player
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        advance()
        check_gesture()
        clock.advance(2950)
        -- Both deadlines are 3 s. Replay the final poll first for the opposite ordering.
        if hook_expired then advance() else
            local last=timers[50]
            timers[50]=nil
            last()
        end
        assert(not timers[50] and not forced and active==5)
        finish_return(mount,wolf)
        assert(active==(hook_expired and 2 or -1) and not riding)
        active=-1
        chord("One")
        assert(active==5)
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
        finish_return(mount,wolf)
        assert(active==-1 and selected==2, "dismount must not summon Anubis")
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


def test_stalled_dismount_never_despawns_the_controlled_pawn(lua, tmp_path):
    start_dismount(lua, tmp_path)
    lua.execute("""
        for i=1,30 do advance() end
        assert(not timers[50] and active==5 and riding and not forced)
        tap()
        assert(timers[50], "the player can retry after a timeout")
    """)


def test_refused_dismount_cannot_force_the_controlled_mount_inactive(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff() return false end
        function pc:IsRiding() return riding end
        pc.Pawn,riding=mount,true
        timers[900]()
        tap()
        assert(active==5 and riding and not forced and gestures==0)
    """)


@pytest.mark.parametrize(
    "change",
    [
        "before_load_map()",
        'party:Get(5).pal=pal(9,"Garm")',
        "active=0",
        "pc.IsRiding=nil player:GetComponentByClass().IsRiding=nil",
        "mount.IsValid=function() return false end",
        "pc.Pawn=obj({GetComponentByClass=player.GetComponentByClass})",
        "party=container(9) party:Get(5).pal=wolf",
        "pc.BP_OtomoPalHolderComponent=obj(setmetatable({}, {__index=holder}))",
        "pc.bShowMouseCursor=true",
    ],
)
def test_dismount_never_finishes_a_stale_recall(lua, tmp_path, change):
    start_dismount(lua, tmp_path)
    lua.execute("riding,pc.Pawn=false,player")
    lua.execute(change)
    lua.execute("""
        local before=active
        advance()
        assert(not timers[50] and gestures==0 and active==before and not forced)
    """)


def test_alt_is_ready_immediately_when_mount_returns_control_to_rider(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        pc.Pawn,riding=mount,true
        timers[900]()
        pc.Pawn,riding=player,false
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        tap()
        check_gesture()
    """)


@pytest.mark.parametrize("swimming,falling,expected", [(True, False, 6), (False, True, 5), (False, False, 5)])
def test_single_tap_waits_for_double_tap_in_every_terrain(lua, tmp_path, swimming, falling, expected):
    setup_recall(lua, tmp_path)
    lua.globals().swimming = swimming
    lua.globals().falling = falling
    lua.globals().expected = expected
    lua.execute("""
        active=-1
        function player:IsSwimming() return swimming end
        player.CharacterMovement=obj({IsFalling=function() return falling end})
        party:Get(6).pal=pal(12,"Serpent")
        party:Get(7).pal=pal(13,"JetDragon")
        press_alt()
        assert(active==-1 and timers[300])
        clock.advance(300)
        assert(active==expected)
        timers[50]()
        active,riding=-1,false
        press_alt()
        press_alt()
        clock.advance(300)
        assert(active==7)
    """)


def test_second_press_reserves_flight_even_with_grapple_disabled(lua, tmp_path):
    lua.execute('require("config").grapple_hold_ms=false')
    setup_recall(lua, tmp_path)
    lua.execute("""
        active=-1
        party:Get(7).pal=pal(13,"JetDragon")
        press_alt()
        keys.LeftAlt=true sample()
        clock.advance(300)
        assert(active==-1)
        keys.LeftAlt=false sample()
        assert(active==7)
    """)


def test_empty_ground_slot_never_falls_back_to_flight_on_single_tap(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        party:Get(5).pal,party:Get(7).pal,active=nil,pal(13,"JetDragon"),-1
        press_alt()
        clock.advance(300)
        assert(active==-1)
        press_alt()
        press_alt()
        assert(active==7)
    """)


def test_alt_is_ready_as_soon_as_player_possesses_mount(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip) animated=not skip return true end
        function pc:IsRiding() return riding end
        pc.Pawn,riding=mount,true
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        tap()
        assert(animated and active==5 and not forced)
    """)


@pytest.mark.parametrize("source", [5, 6])
@pytest.mark.parametrize("mounted", [False, True])
@pytest.mark.parametrize("auto_mount", [False, True])
def test_double_alt_switches_after_native_return(lua, tmp_path, source, mounted, auto_mount):
    lua.execute('require("config").auto_mount=...', auto_mount)
    setup_recall(lua, tmp_path)
    lua.execute(
        """
        local source,mounted,auto_mount=...
        party:Get(6).pal=mount_pal(11,"Serpent")
        party:Get(7).pal=mount_pal(12,"JetDragon")
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip) animated=not skip return true end
        active,riding=source,mounted
        press_alt()
        assert(not animated and gestures==0 and timers[300])
        keys.LeftAlt=true sample()
        clock.advance(300)
        assert(not animated and gestures==0)
        keys.LeftAlt=false sample()
        if mounted then
            assert(animated)
            riding=false
            advance()
        end
        assert(gestures==1 and gesture.slot==source)
        finish_return(gesture.target,party:Get(source).pal)
        advance()
        advance()
        assert(active==7 and riding==auto_mount and selected==2 and not forced)
    """,
        source,
        mounted,
        auto_mount,
    )


@pytest.mark.parametrize("change", ["party:Get(5).pal=mount_pal(15,'Garm')", "active=-1", "pc.bShowMouseCursor=true"])
@pytest.mark.parametrize("double", [False, True])
def test_pending_recall_cancels_when_context_changes(lua, tmp_path, change, double):
    setup_recall(lua, tmp_path)
    lua.execute('party:Get(7).pal=mount_pal(12,"JetDragon"); press_alt()')
    lua.execute(change)
    if double:
        lua.execute("press_alt()")
    lua.execute("clock.advance(300); assert(gestures==0 and not forced and active~=7)")


@pytest.mark.parametrize("destination", ["nil", 'mount_pal(12,"Garm")'])
def test_double_alt_rejects_unavailable_flight_before_dismount(lua, tmp_path, destination):
    setup_recall(lua, tmp_path)
    lua.execute(f"party:Get(7).pal={destination}")
    lua.execute("""
        local rider=player:GetComponentByClass()
        function rider:GetOff() dismounted=true return true end
        riding=true
        press_alt() press_alt()
        clock.advance(300)
        assert(not dismounted and riding and active==5 and gestures==0 and not forced)
    """)


def test_double_alt_on_flying_mount_only_recalls_once(lua, tmp_path):
    setup_recall(lua, tmp_path)
    lua.execute("""
        party:Get(7).pal,active=mount_pal(12,"JetDragon"),7
        press_alt() press_alt()
        assert(gestures==1 and gesture.slot==7)
        finish_return(gesture.target,party:Get(7).pal)
        clock.advance(300)
        assert(active==-1 and gestures==1 and not timers[50])
    """)


def start_summon(lua, tmp_path, *, auto_mount=True):
    lua.globals().auto = auto_mount
    lua.execute('require("config").auto_mount=auto')
    setup_recall(lua, tmp_path, direct=True)
    lua.execute("""
        active,rides,summons=-1,0,0
        local rider=player:GetComponentByClass()
        function rider:Ride(target) rides,ridden,riding=rides+1,target,true end
        function pc:IsRiding() return riding end
        local activate=pc.ActivateCurrentOtomoNearThePlayer
        function pc:ActivateCurrentOtomoNearThePlayer() summons=summons+1 return activate(self) end
        marker=obj({})
        ready=obj({GetComponentByClass=function() return marker end})
        spawned_actor=ready
        function wolf:TryGetIndividualActor() return spawned_actor end
        function holder:TryGetOtomoActorBySlotIndex() return spawned_actor end
    """)


@pytest.mark.parametrize("required", [True, False])
def test_saddle_setting_gates_summoning_without_removing_the_assignment(lua, tmp_path, required):
    scripts = setup_host(lua, tmp_path)
    lua.eval('require("config")').require_saddle = required
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.execute("""
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        bindings[72]()
        assert(party:Get(5).pal==wolf and box:Get(0):IsEmpty())
    """)
    assert lua.globals().active == (-1 if required else 5)


@pytest.mark.parametrize("native_count", [True, False])
def test_summon_and_flight_hint_check_only_the_required_saddle_when_possible(lua, tmp_path, native_count):
    scripts = setup_host(lua, tmp_path)
    lua.execute('require("config").require_saddle=true')
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.globals().native_count = native_count
    lua.execute("""
        local scans,owned=0,{}
        local bag=obj({ItemSlotArray={ForEach=function(_,visit)
            scans=scans+1
            for id in pairs(owned) do
                visit(1,obj({GetStackCount=function() return 1 end,
                    GetItemId=function() return {StaticId=id} end}))
            end
        end}})
        if native_count then
            function bag:GetItemStackCount(id) return owned[id] or 0 end
        end
        function pc.PlayerState:GetInventoryData()
            return obj({GetContainerFromInventoryType=function() return bag end})
        end
        party:Get(5).pal,box:Get(0).pal=wolf,nil
        party:Get(7).pal=pal(12,"JetDragon")
        owned.SkillUnlock_JetDragon=1
        bindings[72]()
        assert(active==-1, "flight saddle must not unlock ground")
        owned.SkillUnlock_Garm=1
        bindings[72]()
        assert(active==5)
        local function hint()
            local ctx=require("SmartUtilities.ue4ss_adapter").get_context()
            local cfg={base_party_size=5,progression="free",require_saddle=true}
            return require("SmartUtilities.deployed_hud").target(ctx,cfg).double
        end
        assert(hint())
        owned.SkillUnlock_JetDragon=nil
        assert(not hint())
        assert(not native_count or scans==0, "enumerated the essential inventory "..scans.." times")
    """)


def test_summon_mounts_as_soon_as_the_pal_is_ready(lua, tmp_path):
    start_summon(lua, tmp_path)
    lua.execute("""
        chord("One")
        assert(active==5 and rides==0 and not timers[350])
        local reads=0
        local other=obj({GetComponentByClass=function() return obj({}) end})
        function holder:TryGetOtomoActorBySlotIndex()
            reads=reads+1
            return reads==1 and ready or other
        end
        advance()
        assert(rides==1 and ridden==marker and summons==1 and not timers[50])
    """)


def test_summon_waits_for_a_late_actor_and_ride_marker(lua, tmp_path):
    start_summon(lua, tmp_path)
    lua.execute("""
        spawned_actor=nil
        chord("One")
        for i=1,10 do advance() end
        assert(rides==0)
        spawned_actor,marker=ready,nil
        advance()
        assert(rides==0)
        marker=obj({})
        advance()
        assert(rides==1 and ridden==marker and summons==1 and not timers[50])
    """)


def test_summon_stops_waiting_for_a_pal_that_never_appears(lua, tmp_path):
    start_summon(lua, tmp_path)
    lua.execute("""
        spawned_actor=nil
        chord("One")
        for i=1,30 do advance() end
        assert(not timers[50] and rides==0 and summons==1)
        spawned_actor=ready
        chord("One")
        assert(gestures==1, "the next shortcut must work after the timeout")
    """)


@pytest.mark.parametrize(
    "change",
    [
        "before_load_map()",
        "riding=true",
        "active=2",
        "pc.bShowMouseCursor=true",
        'party:Get(5).pal=mount_pal(90,"Garm") spawned_actor=party:Get(5).pal.actor',
        "pc.Pawn=obj({GetComponentByClass=player.GetComponentByClass})",
    ],
)
def test_summon_never_mounts_after_the_situation_changed(lua, tmp_path, change):
    start_summon(lua, tmp_path)
    lua.execute("chord('One')")
    lua.execute(change)
    lua.execute("""
        advance()
        assert(rides==0 and summons==1 and not timers[50])
    """)


def test_summon_without_auto_mount_leaves_the_next_action_free(lua, tmp_path):
    start_summon(lua, tmp_path, auto_mount=False)
    lua.execute("""
        chord("One")
        assert(active==5 and not timers[50] and not timers[350] and rides==0)
        chord("One")
        assert(gestures==1)
    """)


def test_second_press_reserves_the_tap_and_replaced_mount_cancels_both_actions(lua):
    lua.execute("""
        local timer
        local engine={
            movement=function() return {spawned=5,riding=true} end,
            mount_candidate=function() return {stable_id="original"} end,
            same_deployed_pal=function(_,_,id) assert(id=="original") return false end,
            mount_recall=function() return function() error("unexpected recall") end end,
        }
        local mounts=require("SmartUtilities.mounts").new(engine,{utility_pals=true,double_tap_ms=300},5,{
            later=function(_,fn) timer=fn end,
        })
        mounts.smart({})
        local first=assert(mounts.take_tap())
        timer()
        mounts.smart({},first)
        assert(not mounts.take_tap())
    """)


def test_only_dismount_allows_the_original_rider_to_repossess(lua):
    lua.execute("""
        local mounts=require("SmartUtilities.mounts").new({},{},5,{})
        local ctx={world="world",player="player",controller_id=1,token=2,holder_id=3,pawn_id=4}
        local scope=require("SLib.session").capture(ctx,"holder_id")
        local ticket={scope=scope,dismount=true,pawn=5}
        ctx.pawn_id=5
        assert(mounts.continues(ticket,ctx))
        assert(not mounts.continues({scope=scope},ctx))
        ctx.pawn_id=6
        assert(not mounts.continues(ticket,ctx))
        ctx.pawn_id,ctx.holder_id=5,9
        assert(not mounts.continues(ticket,ctx))
    """)
