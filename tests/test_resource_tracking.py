from test_context_tools import setup_prompt


def nearby(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        now,scans,mouse=0,0,0
        os.clock=function() return now end
        player={X=0,Y=0,Z=80}
        function pc.Pawn:K2_GetActorLocation() return player end
        function pc.PlayerCameraManager:GetCameraRotation() return {Yaw=mouse,Pitch=-mouse} end
        system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        function trunk:GetOwner() return tree end
        function trunk:GetInstancesOverlappingSphere(center,radius,world)
            assert(world and radius==600 and center.X==player.X)
            return {ForEach=function(_,fn) fn(1,{get=function() return 0 end}) end}
        end
        rootX=160
        function trunk:GetInstanceTransform(index,out,world)
            assert(world and index==0)
            out.Translation={X=rootX,Y=20,Z=0}
            return not removed
        end
        function rock:K2_GetActorLocation() return {X=395,Y=0,Z=70} end
        stone=widget("StaticMeshComponent")
        function stone:GetOwner() return rock end
        function system:SphereOverlapComponents(owner,center,radius,types,filter,ignore,out)
            scans=scans+1
            if lost then return false end
            out[1]=trunk
            if not single then out[2]=stone end
            return true
        end
        wall=widget("StaticMeshActor")
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,draw,hit)
            if start.X==-350 then return false end
            local wood=finish.X==rootX
            local actor=blocked and wall or wood and tree or rock
            hit.ImpactPoint=finish
            hit.bStartPenetrating=touching
            hit.Component={Get=function() if not blocked then return wood and trunk or stone end end}
            hit.HitObjectHandle={Actor={Get=function() return actor end}}
            hit.Item=wood and 0 or -1
            return true
        end
        require("SLib.hud_toast").show=function(message) toast=message end
    """)


def test_rejected_candidates_do_not_need_traces_or_projection(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        rootX=-400 single=true
        local trace=system.LineTraceSingle
        local checks=0
        function system:LineTraceSingle(owner,start,finish,...)
            if finish.X==rootX then checks=checks+1 end
            return trace(self,owner,start,finish,...)
        end
        frames()
        assert(checks==0 and projected~=rootX)
        rootX=200 frames()
        assert(checks>0 and overlay.visibility==3)
    """)


def nearby_ore(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        function system:SphereOverlapComponents(owner,center,radius,types,filter,ignore,out)
            out[1]=stone
            return true
        end
        function rock:GetActorBounds(collision,center,extent)
            center.X,center.Y,center.Z=164,0,70
            extent.X,extent.Y,extent.Z=50,50,50
        end
    """)


def test_ore_overlap_without_contact_immediately_cancels_prompt_and_alt(lua, tmp_path):
    lua.execute('require("config").debug = true')
    nearby_ore(lua, tmp_path)
    lua.execute("""
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip pickaxe"])
        keys.LeftAlt=true sample()
        function system:LineTraceSingle() return false end
        now=0.15 frames()
        assert(overlay.visibility==1)
        keys.LeftAlt=false sample() settle()
        assert(exchanges==0 and not timers[300])
        report()
        assert(not toast:find("Equip pickaxe") and not toast:find("blocked"),toast)
    """)


def test_hidden_ore_mesh_with_lingering_collision_is_not_mineable(lua, tmp_path):
    nearby_ore(lua, tmp_path)
    lua.execute("""
        stone.bHiddenInGame=true
        frames()
        assert(not overlay or overlay.visibility~=3)
        press("LeftAlt") settle()
        assert(exchanges==0 and timers[300])
    """)


def test_f6_identifies_ore_when_only_the_lower_trace_hits(lua, tmp_path):
    lua.execute('require("config").debug = true')
    nearby_ore(lua, tmp_path)
    lua.execute("""
        local trace,lines=system.LineTraceSingle,{}
        function system:LineTraceSingle(owner,start,...)
            if start.Z>player.Z then return false end
            return trace(self,owner,start,...)
        end
        function print(line) lines[#lines+1]=line end
        report()
        assert(toast:find("Equip pickaxe"),toast)
        local log=table.concat(lines)
        assert(log:find("actor=BP_MapObject_DamagableRock0012_C") and log:find("trace=contact")
            and log:find("component=StaticMeshComponent"),log)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick)
    """)


def test_standing_against_a_trunk_accepts_only_that_instance(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        single=true touching=true rootX=35
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"])
        blocked=true frames()
        assert(overlay.visibility==1)
    """)


