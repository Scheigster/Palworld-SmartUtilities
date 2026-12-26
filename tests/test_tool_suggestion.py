"""Tool suggestion through its own interface, with a fake engine adapter."""

import pytest


@pytest.fixture
def world(lua):
    lua.execute("""
        now=0
        os.clock=function() return now end
        ctx={pc={},box_id=1}
        items,sights,offscreen,gone={},{},{},{}
        view={on_foot=true,yaw=0,player={X=0,Y=0,Z=0},camera={X=-300,Y=60,Z=0},rotation={Yaw=0,Pitch=0}}
        calls={}
        local function count(name) calls[name]=(calls[name] or 0)+1 tick_calls[#tick_calls+1]=name end
        tick_calls={}
        adapter={
            get_context=function() return ctx end,
            cursor_menu_open=function() return menu end,
            selected_weapon_index=function() return weapon end,
            tool_snapshot=function() count("loadout") return {} end,
            clear_resource_cache=function() count("clear") end,
            refresh_fishing=function(_,barrels) count("discover") discovered=barrels fish_missing=nil end,
            resource_view=function() count("view") if broken then error("expired") end return view end,
            nearby_resources=function()
                local found,invalid={},{}
                for i,item in ipairs(items) do found[i]=item end
                for id,reason in pairs(gone) do invalid[id]=reason end
                return found,invalid,incomplete
            end,
            resource_sight=function(_,item) count("sight") return sights[item.id] or "contact" end,
            resource_on_screen=function(_,_,point) return not offscreen[point] end,
            camera_ray=function() return {contact=direct~=nil} end,
            ray_resource=function() return direct end,
            fishing_target=function(_,_,_,_,defer)
                if defer and fish_missing~=nil then return nil,fish_missing end
                return fish
            end,
        }
        package.loaded["SmartUtilities.ue4ss_adapter"]=adapter
        package.loaded["SmartUtilities.resource_prompt"]={
            show=function(_,target) shown=target end,
            hide=function() shown=nil end,
            reset=function() shown=nil count("prompt_reset") end,
        }
        local tools={can_draw=function(state,role)
            if not state then return false,"aim_failed" end
            if held=="wait" then return false,"aim_wait" end
            if held==role then return false,"aim_held" end
            return true,nil,{kind=role}
        end}
        package.loaded["SmartUtilities.log"]={write=function() end}
        suggestion=require("SmartUtilities.tool_suggestion").new(tools)
        function item(id,role,x,y,z) return {id=id,role=role,kind=role,point={X=x,Y=y or 0,Z=z or 0}} end
        function sample() tick_calls={} return suggestion.sample(ctx,{caption="Alt"},"en",function() return blocked end) end
        function frames(count) for i=1,count or 20 do sample() end end
        function at(time) now=time return suggestion.target(ctx) end
    """)
    return lua


def test_camera_picks_between_neighbours_after_a_short_delay(world):
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        items={item("left","axe",250,-90),item("right","axe",300,90)}
        view.rotation.Yaw=-9
        assert(at(0).id=="left")
        view.rotation.Yaw=9
        assert(at(0.1).id=="left")
        assert(at(0.25).id=="left")
        assert(at(0.35).id=="right", "a nearer tree must not hold the one being looked at")
        view.rotation.Yaw=-9
        assert(at(0.4).id=="right")
        view.rotation.Yaw=9
        assert(at(0.5).id=="right")
        view.rotation.Yaw=-9
        assert(at(0.65).id=="right", "a passing glance must restart the delay")
    """)


def test_looking_at_a_far_tree_beats_a_rock_at_the_players_side(world):
    world.execute("""
        items={item("side","pickaxe",20,95),item("front","axe",400)}
        view.rotation.Yaw=-5
        assert(at(0).id=="front")
    """)


@pytest.mark.parametrize("pitch", [-40, 0, 50])
def test_neighbours_stay_distinct_when_looking_up_or_down_a_trunk(world, pitch):
    world.globals().pitch = pitch
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        items={item("left","axe",300,-60),item("right","axe",300,60)}
        view.rotation={Yaw=-6,Pitch=pitch}
        assert(at(0).id=="left")
        view.rotation.Yaw=6
        at(0.1)
        assert(at(0.35).id=="right")
    """)


