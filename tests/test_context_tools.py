import pytest

from test_pickaxe import ready


def setup_aim(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        axe=item("Axe_Steal",345)
        loadout:Get(4).item=axe
        choose(8,4)
        loadout:Get(4).item=item("Other",666)
        function pc.Pawn:K2_GetActorLocation() return {X=0,Y=0,Z=80} end
        pc.PlayerCameraManager=obj({
            GetCameraLocation=function() return {X=-350,Y=0,Z=130} end,
            GetCameraRotation=function() return {Yaw=0,Pitch=0} end,
        })
        tree=widget("InstancedFoliageActor")
        trunk=widget("PalFoliageISMComponent")
        trunk.StaticMesh=obj({GetFName=function() return "SM_Plant_Tree_Pine_Mature_01" end})
        rock=widget("BP_MapObject_DamagableRock0012_C")
        traces=0
        local system=obj({})
        sweeps=0
        function system:SphereTraceSingle(owner,start,finish,radius,channel,complex,ignore,draw,hit,selfIgnore)
            sweeps=sweeps+1
            sweep_end=finish.X
            if owner~=pc.Pawn or not selfIgnore or not edge or edge.gap>radius or edge.depth>finish.X then return false end
            hit.ImpactPoint={X=edge.depth,Y=edge.gap,Z=130}
            hit.HitObjectHandle={Actor={Get=function() return edge.actor end}}
            hit.Component={Get=function() return edge.actor==tree and trunk or nil end}
            hit.Item=instance or 0
            hit.bStartPenetrating=edge.overlap
            return true
        end
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,draw,hit,selfIgnore)
            traces=traces+1
            if owner~=pc.Pawn or not selfIgnore or start.X~=-350 or finish.X<300 then return false end
            if not target then return false end
            hit.ImpactPoint={X=distance or 210,Y=0,Z=130}
            hit.HitObjectHandle={Actor={Get=function() return target end}}
            hit.Component={Get=function() return target==tree and trunk or nil end}
            hit.Item=instance or 0
            return true
        end
        local find=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Engine.Default__KismetSystemLibrary" then return system end
            return find(path)
        end
    """)


def test_alt_draws_once_and_switches_from_tree_to_ore_without_mounting(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        press("LeftAlt")
        local mount=assert(timers[300])
        target=tree
        keys.LeftAlt=true sample()
        mount()
        assert(active==-1 and not riding)
        keys.LeftAlt=false sample() settle()
        assert(loadout:Get(index).item==axe and exchanges==1)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe and exchanges==1)
        target=rock
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick and loadout:Get(8).item==axe and exchanges==3)
        press("Three","LeftAlt") settle()
        assert(loadout:Get(index).item==axe and active==-1)
    """)


def test_f6_explains_stump_distance_and_equipped_tool_in_french(lua, tmp_path):
    lua.execute('require("config").language="fr"')
    setup_aim(lua, tmp_path)
    lua.execute("""
        require("SmartUtility.hud_toast").show=function(message) toast=message end
        trunk.StaticMesh.GetFName=function() return "BrokenTree01" end
        target=tree
        report()
        assert(toast:find("Souche") and toast:find("2,2 m") and toast:find("Alt · Sortir la hache"), toast)
        assert(toast:find("10 cases") and not toast:find("Axe_Steal") and exchanges==0)
        press("LeftAlt") settle()
        report()
        assert(toast:find("Hache déjà en main"), toast)
    """)


