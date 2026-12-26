"""Engine reads behind the tool suggestion, against a minimal fake engine."""

import math

import pytest


@pytest.fixture
def engine(lua):
    lua.execute("""
        local address=0
        function object(class,fields)
            address=address+1
            local id=address
            local o=fields or {}
            o.class=class
            o.IsValid=o.IsValid or function() return true end
            o.GetAddress=o.GetAddress or function() return id end
            return o
        end
        function mesh(name) return object("StaticMesh",{GetFName=function() return name end}) end
        now=0
        os.clock=function() return now end
        layout=object("Layout")
        function layout:GetViewportSize() return {X=1920,Y=1080} end
        function layout:GetViewportScale() return 1.5 end
        screen={}
        function layout:ProjectWorldLocationToWidgetPosition(pc,point,out)
            local pos=screen[point.X] or {640,360}
            out.X,out.Y=pos[1],pos[2]
            return not behind
        end
        lib=object("Kismet")
        function lib:LineTraceSingle(pawn,from,to,channel,complex,ignore,draw,hit)
            local found=trace and trace(from,to,ignore)
            if not found then return false end
            for k,v in pairs(found) do hit[k]=v end
            hit.ImpactPoint=hit.ImpactPoint or to
            return true
        end
        function lib:SphereOverlapActors() return near_water==true end
        function StaticFindObject(path) return path:find("Layout") and layout or lib end
        discoveries=0
        shadows,barrels={},{}
        function FindAllOf(name)
            if name=="PalFishShadow" then discoveries=discoveries+1 return shadows end
            local parts={}
            for i,actor in ipairs(barrels) do parts[i]=object("Part",{GetOwner=function() return actor end}) end
            return parts
        end
        world=object("World")
        pawn=object("Pawn",{GetWorld=function() return world end,
            K2_GetActorLocation=function() return {X=0,Y=0,Z=80} end,
            K2_GetActorRotation=function() return {Yaw=0} end})
        pc=object("Controller",{Pawn=pawn,PlayerCameraManager=object("Camera",{
            GetCameraLocation=function() return {X=-350,Y=0,Z=130} end,
            GetCameraRotation=function() return {Yaw=0,Pitch=0} end})})
        ctx={pc=pc,pawn=pawn,pawn_id=pawn:GetAddress(),token=1}
        motion={}
        adapter=require("SmartUtilities.resource_adapter")({
            equipment_owner=function() return pawn end,
            fishing_component=function() return rod_component end,
            movement=function() return motion end,
            to_text=tostring,
            class_name_of=function(o) return o and o.class or "None" end,
            hit_actor=function(hit) return hit.actor end,
            hit_object=function(ref) return ref end,
            trace_color={},
        })
        view=assert(adapter.resource_view(ctx))
        function fishing_actor(class,x,y)
            return object(class,{bHidden=false,GetWorld=function() return world end,
                IsActorBeingDestroyed=function() return false end,
                K2_GetActorLocation=function() return {X=x,Y=y or 0,Z=0} end})
        end
        function aim_at(surface) return {contact=true,hit={actor=surface},ignore={}} end
        function fishing(surface,defer) return adapter.fishing_target(ctx,view,aim_at(surface),nil,defer) end
        water=object("BP_SimpleWater_C")
        function lines() local out={} return out,function(...) out[#out+1]=string.format(...) end end
    """)
    return lua


def test_view_rejects_another_pawn_and_describes_motion(engine):
    engine.execute("""
        assert(view.on_foot and not view.riding and view.player.Z==80)
        motion={falling=true}
        local air=adapter.resource_view(ctx)
        assert(not air.on_foot and not air.riding)
        motion={riding=true,falling=true}
        local rider=adapter.resource_view(ctx)
        assert(rider.riding and not rider.on_foot and rider.lib)
        ctx.pawn_id=-1
        assert(not adapter.resource_view(ctx))
    """)