def test_looking_up_a_trunk_does_not_pick_a_rock_on_the_ledge_beside_it(world):
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        items={item("trunk","axe",300),item("ledge","pickaxe",300,130,250)}
        view.rotation.Pitch=50
        assert(at(0).id=="trunk")
    """)


def test_camera_ranking_works_across_the_yaw_wrap(world):
    world.execute("""
        view.yaw,view.camera=180,{X=300,Y=0,Z=0}
        items={item("a","axe",-300,20),item("b","axe",-300,-150)}
        view.rotation.Yaw=-179
        assert(at(0).id=="a")
    """)


def test_small_camera_moves_between_neighbours_do_not_flicker(world):
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        items={item("left","axe",300,-90),item("right","axe",300,90)}
        view.rotation.Yaw=-3
        assert(at(0).id=="left")
        for i=1,200 do
            view.rotation={Yaw=math.sin(i)*1.5,Pitch=math.cos(i)*20}
            local chosen=at(i*0.15)
            assert(chosen.id=="left" and chosen.since==0, i)
        end
    """)


def test_lone_resource_stays_suggested_when_the_camera_looks_elsewhere(world):
    world.execute("""
        items={item("a","axe",200)}
        for i,yaw in ipairs({0,40,-70}) do
            view.rotation.Yaw=yaw
            assert(at(i*0.15).actionable)
        end
    """)


def test_nearest_of_two_aligned_resources_wins(world):
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        items={item("far","axe",450),item("near","pickaxe",150)}
        assert(at(0).id=="near")
    """)


def test_near_resource_takes_over_an_aligned_distant_one(world):
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        local far,near=item("far","axe",450),item("near","pickaxe",150)
        items={far}
        assert(at(0).id=="far")
        items={far,near}
        assert(at(0.1).id=="far")
        assert(at(0.35).id=="near")
    """)


def test_unreachable_target_yields_to_a_reachable_one(world):
    world.execute("""
        view.camera={X=-300,Y=0,Z=0}
        items={item("a","axe",490)}
        assert(at(0).id=="a")
        view.player.X=-30
        items={items[1],item("b","pickaxe",350,250)}
        assert(at(0.1).id=="a")
        assert(at(0.35).id=="b", "out of reach, even under the camera")
    """)


def test_late_sight_failure_discards_an_earlier_winner_and_keeps_direct_fallback(world):
    world.execute("""
        view.camera.Y=0
        items={item("a","axe",200),item("b","axe",270,60)}
        assert(at(0).id=="a")
        function adapter.resource_sight(_,candidate)
            if candidate.id=="b" then error("expired") end
            return "clear"
        end
        assert(not at(0.1))
        direct=item("ray","pickaxe",230)
        assert(at(0.2)==direct)
    """)


def test_small_player_turn_near_cone_boundary_does_not_flicker(world):
    world.execute("""
        items={item("a","axe",400)}
        local function turn(time,angle) view.yaw,view.rotation.Yaw=angle,angle return at(time) end
        assert(turn(0,59))
        assert(turn(0.16,62))
        assert(not turn(0.32,120))
    """)


def test_resource_behind_the_player_leaves_alt_to_the_mount(world):
    world.execute("""
        items={item("a","axe",-400)}
        view.rotation.Yaw=180
        frames()
        assert(not shown and not calls.sight, "a rejected candidate must not cost a trace")
        local role,consumed=suggestion.release(ctx)
        assert(not role and not consumed)
        items={item("a","axe",200)}
        frames()
        assert(calls.sight and shown.role=="axe")
        role,consumed=suggestion.release(ctx,shown)
        assert(role=="axe" and consumed)
    """)


