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
        timers[50]()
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


def count_contexts(lua):
    lua.execute("""
        contexts=0
        local all=FindAllOf
        function FindAllOf(name)
            if name=="PalPlayerController" then contexts=contexts+1 end
            return all(name)
        end
        frames(320,false)
        contexts=0
    """)


def test_debug_separates_stick_checks_from_native_summon_and_ride(lua, tmp_path):
    lua.execute('require("config").debug=true')
    start_stick(lua, tmp_path, False)
    lua.execute("""
        local messages={}
        print=function(msg) messages[#messages+1]=msg end
        local activate=pc.ActivateCurrentOtomoNearThePlayer
        function pc:ActivateCurrentOtomoNearThePlayer() lag=74 activate(self) end
        local rider=pc.Pawn:GetComponentByClass()
        function rider:Ride() lag=lag+21 riding=true end
        frames(400,true)
        timers[50]()
        local trace=table.concat(messages)
        assert(trace:find("Mount timing LS",1,true),trace)
        assert(trace:find("activate=74 ms",1,true),trace)
        assert(trace:find("ride=21 ms",1,true),trace)
        assert(active==5 and riding)
    """)


@pytest.mark.parametrize(
    "hold,gesture,checks,slot",
    [
        (True, "frames(96,true) frames(400,false)", 1, 5),
        (True, "frames(96,true) frames(96,false) frames(96,true) frames(32,false)", 1, 7),
        (False, "frames(96,true) frames(96,false) frames(96,true) frames(32,false)", 1, 7),
        (False, "frames(400,true) frames(32,false)", 1, 5),
        (True, "frames(2000,true) frames(400,false)", 0, -1),
        (False, "frames(96,true) frames(400,false)", 0, -1),
    ],
)
def test_stick_rebuilds_the_context_only_before_acting(lua, tmp_path, hold, gesture, checks, slot):
    start_stick(lua, tmp_path, hold)
    count_contexts(lua)
    lua.execute(gesture)
    assert (lua.globals().contexts, lua.globals().active) == (checks, slot)


STICK_CANCELS = {
    "cursor": ("pc.bShowMouseCursor=true", "pc.bShowMouseCursor=false"),
    "construction": ("pc.isOpenConstructionMenu=true", "pc.isOpenConstructionMenu=false"),
    "overlay": ("pc.MyHUD=obj({IsAnyOverlayUIActive=function() return true end})", "pc.MyHUD=nil"),
    "pawn": ("old=pc.Pawn pc.Pawn=obj(setmetatable({},{__index=old}))", "pc.Pawn=old"),
    "dead": ("function pc.Pawn:IsDead() return true end", "pc.Pawn.IsDead=nil"),
    "sprint": ("dash_hold=not dash_hold", "dash_hold=not dash_hold"),
    "master": ("keys.LeftAlt=true", "keys.LeftAlt=false"),
    "layout": ("size=party.Num function party:Num() return 5 end", "party.Num=size"),
    "map": ("before_load_map()", ""),
}


@pytest.mark.parametrize("down", [True, False])
@pytest.mark.parametrize("cancel", STICK_CANCELS)
def test_stick_drops_a_gesture_interrupted_between_full_checks(lua, tmp_path, down, cancel):
    start_stick(lua, tmp_path, True)
    begin, undo = STICK_CANCELS[cancel]
    lua.globals().down = down
    lua.execute("frames(48,true) if not down then frames(48,false) end")
    lua.execute(f"{begin} stick(16,down) {undo}")
    lua.execute("""
        frames(48,down) frames(480,false)
        assert(active==-1, "a cancelled click must not act later")
    """)


@pytest.mark.parametrize("on_press", [True, False])
@pytest.mark.parametrize("name", ["EditableText", "BP_PalArenaWorldSubsystem_C", "PalHUDService"])
def test_stick_checks_chat_arena_and_overlays(lua, tmp_path, name, on_press):
    start_stick(lua, tmp_path, True)
    lua.globals().name = name
    lua.globals().on_press = on_press
    lua.execute("""
        if not on_press then frames(96,true) frames(96,false) end
        local all,first=FindAllOf,FindFirstOf
        local function yes() return true end
        function FindAllOf(n)
            if n==name then return {obj({HasKeyboardFocus=yes})} end
            return all(n)
        end
        function FindFirstOf(n)
            if n~=name then return first(n) end
            local battle=obj({GetFullName=function() return "BP_ArenaSequence_InBattle_C" end})
            local sequencer=obj({GetCurrentSequence=function() return battle end})
            return obj({IsAnyOverlayUIActive=yes,GetLocalPlayerSequencer=function() return sequencer end})
        end
        if on_press then
            stick(16,true)
            FindAllOf,FindFirstOf=all,first
            frames(80,true)
        end
        frames(480,false)
        assert(active==-1)
    """)


