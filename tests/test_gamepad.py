import pytest


def start_stick(lua, tmp_path, hold):
    from test_pickaxe import start

    start(lua, tmp_path)
    lua.globals().dash_hold = hold
    lua.execute("""
        local find = FindFirstOf
        local options = obj({GetPadSettings=function() return {bIsDashHold=dash_hold} end})
        function FindFirstOf(n) if n=="PalOptionSubsystem" then return options end return find(n) end
        local now=0
        os.clock=function() return (now+(lag or 0))/1000 end
        function pc:GetGameTimeSinceCreation() return now/1000 end
        function stick(ms,down)
            now=now+ms
            keys.Gamepad_LeftThumbstick=down
            sample()
        end
        function frames(ms,down)
            for i=1,ms,16 do stick(16,down) end
        end
        stick(10,false)
    """)


@pytest.mark.parametrize("hold", [True, False])
def test_playable_stick_calls_recalls_and_flies(lua, tmp_path, hold):
    start_stick(lua, tmp_path, hold)
    lua.execute("""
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
        mount_gesture()
        assert(active==5 and not timers[300])
        timers[350]()
        assert(riding)
        mount_gesture()
        assert(active==-1 and not riding)
        stick(20,true) stick(80,false) stick(120,true) stick(80,false)
        assert(active==7)
    """)


@pytest.mark.parametrize("hold", [True, False])
@pytest.mark.parametrize("first,second", [(208, 80), (80, 208), (96, 96)])
def test_stick_double_click_with_uneven_clicks(lua, tmp_path, hold, first, second):
    start_stick(lua, tmp_path, hold)
    lua.globals().first, lua.globals().second = first, second
    lua.execute("""
        frames(first,true)
        frames(96,false)
        frames(second,true)
        frames(32,false)
        assert(active==7, "Air not summoned, slot="..active)
    """)


def test_medium_single_click_still_sprints(lua, tmp_path):
    start_stick(lua, tmp_path, True)
    lua.execute("""
        frames(224,true) frames(480,false)
        assert(active==-1)
        frames(80,true) frames(416,false)
        assert(active==5)
    """)


@pytest.mark.parametrize("hold", [True, False])
def test_stick_uses_input_frame_time_during_slow_sprint_frames(lua, tmp_path, hold):
    start_stick(lua, tmp_path, hold)
    lua.execute("""
        lag=191 stick(13,true)
        lag=19 stick(230,false)
        lag=0 stick(94,false)
        lag=220 stick(17,true)
        lag=18 stick(225,false)
        assert(active==7, "Slow press frame pushed the second click past the deadline")
    """)


@pytest.mark.parametrize("hold", [True, False])
def test_sprint_or_a_long_gap_does_not_count_as_a_double_click(lua, tmp_path, hold):
    start_stick(lua, tmp_path, hold)
    lua.execute("""
        frames(320,true) frames(64,false)
        frames(208,true) frames(352,false)
        frames(208,true) frames(352,false)
        assert(active==-1)
    """)