@pytest.mark.parametrize(
    "role, upper, lower, expected",
    [
        ("pickaxe", "self", "self", "contact"),
        ("pickaxe", None, "self", "contact"),
        ("pickaxe", None, None, "no_contact"),
        ("pickaxe", "concealed", "concealed", "hidden"),
        ("pickaxe", "wall", "wall", "blocked"),
        ("pickaxe", "expired", "expired", "blocked"),
        ("axe", None, None, "clear"),
        ("axe", "wall", "wall", "blocked"),
    ],
)
def test_sight_distinguishes_contact_from_leftover_collision(engine, role, upper, lower, expected):
    engine.execute(
        """
        local role,upper,lower,expected=...
        local node=object("BP_MapObject_DamagableRock0012_C")
        local hits={
            self={actor=node,Component=object("StaticMeshComponent")},
            concealed={actor=node,Component=object("StaticMeshComponent",{bHiddenInGame=true})},
            wall={actor=object("Wall"),Component=object("StaticMeshComponent")},
            expired={actor=object("Rock",{GetAddress=function() error("expired") end})},
        }
        trace=function(from) return hits[from.Z>80 and upper or from.Z==80 and lower] end
        local item={id=node:GetAddress(),role=role,point={X=200,Y=0,Z=80}}
        local sight=adapter.resource_sight(view,item)
        assert(sight==expected, sight)
    """,
        role,
        upper,
        lower,
        expected,
    )


def test_sight_accepts_only_the_same_trunk_instance(engine):
    engine.execute("""
        local trunk=object("PalFoliageISMComponent")
        trace=function() return {Component=trunk,Item=3,bStartPenetrating=true} end
        local item={id=trunk:GetAddress().."/3",role="axe",point={X=35,Y=0,Z=120}}
        assert(adapter.resource_sight(view,item)=="contact")
        item.id=trunk:GetAddress().."/4"
        assert(adapter.resource_sight(view,item)=="blocked")
    """)


def test_suggestion_reuses_only_current_overlap_geometry(engine):
    engine.execute("""
        package.loaded["SmartUtilities.ue4ss_adapter"]=adapter
        local suggestion=require("SmartUtilities.tool_suggestion").new({can_draw=function() return true end})
        local resource=require("SmartUtilities.resource_target")
        local distance,cos,sin=resource.distance,math.cos,math.sin
        local distances,cosines,sines,traces=0,0,0,0
        function resource.distance(...) distances=distances+1 return distance(...) end
        function math.cos(a) cosines=cosines+1 return cos(a) end
        function math.sin(a) sines=sines+1 return sin(a) end
        local positions={200,350,500,550,600,601}
        local trees=object("PalFoliageISMComponent",{StaticMesh=mesh("SM_Tree"),
            GetInstancesOverlappingSphere=function() return {1,2,3,4,5,6} end,
            GetInstanceTransform=function(_,i,out)
                out.Translation={X=positions[i],Y=0,Z=-40}
                return true
            end})
        function lib:SphereOverlapComponents(_,_,_,_,_,_,out) out[1]=trees return true end
        function adapter.resource_sight() traces=traces+1 return "clear" end
        local first=assert(suggestion.target(ctx,{}))
        assert(first.distance==200 and traces==3)
        assert(distances==6 and cosines==1 and sines==1)
        function lib:SphereOverlapComponents() return false end
        function pawn:K2_GetActorLocation() return {X=-350,Y=0,Z=80} end
        now=0.1
        local retained=assert(suggestion.target(ctx,{}))
        assert(retained.distance==550 and not retained.actionable and distances==7)
    """)


def test_unreadable_foliage_does_not_hide_a_rock(engine):
    engine.execute("""
        local rock=object("BP_MapObject_DamagableRock0012_C",{
            K2_GetActorLocation=function() return {X=395,Y=0,Z=70} end})
        local foliage=object("PalFoliageISMComponent",{StaticMesh=mesh("SM_Tree"),
            GetInstancesOverlappingSphere=function() error("unavailable") end})
        local stone=object("StaticMeshComponent",{GetOwner=function() return rock end})
        function lib:SphereOverlapComponents(_,_,_,_,_,_,out) out[1],out[2]=foliage,stone return true end
        function lib:SphereTraceSingle() return false end
        local items,_,incomplete=adapter.nearby_resources(view)
        assert(incomplete and #items==1 and items[1].id==rock:GetAddress() and items[1].role=="pickaxe")
    """)