def test_f6_explains_range_ground_and_obstructions(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        require("SmartUtility.hud_toast").show=function(message) toast=message end
        target=tree distance=800 report()
        assert(toast:find("Wood") and toast:find("8.0 m") and toast:find("5 m") and not toast:find("Equip axe"), toast)
        target=widget("LandscapeStreamingProxy") report()
        assert(toast:find("Ground") and not toast:find("Wood"), toast)
        target=widget("StaticMeshActor") distance=100 report()
        assert(toast:find("Obstacle") and not toast:find("StaticMeshActor"), toast)
        riding=true report()
        assert(toast:find("Dismount"), toast)
    """)


def setup_prompt(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        trunk=widget("PalFoliageISMComponentBase")
        trunk.StaticMesh=obj({GetFName=function() return "Oak_White_Desktop_Field_3_001" end})
        instance=1
        local find,construct=StaticFindObject,StaticConstructObject
        local layout=obj({})
        function layout:GetViewportSize() return {X=1920,Y=1080} end
        function layout:GetViewportScale() return 1.5 end
        function layout:ProjectWorldLocationToWidgetPosition(owner,point,out,relative)
            assert(owner==pc and relative==true)
            projected=point.X
            if nested then out.ScreenPosition={X=screenX,Y=360}
            else out.X,out.Y=screenX or 640,360 end
            return not behind and point.X~=behindX
        end
        local lib=find("/Script/UMG.Default__WidgetBlueprintLibrary")
        local create=lib.Create
        labels,roots={},0
        function lib:Create(...)
            local root=create(self,...)
            function root:AddToViewport() roots=roots+1 overlay=self end
            function root:SetVisibility(value) self.visibility=value end
            function root:RemoveFromParent() self.removed=true end
            return root
        end
        function StaticFindObject(path)
            if path:find("WidgetLayoutLibrary") then return layout end
            return find(path)
        end
        function StaticConstructObject(...)
            local w=construct(...)
            function w:SetText(value) labels[value]=self self.value=value end
            function w:AddChildToCanvas(child)
                local slot=obj({})
                function slot:SetPosition(pos) child.position=pos end
                function slot:SetAnchors() end
                function slot:SetAlignment() end
                function slot:SetSize() end
                function slot:SetZOrder() end
                child.slot=slot
                self.first=self.first or child
                return slot
            end
            function w:SetVisibility(value) self.visibility=value end
            return w
        end
        function frames() for i=1,20 do sample() end end
    """)


def setup_fishing(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        rod=item("FishingRod_02_1",404)
        loadout:Get(4).item=rod
        choose(9,4)
        loadout:Get(4).item=item("Other",666)
        world=obj({})
        function pc.Pawn:GetWorld() return world end
        function shadow(x,y)
            local fish=widget("BP_FishShadow_C")
            fish.point={X=x,Y=y,Z=0}
            fish.bHidden=false
            function fish:GetWorld() return world end
            function fish:IsActorBeingDestroyed() return false end
            function fish:K2_GetActorLocation() return self.point end
            return fish
        end
        fish=shadow(1100,0)
        shadows={fish}
        scans,now=0,0
        function os.clock() return now end
        local find=FindAllOf
        function FindAllOf(name)
            if name=="PalFishShadow" then scans=scans+1 return shadows end
            return find(name)
        end
    """)


def test_fishing_prompt_before_draw_and_alt_release_equip_once(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        frames()
        assert(overlay and overlay.visibility==3 and labels.Alt and labels["Equip fishing rod"])
        assert(projected==1100 and loadout:Get(9).item==rod)
        assert(require("SmartUtility.i18n").t("fr","draw_rod")=="Sortir la canne")
        keys.LeftAlt=true sample()
        assert(index==1 and exchanges==0)
        keys.LeftAlt=false sample() settle() frames()
        assert(loadout:Get(index).item==rod and exchanges==1 and overlay.visibility==1)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==1 and not timers[300])
    """)


def test_fishing_from_shore_tracks_offset_shadow_only_when_aiming_at_water(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        -- F6 reported water within 5 m and a shadow at 7.30 m. The screen offset is simulated.
        fish.point.X=math.sqrt(730^2-80^2)
        local water=widget("BP_SimpleWater_C")
        local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local ray=system.LineTraceSingle
        function system:LineTraceSingle(owner,start,finish,...)
            if finish.X<2000 then return false end
            return ray(self,owner,start,finish,...)
        end
        local layout=StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
        local y=274
        function layout:ProjectWorldLocationToWidgetPosition(owner,point,out,relative)
            out.X,out.Y=640,y
            return true
        end
        distance=410 target=widget("StaticMeshActor") frames()
        assert(not overlay)
        target=water frames()
        assert(overlay and overlay.visibility==3 and labels["Equip fishing rod"], "missing shore prompt")
        assert(overlay.WidgetTree.RootWidget.first.position.Y==254)
        y=100 frames()
        assert(overlay.visibility==1, "peripheral shadow should not capture Alt")
        y=274 frames()
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and not timers[300])
    """)


def test_fishing_sight_ignores_only_the_aimed_water_surface(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local water=widget("BP_SimpleWater_C")
        local bank=widget("LandscapeStreamingProxy")
        local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local ray=system.LineTraceSingle
        local obstacle
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,...)
            target=water
            if finish.X<2000 and ignore[1]==water and #ignore==1 then target=obstacle end
            return ray(self,owner,start,finish,channel,complex,ignore,...)
        end
        distance=410 frames()
        assert(overlay and overlay.visibility==3, "the water itself blocked the shadow")
        keys.LeftAlt=true sample()
        obstacle=bank frames()
        keys.LeftAlt=false sample() settle()
        assert(overlay.visibility==1 and not timers[300] and exchanges==0)
        obstacle=nil shadows={} now=2 frames()
        press("LeftAlt")
        assert(overlay.visibility==1 and timers[300], "empty water captured Alt")
    """)