def test_missed_scan_keeps_the_prompt_briefly_without_authorizing_a_draw(world):
    world.execute("""
        items={item("a","axe",530)}
        assert(not at(0))
        view.player.X=50
        assert(at(0.1).actionable)
        view.player.X=0
        assert(not at(0.2).actionable)
        view.player.X=-30
        assert(not at(0.3))
        view.player.X=50
        assert(at(0.4).actionable)
        items={}
        assert(not at(0.7).actionable)
        local role,consumed=suggestion.release(ctx)
        assert(not role and consumed)
        assert(not at(0.81))
        items={item("a","axe",530)}
        assert(at(1).actionable)
        items,gone={},{a="removed"}
        assert(not at(1.05))
    """)


@pytest.mark.parametrize("sight", ["blocked", "hidden", "no_contact"])
def test_resource_that_cannot_be_hit_cancels_prompt_and_press(world, sight):
    world.globals().sight = sight
    world.execute("""
        items={item("a","pickaxe",200)}
        frames()
        assert(shown.role=="pickaxe")
        local pressed=suggestion.target(ctx)
        sights.a=sight
        local role,consumed=suggestion.release(ctx,pressed)
        assert(not role and consumed)
        frames()
        assert(not shown)
    """)


def test_reused_instance_consumes_the_press(world):
    world.execute("""
        items={item("a","axe",200)}
        items[1].key="a@200"
        local pressed=suggestion.target(ctx)
        items[1].key="a@340"
        local role,consumed=suggestion.release(ctx,pressed)
        assert(not role and consumed)
    """)


def test_visual_range_asks_to_move_closer_and_never_draws(world):
    world.execute("""
        items={item("a","axe",480)}
        frames()
        view.player.X=-50 frames()
        assert(shown.distance==530)
        local role,consumed=suggestion.release(ctx)
        assert(not role and consumed)
        view.player.X=-80 frames()
        assert(not shown)
    """)


def test_held_tool_never_claims_the_press(world):
    world.execute("""
        items={item("a","axe",200)}
        held="axe" frames()
        assert(not shown)
        local role,consumed=suggestion.release(ctx)
        assert(not role and not consumed)
        held=nil frames(40)
        assert(shown.draw_kind=="axe" and suggestion.offered(ctx).role=="axe")
    """)


@pytest.mark.parametrize("elapsed", range(0, 40, 3))
def test_prompt_follows_a_manual_weapon_change_at_once(world, elapsed):
    world.globals().elapsed = elapsed
    world.execute("""
        items={item("a","axe",200)}
        weapon=1 frames(60+elapsed)
        assert(shown)
        weapon,held=2,"axe" frames(3)
        assert(not shown, "the matching tool is already in hand")
        weapon,held=1,nil frames(3)
        assert(shown)
    """)


def test_prompt_returns_soon_after_the_hand_catches_up(world):
    world.execute("""
        items={item("a","axe",200)}
        weapon=1 frames(60)
        weapon,held=2,"wait" frames(3)
        assert(not shown)
        frames(50) held=nil frames(15)
        assert(shown)
    """)


def test_camera_can_leave_and_reenter_view_without_new_selection(world):
    world.execute("""
        items={item("a","axe",200)}
        frames()
        offscreen[items[1].point]=true
        now=0.12 frames()
        assert(not suggestion.target(ctx).actionable)
        offscreen={} now=0.25
        local target,aim=suggestion.report(ctx)
        assert(target.actionable and aim.age==0.25 and aim.count==1)
        sights.a="blocked"
        target,aim=suggestion.report(ctx)
        assert(not target and aim.reason=="aim_blocked")
    """)


def test_offscreen_tree_yields_to_a_visible_rock(world):
    world.execute("""
        items={item("tree","axe",160),item("rock","pickaxe",395)}
        assert(at(0).id=="tree")
        offscreen[items[1].point]=true
        at(0.15)
        assert(at(0.6).id=="rock")
    """)


def test_airborne_or_swimming_player_gets_no_suggestion(world):
    world.execute("""
        items={item("a","axe",200)}
        view={on_foot=false}
        local target,aim=suggestion.report(ctx)
        assert(not target and aim.reason=="aim_on_foot")
        local role,consumed=suggestion.release(ctx)
        assert(not role and not consumed)
    """)