def test_f6_overlay_and_alt_use_the_same_nearby_instance(lua, tmp_path):
    lua.execute('require("config").debug = true')
    nearby(lua, tmp_path)
    lua.execute("""
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"] and projected==160)
        for i=1,200 do
            mouse=math.sin(i)*20 now=i*0.15
            for frame=1,9 do
                sample()
                assert(overlay.visibility==3 and projected==160)
            end
        end
        assert(scans>=200 and scans<=204, scans)
        report()
        assert(toast:find("Wood") and toast:find("2 nearby") and toast:find("Equip axe")
            and toast:find("tracked for 30.0"),toast)
        keys.LeftAlt=true sample()
        mouse=35 keys.LeftAlt=false sample() settle()
        assert(loadout:Get(index).item==axe and not timers[300])
    """)


def test_player_scan_falls_back_to_pawn_sweeps_if_overlap_api_fails(lua, tmp_path):
    lua.execute('require("config").debug = true')
    nearby(lua, tmp_path)
    lua.execute("""
        trunk.StaticMesh.GetFName=function() return "BrokenTree01" end
        function system:SphereOverlapComponents() error("unsupported output array") end
        function system:SphereTraceSingle(owner,start,finish,radius,channel,complex,ignore,draw,hit)
            if start.X~=player.X or finish.X<400 or math.abs(finish.Y)>20 then return false end
            hit.ImpactPoint={X=160,Y=20,Z=120}
            hit.Component={Get=function() return trunk end}
            hit.HitObjectHandle={Actor={Get=function() return tree end}}
            hit.Item=0
            return true
        end
        frames()
        assert(overlay and overlay.visibility==3 and projected==160)
        mouse=35 now=0.3 frames()
        assert(overlay.visibility==3 and projected==160)
        report()
        assert(toast:find("Stump") and toast:find("Equip axe"),toast)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe)
    """)


def test_blocked_destroyed_or_reused_instance_cancels_alt(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        single=true frames()
        assert(overlay.visibility==3)
        blocked=true frames()
        assert(overlay.visibility==1)
        blocked=false frames()
        assert(overlay.visibility==3)
        removed=true frames()
        assert(overlay.visibility==1)
        removed=false frames()
        keys.LeftAlt=true sample()
        rootX=340 keys.LeftAlt=false sample() settle()
        assert(exchanges==0 and not timers[300])
    """)


def test_missing_scan_and_visual_range_never_equip_or_mount(lua, tmp_path):
    lua.execute('require("config").debug = true')
    nearby(lua, tmp_path)
    lua.execute("""
        single=true frames()
        lost=true now=0.25 frames()
        assert(overlay.visibility==3)
        press("LeftAlt") settle()
        assert(exchanges==0 and not timers[300])
        now=0.45 frames()
        assert(overlay.visibility==1)
        lost=false frames()
        player.X=-360 now=0.6 frames()
        assert(overlay.visibility==3 and labels["Move closer"])
        report()
        assert(toast:find("Too far") and not toast:find("Equip axe"))
        press("LeftAlt") settle()
        assert(exchanges==0 and not timers[300])
        player.X=-400 now=0.8 frames()
        assert(overlay.visibility==1)
    """)


def test_visual_range_with_held_tool_releases_alt_for_mount(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        single=true frames()
        press("LeftAlt") settle() frames()
        assert(loadout:Get(index).item==axe and overlay.visibility==1)
        player.X=-360 now=0.6 frames()
        assert(overlay.visibility==1)
        timers[300]=nil
        press("LeftAlt")
        assert(timers[300])
        timers[300]() timers[350]()
        assert(riding and active==5 and loadout:Get(index).item==axe)
    """)


def test_camera_can_leave_and_reenter_view_without_new_selection(lua, tmp_path):
    lua.execute('require("config").debug = true')
    nearby(lua, tmp_path)
    lua.execute("""
        frames()
        behind=true now=0.12 frames()
        assert(overlay.visibility==1)
        behind=false now=0.25 frames()
        report()
        assert(overlay.visibility==3 and roots==1 and toast:find("tracked for 0.2"), toast)
        blocked=true report()
        assert(toast:find("blocked"), toast)
    """)