def test_fishing_preserves_manual_chords_and_blocks_switch_during_cast(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        press("Two","LeftAlt") settle()
        assert(loadout:Get(index).item==pick and exchanges==1)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and loadout:Get(7).item==pick and exchanges==3)
        aiming=true
        target=tree frames()
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==3)
        aiming=false fishing=true
        press("Four","LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==3)
        fishing=false target=nil
        keys.LeftAlt=true sample()
        bindings["52:1"]()
        keys.LeftAlt=false sample() settle()
        assert(index==1 and loadout:Get(9).item==rod and exchanges==4 and not timers[300])
    """)


def test_fishing_requires_visible_in_range_shadow_near_reticle(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtility.ue4ss_adapter")
        local ctx=adapter.get_context()
        local function aim() return adapter.resource_target(ctx) end
        assert(aim().role=="rod")
        fish.point.X=1600
        assert(not aim(), "distant shadow")
        fish.point.X=1100
        screenX=750
        assert(not aim(), "off reticle")
        screenX=640 behind=true
        assert(not aim(), "projection failed")
        behind=false fish.bHidden=true
        assert(not aim(), "hidden")
        fish.bHidden=false
        function fish:GetWorld() return obj({}) end
        assert(not aim(), "other world")
        fish.GetWorld=pc.Pawn.GetWorld
        target=widget("LandscapeStreamingProxy") distance=750
        assert(not aim(), "bank blocks line of sight")
        target=fish
        assert(aim().role=="rod", "direct hit on shadow")
        target=rock distance=210
        assert(aim().role=="pickaxe")
        target=nil
        function fish:IsActorBeingDestroyed() return true end
        frames()
        press("LeftAlt")
        assert(timers[300] and exchanges==0 and not overlay)
        assert(scans==1, "discovery ran again during input sampling")
    """)


def test_fishing_tracks_closest_shadow_and_cancels_on_change_or_loss(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local other=shadow(800,24)
        shadows={other,fish}
        local layout=StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
        function layout:ProjectWorldLocationToWidgetPosition(owner,point,out,relative)
            out.ScreenPosition={X=640+point.Y,Y=360}
            return true
        end
        frames()
        local row=overlay.WidgetTree.RootWidget.first
        assert(row.position.X==684, "nearest to reticle should win")
        fish.point.Y=-10 frames()
        assert(row.position.X==674, "prompt should follow a moving shadow")
        keys.LeftAlt=true sample()
        other.point.Y=0
        keys.LeftAlt=false sample() settle()
        assert(not timers[300] and exchanges==0, "switched to another shadow")
        keys.LeftAlt=true sample()
        shadows={}
        keys.LeftAlt=false sample() settle() frames()
        assert(overlay.visibility==1 and not timers[300] and exchanges==0, "despawn within cache lifetime")
        press("LeftAlt")
        local pending=assert(timers[300])
        shadows={fish} now=2
        keys.LeftAlt=true sample()
        pending()
        fish.IsValid=function() return false end
        keys.LeftAlt=false sample() settle()
        assert(active==-1 and exchanges==0)
    """)


def test_fishing_report_compares_shadow_with_native_rod_without_equipping(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local lines={}
        function print(line) lines[#lines+1]=line end
        require("SmartUtility.hud_toast").show=function(message) toast=message end
        report()
        assert(toast:find("Fish shadow") and toast:find("11.0 m") and toast:find("Equip fishing rod"), toast)
        local log=table.concat(lines)
        assert(log:find("Fishing aim: shadows=1") and log:find("module=false"))
        assert(log:find("role=rod") and log:find("distance=1103"))
        lines={}
        local module=obj({GetTargetFishShadow=function() return fish end})
        function pc.Pawn.FishingComponent:GetFishingRodModule() return module end
        target=widget("LandscapeStreamingProxy") distance=750
        report()
        log=table.concat(lines)
        assert(log:find("module=true") and log:find("native="..fish:GetAddress()))
        assert(log:find("blocked=LandscapeStreamingProxy"))
        target=widget("BP_SimpleWater_C") distance=410 screenX=820 lines={}
        local closer=shadow(600,0)
        closer.bHidden=true
        shadows={closer,fish}
        report()
        log=table.concat(lines)
        assert(log:find("off reticle") and log:find("offset=180.0 radius=144.0"), log)
        shadows={} lines={}
        report()
        assert(table.concat(lines):find("Fishing aim: shadows=0"))
        assert(exchanges==0 and index==1 and not timers[300])
    """)