def test_stick_release_and_repress_in_one_frame(lua, tmp_path):
    start_stick(lua, tmp_path, False)
    lua.execute("""
        function pc:WasInputKeyJustPressed(key) return edge and key.KeyName=="Gamepad_LeftThumbstick" end
        function pc:WasInputKeyJustReleased(key) return edge and key.KeyName=="Gamepad_LeftThumbstick" end
        frames(96,true)
        edge=true stick(16,true) stick(0,true) edge=false
        frames(96,true) frames(32,false)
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

    setup_prompt(lua, tmp_path)
    pad_controls(lua)
    lua.execute("""
        controls(true,false)
        assert(not swap_guard)
        controls(false,false)
        assert(active==-1 and not aim_guard)
        target=rock frames()
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local snapshot, reads=adapter.tool_snapshot, 0
        adapter.tool_snapshot=function(...)
            reads=reads+1
            return snapshot(...)
        end
        controls(true,false)
        adapter.tool_snapshot=snapshot
        assert(swap_guard and reads==1, "Loadout reads on Y: "..reads)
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


def test_y_toggles_grapple_repeatedly_during_one_aim(lua, tmp_path):
    from test_grapple_aim import setup_grapple

    setup_grapple(lua, tmp_path)
    pad_controls(lua)
    lua.execute("""
        function shooter:StartAim()
            assert(keys.Gamepad_LeftTrigger)
            aimed=true
        end
        aimed=true
        controls(false,true)
        for i=1,2 do
            controls(true,true) settle() sample() sample()
            assert(aimed and loadout:Get(index).item==grapple)
            controls(false,true)
            controls(true,true) settle() sample() sample()
            assert(aimed and index==original and swap_guard)
            controls(false,true)
        end
        controls(false,false) settle() sample()
        restored()
        assert(not swap_guard and not palette_guard and not aim_guard)
        loadout:Get(6).item=nil
        aimed=true
        controls(false,true) controls(true,true)
        assert(aimed and not swap_guard and not palette_guard and not aim_guard)
    """)


def test_native_cycle_filter_starts_with_tools(lua, tmp_path):
    from test_direct_tools import direct_loadout

    lua.execute("""
        starts=0
        package.loadlib=function(_,name)
            return function(arg)
                if name=="su_palette" then starts=starts+1 end
                return arg
            end
        end
    """)
    direct_loadout(lua, tmp_path)
    assert lua.globals().starts == 1


def test_palette_cycles_equipped_slots_and_checks_identity(lua):
    lua.execute("""
        local palette=require("SmartUtilities.gamepad_ui")
        local state={address=123, direct=true, size=10, index=0, items={
            [6]={name="GrapplingGun4",id="g"}, [7]={},
            [8]={name="Axe_Steal",id="a"}, [9]={name="FishingRod_03_1",id="f"}}}
        local page=palette.page(state)
        assert(not page.start_tools)
        state.index=8
        local equipped=palette.page(state)
        assert(equipped.start_tools and equipped.index==2)
        state.index=0
        assert(page:choice(state)=="grapple")
        page:move(-1)
        assert(page:choice(state)=="rod")
        page:move(1) page:move(1)
        assert(page:choice(state)=="axe")
        state.index=8
        assert(not page:choice(state))
        state.index=0 state.items[8].id="other"
        assert(not page:choice(state))
        state.items[8].id="a" state.address=456
        assert(not page:choice(state))
    """)


@pytest.mark.parametrize("cancel", [True, False])
def test_keyboard_page_uses_v_release_and_cancels_master_gestures(lua, tmp_path, cancel):
    from test_grapple_aim import setup_grapple

    setup_grapple(lua, tmp_path)
    pad_controls(lua)
    lua.globals().cancel = cancel
    lua.execute("""
        local panel=FindAllOf("WBP_Ingame_WeaponChange_C")[1]
        function panel:GetOuter() return self end
        function panel:EnableWeaponChangeList() wheel=true end
        function panel:DisableWeaponChangeList() wheel=false end
        local ui=require("SmartUtilities.gamepad_ui")
        function ui.page()
            return {
                sample=function(self) self.rows={} return true end,
                choice=function() return "grapple" end,
                close=function() closed=true end
            }
        end
        keys.LeftAlt=true sample()
        keys.V=true sample()
        assert(wheel and swap_guard)
        if timers[350] then timers[350]() end
        keys.LeftAlt=false sample()
        assert(wheel and index==original and not aimed)
        keys.Escape=cancel sample()
        if cancel then
            assert(closed and not wheel)
            local find=FindAllOf
            local menu=obj({CurrentTabType=7,GetOwningPlayer=function() return pc end,
                IsVisible=function() return true end,Close=function() options_closed=true end,
                CurrentContentWidget=obj({GetClass=function() return {
                    GetFName=function() return {ToString=function() return "WBP_MenuESC_C" end} end
                } end})})
            function FindAllOf(n)
                if n=="WBP_InGameMainMenu_C" then return {menu} end
                return find(n)
            end
            keys.Escape=false sample()
            assert(options_closed, "Palworld handles Escape on release")
        end
        keys.V=false sample()
        keys={} sample() settle()
        assert(not wheel and not swap_guard and closed)
        if cancel then restored() else assert(loadout:Get(index).item==grapple) end
        assert(not timers[300] and not aimed and active==-1)
    """)


def test_palette_key_uses_existing_master_without_replacing_a_slot(lua):
    lua.execute("""
        local pad=require("SmartUtilities.gamepad")
        local cfg={utility_tools=true,master_key="LEFT_CONTROL",linked={axe="Three"},physical={}}
        pad:configure(cfg, "THREE")
        assert(not cfg.linked.palette and cfg.linked.axe=="Three")
        pad:configure(cfg, false)
        assert(not cfg.linked.palette)
        pad:configure(cfg, "j")
        assert(cfg.linked.palette=="J" and cfg.physical.palette=="J")
    """)


def test_tool_page_refreshes_native_timer_and_exits_on_left(lua):
    lua.execute("""
        local ui=require("SmartUtilities.gamepad_ui")
        local shortcuts=require("SLib.shortcuts")
        local held={}
        shortcuts.held=function(_,name) return held[name] or false end
        local function widget(id)
            return {IsValid=function() return true end, GetAddress=function() return id end}
        end
        local ctx={pc=widget(1),pawn_id=2}
        local panel=widget(3)
        panel.VerticalBox_List=widget(4)
        function panel:GetOwningPlayer() return ctx.pc end
        panel.BoundLoadoutConatiner=widget(5)
        function panel:GetOuter() return self end
        function panel:ResetDisableWeaponChangeTimer() self.refreshed=true end
        local state={address=5,pawn=2,direct=true,size=10,index=0,items={
            [6]={name="GrapplingGun4",id="g"}, [7]={name="Pickaxe_Steal",id="p"}}}
        local page=ui.page(state)
        page.panel=panel
        local function row(id)
            local w=widget(id)
            function w:GetParent() return panel.VerticalBox_List end
            function w:AnmEvent_Focus() self.focused=true end
            function w:AnmEvent_Unfocus() self.focused=false end
            function w:RemoveFromParent() self.removed=true end
            return w
        end
        page.rows,page.hidden={row(6),row(7)},{}
        local events={}
        function RegisterHook(path, fn) events[path:match("OnInputAction_(.*)")]=fn end
        page:listen()
        events.NextWeapon(widget(100))
        events.NextWeapon(panel)
        assert(page:sample(ctx) and page:sample(ctx))
        assert(page:choice(state)=="pickaxe" and page.rows[2].focused)
        events.PrevWeapon(panel)
        assert(page:choice(state)=="grapple")
        local poll=shortcuts.held
        page.keyboard=true
        shortcuts.held=function() error("Keyboard palette polled the D-pad") end
        assert(page:sample(ctx) and page.rows[1].focused)
        page.keyboard=false
        shortcuts.held=poll
        held.Gamepad_DPad_Left=true
        assert(page:sample(ctx, {tool_snapshot=function() return state end}) and not page.rows and panel.refreshed)
    """)


def test_playable_y_selects_the_riders_rod(lua, tmp_path):
    from test_context_tools import setup_fishing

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


@pytest.mark.parametrize("blocked", ["cast", "battle", "unknown", "missing", None])
def test_trigger_then_y_only_interrupts_idle_rod_aim(lua, tmp_path, blocked):
    from test_grapple_aim import setup_grapple

    setup_grapple(lua, tmp_path)
    pad_controls(lua)
    lua.globals().blocked = blocked
    lua.execute("""
        local rod=item("FishingRod_03_1",567)
        loadout:Get(index).item=rod
        local f=pc.Pawn.FishingComponent
        function f:IsFishing() return blocked=="cast" end
        function f:IsCatchBattle()
            if blocked=="unknown" then error("unavailable") end
            return blocked=="battle"
        end
        if blocked=="missing" then loadout:Get(6).item=nil end
        function shooter:EndAim()
            ends=ends+1
            aimed,aiming=false,false
        end
        function shooter:StartAim()
            aimed=true
            aiming=loadout:Get(index).item==rod
        end
        remember()
        aimed,aiming=true,true
        controls(false,true)
        assert(aiming and ends==0)
        controls(true,true) controls(false,true) settle() sample() sample()
        if blocked then
            assert(aiming and ends==0 and loadout:Get(index).item==rod)
            return
        end
        assert(aimed and not aiming and loadout:Get(index).item==grapple)
        controls(true,true) settle() sample() sample()
        assert(not aiming, "bait UI must not consume Y release")
        controls(false,true) settle() sample() sample()
        assert(aiming and loadout:Get(index).item==rod)
        controls(true,true) controls(false,true) settle() sample() sample()
        assert(aimed and not aiming and loadout:Get(index).item==grapple)
        controls(false,false) settle() sample()
        restored()
    """)
