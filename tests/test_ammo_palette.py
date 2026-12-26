def test_ammo_palette_wraps_across_weapons_and_tools(lua):
    lua.execute("""
        local ui=require("SmartUtilities.gamepad_ui")
        local widgets=require("SLib.widgets")
        local shortcuts=require("SLib.shortcuts")
        shortcuts.held=function() return true end
        local function widget(id)
            return {IsValid=function() return true end, GetAddress=function() return id end}
        end
        local pc,panel,box,ammo=widget(1),widget(2),widget(3),widget(4)
        local ctx={pc=pc,pawn_id=9}
        function panel:GetOwningPlayer() return pc end
        function panel:GetOuter() return self end
        function panel:ResetDisableWeaponChangeTimer() end
        function ammo:GetOwningPlayer() return pc end
        function ammo:GetParent() return box end
        function ammo:IsVisible() return true end
        function pc:IsSelectingBullet() return true end
        local gauge,guide,anchor,throw=widget(61),widget(62),widget(63),widget(64)
        function gauge:GetOwningPlayer() return pc end
        gauge.VerticalBox_CommonKeyGuide=guide
        gauge.WBP_Ingame_PlayerGauge_KeyGuide_ThrowSphere=throw
        function guide:GetParent() return anchor end
        function throw:IsVisible() return true end
        function throw:GetDesiredSize() return {X=245,Y=32} end
        function guide:IsVisible() return true end
        function gauge:IsVisible() return true end
        local function slot(y,h) return {GetOffsets=function() return {Top=y,Bottom=h} end} end
        panel.Slot,anchor.Slot,guide.Slot=slot(-164,30),slot(17,289),slot(90,30)
        panel.RenderTransform={Translation={X=3,Y=2}}
        function panel:SetRenderTranslation(pos) self.RenderTransform.Translation=pos end
        function panel:GetDesiredSize() return {X=400,Y=132.5} end
        function FindAllOf(name)
            if name=="WBP_BulletChange_C" then return {ammo} end
            if name=="WBP_Ingame_PlayerGauge_Separated_C" then return {gauge} end
        end
        local function row(id)
            local r=widget(id)
            function r:GetParent() return box end
            function r:GetVisibility() return 4 end
            function r:SetVisibility(v) self.hidden=v==1 end
            function r:AnmEvent_Focus() self.focused=true end
            function r:AnmEvent_Unfocus() self.focused=false end
            function r:RemoveFromParent() self.removed=true end
            function r:SetWeaponSlot(slot) self.slot=slot end
            function r:ForceLayoutPrepass() end
            r.Text_WeaponName={GetParent=function() return {WidthOverride=0} end}
            return r
        end
        local first,last=row(11),row(12)
        function box:GetChildrenCount() return 2 end
        function box:GetChildAt(i) return ({first,last})[i+1] end
        local strip, texts, lines=nil,{},{}
        local function separator(name,left,width)
            return {GetFName=function() return {ToString=function() return name end} end,
                Slot={GetOffsets=function() return {Left=left,Right=width,Top=6} end},
                Brush=name, ColorAndOpacity={R=0.6,G=0.9,B=1,A=1}}
        end
        local native={separator("Image_Bar_3",-76,1.5),separator("Image",0,192)}
        last.WidgetTree={RootWidget={GetChildrenCount=function() return 2 end,
            GetChildAt=function(_,i) return native[i+1] end}}
        function first:GetDesiredSize() return {X=400,Y=50} end
        function last:GetDesiredSize() return {X=400,Y=50} end
        function box:AddChild(child)
            if child.height then assert(not strip) strip=child end
        end
        function FText(value) return value end
        widgets.construct=function()
            local w=row(20)
            function w:SetHeightOverride(h) self.height=h end
            function w:SetWidthOverride() end
            function w:AddChild() end
            function w:SetBrush(brush) lines[brush]=self end
            function w:SetColorAndOpacity(color) self.color=color end
            return w
        end
        widgets.border=function() error("Unexpected custom background") end
        widgets.add=function() return true end
        widgets.text=function(_,value)
            local w=row(22)
            w.value=value
            function w:SetFont() end
            function w:SetText(v) self.value=v end
            function w:SetJustification(j) self.justification=j end
            function w:SetRenderTransformAngle(v) self.angle=v end
            texts[#texts+1]=w
            return w
        end
        widgets.blueprint=function() return row(13) end
        panel.VerticalBox_List,panel.CachedSelectedWeaponListWidget=box,last
        panel.BoundLoadoutConatiner=widget(5)
        local state={address=5,pawn=9,direct=true,size=10,index=2,unlocked=3,
            container={Get=function(_,i) return i end},
            items={[0]={id="a"},[1]={},[2]={id="b"},
                   [6]={name="GrapplingGun4",id="g"},[8]={name="Axe_Steal",id="x"}}}
        local adapter={tool_snapshot=function() return state end}
        local events={}
        function RegisterHook(path,fn) events[path:match("OnInputAction_(.*)")]=fn end
        local page=ui.page(state)
        page.panel,page.lang=panel,"fr"
        local function step(key)
            if key then events[key](panel) end
            assert(page:sample(ctx,adapter))
        end
        step()
        assert(not page.rows)
        assert(strip and strip.height==32.5 and texts[2].value==utf8.char(187))
        assert(panel.RenderTransform.Translation.Y<=-50 and panel.RenderTransform.Translation.X==3)
        assert(lines.Image and lines.Image_Bar_3.color==native[1].ColorAndOpacity)
        assert(texts[1].justification==1 and texts[1].value=="Outils" and texts[2].angle==90)
        step("NextWeapon")
        assert(first.hidden and page.rows[1].focused and page:choice(state)=="grapple")
        assert(texts[1].value=="Armes" and texts[2].angle==-90)
        step("PrevWeapon")
        assert(texts[1].value=="Outils" and texts[2].angle==90)
        assert(not page.rows and last.focused and not last.hidden)
        step("NextWeapon")
        step("NextWeapon")
        assert(page.rows[2].focused and page:choice(state)=="axe")
        step("NextWeapon")
        assert(not page.rows and first.focused and select(3,page:choice(state))==0)
        events.PrevWeapon(panel)
        assert(page:choice(state)=="axe")
        state.items[8].id="replacement"
        assert(not page:choice(state))
        events.NextWeapon(panel)
        local runtime=require("SmartUtilities.ue4ss_adapter")
        runtime.tool_snapshot=adapter.tool_snapshot
        local equipped
        runtime.select_tool=function(snapshot,slot)
            assert(snapshot==state)
            equipped=slot
        end
        local pad=setmetatable({press={page=page}},require("SmartUtilities.gamepad"))
        pad:commit(ctx)
        assert(equipped==0 and not pad.press and strip.removed)
        assert(panel.RenderTransform.Translation.Y==2)
    """)