def test_offscreen_tree_stops_claiming_alt_when_a_rock_is_visible(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        frames()
        assert(projected==160)
        behindX=160 now=0.15 frames()
        assert(overlay.visibility==1)
        now=0.6 frames()
        assert(overlay.visibility==3 and labels["Equip pickaxe"] and projected==395)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick)
    """)


def test_player_position_outweighs_camera_for_thirty_seconds(lua):
    lua.execute("""
        local tracker=require("SmartUtilities.resource_tracker").new()
        local player={X=0,Y=0,Z=0}
        local camera={X=-300,Y=60,Z=0}
        local side={id="a",role="axe",point={X=20,Y=95,Z=0}}
        local front={id="b",role="pickaxe",point={X=400,Y=0,Z=0}}
        for i=0,200 do
            local rotation={Yaw=math.sin(i)*25,Pitch=math.cos(i)*20}
            local chosen=tracker:update(i*0.15,player,0,camera,rotation,{front,side})
            assert(chosen.id=="a" and chosen.since==0 and chosen.actionable, i)
        end
    """)


def test_switch_requires_a_sustained_advantage(lua):
    lua.execute("""
        local tracker=require("SmartUtilities.resource_tracker").new()
        local a={id="a",role="axe",point={X=410,Y=0,Z=0}}
        local b={id="b",role="pickaxe",point={X=80,Y=0,Z=0}}
        local function step(now,items)
            return tracker:update(now,{X=0,Y=0,Z=0},0,{X=-300,Y=60,Z=0},{Yaw=0,Pitch=0},items).id
        end
        assert(step(0,{a})=="a")
        assert(step(0.1,{a,b})=="a")
        assert(step(0.2,{a})=="a")
        assert(step(0.3,{b,a})=="a")
        assert(step(0.45,{a,b})=="a")
        assert(step(0.55,{a,b})=="b")
    """)


def test_small_player_turn_near_cone_boundary_does_not_flicker(lua):
    lua.execute("""
        local tracker=require("SmartUtilities.resource_tracker").new()
        local a={id="a",role="axe",point={X=400,Y=0,Z=0}}
        local function step(now,angle)
            return tracker:update(now,{X=0,Y=0,Z=0},angle,{X=-300,Y=60,Z=0},{Yaw=angle,Pitch=0},{a})
        end
        assert(step(0,59))
        assert(step(0.16,62))
        assert(not step(0.32,120))
    """)


def test_reachable_rock_remains_available_when_foliage_is_unreadable(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        function trunk:GetInstancesOverlappingSphere() error("unavailable") end
        function rock:GetActorBounds(collision,center,extent)
            center.X,center.Y,center.Z=395,0,80
            extent.X,extent.Y,extent.Z=80,80,80
        end
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip pickaxe"] and projected==395)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick)
    """)


def test_visual_grace_does_not_authorize_alt_or_hide_a_confirmed_loss(lua):
    lua.execute("""
        local tracker=require("SmartUtilities.resource_tracker").new()
        local player={X=0,Y=0,Z=0}
        local a={id="a",role="axe",point={X=530,Y=0,Z=0}}
        local function step(now,items,invalid)
            return tracker:update(now,player,0,{X=-300,Y=60,Z=0},{Yaw=0,Pitch=0},items,invalid)
        end
        assert(not step(0,{a}))
        player.X=50
        assert(step(0.1,{a}).actionable)
        player.X=0
        assert(not step(0.2,{a}).actionable)
        player.X=-30
        assert(not step(0.3,{a}))
        player.X=50
        assert(step(0.4,{a}).actionable)
        assert(not step(0.7,{}).actionable)
        assert(not step(0.81,{}))
        assert(step(1,{a}).actionable)
        assert(not step(1.05,{}, {a="blocked"}))
    """)


def test_expired_foliage_in_sight_trace_keeps_ore_available(lua, tmp_path):
    nearby(lua, tmp_path)
    lua.execute("""
        local trace = system.LineTraceSingle
        local expired = widget("PalFoliageISMComponent")
        local attempted = false
        function expired:GetAddress() attempted=true error("expired") end
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,draw,hit)
            local result = trace(self,owner,start,finish,channel,complex,ignore,draw,hit)
            if result and finish.X==rootX then hit.Component={Get=function() return expired end} end
            return result
        end
        function rock:GetActorBounds(collision,center,extent)
            center.X,center.Y,center.Z=395,0,80
            extent.X,extent.Y,extent.Z=80,80,80
        end
        frames()
        assert(attempted and overlay and overlay.visibility==3 and labels["Equip pickaxe"])
    """)