def test_sweeps_replace_an_unavailable_overlap(engine):
    engine.execute("""
        local stump=object("PalFoliageISMComponent",{StaticMesh=mesh("BrokenTree01")})
        function lib:SphereOverlapComponents() error("unsupported output array") end
        function lib:SphereTraceSingle(_,start,finish,_,_,_,_,_,hit)
            if finish.X<400 or math.abs(finish.Y)>20 then return false end
            hit.ImpactPoint,hit.Component,hit.Item={X=160,Y=20,Z=120},stump,0
            return true
        end
        local items,_,incomplete=adapter.nearby_resources(view)
        assert(incomplete and #items==1 and items[1].role=="axe" and items[1].kind=="stump")
    """)


@pytest.mark.parametrize(
    "class_name, distance, kind, reason",
    [
        ("LandscapeStreamingProxy", 200, "ground", "aim_ground_hint"),
        ("BP_SimpleWater_C", 200, "water", "aim_water_hint"),
        ("BP_MapObject_DestroyableWall_Rock01_C", 200, "obstacle", "aim_obstacle_hint"),
        ("BP_MapObject_PickupItem_SmallStone_C", 200, "obstacle", "aim_obstacle_hint"),
        ("BP_MapObject_DamagableRock0012_C", 800, "pickaxe", "aim_far"),
        ("BP_MapObject_DamagableRock0012_C", 200, "pickaxe", None),
    ],
)
def test_camera_ray_explains_what_it_hits(engine, class_name, distance, kind, reason):
    engine.execute(
        """
        local class,distance,kind,reason=...
        trace=function() return {actor=object(class),ImpactPoint={X=distance,Y=0,Z=80}} end
        local ray=adapter.camera_ray(ctx,view)
        local aim,log,report={},lines()
        local target=adapter.ray_resource(view,ray,report,aim)
        assert(aim.kind==kind and aim.reason==reason and aim.distance==distance, aim.reason)
        assert((target~=nil)==(reason==nil) and log[1]:find(class,1,true))
    """,
        class_name,
        distance,
        kind,
        reason,
    )


@pytest.mark.parametrize("kind", ["tree", "rock"])
def test_lost_resource_address_does_not_abort_aim(engine, kind):
    engine.execute(
        """
        local expired=function() error("expired") end
        local tree=object("PalFoliageISMComponent",{StaticMesh=mesh("SM_Tree"),GetAddress=expired})
        local rock=object("BP_MapObject_DamagableRock0012_C",{GetAddress=expired})
        local hit={ImpactPoint={X=200,Y=0,Z=80},Item=0}
        if (...)=="tree" then hit.Component=tree else hit.actor=rock end
        assert(not adapter.ray_resource(view,{hit=hit}))
    """,
        kind,
    )


def test_dry_ground_skips_fish_discovery_until_water_is_near_or_aimed_at(engine):
    engine.execute("""
        shadows={fishing_actor("BP_FishShadow_C",1100)}
        assert(not fishing(nil) and discoveries==0)
        near_water=true
        assert(fishing(nil).role=="rod" and discoveries==1)
        now,near_water=2,false
        assert(not fishing(nil) and discoveries==1)
        assert(fishing(water).role=="rod" and discoveries==2)
    """)


def test_background_aim_leaves_discovery_to_another_tick(engine):
    engine.execute("""
        shadows={fishing_actor("BP_FishShadow_C",1100)}
        near_water=true
        local target,missing=fishing(nil,true)
        assert(not target and missing==false and discoveries==0)
        adapter.refresh_fishing(ctx,missing)
        assert(fishing(nil,true).role=="rod" and discoveries==1)
        target,missing=fishing(water,true)
        assert(not target and missing==true, "barrels were never listed")
        adapter.refresh_fishing(ctx,missing)
        assert(fishing(water,true).role=="rod" and discoveries==1)
        adapter.clear_resource_cache()
        target,missing=fishing(water,true)
        assert(missing==true)
    """)