def test_prompt_projects_fixed_anchor_reuses_widget_and_hides_on_loss(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        target=tree frames()
        assert(roots==1 and overlay.visibility==3 and labels.Alt and labels["Equip axe"])
        assert(projected==210)
        local row=overlay.WidgetTree.RootWidget.first
        local x=row.position.X
        distance=220 screenX=540 frames()
        assert(projected==210 and row.position.X==x-100)
        nested=true screenX=1200 frames()
        assert(overlay.visibility==3 and row.position.X+238<=1280)
        screenX=1300 frames()
        assert(overlay.visibility==1)
        screenX=640
        instance=7 frames()
        assert(projected==220)
        target=rock frames()
        assert(roots==1 and labels["Equip pickaxe"].value=="Equip pickaxe")
        behind=true frames()
        assert(overlay.visibility==1)
        behind=false frames()
        assert(overlay.visibility==3)
        pc.bShowMouseCursor=true frames()
        assert(overlay.visibility==1)
        pc.bShowMouseCursor=false frames()
        press("LeftAlt") settle() frames()
        assert(loadout:Get(index).item==pick and overlay.visibility==1)
        target=tree frames()
        assert(overlay.visibility==3)
        target=nil frames()
        assert(overlay.visibility==1)
        hooks["/Script/Engine.PlayerController:ClientRestart"](pc)
        assert(overlay.removed and roots==1)
    """)


def test_prompt_reanchors_when_first_impact_moves_behind_camera(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        target=tree frames()
        distance=280 frames()
        assert(projected==210)
        behindX=210 frames()
        assert(projected==280 and overlay.visibility==3 and roots==1)
    """)


def test_tree_prompt_survives_grazing_angles_and_alt_release(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        trunk.StaticMesh.GetFName=function() return "S_Dead_Tree_qlEtl_lod3" end
        instance=0
        edge={actor=tree,depth=210,gap=15}
        target=tree frames()
        assert(overlay.visibility==3 and labels["Equip axe"])
        local ground=widget("LandscapeStreamingProxy")
        target=ground distance=900 frames()
        assert(overlay.visibility==3, "lost the trunk when the center ray hit distant terrain")
        target=nil frames()
        assert(overlay.visibility==3, "lost the trunk against the sky")
        keys.LeftAlt=true sample()
        target=ground distance=350 frames()
        assert(overlay.visibility==3, "lost the trunk against nearby terrain")
        keys.LeftAlt=false sample() settle()
        assert(loadout:Get(index).item==axe and not timers[300])
    """)


def test_trunk_margin_respects_range_obstacles_and_direct_targets(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtility.ue4ss_adapter")
        local ctx=adapter.get_context()
        edge={actor=tree,depth=210,gap=15}
        target=rock
        assert(adapter.resource_target(ctx).role=="pickaxe")
        target=widget("BP_MapObject_DestroyableWall_Rock01_C")
        assert(not adapter.resource_target(ctx) and sweeps==0)
        target=widget("LandscapeStreamingProxy") distance=100
        assert(not adapter.resource_target(ctx) and sweep_end==100)
        target=nil
        edge.depth=600
        assert(not adapter.resource_target(ctx) and sweep_end<=510)
        edge.depth=210 edge.gap=30
        assert(not adapter.resource_target(ctx))
        edge.gap=15 edge.actor=rock
        assert(not adapter.resource_target(ctx))
        edge.actor=tree edge.overlap=true
        assert(not adapter.resource_target(ctx))
        edge.overlap=false
        assert(adapter.resource_target(ctx).role=="axe")
        edge=nil
        press("LeftAlt")
        assert(timers[300] and exchanges==0)
    """)


