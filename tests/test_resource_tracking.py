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
