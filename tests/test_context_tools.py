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
        function pc.Pawn:K2_GetActorRotation() return {Yaw=0} end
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
        -- Exercise direct aim when the overlap API is unavailable and the pawn scan misses.
        function system:SphereOverlapComponents() error("unsupported output array") end
        function system:SphereTraceSingle()
            traces=traces+1
            return false
        end
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,draw,hit,selfIgnore)
            traces=traces+1
            if owner~=pc.Pawn or not selfIgnore or start.X~=-350 or finish.X<300 then return false end
            if not target then return false end
            for _,actor in ipairs(ignore) do if actor==target then return false end end
            hit.ImpactPoint={X=distance or 210,Y=0,Z=130}
            local actor=target
            hit.HitObjectHandle={Actor={Get=function() return actor end}}
            hit.Component={Get=function() return actor==tree and trunk or nil end}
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
    lua.execute('require("config").debug = true')
    lua.execute('require("config").language="fr"')
    setup_aim(lua, tmp_path)
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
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
    lua.execute('require("config").debug = true')
    setup_aim(lua, tmp_path)
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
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
                function slot:SetSize(size) child.width=size.X end
                function slot:SetAutoSize(value) child.auto=value end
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
        function fishing_actor(x,y,class)
            local fish=widget(class)
            fish.point={X=x,Y=y,Z=0}
            fish.bHidden=false
            function fish:GetWorld() return world end
            function fish:IsActorBeingDestroyed() return false end
            function fish:K2_GetActorLocation() return self.point end
            return fish
        end
        function shadow(x,y) return fishing_actor(x,y,"BP_FishShadow_C") end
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


def test_idle_world_scans_use_separate_ticks_and_slow_down_at_rest(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local a=require("SmartUtilities.ue4ss_adapter")
        local t,events,count,overlap=0,{},{}
        local function record(name)
            if events[t] then overlap=events[t].." overlapped "..name end
            events[t]=name
            count[name]=(count[name] or 0)+1
        end
        for _,name in ipairs({"resource_target","tool_snapshot","sphere_target"}) do
            local f=a[name]
            a[name]=function(...) record(name) return f(...) end
        end
        local find=FindAllOf
        function FindAllOf(name)
            if name=="PalFishShadow" then record("discover") end
            return find(name)
        end
        local yaw=0
        function pc.PlayerCameraManager:GetCameraRotation() return {Yaw=yaw,Pitch=0} end
        local function run(moving)
            count={}
            for i=1,117 do
                t=t+1 now=now+.016
                if moving then yaw=yaw+1 end
                sample()
            end
            assert(not overlap, overlap)
            assert(count.tool_snapshot and count.sphere_target and count.discover)
            assert(overlay and overlay.visibility==3)
            return count.resource_target
        end
        local idle=run(false)
        local moving=run(true)
        assert(idle<moving and moving<=15, idle.."/"..moving)
    """)


def test_dry_ground_skips_fish_discovery_until_water_is_near_or_aimed_at(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local lib=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        function lib:SphereOverlapActors() return near_water==true end
        frames()
        assert(scans==0 and not overlay)
        near_water=true
        frames()
        assert(scans==1 and overlay.visibility==3)
        now=2 near_water=false
        frames()
        assert(scans==1 and overlay.visibility==1)
        target=widget("BP_SimpleWater_C")
        frames()
        assert(scans==2 and overlay.visibility==3)
    """)