def setup_shoulder(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local cliff=widget("StaticMeshActor")
        local camera=pc.PlayerCameraManager
        boxes=0
        shoulder_actor=tree
        function camera:GetCameraLocation() return {X=-350,Y=camera_y or 80,Z=130} end
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,draw,hit)
            local actor=target or cliff
            if finish.X<1000 then
                if not obstruction then return false end
                actor=obstruction
            end
            hit.ImpactPoint={X=actor==cliff and 1250 or distance or 150,Y=camera_y or 80,Z=130}
            hit.HitObjectHandle={Actor={Get=function() return actor end}}
            hit.Item=-1
            return true
        end
        function system:BoxTraceSingle(owner,start,finish,half,rotation,channel,complex,ignore,draw,hit,selfIgnore)
            boxes=boxes+1
            if not selfIgnore or owner~=pc.Pawn then return false end
            if overlap_until and start.X<overlap_until then
                hit.bStartPenetrating=true
                hit.ImpactPoint=start
                return true
            end
            local depth=trunk_depth or 210
            if start.X>depth or finish.X<depth then return false end
            local y=start.Y+(finish.Y-start.Y)*(depth-start.X)/(finish.X-start.X)
            if math.abs(y-(trunk_y or 0))>half.Y then return false end
            hit.ImpactPoint={X=depth,Y=trunk_y or 0,Z=130}
            hit.HitObjectHandle={Actor={Get=function() return shoulder_actor end}}
            hit.Component={Get=function() return shoulder_actor==tree and trunk or nil end}
            hit.Item=instance
            return true
        end
    """)


@pytest.mark.parametrize("near_y,front,sphere_overlap,ground", [
    (-10, -5, False, 830), (80, -5, False, 910), (25, -5, True, 480), (-40, 15, False, 620),
])
def test_close_trunk_at_sweep_start(lua, tmp_path, near_y, front, sphere_overlap, ground):
    setup_shoulder(lua, tmp_path)
    lua.globals().near_y = near_y
    lua.globals().front = front
    lua.globals().sphere_overlap = sphere_overlap
    lua.globals().distance = ground
    lua.execute("""
        camera_y=60
        target=widget("LandscapeStreamingProxy")
        if sphere_overlap then edge={actor=rock,depth=-350,gap=10,overlap=true} end
        local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        function system:BoxTraceSingle(owner,start,finish,half,rotation,channel,complex,ignore,draw,hit)
            if math.abs(start.Y-near_y)>half.Y or start.X>front+60 or finish.X<front then return false end
            hit.bStartPenetrating=start.X>=front
            hit.ImpactPoint=hit.bStartPenetrating and start or {X=front,Y=near_y,Z=130}
            hit.HitObjectHandle={Actor={Get=function() return tree end}}
            hit.Component={Get=function() return trunk end}
            hit.Item=instance
            return true
        end
        require("SmartUtility.hud_toast").show=function(message) toast=message end
        local lines={}
        function print(line) lines[#lines+1]=line end
        report()
        local log=table.concat(lines)
        assert(log:find("initial overlap actor=InstancedFoliageActor") and log:find("source=close actor="), log)
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"] and projected==front, toast)
        assert(toast:find("Wood") and toast:find("Equip axe"))
        obstruction=widget("StaticMeshActor") frames()
        assert(overlay.visibility==1)
        obstruction=nil
        local saved=front
        front=-50 frames()
        assert(overlay.visibility==1)
        front=saved
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe)
    """)


def test_shoulder_camera_finds_visible_trunk_in_front_of_player(lua, tmp_path):
    setup_shoulder(lua, tmp_path)
    lua.execute("""
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"], "trunk in front of pawn missed")
        assert(projected==210)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe and active==-1 and not timers[300])
    """)


def test_camera_overlap_still_finds_visible_trunk_but_not_through_wall(lua, tmp_path):
    setup_shoulder(lua, tmp_path)
    lua.execute("""
        edge={actor=rock,depth=-350,gap=10,overlap=true}
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"] and projected==210)
        obstruction=widget("StaticMeshActor")
        frames()
        assert(overlay.visibility==1)
        require("SmartUtility.hud_toast").show=function(message) toast=message end
        report()
        assert(toast:find("blocked") and not toast:find("Equip axe"), toast)
        obstruction=nil
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe)
    """)


def test_spruce_after_initial_overlap_needs_a_clear_in_range_hit(lua, tmp_path):
    setup_shoulder(lua, tmp_path)
    lua.execute("""
        camera_y,overlap_until,trunk_depth=60,25,185
        trunk.StaticMesh.GetFName=function() return "Spruce_Norway_Desktop_3_Forest_001" end
        edge={actor=rock,depth=-350,gap=10,overlap=true}
        frames()
        assert(overlay and overlay.visibility==3 and projected==185 and labels["Equip axe"])
        require("SmartUtility.hud_toast").show=function(message) toast=message end
        report()
        assert(toast:find("Wood") and toast:find("1.9 m") and toast:find("Equip axe"), toast)
        obstruction=widget("StaticMeshActor") frames()
        assert(overlay.visibility==1)
        obstruction=nil trunk_depth=499 frames()
        assert(overlay.visibility==1)
        trunk_depth=185 overlap_until=200 frames()
        assert(overlay.visibility==1)
        overlap_until=25
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe)
    """)


def test_shoulder_target_respects_obstacles_direct_aim_and_release(lua, tmp_path):
    setup_shoulder(lua, tmp_path)
    lua.execute("""
        target=rock frames()
        assert(boxes==0 and labels["Equip pickaxe"])
        target=widget("StaticMeshActor") frames()
        assert(boxes==0 and overlay.visibility==1)
        obstruction=target target=nil frames()
        assert(boxes>0 and overlay.visibility==1)
        obstruction=nil frames()
        assert(overlay.visibility==3 and labels["Equip axe"])
        keys.LeftAlt=true sample()
        instance=2
        keys.LeftAlt=false sample() settle()
        assert(not timers[300] and exchanges==0)
        shoulder_actor=rock frames()
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick and not timers[300])
    """)


@pytest.mark.parametrize("side", [-1, 1])
def test_extra_margin_on_both_sides_is_limited_to_trees(lua, tmp_path, side):
    setup_shoulder(lua, tmp_path)
    lua.globals().side = side
    lua.execute("""
        camera_y=60*side
        trunk_y=105*side
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"])
        trunk_y=115*side
        frames()
        assert(overlay.visibility==1)
        trunk_y=-45*side
        frames()
        assert(overlay.visibility==3)
        shoulder_actor=rock
        frames()
        assert(overlay.visibility==1)
    """)


def test_shoulder_sweep_tracks_yaw_pitch_and_camera_side(lua):
    lua.execute("""
        local resource=require("SmartUtility.resource_target")
        local player={X=100,Y=200,Z=80}
        for _,side in ipairs({-1,1}) do
            local camera={X=100+side*60,Y=-100,Z=200}
            local limit={X=camera.X,Y=500,Z=100}
            local box=resource.shoulder_sweep(player,camera,limit,math.pi/2,20,30)
            assert(math.abs(box.start.Y-200)<0.001 and math.abs(box.start.Z-150)<0.001)
            assert(math.abs(box.finish.Y-500)<0.001 and box.finish.Z==100)
            assert(math.abs(box.start.X-(100+side*35))<0.001)
            assert(math.abs(box.half.Y-55)<0.001)
            limit.Y=175
            assert(not resource.shoulder_sweep(player,camera,limit,math.pi/2,20,30))
        end
    """)


def test_disabled_setting_skips_traces_and_preserves_mount_and_chords(lua, tmp_path):
    lua.execute('require("config").context_tools=false')
    setup_aim(lua, tmp_path)
    lua.execute("""
        target=tree
        for i=1,20 do sample() end
        press("LeftAlt") timers[300]() timers[350]()
        assert(riding and active==5 and traces==0 and sweeps==0)
        press("LeftAlt")
        press("Two","LeftAlt") settle()
        assert(loadout:Get(index).item==pick and traces==0)
    """)


def test_lost_target_changed_instance_empty_slot_and_menu_consume_alt(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        target=tree
        keys.LeftAlt=true sample()
        instance=2
        keys.LeftAlt=false sample() settle()
        assert(not timers[300] and exchanges==0)
        keys.LeftAlt=true sample()
        target=nil
        keys.LeftAlt=false sample() settle()
        assert(not timers[300] and exchanges==0)
        target=tree pc.bShowMouseCursor=true
        press("LeftAlt") settle()
        pc.bShowMouseCursor=false
        assert(not timers[300] and exchanges==0)
        loadout:Get(4).item=nil
        choose(8,nil)
        press("LeftAlt") settle()
        assert(not timers[300] and exchanges==0 and index==1 and loadout:Get(4).item==axe)
    """)


