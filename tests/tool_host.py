from fake_engine import setup_host


def start(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.execute("""
        require("config").pickaxe_poc=true  -- preserved config cannot recreate the prototype
        -- Exercise opt-in direct tool bindings throughout the inventory scenarios.
        local config=require("config")
        config.key_water_mount,config.key_flying_mount="SIX","SEVEN"
        for role,key in pairs({grapple="ONE",pickaxe="TWO",axe="THREE",rod="FOUR"}) do
            config["mode_tool_"..role],config["key_tool_"..role]="master",key
        end
        Key.F5,Key.F6,Key.NUM_EIGHT=116,117,104
        Key.LEFT_MOUSE_BUTTON,Key.RIGHT_MOUSE_BUTTON,Key.ESCAPE=1,2,27
        Key.ONE,Key.TWO,Key.THREE,Key.FOUR=49,50,51,52
        function LoopInGameThreadWithDelay(ms,fn) sample=fn end
        keys={}
        function pc:IsInputKeyDown(key) return keys[key.KeyName] or false end
        function press(key,modifier)
            if modifier then keys[modifier]=true sample() end
            keys[key]=true sample() sample()
            keys[key]=false sample()
            if modifier then keys[modifier]=false sample() end
        end
    """)
    lua.execute(f"dofile('{scripts.as_posix()}/main.lua'); timers[900]()")
    lua.execute("""
        party:Get(5).pal=wolf
        party:Get(7).pal=pal(12,"JetDragon")
        box:Get(0).pal=nil
    """)


def inventory(lua, unlocked=6):
    lua.globals().unlocked = unlocked
    lua.execute("""
        local function guid(n) return {A=n,B=1,C=2,D=3} end
        function item(name,n)
            return {StaticId=name, DynamicId={CreatedWorldId=guid(10),LocalIdInCreatedWorld=guid(n)}}
        end
        function grenades(i,count)
            local s=loadout:Get(i)
            local zero={A=0,B=0,C=0,D=0}
            s.item={StaticId="FragGrenade",DynamicId={CreatedWorldId=zero,LocalIdInCreatedWorld=zero}}
            function s:GetStackCount() return count end
            function s:GetMaxStack() return 9999 end
            return s
        end
        local cls=obj({})
        function slot(i)
            return obj({SlotIndex=i,ContainerId={ID=guid(30)}, GetClass=function() return cls end,
                GetSlotId=function(s) return {SlotIndex=s.SlotIndex, ContainerId=s.ContainerId} end,
                GetItemId=function(s) return s.item end,
                GetStackCount=function(s) return s.item and 1 or 0 end,
                IsEmpty=function(s) return s.item==nil end})
        end
        loadout=container(6)
        loadout.ItemSlotArray=loadout.SlotArray
        function loadout:GetId() return {ID=guid(40)} end
        for i=0,5 do
            local s=slot(i)
            s.ContainerId=loadout:GetId()
            if i<unlocked then s.item=item("Other",100+i) end
            loadout.ItemSlotArray[i+1]=s
        end
        pick=item("Pickaxe_Steal",22)
        loadout:Get(4).item=pick
        local construct=StaticConstructObject
        function StaticConstructObject(c,outer,...)
            if c==cls and outer==loadout then return slot(-1) end
            return construct(c,outer,...)
        end
        local inv=obj({GetUnlockedWeaponSlotNum=function() return unlocked end})
        function inv:TryGetContainerFromInventoryType(kind,out)
            if kind==0 and bag then out.OutContainer=bag return true end
            if kind~=3 then return false end
            out.OutContainer=loadout
            return true
        end
        function pc.PlayerState:GetInventoryData() return inv end
        index,swaps,selections=1,0,0
        selector=obj({GetNowSelectedIndex=function() return index end,
            GetNowSelectedItemSlot=function() return loadout:Get(index) end,
            SetWeaponLoadoutIndex=function(_,i) assert(i>=0 and i<unlocked and i<6) index=i selections=selections+1 end})
        function pc:GetLoadoutSelectorComponent() return selector end
        local actor=obj({GetItemId=function() return pick end, GetLoadoutSelectorIndex=function() return 6 end})
        function selector:GetWeaponList()
            return {ForEach=function(_,fn) fn(1,actor) end}
        end
        local weapon=obj({GetItemId=function() return loadout:Get(index).item end})
        function weapon:GetLoadoutSelectorIndex() return index end
        pc.Pawn.ShooterComponent=obj({GetHasWeapon=function() return weapon end})
        function endpoint(id)
            if id.ContainerId.ID.A==41 then return bag:Get(id.SlotIndex) end
            assert(id.ContainerId.ID.A==40 and (id.SlotIndex<unlocked or id.SlotIndex>=6))
            assert(id.SlotIndex~=index)
            return loadout:Get(id.SlotIndex)
        end
        function backpack()
            bag=container(4)
            function bag:GetId() return {ID=guid(41)} end
            for i=0,3 do
                local entry=slot(i)
                entry.ContainerId=bag:GetId()
                bag.SlotArray[i+1]=entry
            end
        end
        net=obj({RequestMove_ToServer=function(_,request,b,froms)
            assert(#froms==1 and froms[1].Num==1)
            local a=froms[1].SlotId
            assert(request.A)
            local x,y=endpoint(a),endpoint(b)
            assert(x.item and y:IsEmpty())
            x.item,y.item=y.item,x.item
            swaps=swaps+1
        end})
        function pc.Transmitter:GetItem() return net end
        signature={"RequestID","To","Froms"}
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Pal.PalNetworkItemComponent:RequestMove_ToServer" then
                return obj({ForEachProperty=function(_,callback)
                    for _,name in ipairs(signature) do callback({GetFName=function() return name end}) end
                end})
            end
            return lookup(path)
        end
        function report() bindings[117]() end
        elapsed=0
        function step()
            local next_ms
            for ms in pairs(timers) do
                if ms<=250 and (not next_ms or ms<next_ms) then next_ms=ms end
            end
            if not next_ms then return false end
            local callback=timers[next_ms]
            timers[next_ms]=nil
            elapsed=elapsed+next_ms
            callback()
            return true
        end
        function settle()
            for i=1,20 do if not step() then return end end
            error("selection never settled")
        end
        function reload()
            before_load_map()
            local copy=container(0)
            copy.ItemSlotArray=loadout.ItemSlotArray
            copy.Get,copy.Num,copy.GetId=loadout.Get,loadout.Num,loadout.GetId
            loadout=copy
            timers[900]()
        end
    """)


def loan_loadout(lua, tmp_path, unlocked=5):
    ready(lua, tmp_path, unlocked, direct=False)


def ready(lua, tmp_path, unlocked=5, *, direct=True):
    lua.globals().root = (tmp_path / "SmartUtilities").as_posix()
    start(lua, tmp_path)
    inventory(lua, unlocked)
    if direct:
        enable_direct_selection(lua)
    lua.execute("""
        timers[900]()
        pc.Pawn.CharacterMovement=obj({IsGrappling=function() return grappling==true end})
        pc.Pawn.FishingComponent=obj({IsFishing=function() return fishing==true end,
            IsCatchBattle=function() return false end,IsAiming=function() return aiming==true end})
        function choose(home,source)
            local adapter=require("SmartUtilities.ue4ss_adapter")
            local owner=adapter.get_context()
            local state=adapter.tool_snapshot(owner,true)
            local choice={home=home,source=source,expected=state.items[home].id,
                id=source and state.items[source].id,container=state.id,address=state.address,bag=state.bag_id,bag_address=state.bag_address}
            fixture_tools().edit(owner,choice)
            settle()
        end
        exchanges=0
        swap_signature={"RequestID","SlotA","SlotB"}
        local lookup=StaticFindObject
        function StaticFindObject(path)
            if path=="/Script/Pal.PalNetworkItemComponent:RequestSwap_ToServer" then
                return obj({ForEachProperty=function(_,callback)
                    for _,name in ipairs(swap_signature) do callback({GetFName=function() return name end}) end
                end})
            end
            return lookup(path)
        end
        function net:RequestSwap_ToServer(request,a,b)
            assert(request.A)
            local x,y=endpoint(a),endpoint(b)
            assert(x.item and y.item and y.item~=x.item)
            x.item,y.item=y.item,x.item
            exchanges=exchanges+1
        end
    """)


def direct_loadout(lua, tmp_path):
    ready(lua, tmp_path)
    lua.execute("""
        choose(7,4)
        loadout:Get(4).item=item("Other",444)
    """)


def enable_direct_selection(lua):
    lua.execute("""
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
            return fixture_tools().can_draw(s,"pickaxe")
        end
    """)