# F6 readings recorded in game, replayed at the fixture's 1.5 viewport scale.
@pytest.mark.parametrize(
    "distance, offset, visible",
    [
        (1391, 108.1, True),
        (1471, 264.1, True),
        (1348, 223.2, True),
        (2200, 300, True),
        (2500, 0, True),
        (2501, 0, False),
        (730, 330, False),
    ],
)
def test_shadow_range_and_offset_over_water(engine, distance, offset, visible):
    x = math.sqrt(distance**2 - 80**2)
    engine.execute(
        """
        local x,offset,visible=...
        shadows={fishing_actor("BP_FishShadow_C",x)}
        screen[x]={640+offset/1.5,360}
        assert((fishing(water)~=nil)==visible)
    """,
        x,
        offset,
        visible,
    )


def test_shadow_without_water_under_the_reticle_must_be_close_and_centered(engine):
    engine.execute("""
        near_water=true
        local near=fishing_actor("BP_FishShadow_C",1100)
        shadows={near}
        assert(fishing(nil))
        screen[1100]={750,360}
        assert(not fishing(nil), "off reticle")
        screen={}
        shadows={fishing_actor("BP_FishShadow_C",1600)}
        now=2
        assert(not fishing(nil), "distant")
    """)


@pytest.mark.parametrize("loss", ["projection", "hidden", "world", "destroyed", "invalid"])
def test_unusable_shadow_is_never_selected(engine, loss):
    engine.execute(
        """
        local loss=...
        local actor=fishing_actor("BP_FishShadow_C",1100)
        shadows={actor}
        assert(fishing(water))
        if loss=="projection" then behind=true end
        if loss=="hidden" then actor.bHidden=true end
        if loss=="world" then actor.GetWorld=function() return object("World") end end
        if loss=="destroyed" then actor.IsActorBeingDestroyed=function() return true end end
        if loss=="invalid" then actor.IsValid=function() return false end end
        assert(not fishing(water))
    """,
        loss,
    )


def test_fishing_sight_ignores_only_the_aimed_water_surface(engine):
    engine.execute("""
        local actor=fishing_actor("BP_FishShadow_C",1100)
        shadows={actor}
        trace=function(_,_,ignore)
            assert(#ignore==1 and ignore[1]==water)
            return obstacle and {actor=obstacle}
        end
        assert(fishing(water))
        obstacle=object("LandscapeStreamingProxy")
        assert(not fishing(water), "bank blocks line of sight")
        obstacle=actor
        assert(fishing(water), "direct hit on the shadow")
    """)


def test_closest_shadow_to_the_reticle_wins(engine):
    engine.execute("""
        local near,far=fishing_actor("BP_FishShadow_C",800),fishing_actor("BP_FishShadow_C",1100)
        shadows={near,far}
        screen[800],screen[1100]={664,360},{640,360}
        assert(fishing(water).id==far:GetAddress())
        screen[800],screen[1100]={640,360},{650,360}
        assert(fishing(water).id==near:GetAddress())
    """)


def test_salvage_barrel_is_found_through_water_without_fish(engine):
    engine.execute("""
        local barrel=fishing_actor("BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank2_C",920)
        barrels={barrel}
        local target=fishing(water)
        assert(target.role=="rod" and target.kind=="salvage" and target.id==barrel:GetAddress())
        barrel.bHidden=true
        assert(not fishing(water))
        barrel.bHidden=false
        trace=function() error("a direct hit needs no sight trace") end
        shadows={fishing_actor("BP_FishShadow_C",700)}
        assert(fishing(barrel).kind=="salvage", "aimed barrel takes priority over fish")
    """)


def test_fishing_report_explains_the_closest_rejected_shadow(engine):
    engine.execute("""
        local actor=fishing_actor("BP_FishShadow_C",1100)
        local closer=fishing_actor("BP_FishShadow_C",600)
        closer.bHidden=true
        shadows={closer,actor}
        screen[1100]={860,360}
        local log,report=lines()
        assert(not adapter.fishing_target(ctx,view,aim_at(water),report))
        local text=table.concat(log)
        assert(text:find("shadows=2") and text:find("off reticle") and text:find("offset=220.0 radius=216.0"), text)
        assert(text:find("module=false") and text:find("native=none"), text)
        screen={}
        local rod=object("Rod",{GetTargetFishShadow=function() return actor end})
        rod_component=object("Fishing",{GetFishingRodModule=function() return rod end})
        log,report=lines()
        assert(adapter.fishing_target(ctx,view,aim_at(water),report))
        assert(table.concat(log):find("native="..actor:GetAddress()))
        assert(table.concat(log):find("role=rod") and table.concat(log):find("distance=1103"))
    """)