def test_pickups_walls_unverified_fish_hits_distant_rocks_and_decor_preserve_smart_mount(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        function check_mount(actor)
            target=actor
            timers[300]=nil
            press("LeftAlt") assert(timers[300]) timers[300]() timers[350]()
            assert(active==5 and riding)
            target=tree
            press("LeftAlt")
            assert(not riding and active==-1 and exchanges==0)
        end
        check_mount(widget("BP_MapObject_PickupItem_SmallStone_C"))
        check_mount(widget("BP_MapObject_DestroyableWall_Rock01_C"))
        check_mount(widget("PalFishShadow"))
        distance=600 check_mount(rock)
        distance=200
        trunk.StaticMesh.GetFName=function() return "SM_pal_b00_tree_ConiferForestPack_CutStump_1" end
        check_mount(tree)
        trunk.StaticMesh.GetFName=function() return "SM_pal_b00_tree_ConiferForestPack_FallenTree" end
        check_mount(tree)
        trunk.StaticMesh.GetFName=function() return "SM_b07_pine_mature_01" end
        timers[300]=nil
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe and not timers[300])
    """)


def test_report_identifies_hit_even_when_unclassified_without_equipping(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        local lines={}
        function print(line) lines[#lines+1]=line end
        target=tree report()
        target=widget("BP_MapObject_DestroyableWall_Rock01_C") report()
        local log=table.concat(lines)
        assert(log:find("PalFoliageISMComponent") and log:find("SM_Plant_Tree_Pine_Mature_01"))
        assert(log:find("role=axe") and log:find("BP_MapObject_DestroyableWall_Rock01_C"))
        assert(exchanges==0 and active==-1)
    """)