def test_stick_works_when_the_hud_cannot_report_overlays(lua, tmp_path):
    start_stick(lua, tmp_path, True)
    lua.execute("""
        pc.MyHUD=obj({})
        frames(96,true) frames(400,false)
        assert(active==5)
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
        function pc:IsSelectingBullet() return wheel and not preview end
        local find=FindAllOf
        local palette=obj({GetOwningPlayer=function() return pc end,IsActivated=function() return wheel==true end})
        function palette:GetOuter() return self end
        function palette:EnableWeaponChangeList() wheel=true end
        function palette:DisableWeaponChangeList() wheel=false end
        function FindAllOf(n)
            if n=="WBP_Ingame_WeaponChange_C" then return {palette} end
            return find(n)
        end
        local clock=0
        function pc:GetGameTimeSinceCreation() return clock/1000 end
        function controls(top,trigger,ms)
            clock=clock+(ms or 0)
            keys[y],keys[lt]=top,trigger
            sample()
        end
        function hold_y()
            controls(true,true)
            controls(true,true,350)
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


def setup_direct_prompt(lua, tmp_path):
    from test_context_tools import setup_prompt
    from test_direct_tools import enable_direct_selection

    setup_prompt(lua, tmp_path)
    enable_direct_selection(lua)
    pad_controls(lua)


def test_y_switches_directly_between_suggested_tools(lua, tmp_path):
    setup_direct_prompt(lua, tmp_path)
    lua.execute("""
        for n,resource in ipairs({tree,rock,tree,rock}) do
            target=resource frames()
            controls(true,false)
            assert(swap_guard, "Unreserved tap "..n)
            controls(false,false,80) settle()
            assert(not swap_guard and index==(resource==tree and 8 or 7))
            assert(selections==n and exchanges==0)
        end
        controls(true,false)
        assert(not swap_guard)
        controls(false,false) settle()
        assert(selections==4)
        toggle("Two")
        assert(index==1 and selections==5)
    """)


def test_y_during_keyboard_preview_keeps_the_suggestion_until_a_real_hold(lua, tmp_path):
    setup_direct_prompt(lua, tmp_path)
    lua.execute("""
        toggle("Two")
        target=tree frames()
        wheel,preview=true,true
        controls(true,false)
        controls(true,false,40)
        assert(swap_guard and not palette_guard)
        controls(false,false,40) settle()
        assert(index==8 and not swap_guard)

        target=rock frames()
        controls(true,false)
        assert(swap_guard)
        preview=false
        controls(true,false,450)
        wheel=false controls(false,false) settle()
        assert(index==8 and not swap_guard)
    """)


@pytest.mark.parametrize("change", ["lost", "different_resource", "different_tree", "missing_tool"])
def test_y_cancels_a_stale_suggestion_on_release(lua, tmp_path, change):
    setup_direct_prompt(lua, tmp_path)
    lua.execute(
        """
        local change=...
        toggle("Two")
        target=tree frames()
        controls(true,false)
        assert(swap_guard)
        if change=="lost" then target=nil
        elseif change=="different_resource" then target=rock
        elseif change=="different_tree" then instance=2
        elseif change=="missing_tool" then loadout:Get(8).item=nil end
        controls(false,false,80) settle()
        assert(not swap_guard and index==7 and selections==1)
    """,
        change,
    )


@pytest.mark.parametrize("case", ["empty_slot", "multicutter", "no_target", "aiming", "palette"])
def test_y_leaves_native_controls_available_with_a_tool_in_hand(lua, tmp_path, case):
    setup_direct_prompt(lua, tmp_path)
    lua.execute(
        """
        local case=...
        if case=="multicutter" then
            backpack()
            bag:Get(0).item=item("LaserMiningTool",811)
            choose(7,-1)
        elseif case=="empty_slot" then
            backpack()
            choose(8,nil)
        end
        toggle("Two")
        assert(index==7)
        if case~="no_target" then target=tree end
        frames()
        controls(true,case=="aiming")
        if case=="palette" then
            assert(swap_guard)
            wheel=true controls(true,false,450)
        end
        assert(not swap_guard)
        wheel=false controls(false,case=="aiming") settle()
        assert(not swap_guard and index==7 and selections==1)
    """,
        case,
    )


def test_aimed_tap_leaves_weapon_change_to_palworld(lua, tmp_path):
    from test_grapple_aim import setup_grapple

    setup_grapple(lua, tmp_path, direct=True)
    pad_controls(lua)
    lua.execute("""
        aimed=true
        controls(false,true)
        controls(true,true)
        controls(true,true,349)
        assert(not swap_guard and not aim_guard and aimed and index==original)
        controls(false,true,1)
        settle()
        assert(index==original and aimed and not swap_guard and not palette_guard)
        controls(true,false)
        controls(false,true,400)
        settle()
        assert(index==original and aimed and not aim_guard)
    """)


def test_controller_uses_configured_grapple_delay(lua, tmp_path):
    from test_grapple_aim import setup_grapple

    lua.execute('require("config").grapple_hold_ms=475')
    setup_grapple(lua, tmp_path, direct=True)
    pad_controls(lua)
    lua.execute("""
        aimed=true
        hold_y()
        controls(true,true,124)
        assert(not swap_guard and not aim_guard and index==original)
        controls(true,true,1)
        settle() sample()
        assert(swap_guard and aim_guard and index==6)
        controls(false,false) settle() sample()
        restored()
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
        hold_y()
        controls(false,true)
        settle() sample() sample()
        assert(aimed and starts==1)
        controls(false,false)
        settle() sample()
        restored()
        assert(not swap_guard and not aim_guard and not palette_guard)

        controls(true,false) hold_y()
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


@pytest.mark.parametrize(
    "gesture",
    [
        "aimed=true hold_y()",
        "aimed=true controls(false,true) assert(aimed and not aim_guard) hold_y()",
        "controls(true,false) wheel=true controls(true,false) hold_y() wheel=false",
    ],
    ids=["simultaneous", "aim-first", "palette"],
)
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
            hold_y() settle() sample() sample()
            assert(aimed and loadout:Get(index).item==grapple)
            controls(false,true)
            controls(true,true) settle() sample() sample()
            assert(swap_guard and loadout:Get(index).item==grapple)
            controls(false,true) settle() sample() sample()
            assert(aimed and index==original and not swap_guard)
        end
        controls(false,false) settle() sample()
        restored()
        assert(not swap_guard and not palette_guard and not aim_guard)
        loadout:Get(6).item=nil
        aimed=true
        controls(false,true) hold_y()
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


def setup_scroll(lua, tmp_path):
    from test_grapple_aim import setup_grapple

    setup_grapple(lua, tmp_path, direct=True)
    pad_controls(lua)
    lua.execute("""
        local schedule=ExecuteInGameThreadWithDelay
        polls={}
        function ExecuteInGameThreadWithDelay(ms,fn)
            if ms==1 then table.insert(polls,fn) else schedule(ms,fn) end
        end
        local notch
        function pc:WasInputKeyJustPressed(key) return key.KeyName==notch end
        function scroll(key)
            local callbacks=polls
            polls,notch={},key
            for _,poll in ipairs(callbacks) do poll() end
            notch=nil
            sample() settle() sample()
        end
    """)


@pytest.mark.parametrize("aim", [False, True])
def test_alt_scroll_selects_equipped_tools_and_releases_weapon_cycle(lua, tmp_path, aim):
    setup_scroll(lua, tmp_path)
    lua.globals().aim = aim
    lua.execute("""
        if aim then hold() assert(aimed) else keys.LeftAlt=true sample() end
        assert(swap_guard)
        scroll("MouseScrollDown")
        assert(index==7 and not aimed and ends==(aim and 1 or 0))
        scroll("MouseScrollUp")
        assert(index==6 and not aimed)
        timers[350]()
        release()
        assert(not swap_guard and not aimed and index==6 and not timers[300])
        index=2 sample()
        assert(index==2 and active==-1)
    """)


def keyboard_panel(lua):
    lua.execute("""
        local shortcuts=require("SLib.shortcuts")
        local held=shortcuts.held
        function shortcuts.held(owner, key)
            assert(not key:find("Gamepad_DPad_"),"Keyboard preview polled the D-pad")
            return held(owner, key)
        end
        local panel=FindAllOf("WBP_Ingame_WeaponChange_C")[1]
        panel.BoundLoadoutConatiner=loadout
        function panel:GetParent() return pc end
        function panel:ResetDisableWeaponChangeTimer() end
        local box=obj({GetChildrenCount=function() return 0 end, AddChild=function() end})
        panel.VerticalBox_List=box
        local widgets=require("SLib.widgets")
        local blueprint=widgets.blueprint
        function widgets.blueprint(owner,asset)
            if not asset:find("WeaponChangeList") then return blueprint(owner,asset) end
            local row=obj({Text_WeaponName={GetParent=function() return {WidthOverride=0} end},
                WBP_PlayerInputKeyGuideIcon_4={SetVisibility=function() end,
                    Image_32={SetBrushFromTexture=function() end,SetVisibility=function() end}}})
            function row:GetParent() return box end
            function row:ForceLayoutPrepass() end
            function row:SetWeaponSlot(slot) self.slot=slot end
            function row:AnmEvent_Focus() focused=self.slot end
            function row:AnmEvent_Unfocus() focused=nil end
            function row:RemoveFromParent() if focused==self.slot then focused=nil end end
            return row
        end
    """)


def test_hold_without_grapple_previews_tools_without_summoning(lua, tmp_path):
    setup_scroll(lua, tmp_path)
    keyboard_panel(lua)
    lua.execute("""
        loadout:Get(4).item=nil
        choose(6,nil)
        local panel=FindAllOf("WBP_Ingame_WeaponChange_C")[1]
        panel.BoundLoadoutConatiner=nil
        function panel:EnableWeaponChangeList()
            wheel,self.BoundLoadoutConatiner=true,loadout
        end
        hold()
        assert(wheel and focused==loadout:Get(7) and index==original and not aimed)
        release()
        assert(not timers[300] and not swap_guard and index==original)
        wheel=false sample()
        assert(not focused)
    """)


def test_alt_v_no_longer_opens_a_keyboard_page(lua, tmp_path):
    setup_scroll(lua, tmp_path)
    keyboard_panel(lua)
    lua.execute("""
        keys.LeftAlt=true sample()
        keys.V=true sample() sample()
        assert(not wheel and not focused)
        keys={} sample()
        assert(not swap_guard)
    """)


def test_scrolling_with_only_the_grapple_stops_aim_without_stowing(lua, tmp_path):
    setup_scroll(lua, tmp_path)
    lua.execute("""
        loadout:Get(4).item=nil
        choose(7,nil)
        assert(loadout:Get(4).item==pick)
        hold()
        assert(aimed)
        scroll("MouseScrollDown")
        release()
        assert(not aimed and index==6 and ends==1)
    """)


def test_keyboard_selection_previews_current_tool_until_native_close(lua, tmp_path):
    setup_scroll(lua, tmp_path)
    keyboard_panel(lua)
    lua.execute("""
        toggle("Two")
        wheel=true sample()
        assert(focused==loadout:Get(7))
        scroll("MouseScrollUp")
        assert(#polls==0 and focused==loadout:Get(7))
        wheel=false sample()
        assert(not focused and index==7)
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
        assert(page:sample(ctx) and page.rows[1].focused)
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
        hold_y() controls(false,true) settle() sample() sample()
        if blocked then
            assert(aiming and ends==0 and loadout:Get(index).item==rod)
            return
        end
        assert(aimed and not aiming and loadout:Get(index).item==grapple)
        controls(true,true) settle() sample() sample()
        assert(not aiming, "bait UI must not consume Y release")
        controls(false,true) settle() sample() sample()
        assert(aiming and loadout:Get(index).item==rod)
        hold_y() controls(false,true) settle() sample() sample()
        assert(aimed and not aiming and loadout:Get(index).item==grapple)
        controls(false,false) settle() sample()
        restored()
    """)


@pytest.mark.parametrize("missing", ["Image", "SizeBox"])
def test_missing_direction_widget_keeps_navigation_active(lua, missing):
    lua.execute(
        """
        local missing = ...
        local ui = require("SmartUtilities.gamepad_ui")
        local page = ui.page({direct=true,size=10,items={[7]={name="Pickaxe_Steal",id="p"}}})
        local texture = {IsValid=function() return true end, GetFullName=function() return "Texture2D DirectionalUD" end}
        local key = {GetParent=function() return {} end, Image_32={Brush={ResourceObject=texture}}}
        local row = {IsValid=texture.IsValid,GetAddress=function() return 1 end,WBP_PlayerInputKeyGuideIcon_4=key}
        page.panel = {CachedSelectedWeaponListWidget=row}
        page.bound = function() return true end
        page.refresh, page.checked_ammo = math.huge, true
        require("SLib.shortcuts").held = function() return false end
        function StaticFindObject() return texture end
        local attempted = false
        require("SLib.widgets").construct = function(_, path)
            if path:match(missing .. "$") then attempted=true return nil end
            return {IsValid=texture.IsValid}
        end
        assert(page:sample({}) and attempted and not page.arrow)
    """,
        missing,
    )


@pytest.mark.parametrize("hold", [True, False])
def test_double_stick_switches_from_saddle_to_flight(lua, tmp_path, hold):
    from test_mount_recall import enable_mount_actions

    start_stick(lua, tmp_path, hold)
    enable_mount_actions(lua)
    lua.execute("""
        party:Get(7).pal=mount_pal(12,"JetDragon")
        active,riding=5,true
        local rider=player:GetComponentByClass()
        function rider:GetOff(skip) animated=not skip return true end
        stick(20,true) stick(80,false) stick(120,true) stick(80,false)
        assert(animated and gestures==0)
        riding=false
        timers[50]()
        check_gesture()
        finish_return(mount,wolf)
        timers[50]()
        timers[50]()
        assert(active==7 and riding and not forced)
    """)