@pytest.mark.parametrize(
    "mesh, expected",
    [
        ("Oak_White_Desktop_Field_3_001", "axe"),
        ("SM_Plant_Tree_Pine_Mature_01", "axe"),
        ("Spruce_Norway_Desktop_1_Forest", "axe"),
        ("Spruce_Norway_Desktop_3_Forest_001", "axe"),
        ("S_Dead_Tree_qlEtl_lod3", "axe"),
        ("SM_b07_pine_mature_01", "axe"),
        ("BrokenTree01", "axe"),
        ("SM_pal_b02_Mushroom_LargeA_Gradation", "axe"),
        ("SM_pal_b02_Mushroom_Clusters_001_A_Gradation_Blue", "axe"),
        ("SM_pal_b08_BigMashroom_01", "axe"),
        ("SM_pln_Mushroom_11", "axe"),
        ("Ginkgo_Biloba_Desktop_1_Field_001_Cherry", "axe"),
        ("pal_b07_Ginkgo_Biloba_Desktop_1_Field_003_Red", "axe"),
        ("Cypress_Italian_Hero_4_Field_002_snow", "axe"),
        ("SM_pal_b00_bamboo_medium", "axe"),
        ("SM_pal_b09_tree_RainforestMahoganyTree_01", "axe"),
        ("SM_pal_b05_grass_AncientMushroomGrass_A_01", None),
        ("SM_pal_b08_grass_AncientMushroomGrass_A_01", None),
        ("SM_pal_b07_grass_Lodenfel_Ash_Tree_Yellow", None),
        ("SM_pal_b07_SeaOfTrees_Ground_root_cluster", None),
        ("SM_pal_b00_tree_ConiferForestPack_CutStump_1", None),
        ("SM_pal_b00_tree_ConiferForestPack_FallenTree", None),
        ("SM_pal_b00_tree_ConiferForestPack_Branch", None),
        ("BrokenTree01_Branch", None),
        ("Palm_Yucca_Seedling", None),
        ("SM_pal_b09_SM_Jungle_Pine1", None),
    ],
)
@pytest.mark.parametrize("component", ["PalFoliageISMComponentBase", "PalFoliageISMComponent"])
def test_foliage_role(lua, component, mesh, expected):
    role = lua.eval('function(...) return (require("SmartUtilities.resource_target").role("", ...)) end')
    assert role(component, mesh, 0) == expected
    assert role(component, mesh, -1) is None, "a missing instance is never a tree"


@pytest.mark.parametrize(
    "actor, expected",
    [
        ("BP_MapObject_DamagableRock0018_C", "pickaxe"),
        ("BP_MapObject_DamagableRock0020_C", "pickaxe"),
        ("BP_MapObject_DamagableRock0021_C", "pickaxe"),
        ("BP_MapObject_DamagableRock0022_C", "pickaxe"),
        ("BP_MapObject_DamagableBone0001_C", "pickaxe"),
        ("BP_MapObject_Yakushima_Crystal_C", "pickaxe"),
        ("BP_MapObject_MeteorDrop_Damagable_C", "pickaxe"),
        ("PalMapObjectWeakPointOre", "pickaxe"),
        ("BP_MapObject_DamagableTree_Yakushima002_C", "axe"),
        ("BP_MapObject_DamagableWood0001_C", "axe"),
        ("BP_MapObject_PickupItem_MeteorDrop_C", None),
        ("BP_MapObject_PickupItem_MushRoom_C", None),
        ("BP_MapObject_PickupItem_SmallStone_C", None),
        ("BP_MapObject_DestroyableWall_Rock01_C", None),
    ],
)
def test_actor_role(lua, actor, expected):
    role = lua.eval('function(...) return (require("SmartUtilities.resource_target").role(...)) end')
    assert role(actor, "StaticMeshComponent", "", -1) == expected