def test_midair_or_swimming_never_selects_a_tool(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        target=tree
        function pc.Pawn.CharacterMovement:IsFalling() return airborne end
        function pc.Pawn:IsSwimming() return swimming end
        airborne=true
        press("LeftAlt") timers[350]()
        assert(active==7 and riding)
        press("LeftAlt")
        airborne=false swimming=true
        press("LeftAlt") settle()
        assert(index==1 and exchanges==0 and not timers[300])
    """)


def test_direct_tree_and_ore_on_release_and_manual_stow(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        keys.LeftAlt=true sample()
        target=widget("BP_MapObject_DamagableTree_Yakushima002_C")
        keys.LeftAlt=false sample() settle()
        assert(loadout:Get(index).item==axe)
        press("Three","LeftAlt") settle()
        assert(index==1 and loadout:Get(8).item==axe)
        target=widget("PalMapObjectWeakPointOre")
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick and not timers[300])
    """)


def test_remapped_smart_mount_keeps_manual_tools_only(lua, tmp_path):
    lua.execute('require("config").hotkeys.smart={"F","ALT"}')
    setup_aim(lua, tmp_path)
    lua.execute("""
        target=tree
        press("LeftAlt") settle()
        assert(traces==0 and index==1 and not timers[300])
        bindings["70:1"]() timers[300]() timers[350]()
        assert(riding and active==5 and traces==0)
    """)