def test_rider_only_gets_the_fishing_rod(world):
    world.execute("""
        items={item("a","axe",200)}
        view.on_foot,view.riding=false,true
        local target,aim=suggestion.report(ctx)
        assert(not target and aim.reason=="tool_riding")
        fish={id=9,role="rod",kind="rod",point={X=900,Y=0,Z=0},distance=900}
        assert(suggestion.target(ctx).role=="rod")
        calls.clear=0
        assert(suggestion.release(ctx,fish)=="rod")
        assert(calls.clear==1, "a pressed fish must be searched again")
    """)


def test_camera_ray_replaces_an_unavailable_scan(world):
    world.execute("""
        incomplete=true
        direct={id="ray",role="axe",kind="axe",point={X=210,Y=0,Z=0}}
        assert(suggestion.target(ctx).id=="ray")
        incomplete=false
        assert(not suggestion.target(ctx), "a complete scan already ruled the resource out")
        local target,aim=suggestion.report(ctx)
        assert(not target and aim.reason=="aim_none")
    """)


def test_world_reads_use_separate_ticks_and_slow_down_at_rest(world):
    world.execute("""
        items={item("a","axe",200)}
        fish_missing=true
        local function run(moving)
            calls={}
            for i=1,117 do
                if moving then view.rotation={Yaw=i%2,Pitch=0} end
                local busy=sample()
                assert(#tick_calls<=1 or tick_calls[1]=="view" and tick_calls[2]=="sight" and #tick_calls==2,
                    table.concat(tick_calls,","))
                assert((#tick_calls>0)==(busy==true))
            end
            assert(calls.loadout and shown)
            return calls.view
        end
        local idle=run(false)
        local moving=run(true)
        assert(idle<moving and moving<=15, idle.."/"..moving)
    """)


@pytest.mark.parametrize("barrels", [False, True])
def test_fish_discovery_waits_for_the_next_tick(world, barrels):
    world.globals().barrels = barrels
    world.execute("""
        fish={id=9,role="rod",kind="rod",point={X=900,Y=0,Z=0},distance=900}
        fish_missing=barrels
        sample()
        assert(sample() and calls.view==1 and not calls.discover)
        assert(sample() and calls.view==1 and calls.discover==1 and discovered==barrels)
        frames()
        assert(shown.role=="rod" and calls.discover==1)
        fish_missing,blocked=barrels,"menu"
        frames(30)
        assert(calls.discover==1, "a blocked player must not walk the object array")
    """)


def test_open_menu_or_pause_stops_world_reads_until_gameplay_resumes(world):
    world.execute("""
        items={item("a","axe",200)}
        frames()
        assert(shown)
        menu=true frames(30)
        local reads=calls.view
        frames(120)
        assert(not shown and calls.view==reads)
        menu=false frames(30)
        assert(shown and calls.view>reads)
        local player=ctx
        ctx=nil frames(30) reads=calls.view frames(30)
        assert(not shown and calls.view==reads)
        ctx=player frames()
        assert(shown)
        suggestion.reset()
        assert(not shown and calls.prompt_reset==1 and calls.clear==1)
    """)


def test_failed_read_reports_the_failure_and_clears_the_suggestion(world):
    world.execute("""
        items={item("a","axe",200)}
        frames()
        broken=true
        local target,aim=suggestion.report(ctx)
        assert(not target and aim.reason=="aim_failed")
        frames()
        assert(not shown)
    """)


def test_visible_resource_is_measured_once_and_missing_target_tracks_player_motion(world):
    world.execute("""
        local resource=require("SmartUtilities.resource_target")
        local distance,reads=resource.distance,0
        resource.distance=function(...)
            reads=reads+1
            return distance(...)
        end
        items={item("tree","axe",200)}
        assert(at(0).id=="tree" and reads==1)
        items={}
        view.player.X=-400
        assert(not at(0.1))
    """)
