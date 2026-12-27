import pytest
from tool_host import loan_loadout


def setup_aim(lua, tmp_path):
    loan_loadout(lua, tmp_path)
    lua.execute("""
        if require("config").utility_tools then
            choose(7,4)
            axe=item("Axe_Steal",345)
            loadout:Get(4).item=axe
            choose(8,4)
            loadout:Get(4).item=item("Other",666)
        end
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


def test_tool_snapshot_reads_only_rider_state_and_preserves_unknown(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local ctx=adapter.get_context()
        local extra=0
        local function unused() extra=extra+1 return false end
        ctx.holder.GetSpawnedOtomoID=unused
        ctx.pawn.IsSwimming=unused
        ctx.pawn.CharacterMovement.IsFalling=unused
        function pc:IsRiding() return true end
        assert(adapter.tool_snapshot(ctx).riding==true)
        function pc:IsRiding() return false end
        riding=true
        assert(adapter.tool_snapshot(ctx).riding==true)
        ctx.rider_comp=nil
        assert(adapter.tool_snapshot(ctx).riding==false)
        function pc:IsRiding() error("unavailable") end
        assert(adapter.tool_snapshot(ctx).riding==nil)
        assert(extra==0)
    """)


def test_resource_view_tracks_terrain_without_querying_the_party(lua, tmp_path):
    setup_aim(lua, tmp_path)
    lua.execute("""
        local adapter=require("SmartUtilities.ue4ss_adapter")
        local ctx=adapter.get_context()
        local slots,swimming,falling=0,false,false
        function ctx.holder:GetSpawnedOtomoID() slots=slots+1 return active end
        function ctx.pawn:IsSwimming() return swimming end
        function ctx.pawn.CharacterMovement:IsFalling() return falling end
        function ctx.pawn.CharacterMovement:IsFlying() return false end
        assert(adapter.resource_view(ctx).on_foot)
        swimming=true
        assert(not adapter.resource_view(ctx).on_foot)
        swimming,falling=false,true
        assert(not adapter.resource_view(ctx).on_foot)
        riding,active=true,6
        local view=adapter.resource_view(ctx)
        assert(view.riding and not view.on_foot and view.camera)
        assert(slots==0)
        assert(adapter.movement(ctx).spawned==6 and slots==1)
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
            function w:SetBrushColor(value) self.brush=value end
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
        for _,name in ipairs({"resource_view","tool_snapshot","sphere_target"}) do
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
            return count.resource_view
        end
        local idle=run(false)
        local moving=run(true)
        assert(idle<moving and moving<=15, idle.."/"..moving)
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
        timers[300]() timers[50]()
        assert(riding and active==5 and loadout:Get(index).item==rod)
        press("LeftAlt") timers[300]() settle()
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
        press("LeftAlt") timers[300]() settle()
        assert(not riding and active==-1 and exchanges==0)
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
        press("LeftAlt") timers[300]() timers[50]()
        assert(riding and active==5 and traces==0)
        press("LeftAlt") timers[300]()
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
            press("LeftAlt") assert(timers[300]) timers[300]() timers[50]()
            assert(active==5 and riding)
            target=tree
            press("LeftAlt") timers[300]()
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
        bindings["71:1"]() timers[300]() timers[50]()
        assert(riding and active==5 and traces==0)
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
            timers[300]() timers[50]()
            assert(riding and active==5)
            press("LeftAlt") timers[300]() settle()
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
        timers[300]() timers[50]()
        assert(riding and active==5 and loadout:Get(index).item==pick)
        press("LeftAlt") timers[300]()
        assert(not riding and active==-1)

        -- Double tap still summons the flying mount in front of the ore.
        timers[300]=nil timers[50]=nil
        press("LeftAlt")
        assert(timers[300])
        press("LeftAlt")
        assert(timers[50])
        timers[50]()
        assert(riding and active==7 and loadout:Get(index).item==pick)
        press("LeftAlt") timers[300]()
        assert(not riding and active==-1)

        -- Looking away mid-press does not cancel Smart Mount when the prompt was hidden.
        timers[300]=nil
        keys.LeftAlt=true sample()
        target=nil
        keys.LeftAlt=false sample()
        assert(timers[300])
        timers[300]() timers[50]()
        assert(riding and active==5)
        press("LeftAlt") timers[300]()
        assert(not riding and active==-1)

        -- Turning to a tree still shows the axe prompt and equips the axe instead of mounting.
        target=tree frames()
        assert(overlay.visibility==3 and labels["Equip axe"])
        timers[300]=nil
        press("LeftAlt") settle()
        assert(loadout:Get(index).item==axe and not timers[300] and active==-1)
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


def setup_interaction(lua, tmp_path):
    setup_prompt(lua, tmp_path)
    lua.execute("""
        local build=StaticConstructObject
        canvas=build()
        interaction_box=obj({IsVisible=function() return true end})
        function interaction_box:AddChildToVerticalBox(row) self.row=row return obj({}) end
        owner=widget("Ore")
        indicator=obj({IndicatorVerticalBox=interaction_box,IsVisible=function() return true end,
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
            function row:SetIsValidInteract(value) self.available=value end
            function row:SetInteractText(s) self.caption=s end
            function row:RemoveFromParent() self.removed=true end
            return row
        end
    """)


def test_prompt_follows_only_the_interaction_for_its_actor(lua, tmp_path):
    setup_interaction(lua, tmp_path)
    lua.execute("""
        local prompt=require("SmartUtilities.resource_prompt")
        local build=StaticConstructObject
        local hit={role="pickaxe",id=owner:GetAddress(),point={X=50}}
        prompt.show(pc,hit,"fr",print,"Alt")
        assert(interaction_box.row and interaction_box.row.visibility==3 and not projected and roots==0)
        owner=widget("Pickup")
        hit.distance=520
        indicator.CanvasPanel_1=obj({
            IsVisible=function() return true end,
            RenderTransform={Translation={X=670,Y=370}},
            Slot=obj({GetAlignment=function() return {X=0,Y=0.5} end}),
            GetDesiredSize=function() return {X=147,Y=48} end})
        prompt.show(pc,hit,"fr",print,"Ctrl")
        assert(interaction_box.row.removed and projected==50 and canvas.first.auto and roots==0)
        assert(canvas.first.position.Y+48<=346, "too-far hint overlaps pickup action")
        indicator.CanvasPanel_1.RenderTransform.Translation.Y=355
        prompt.show(pc,hit,"fr",print,"Ctrl")
        assert(canvas.first.position.Y+48<=331, "hint covers the building owner below the action")
        indicator.CanvasPanel_1.RenderTransform.Translation.Y=25
        prompt.show(pc,hit,"fr",print,"Ctrl")
        assert(canvas.first.position.Y==336, "distant action moved the hint")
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