@pytest.mark.parametrize("mesh", [
    "Oak_White_Desktop_Field_3_001", "SM_Plant_Tree_Pine_Mature_01", "Spruce_Norway_Desktop_1_Forest",
])
def test_foliage_base_component_equips_axe_and_distinguishes_trunks(lua, tmp_path, mesh):
    setup_aim(lua, tmp_path)
    lua.globals().mesh_name = mesh
    lua.execute("""
        trunk=widget("PalFoliageISMComponentBase")
        trunk.StaticMesh=obj({GetFName=function() return mesh_name end})
        target,instance=tree,1
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe, "tree did not equip the axe")
        press("Three","LeftAlt") settle()
        keys.LeftAlt=true sample()
        instance=2
        keys.LeftAlt=false sample() settle()
        assert(index==1 and not timers[300], "changed trunk must cancel Alt")
    """)


def test_foliage_base_rejects_debris_and_missing_instances(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        trunk=widget("PalFoliageISMComponentBase")
        target=tree
        local adapter=require("SmartUtility.ue4ss_adapter")
        local ctx=adapter.get_context()
        for _, name in ipairs({"BrokenTree01_Branch", "SM_pal_b00_tree_ConiferForestPack_Branch", "Palm_Yucca_Seedling"}) do
            trunk.StaticMesh=obj({GetFName=function() return name end})
            assert(not adapter.resource_target(ctx), name)
        end
        instance=-1
        trunk.StaticMesh=obj({GetFName=function() return "Oak_White_Desktop_Field_3_001" end})
        assert(not adapter.resource_target(ctx))
    """)


def test_meteor_bone_and_crystal_nodes_show_prompt_and_equip_pickaxe(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        local meteor=widget("BP_MapObject_MeteorDrop_Damagable_C")
        target=meteor instance=-1 frames()
        assert(overlay and overlay.visibility==3 and labels.Alt and labels["Equip pickaxe"])
        assert(projected==210)
        press("LeftAlt") settle() frames()
        assert(loadout:Get(index).item==pick and overlay.visibility==1 and not timers[300])
        press("Two","LeftAlt") settle()

        local resource=require("SmartUtility.resource_target")
        assert(resource.role("BP_MapObject_DamagableBone0001_C", "StaticMeshComponent", "", -1)=="pickaxe")
        assert(resource.role("BP_MapObject_Yakushima_Crystal_C", "StaticMeshComponent", "", -1)=="pickaxe")
        assert(not resource.role("BP_MapObject_PickupItem_MeteorDrop_C", "StaticMeshComponent", "", -1))
        assert(not resource.role("BP_MapObject_PickupItem_MushRoom_C", "StaticMeshComponent", "", -1))
    """)


@pytest.mark.parametrize("mesh", [
    "BrokenTree01",
    "SM_pal_b02_Mushroom_LargeA_Gradation",
    "SM_pal_b02_Mushroom_Clusters_001_A_Gradation_Blue",
    "SM_pal_b08_BigMashroom_01",
    "SM_pln_Mushroom_11",
    "Ginkgo_Biloba_Desktop_1_Field_001_Cherry",
    "pal_b07_Ginkgo_Biloba_Desktop_1_Field_003_Red",
    "Cypress_Italian_Hero_4_Field_002_snow",
    "SM_pal_b00_bamboo_medium",
])
def test_giant_mushrooms_and_additional_tree_families_equip_axe(lua, tmp_path, mesh):
    setup_prompt(lua, tmp_path)
    lua.globals().mesh_name = mesh
    lua.execute("""
        trunk.StaticMesh=obj({GetFName=function() return mesh_name end})
        target,instance=tree,1
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip axe"], mesh_name)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe and not timers[300], mesh_name)
    """)


@pytest.mark.parametrize("mesh", [
    "SM_pal_b05_grass_AncientMushroomGrass_A_01",
    "SM_pal_b08_grass_AncientMushroomGrass_A_01",
    "SM_pal_b07_grass_Lodenfel_Ash_Tree_Yellow",
    "SM_pal_b07_SeaOfTrees_Ground_root_cluster",
])
def test_grass_and_ground_root_foliage_do_not_trigger_axe(lua, tmp_path, mesh):
    setup_aim(lua, tmp_path)
    lua.globals().mesh_name = mesh
    lua.execute("""
        trunk=widget("PalFoliageISMComponentBase")
        trunk.StaticMesh=obj({GetFName=function() return mesh_name end})
        target,instance=tree,1
        local adapter=require("SmartUtility.ue4ss_adapter")
        assert(not adapter.resource_target(adapter.get_context()), mesh_name)
    """)
