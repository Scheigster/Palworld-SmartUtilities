import pytest

from test_pickaxe import ready


def direct_loadout(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",444)
        local empty=obj({})
        function empty:IsValid() return false end
        function CreateInvalidObject() return empty end
        selector.spawnedWeaponsArray={empty,empty,empty,empty,empty,empty}
        function selector:OnUpdateWeaponLoadoutSlot(slot)
            local id=slot.item
            self.spawnedWeaponsArray[slot.SlotIndex+1]=obj({
                GetItemId=function() return id end,
                GetLoadoutSelectorIndex=function() return slot.SlotIndex end,
            })
        end
        function selector:SetWeaponLoadoutIndex(i)
            assert(i>=0 and (i<unlocked or i>=6 and i<10))
            index=i
            selections=selections+1
        end
        local native=pc.Pawn.ShooterComponent.GetHasWeapon
        function pc.Pawn.ShooterComponent:GetHasWeapon()
            if index>=6 then return selector.spawnedWeaponsArray[index+1] end
            if index>=0 and loadout:Get(index).item then return native() end
        end
        function toggle(key) press(key,"LeftAlt") settle() end
        function available()
            local a=require("SmartUtilities.ue4ss_adapter")
            local s=a.tool_snapshot(a.get_context())
            return require("SmartUtilities.tools").can_draw(s,"pickaxe")
        end
    """)


@pytest.mark.parametrize("initial", ["full", "unarmed", "empty", "no_index"])
def test_direct_selection_keeps_every_item_and_restores_hand(lua, tmp_path, initial):
    direct_loadout(lua, tmp_path)
    lua.globals().initial = initial
    lua.execute("""
        if initial~="full" then loadout:Get(1).item=nil end
        if initial=="empty" then for i=0,4 do loadout:Get(i).item=nil end end
        if initial=="no_index" then index=-1 end
        local before={}
        for i=0,9 do before[i]=loadout:Get(i).item end
        local moves=swaps
        assert(available())
        toggle("Two")
        assert(index==7 and not available())
        for i=0,9 do assert(loadout:Get(i).item==before[i]) end
        toggle("Two")
        assert(index==1 and swaps==moves and exchanges==0)
    """)


def test_switch_tools_then_return_to_original_empty_slot(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        loadout:Get(3).item=item("Axe_Steal",345)
        choose(8,3)
        loadout:Get(1).item=nil
        toggle("Two")
        toggle("Three")
        assert(index==8)
        toggle("Three")
        assert(index==1)
    """)


@pytest.mark.parametrize("reason", ["missing", "stale", "scroll", "unknown"])
def test_failed_preparation_does_not_move_or_select_anything(lua, tmp_path, reason):
    direct_loadout(lua, tmp_path)
    lua.globals().reason = reason
    lua.execute("""
        local moves=swaps
        local prepare=selector.OnUpdateWeaponLoadoutSlot
        function selector:OnUpdateWeaponLoadoutSlot(slot)
            if reason=="missing" then return end
            prepare(self,slot)
            if reason=="scroll" then index=2 end
            if reason=="stale" then slot.item=item("Pickaxe_Steal",987) end
        end
        if reason=="unknown" then
            index=-1
            function pc.Pawn.ShooterComponent:GetHasWeapon() error("unknown") end
            assert(not available())
        end
        toggle("Two")
        assert(selections==0 and swaps==moves and exchanges==0)
    """)


def test_scrolling_from_direct_slot_skips_other_tools(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        toggle("Two")
        assert(index==7)
        index=8
        sample()
        settle()
        assert(index==0)
        toggle("Two")
        index=6
        sample()
        settle()
        assert(index==4)
        toggle("Two")
        index=3
        sample()
        settle()
        assert(index==3)
    """)


def test_contextual_draw_from_empty_loadout_and_held_grapple_return(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        loadout:Get(3).item=item("GrapplingGun4",441)
        choose(6,3)
        for i=0,4 do loadout:Get(i).item=nil end
        local a=require("SmartUtilities.ue4ss_adapter")
        local tools=require("SmartUtilities.tools")
        local function run(action, choice)
            tools.run(action,a.get_context(),root,a,print,print,
                function(ms,fn) timers[ms]=function() fn(a.get_context()) end end,choice)
            settle()
        end
        local function grapple()
            local state=a.tool_snapshot(a.get_context())
            local grip=assert(require("SmartUtilities.grapple_hold").plan(state,{}))
            run("tool_grapple",{grapple=grip,draw_only=true})
            assert(index==6 and grip.ready)
            run("tool_return_grapple",{grapple=grip})
        end
        grapple()
        assert(index==1)
        run("tool_pickaxe",{draw_only=true,capability="pickaxe"})
        assert(index==7)
        grapple()
        assert(index==7)
        toggle("Two")
        assert(index==1)
    """)