def test_fishing_prompt_before_draw_and_alt_release_equip_once(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        frames()
        assert(overlay and overlay.visibility==3 and labels.Alt and labels["Equip fishing rod"])
        assert(projected==1100 and loadout:Get(9).item==rod)
        assert(require("SmartUtilities.i18n").t("fr","draw_rod")=="Sortir la canne")
        keys.LeftAlt=true sample()
        assert(index==1 and exchanges==0)
        keys.LeftAlt=false sample() settle() frames()
        assert(loadout:Get(index).item==rod and exchanges==1 and overlay.visibility==1)
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==1 and timers[300])
        timers[300]() timers[350]()
        assert(riding and active==5 and loadout:Get(index).item==rod)
        press("LeftAlt") settle()
        assert(not riding and active==-1 and exchanges==1)
    """)


def test_mounted_fishing_uses_rider_loadout_and_keeps_mount(lua, tmp_path):
    lua.execute('require("config").debug = true')
    setup_fishing(lua, tmp_path)
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
        press("Three","LeftAlt") settle()
        local rider=pc.Pawn
        function pc:GetDefaultPlayerCharacter() return rider end
        function pc:IsRiding() return true end
        pc.Pawn=obj({GetWorld=rider.GetWorld,K2_GetActorLocation=rider.K2_GetActorLocation,
            CharacterMovement=obj({IsFalling=function() return false end,IsFlying=function() return true end})})
        riding,active=true,7
        hooks["/Script/Engine.PlayerController:ClientRestart"]()
        timers[900]()
        target=widget("BP_SimpleWater_C")
        frames() report()
        assert(overlay and overlay.visibility==3 and labels["Equip fishing rod"], toast)
        assert(toast:find("Fish shadow") and toast:find("Equip fishing rod"), toast)
        press("LeftAlt") settle() frames()
        assert(riding and active==7 and loadout:Get(index).item==rod and loadout:Get(8).item==axe)
        assert(overlay.visibility==1 and exchanges==3)
        aiming=true
        press("Four","LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==3)
        aiming=false
        press("Four","LeftAlt") settle()
        assert(loadout:Get(9).item==rod and exchanges==4 and riding)
    """)


@pytest.mark.parametrize("rank", [1, 2])
def test_salvage_barrel_under_reticle_takes_priority_over_fish(lua, tmp_path, rank):
    lua.execute('require("config").debug = true')
    lua.execute('require("config").language="fr"')
    setup_fishing(lua, tmp_path)
    lua.globals().rank = rank
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
        riding,active=true,6
        function pc.Pawn:IsSwimming() return true end
        target=fishing_actor(700,0,"BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank"..rank.."_C")
        local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local ray=system.LineTraceSingle
        function system:LineTraceSingle(owner,start,finish,...)
            local barrel=target
            if finish.X==700 then target=widget("BP_SimpleWater_C") end
            local contact=ray(self,owner,start,finish,...)
            target=barrel
            return contact
        end
        distance=670
        frames() report()
        assert(overlay and overlay.visibility==3 and labels["Sortir la canne"], toast)
        assert(projected==700 and toast:find("Tonneau") and toast:find("7,0 m"), toast)
        assert(not toast:find("Descends") and exchanges==0)
        press("LeftAlt") settle()
        assert(riding and active==6 and loadout:Get(index).item==rod and exchanges==1)
    """)


def test_salvage_with_water_hit_and_no_fish_rechecks_visibility_and_identity(lua, tmp_path):
    lua.execute('require("config").debug = true')
    setup_fishing(lua, tmp_path)
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
        local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        function system:SphereOverlapComponents() return false end
        shadows={}
        target=widget("BP_SimpleWater_C")
        local barrel=fishing_actor(920,0,"BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank2_C")
        local parts={obj({GetOwner=function() return barrel end})}
        local find=FindAllOf
        function FindAllOf(name)
            if name=="PalMapObjectTreasureBoxSalvageParameterComponent" then return parts end
            return find(name)
        end
        frames() report()
        assert(overlay and overlay.visibility==3 and labels["Equip fishing rod"], toast)
        assert(projected==920 and toast:find("Salvage barrel"), toast)
        barrel.bHidden=true frames()
        assert(overlay.visibility==1)
        barrel.bHidden=false frames()
        keys.LeftAlt=true sample()
        parts={}
        keys.LeftAlt=false sample() settle() frames()
        assert(overlay.visibility==1 and not timers[300] and exchanges==0)
        parts={obj({GetOwner=function() return barrel end})}
        now=2 frames()
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==1)
    """)


