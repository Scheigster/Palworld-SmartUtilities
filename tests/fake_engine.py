import shutil
from functools import cache
from conftest import SCRIPTS_DIR, SLIB


@cache
def host_sources():
    # Cache source text only. Each host compiles fresh closures in its own Lua state.
    return {
        f"{module.parent.name}.{module.stem}": (module.read_bytes(), "@" + module.as_posix())
        for root in (SCRIPTS_DIR, SLIB / "Scripts")
        for module in root.glob("*/*.lua")
    }


def setup_host(lua, tmp_path):
    mod_root = tmp_path / "SmartUtilities"
    shared = tmp_path / "shared"
    scripts = mod_root / "Scripts"
    # Only the entry point derives journal paths from its location. conftest supplies the module path.
    scripts.mkdir(parents=True)
    shared.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SCRIPTS_DIR / "main.lua", scripts / "main.lua")
    sources = lua.table_from({name: lua.table_from(pair) for name, pair in host_sources().items()})
    lua.execute(
        """
        local sources = ...
        table.insert(package.searchers, 2, function(name)
            local file = sources[name]
            if file then return assert(load(file[1], file[2])), file[2]:sub(2) end
        end)
    """,
        sources,
    )
    lua.globals().test_root = mod_root.as_posix()
    lua.execute("""
        local address = 0
        function obj(t)
            address = address + 1
            local id = address
            t.IsValid = function() return true end
            t.GetAddress = function() return id end
            return t
        end
        local function native_array()
            return {Empty=function(s) for i=#s,1,-1 do s[i]=nil end end}
        end
        function container(count)
            local array = native_array()
            for i=1,count do
                array[i]=obj({
                    GetSlotIndex=function() return i-1 end,
                    GetHandle=function(s) return s.pal end,
                    IsEmpty=function(s) return s.pal==nil end,
                    GetSlotId=function(s) return s end
                })
            end
            return obj({Num=function() return #array end, Get=function(_,i) return array[i+1] end,
                SlotArray=array,GetId=function() return {} end})
        end
        function pal(id, species)
            return obj({GetIndividualID=function() return {InstanceId={A=id,B=1,C=2,D=3}} end,
                TryGetIndividualParameter=function() return obj({SaveParameter={CharacterID=species,Level=18}}) end,
                TryGetIndividualActor=function()
                    return pc.BP_OtomoPalHolderComponent:TryGetOtomoActorBySlotIndex(active)
                end})
        end
        party,box=container(9),container(2)
        combat,wolf=pal(7,"PinkCat"),pal(8,"Garm")
        party:Get(0).pal=combat
        box:Get(0).pal=wolf
        local net=obj({RequestSwap_ToServer_Rep=function(_,a,b) a.pal,b.pal=b.pal,a.pal end})
        local actor=obj({GetComponentByClass=function() return obj({}) end})
        local rider=obj({IsRiding=function() return riding end,
            GetOff=function() riding=false end, Ride=function() riding=true end})
        local holder=obj({GetCharacterContainer=function() return party end,
            GetMaxOtomoNum=function() return 5 end,
            GetSelectedOtomoID=function() return selected end,
            GetSpawnedOtomoID=function() return active end,
            SetActivateOtomoID_ToALL=function(_,i) active=i end,
            TryGetOtomoActorBySlotIndex=function() return actor end})
        local player=obj({GetPlayerUId=function() return {A=0,B=0,C=0,D=1} end,
            GetPalStorage=function() return obj({TargetContainer=box}) end})
        selected,active,riding=2,-1,false
        pc=obj({IsLocalPlayerController=function() return true end, HasAuthority=function() return true end,
            PlayerState=player, Pawn=obj({GetComponentByClass=function() return rider end}),
            BP_OtomoPalHolderComponent=holder, Transmitter=obj({GetCharacterContainer=function() return net end}),
            SetOtomoSlot=function(_,i) selected=i end,
            ActivateCurrentOtomoNearThePlayer=function() active=selected end})
        local game=obj({GetSelectedWorldSaveDirectoryName=function() return string.rep("a",32) end})
        local setting=obj({OtomoSlotNum=5})
        local lib=obj({})
        function lib:Create()
            local w=obj({WidgetTree=obj({})})
            w.Text_Main=obj({SetText=function(_,value)
                if value=="Assign" then assign_count=assign_count+1 end
                buttons[value]=buttons[value] or w
            end})
            return w
        end
        function FText(value) return value end
        function FName(value) return value end
        EObjectFlags={RF_Transient=0x40,RF_MarkAsRootSet=0x80}
        local referencer_class=obj({})
        local rooted_referencers={}
        local modes = {"GroundOnly","Fly","FlyAndLanding","Swim","SwimGroundDamage"}
        native_modes = {Garm=0,Alpaca=0,WeaselDragon=0,IceHorse=2,BOSS_IceHorse_Dark=2,
            BlackGriffon=2,JetDragon=1,HawkBird=1,Serpent=3}
        native_gear, native_stats, movement_reads = {}, {}, 0
        local movement_enum=obj({ForEachName=function(_,fn)
            for i,v in ipairs(modes) do fn("EPalMonsterMovementType::"..v,i-1) end
        end})
        local handler=obj({GetStaticCharacterParameterComponentForIndividual=function(_,controller,param)
            assert(controller==pc)
            movement_reads=movement_reads+1
            return obj({MovementType=native_modes[param.SaveParameter.CharacterID]})
        end})
        local partners=obj({FindRow=function(_,id)
            local gear=native_gear[id]
            if gear==nil then gear="SkillUnlock_"..id:gsub("^BOSS_","") end
            return {bIsRideable_ForUI=native_modes[id]~=nil,RestrictionItems=gear and {{Key=gear}} or {}}
        end})
        local stats=obj({FindRow=function(_,id)
            if native_stats[id] then return native_stats[id] end
            if native_modes[id] then
                return {RideSprintSpeed=800, SwimDashSpeed=400}
            end
        end})
        function rider:GetAllGliderPalNames() return {"Eagle","BOSS_Eagle"} end
        function StaticFindObject(path)
            if path=="/Script/Pal.EPalMonsterMovementType" then return movement_enum end
            if path=="/Script/Pal.EPalElementType" then
                return obj({ForEachName=function(_,fn) fn("EPalElementType::Water",3) end})
            end
            if path=="/Script/Pal.Default__PalUIItemUseHandler" then return handler end
            if path:find("DT_PartnerSkillParameter") then return partners end
            if path:find("DT_PalMonsterParameter_Common") then return stats end
            if path:find("WidgetBlueprintLibrary") then return lib end
            if path=="/Script/Engine.ObjectReferencer" then return referencer_class end
            return obj({})
        end
        function StaticConstructObject(class, outer, name, flags)
            if class~=referencer_class then return obj({}) end
            local referencer=obj({ReferencedObjects=native_array()})
            if (flags & EObjectFlags.RF_MarkAsRootSet)~=0 then
                rooted_referencers[#rooted_referencers+1]=referencer
            end
            return referencer
        end
        function collect_slots(slots)
            local reachable={}
            for _,slot in ipairs(party.SlotArray) do reachable[slot]=true end
            for _,referencer in ipairs(rooted_referencers) do
                for _,slot in ipairs(referencer.ReferencedObjects) do reachable[slot]=true end
            end
            for _,slot in ipairs(slots) do
                if not reachable[slot] then slot.IsValid=function() return false end end
            end
        end
        local registry={}
        objects={}
        function objects.set(name,...) registry[name]={...} end
        objects.set("PalGameInstance",game)
        objects.set("PalGameSetting",setting)
        objects.set("PalItemIDManager",obj({GetStaticItemData=function() return obj({}) end}))
        local function lookup(name)
            if registry[name] then return {table.unpack(registry[name])} end
            if name=="PalPlayerController" then return {pc} end
            if name=="PalArenaWorldSubsystem" then return {arena} end
            return {}
        end
        FindAllOf=lookup
        function FindFirstOf(name) return lookup(name)[1] end
        function widget(name)
            return obj({GetClass=function() return obj({GetFName=function() return name end}) end})
        end
        buttons,bindings,timers,hooks={},{},{},{}
        assign_count=0
        function RegisterHook(path,fn,post)
            if path:find("WBP_MenuESC_Button") then click=fn end
            hooks[path]=post or fn
        end
        function RegisterLoadMapPreHook(fn) before_load_map=fn end
        Key={F7=7,F=70,NUM_ZERO=96,NUM_ONE=97,NUM_TWO=98,NUM_THREE=99}
        ModifierKey={ALT=1,CONTROL=2}
        function RegisterKeyBind(k,mods,fn)
            if fn then bindings[k .. ":" .. table.concat(mods, "+")]=fn else bindings[k]=mods end
        end
        function ExecuteInGameThread(fn) fn() end
        local now, queue = 0, {}
        clock = {}
        function ExecuteInGameThreadWithDelay(ms, fn)
            local event = {due=now+ms, delay=ms}
            local index = #queue+1
            while index>1 and queue[index-1].due>event.due do index=index-1 end
            table.insert(queue,index,event)
            -- Older tests also replay specific callbacks to simulate stale engine events.
            function event.run()
                for i,pending in ipairs(queue) do
                    if pending==event then table.remove(queue,i) break end
                end
                fn()
            end
            timers[ms]=event.run
        end
        function clock.advance(ms)
            assert(ms>=0)
            local deadline=now+ms
            while queue[1] and queue[1].due<=deadline do
                local event=queue[1]
                now=event.due
                if timers[event.delay]==event.run then timers[event.delay]=nil end
                event.run()
            end
            now=deadline
        end
        local cfg=require("config")
        cfg.language,cfg.require_saddle=cfg.language or "en",false
        cfg.debug_unlock_all=true
        cfg.hotkeys.tool_report={"F6"}
        cfg.hotkeys.tool_prepare={"F6","CONTROL"}
        cfg.hotkeys.tool_remove={"F5","CONTROL"}
        Key.E, Key.G, ModifierKey.SHIFT=69,71,4
        Key.F5, Key.F6, Key.H=116,117,72
        cfg.hotkeys.ground_mount={"H"}
        keys={}
        function pc:IsInputKeyDown(key) return keys[key.KeyName] or false end
        local fixture
        function fixture_tools()
            if not fixture then
                local a=require("SmartUtilities.ue4ss_adapter")
                fixture=require("SmartUtilities.tools").new(test_root,a,print,print,function(ms,fn)
                    ExecuteInGameThreadWithDelay(ms,function() fn(a.get_context()) end)
                end)
            end
            return fixture
        end
        function disable_tools()
            return fixture_tools().disable(require("SmartUtilities.ue4ss_adapter").get_context())
        end
    """)
    return scripts