def test_disable_selected_tool_returns_to_empty_hand_without_moving(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        backpack()
        loadout:Get(1).item=nil
        toggle("Two")
        assert(index==7)
        assert(disable_tools()) settle()
        assert(index==1 and loadout:Num()==10 and loadout:Get(7).item==pick)
    """)


def test_first_selection_never_reads_beyond_native_actor_list(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        setmetatable(selector.spawnedWeaponsArray,{__index=function(t,i)
            for k=#t+1,i do t[k]=CreateInvalidObject() end
            return rawget(t,i)
        end})
        toggle("Two")
        assert(index==7)
    """)


@pytest.mark.parametrize("bare", [False, True])
def test_reload_rebuilds_actor_for_saved_selection_and_remembers_return(lua, tmp_path, bare):
    direct_loadout(lua, tmp_path)
    lua.globals().bare = bare
    lua.execute("""
        if bare then loadout:Get(1).item=nil end
        toggle("Two")
        assert(index==7)
        for i=7,10 do selector.spawnedWeaponsArray[i]=nil end
        reload()
        assert(index==7 and selector.spawnedWeaponsArray[8]:GetItemId()==pick)
        toggle("Two")
        assert(index==1)
    """)


def test_native_tool_row_follows_rebuilds_and_never_owns_another_player(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        local function panel(owner)
            local box=obj({})
            local map={}
            function map:Add(i,row) self[i]=row end
            function map:Find(i) if self[i] then return {get=function() return self[i] end} end end
            function map:Remove(i) self[i]=nil end
            function box:AddChild(row)
                assert(self.row==nil)
                self.row=row
                row.parent=self
            end
            return obj({BoundLoadoutConatiner=loadout,VerticalBox_List=box,WeaponListWidgetMap=map,
                GetOwningPlayer=function() return owner end,GetParent=function() return box end,
                IsVisible=function() return true end,
                SelectWeapon=function(self,actor)
                    local row=map[actor:GetLoadoutSelectorIndex()]
                    assert(row.slot.item==actor:GetItemId())
                    self.selected=row
                end})
        end
        local other,localPanel=panel(obj({})),panel(pc)
        local find=FindAllOf
        function FindAllOf(name)
            if name=="WBP_Ingame_WeaponChange_C" then return {other,localPanel} end
            return find(name)
        end
        require("SLib.widgets").blueprint=function()
            return obj({GetParent=function(self) return self.parent end,
                SetWeaponSlot=function(self,slot) self.slot=slot end,
                RemoveFromParent=function(self)
                    if self.parent then self.parent.row=nil self.parent=nil end
                end})
        end
        toggle("Two")
        sample() sample()
        local box=localPanel.VerticalBox_List
        assert(box.row and box.row==localPanel.selected and not other.selected)
        local old=box.row
        old:RemoveFromParent()
        sample()
        assert(box.row and box.row~=old and box.row==localPanel.selected)
        toggle("Two")
        assert(not box.row and not localPanel.WeaponListWidgetMap[7])
    """)


def test_direct_pickaxe_in_front_of_ore_leaves_alt_available_for_mounts(lua, tmp_path):
    direct_loadout(lua, tmp_path)
    lua.execute("""
        function pc.Pawn:K2_GetActorLocation() return {X=0,Y=0,Z=80} end
        function pc.Pawn:K2_GetActorRotation() return {Yaw=0} end
        pc.PlayerCameraManager=obj({
            GetCameraLocation=function() return {X=-350,Y=0,Z=130} end,
            GetCameraRotation=function() return {Yaw=0,Pitch=0} end,
        })
        local rock=widget("BP_MapObject_DamagableRock0012_C")
        local system=obj({})
        function system:SphereOverlapComponents() error("unsupported output array") end
        function system:SphereTraceSingle() return false end
        function system:LineTraceSingle(owner,start,finish,channel,complex,ignore,draw,hit,selfIgnore)
            if owner~=pc.Pawn or not selfIgnore then return false end
            hit.ImpactPoint={X=210,Y=0,Z=130}
            hit.HitObjectHandle={Actor={Get=function() return rock end}}
            hit.Component={Get=function() return nil end}
            hit.Item=-1
            return true
        end
        local find=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Engine.Default__KismetSystemLibrary" then return system end
            return find(path)
        end

        press("LeftAlt") settle()
        assert(index==7 and not timers[300])

        press("LeftAlt")
        assert(timers[300])
        timers[300]() timers[350]()
        assert(riding and active==5 and index==7)
        press("LeftAlt")
        assert(not riding and active==-1)

        timers[300]=nil timers[350]=nil
        press("LeftAlt")
        press("LeftAlt")
        assert(timers[350])
        timers[350]()
        assert(riding and active==7 and index==7)
    """)