def test_mounted_alt_dismounts_over_empty_water_but_not_on_lost_fish(lua, tmp_path):
    setup_fishing(lua, tmp_path)
    lua.execute("""
        riding,active=true,5
        target=widget("BP_SimpleWater_C")
        frames()
        keys.LeftAlt=true sample()
        shadows={}
        keys.LeftAlt=false sample() settle() frames()
        assert(riding and active==5 and overlay.visibility==1 and exchanges==0)
        press("LeftAlt") settle()
        assert(not riding and active==-1 and exchanges==0)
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


@pytest.mark.parametrize("distance_cm, offset", [(1391, 108.1), (1471, 264.1), (1348, 223.2), (2200, 300)])
def test_fishing_prompt_and_alt_at_recorded_offsets_and_further_inland(lua, tmp_path, distance_cm, offset):
    setup_fishing(lua, tmp_path)
    lua.globals().distance_cm = distance_cm
    lua.globals().offset = offset
    lua.execute("""
        fish.point.X=math.sqrt(distance_cm^2-80^2)
        target=widget("BP_SimpleWater_C")
        -- Replay the 1080-unit F6 readings at the fixture's 1.5 viewport scale.
        screenX=640+offset/1.5
        frames()
        assert(overlay and overlay.visibility==3 and labels["Equip fishing rod"], "missing prompt")
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==rod and exchanges==1 and not timers[300])
    """)


def test_fishing_from_inland_uses_same_range_for_f6_prompt_and_alt(lua, tmp_path):
    lua.execute('require("config").debug = true')
    setup_fishing(lua, tmp_path)
    lua.execute("""
        require("SLib.hud_toast").show=function(message) toast=message end
        target=widget("BP_SimpleWater_C")
        fish.point.X=math.sqrt(2500^2-80^2)
        frames() report()
        assert(toast:find("Fish shadow") and toast:find("25.0 m"), toast)
        assert(overlay and overlay.visibility==3 and labels["Equip fishing rod"])
        keys.LeftAlt=true sample()
        fish.point.X=fish.point.X+1
        keys.LeftAlt=false sample() settle() frames() report()
        assert(exchanges==0 and overlay.visibility==1 and toast:find("within 25 m"), toast)
        press("LeftAlt")
        assert(timers[300], "distant shadow captured Alt")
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
        local adapter=require("SmartUtilities.ue4ss_adapter")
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
    lua.execute('require("config").debug = true')
    setup_fishing(lua, tmp_path)
    lua.execute("""
        local lines={}
        function print(line) lines[#lines+1]=line end
        require("SLib.hud_toast").show=function(message) toast=message end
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
        target=widget("BP_SimpleWater_C") distance=410 screenX=860 lines={}
        local closer=shadow(600,0)
        closer.bHidden=true
        shadows={closer,fish}
        report()
        log=table.concat(lines)
        assert(log:find("off reticle") and log:find("offset=220.0 radius=216.0"), log)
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
        assert(overlay.visibility==3 and row.position.X+row.width<=1280)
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


def test_disabled_setting_skips_traces_and_preserves_mount_and_chords(lua, tmp_path):
    lua.execute('require("config").context_tools=false')
    setup_aim(lua, tmp_path)
    lua.execute("""
        target=tree
        for i=1,20 do sample() end
        press("LeftAlt") timers[300]() timers[350]()
        assert(riding and active==5 and traces==0)
        press("LeftAlt")
        press("Two","LeftAlt") settle()
        assert(loadout:Get(index).item==pick and traces==0)
    """)


def test_open_menu_pauses_world_scans_until_gameplay_resumes(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        pc.bShowMouseCursor=true
        traces=0
        for i=1,120 do sample() end
        assert(traces==0, traces)
        pc.bShowMouseCursor=false
        for i=1,10 do sample() end
        assert(traces>0)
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
        press("LeftAlt") timers[300]() timers[350]()
        assert(active==5 and riding)
        press("LeftAlt")
        airborne=false swimming=true
        press("LeftAlt") timers[300]() settle()
        assert(index==1 and exchanges==0)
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
    lua.execute('require("config").hotkeys.smart={"G","ALT"}')
    setup_aim(lua, tmp_path)
    lua.execute("""
        target=tree
        press("LeftAlt") settle()
        assert(traces==0 and index==1 and not timers[300])
        bindings["71:1"]() timers[300]() timers[350]()
        assert(riding and active==5 and traces==0)
    """)


@pytest.mark.parametrize(
    "mesh",
    [
        "Oak_White_Desktop_Field_3_001",
        "SM_Plant_Tree_Pine_Mature_01",
        "Spruce_Norway_Desktop_1_Forest",
        "S_Dead_Tree_qlEtl_lod3",
        "Spruce_Norway_Desktop_3_Forest_001",
    ],
)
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
        local adapter=require("SmartUtilities.ue4ss_adapter")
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

        local resource=require("SmartUtilities.resource_target")
        assert(resource.role("BP_MapObject_DamagableBone0001_C", "StaticMeshComponent", "", -1)=="pickaxe")
        assert(resource.role("BP_MapObject_Yakushima_Crystal_C", "StaticMeshComponent", "", -1)=="pickaxe")
        assert(not resource.role("BP_MapObject_PickupItem_MeteorDrop_C", "StaticMeshComponent", "", -1))
        assert(not resource.role("BP_MapObject_PickupItem_MushRoom_C", "StaticMeshComponent", "", -1))
    """)


@pytest.mark.parametrize(
    "mesh",
    [
        "BrokenTree01",
        "SM_pal_b02_Mushroom_LargeA_Gradation",
        "SM_pal_b02_Mushroom_Clusters_001_A_Gradation_Blue",
        "SM_pal_b08_BigMashroom_01",
        "SM_pln_Mushroom_11",
        "Ginkgo_Biloba_Desktop_1_Field_001_Cherry",
        "pal_b07_Ginkgo_Biloba_Desktop_1_Field_003_Red",
        "Cypress_Italian_Hero_4_Field_002_snow",
        "SM_pal_b00_bamboo_medium",
    ],
)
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


@pytest.mark.parametrize(
    "mesh",
    [
        "SM_pal_b05_grass_AncientMushroomGrass_A_01",
        "SM_pal_b08_grass_AncientMushroomGrass_A_01",
        "SM_pal_b07_grass_Lodenfel_Ash_Tree_Yellow",
        "SM_pal_b07_SeaOfTrees_Ground_root_cluster",
    ],
)
def test_grass_and_ground_root_foliage_do_not_trigger_axe(lua, tmp_path, mesh):
    setup_aim(lua, tmp_path)
    lua.globals().mesh_name = mesh
    lua.execute("""
        trunk=widget("PalFoliageISMComponentBase")
        trunk.StaticMesh=obj({GetFName=function() return mesh_name end})
        target,instance=tree,1
        local adapter=require("SmartUtilities.ue4ss_adapter")
        assert(not adapter.resource_target(adapter.get_context()), mesh_name)
    """)


@pytest.mark.parametrize("home", [7, 8])
@pytest.mark.parametrize("resource", ["tree", "rock", "stump"])
@pytest.mark.parametrize("other", ["empty", "dedicated", "second"])
def test_multicutter_prompt_and_draw_use_the_same_physical_slot(lua, tmp_path, home, resource, other):
    lua.execute('require("config").debug = true')
    lua.execute('require("config").language="fr"')
    setup_prompt(lua, tmp_path)
    lua.execute(
        """
        local home,kind,other=...
        backpack()
        local cutter=item("LaserMiningTool",811)
        bag:Get(0).item=cutter choose(home,-1)
        if other=="empty" then choose(15-home,nil) end
        if other=="second" then
            bag:Get(1).item=item("LaserMiningTool",812)
            choose(15-home,-2)
            cutter=loadout:Get(7).item
        end
        target=kind=="rock" and rock or tree
        if kind=="stump" then trunk.StaticMesh.GetFName=function() return "BrokenTree01" end end
        require("SLib.hud_toast").show=function(message) toast=message end
        frames() report()
        assert(overlay and overlay.visibility==3 and labels["Sortir le découpeur"],toast)
        assert(labels["Sortir le découpeur"].width>=171, "French label clipped at size 14")
        assert(toast:find("Sortir le découpeur") and toast:find("Outils · .*Découpeur multi%-plasma"),toast)
        press("LeftAlt") settle() frames()
        assert(loadout:Get(index).item==cutter and overlay.visibility==1)
        target=target==rock and tree or rock
        frames() press("LeftAlt") settle() frames() report()
        assert(loadout:Get(index).item==cutter and overlay.visibility==1)
        assert(toast:find("Découpeur multi-plasma déjà en main",1,true),toast)
    """,
        home,
        resource,
        other,
    )


def test_native_multicutter_suppresses_both_prompts_and_draws(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        loadout:Get(index).item=item("LaserMiningTool",813)
        for _,node in ipairs({rock,tree}) do
            target=node frames()
            timers[300]=nil
            press("LeftAlt") settle()
            assert(not overlay and exchanges==0 and selections==0 and timers[300])
            timers[300]() timers[350]()
            assert(riding and active==5)
            press("LeftAlt") settle()
            assert(not riding and active==-1)
        end
    """)


def test_held_pickaxe_releases_alt_for_single_and_double_tap_mounts(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        target=rock frames()
        assert(overlay and overlay.visibility==3 and labels["Equip pickaxe"])
        press("LeftAlt") settle() frames()
        assert(loadout:Get(index).item==pick and overlay.visibility==1)

        -- Single tap summons ground mount without moving away from the ore.
        timers[300]=nil
        press("LeftAlt")
        assert(timers[300])
        timers[300]() timers[350]()
        assert(riding and active==5 and loadout:Get(index).item==pick)
        press("LeftAlt")
        assert(not riding and active==-1)

        -- Double tap still summons the flying mount in front of the ore.
        timers[300]=nil timers[350]=nil
        press("LeftAlt")
        assert(timers[300])
        press("LeftAlt")
        assert(timers[350])
        timers[350]()
        assert(riding and active==7 and loadout:Get(index).item==pick)
        press("LeftAlt")
        assert(not riding and active==-1)

        -- Looking away mid-press does not cancel Smart Mount when the prompt was hidden.
        timers[300]=nil
        keys.LeftAlt=true sample()
        target=nil
        keys.LeftAlt=false sample()
        assert(timers[300])
        timers[300]() timers[350]()
        assert(riding and active==5)
        press("LeftAlt")
        assert(not riding and active==-1)

        -- Turning to a tree still shows the axe prompt and equips the axe instead of mounting.
        target=tree frames()
        assert(overlay.visibility==3 and labels["Equip axe"])
        timers[300]=nil
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe and not timers[300] and active==-1)
    """)


def test_palworld_11_harvestable_actors_and_sunreach_foliage(lua):
    lua.execute("""
        local resource=require("SmartUtilities.resource_target")
        for _,id in ipairs({"0018","0020","0021","0022"}) do
            assert(resource.role("BP_MapObject_DamagableRock"..id.."_C","StaticMeshComponent","",-1)=="pickaxe")
        end
        assert(resource.role("BP_MapObject_DamagableWood0001_C","StaticMeshComponent",
            "SM_pal_b09_Hickory_Pignut_Undergrowth",-1)=="axe")
        assert(resource.role("InstancedFoliageActor","PalFoliageISMComponent",
            "SM_pal_b09_tree_RainforestMahoganyTree_01",0)=="axe")
        assert(not resource.role("InstancedFoliageActor","PalFoliageISMComponent","SM_pal_b09_SM_Jungle_Pine1",0))
    """)


def test_native_multicutter_displaced_by_a_loan_is_not_a_stored_tool(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        local native=item("LaserMiningTool",814)
        loadout:Get(4).item=native
        press("Three","LeftAlt") settle()
        assert(loadout:Get(8).item==native and loadout:Get(index).item==axe)
        target=rock frames()
        assert(labels["Equip pickaxe"] and not labels["Equip multicutter"])
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==pick and loadout:Get(8).item==axe)
        press("Two","LeftAlt") settle()
        assert(loadout:Get(4).item==native)
    """)


def test_prompt_follows_only_the_interaction_for_its_actor(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        local prompt=require("SmartUtilities.resource_prompt")
        local build=StaticConstructObject
        local canvas=build()
        local box=obj({IsVisible=function() return true end})
        function box:AddChildToVerticalBox(row) self.row=row return obj({}) end
        local owner=widget("Ore")
        local indicator=obj({IndicatorVerticalBox=box,IsVisible=function() return true end,
            ["Interactive Object"]=obj({GetOwner=function() return owner end})})
        local listener=obj({GetOwningPlayer=function() return pc end,WidgetTree=obj({RootWidget=canvas}),
            WBP_PalInteractiveObjectIndicatorCanvas=indicator})
        local find=FindAllOf
        function FindAllOf(cls)
            if cls=="WBP_PalHUD_InGame_InputListener_C" then return {listener} end
            return find(cls)
        end
        local lib=StaticFindObject("WidgetBlueprintLibrary")
        local create=lib.Create
        local lookup=StaticFindObject
        local interact=obj({})
        function StaticFindObject(path)
            if path:find("WBP_Ingame_Interact_C") then return interact end
            return lookup(path)
        end
        function lib:Create(player,class,...)
            if class~=interact then return create(self,player,class,...) end
            local row=build()
            row.WidgetTree=obj({})
            row.CanvasPanel_btn=build()
            row.KeyGuide=build()
            row.BP_PalTextBlock_C_101=build()
            function row:SetInteractText(s) self.caption=s end
            function row:RemoveFromParent() self.removed=true end
            return row
        end
        local hit={role="pickaxe",id=owner:GetAddress(),point={X=50}}
        prompt.show(pc,hit,"fr",print,"Alt")
        assert(box.row and box.row.visibility==3 and not projected and roots==0)
        owner=widget("Pickup")
        hit.distance=520
        indicator.CanvasPanel_1=obj({
            IsVisible=function() return true end,
            RenderTransform={Translation={X=670,Y=370}},
            Slot=obj({GetAlignment=function() return {X=0,Y=0.5} end}),
            GetDesiredSize=function() return {X=147,Y=48} end})
        prompt.show(pc,hit,"fr",print,"Ctrl")
        assert(box.row.removed and projected==50 and canvas.first.auto and roots==0)
        assert(canvas.first.position.Y+48<=346, "too-far hint overlaps pickup action")
        indicator.CanvasPanel_1.RenderTransform.Translation.X=200
        hit.distance=380
        prompt.show(pc,hit,"fr",print,"Ctrl")
        assert(canvas.first.position.Y==336)
        assert(labels.Ctrl and labels.Ctrl.value=="Ctrl")
        local row=canvas.first
        local guide=build()
        local input=require("SLib.input")
        input.bind=function(icon,action)
            assert(icon==guide and action=="ChangeWeaponNext_GamePad")
            return true
        end
        require("SLib.widgets").blueprint=function() return guide end
        prompt.show(pc,hit,"fr",print,"Ctrl",true)
        assert(canvas.first==row and guide.visibility==3 and labels.Y.visibility==1)
        prompt.show(pc,hit,"fr",print,"Ctrl",false)
        assert(canvas.first==row and guide.visibility==1 and labels.Ctrl.visibility==3)
        prompt.hide()
        assert(canvas.first.visibility==1)
    """)


@pytest.mark.parametrize("kind", ["tree", "rock"])
def test_lost_resource_address_does_not_abort_aim(lua, tmp_path, kind):
    setup_aim(lua, tmp_path)
    lua.execute(
        """
        target = _G[...]
        local object = target == tree and trunk or rock
        local attempted = false
        function object:GetAddress() attempted=true error("expired") end
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local aim = {}
        local result = adapter.resource_target(adapter.get_context(), function() end, nil, aim)
        assert(attempted and not result and aim.reason ~= "aim_failed")
    """,
        kind,
    )
