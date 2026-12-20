local ue = require("SLib.ue4ss_read")
local input = require("SLib.input")
local hud = require("SLib.hud")
local widgets = require("SLib.widgets")
local slots = require("SmartUtilities.tool_slots")
local shortcuts = require("SLib.shortcuts")
local log = require("SmartUtilities.log").write
local t = require("SmartUtilities.i18n").t
local asset = "/Game/Pal/Blueprint/UI/UserInterface/InGame/PlayerGauge/"
local ui = {}
local page = {}
page.__index = page
local active
local hooks = {}

-- CommonUI consumes up/down before the player controller sees the button.
-- Only queue the direction here. The next game-thread sample owns the widgets.
function page:listen()
    for action, delta in pairs({NextWeapon=1, PrevWeapon=-1}) do
        if not hooks[action] then
            local path = asset .. "WBP_Ingame_WeaponChange.WBP_Ingame_WeaponChange_C:OnInputAction_" .. action
            RegisterHook(path, function(param)
                if active and active.owner == ue.address(ue.unwrap(param)) then
                    active.delta = active.delta + delta
                end
            end)
            hooks[action] = true
        end
    end
    self.delta, self.owner = 0, assert(ue.address(self.panel))
    active = self
end

function ui.page(state)
    if not state or not state.direct or state.size ~= 10 then return end
    local self = setmetatable({address=state.address, pawn=state.pawn, items={}, index=1}, page)
    for _, role in ipairs(slots.list) do
        local item = state.items[role.home]
        if item and item.id and slots.accepts(role.key, item.name) then
            self.items[#self.items+1] = {role=role, id=item.id}
            if state.index == role.home then
                self.index, self.start_tools = #self.items, true
            end
        end
    end
    if #self.items > 0 then return self end
end

local function shifted_index(self, delta)
    return (self.index - 1 + delta) % #self.items + 1
end

function page:choice(state)
    local item = self.items[shifted_index(self, self.delta or 0)]
    local home = item.role.home
    if state and state.direct and state.address == self.address and state.pawn == self.pawn
        and state.index ~= home and state.items[home] and state.items[home].id == item.id then
        return item.role.key
    end
end

function page:move(delta)
    local previous = self.index
    self.index = shifted_index(self, delta)
    if self.rows and previous ~= self.index then
        self.rows[previous]:AnmEvent_Unfocus()
        self.rows[self.index]:AnmEvent_Focus()
    end
end

local function detach(widget)
    if ue.valid(widget) then pcall(function() widget:RemoveFromParent() end) end
end

local function fit_label(row)
    local text = row.Text_WeaponName
    local width = text:GetParent().WidthOverride
    row:ForceLayoutPrepass()
    if width <= 0 or text:GetDesiredSize().X <= width then return end
    -- Rod names include a Pal in parentheses that overflows the native name box.
    local short, count = text:GetText():ToString():gsub(" %(.+%)$", "")
    if count > 0 then
        text:SetText(FText(short))
        row:ForceLayoutPrepass()
    end
    if text:GetDesiredSize().X > width then
        local font = text.Font
        font.Size = math.max(1, math.floor(font.Size * width / text:GetDesiredSize().X))
        text:SetFont(font)
    end
end

-- Keep the animated up/down glyph and overlay the game's matching horizontal direction.
local function arrow(row, direction)
    local key = row.WBP_PlayerInputKeyGuideIcon_4
    local size = key:GetParent()
    local path = key.Image_32.Brush.ResourceObject:GetFullName():gsub("^Texture2D ", "")
    if not path:find("DirectionalUD") then return end
    local texture = StaticFindObject((path:gsub("DirectionalUD", "Directional" .. direction)))
    if not ue.valid(texture) then return end
    local image = widgets.construct(row.WidgetTree, "/Script/UMG.Image")
    local wrap = widgets.construct(row.WidgetTree, "/Script/UMG.SizeBox")
    wrap:SetWidthOverride(size.WidthOverride)
    wrap:SetHeightOverride(size.HeightOverride)
    image:SetBrushFromTexture(texture, false)
    wrap:AddChild(image)
    wrap:SetVisibility(3)
    local slot = size:GetParent():AddChildToOverlay(wrap)
    slot:SetPadding(size.Slot.Padding)
    slot:SetHorizontalAlignment(size.Slot.HorizontalAlignment)
    slot:SetVerticalAlignment(size.Slot.VerticalAlignment)
    return wrap
end

function page:weapons()
    if active == self then active = nil end
    if not self.rows then return end
    for _, row in ipairs(self.rows) do detach(row) end
    for _, saved in ipairs(self.hidden) do
        if ue.valid(saved.row) then pcall(function() saved.row:SetVisibility(saved.visibility) end) end
    end
    self.rows, self.hidden = nil, nil
end

function page:close()
    self:weapons()
    detach(self.arrow)
    self.arrow = nil
end

local function wheel_icon(row)
    local path = "/Game/Pal/Texture/UI/KeyGuide/mouse/T_MenuKeyGuide_MouseWheelAxis"
    local texture = StaticFindObject(path .. ".T_MenuKeyGuide_MouseWheelAxis")
    local key = row.WBP_PlayerInputKeyGuideIcon_4
    if not ue.valid(texture) then key:SetVisibility(1) return end
    key.Image_32:SetBrushFromTexture(texture, false)
    key.Image_32:SetVisibility(3)
    key:SetVisibility(3)
end

function ui.watch_scroll(pc, owner, active_scroll)
    local up = {KeyName=FName("MouseScrollUp")}
    local down = {KeyName=FName("MouseScrollDown")}
    -- Wheel notches are one-frame events. The regular 16 ms gesture loop can miss them.
    local function tick()
        if not active_scroll() then return end
        if not owner.paused then
            if pc:WasInputKeyJustPressed(up) then owner.delta = owner.delta - 1 end
            if pc:WasInputKeyJustPressed(down) then owner.delta = owner.delta + 1 end
        end
        ExecuteInGameThreadWithDelay(1, tick)
    end
    owner.delta = 0
    ExecuteInGameThreadWithDelay(1, tick)
end

function page:tools(pc, state)
    local panel = self.panel
    local box = panel.VerticalBox_List
    self.rows, self.hidden = {}, {}
    for i=0,box:GetChildrenCount()-1 do
        local row = box:GetChildAt(i)
        self.hidden[#self.hidden+1] = {row=row, visibility=row:GetVisibility()}
        row:SetVisibility(1)
    end
    for i, item in ipairs(self.items) do
        local row = assert(widgets.blueprint(pc, asset .. "WBP_Ingame_WeaponChangeList"))
        self.rows[i] = row
        box:AddChild(row)
        row:SetWeaponSlot(state.container:Get(item.role.home))
        fit_label(row)
        if self.keyboard then wheel_icon(row) else arrow(row, "L") end
    end
    self.rows[self.index]:AnmEvent_Focus()
    if not self.keyboard then self:listen()
    elseif not self.preview then
        ui.watch_scroll(pc, self, function() return self.rows and hud.owned(self.panel, pc) end)
    end
end

local function edge(self, pc, key)
    local down = shortcuts.held(pc, "Gamepad_DPad_" .. key)
    local pressed = down and not self[key]
    self[key] = down
    return pressed
end

function page:sample(ctx, adapter)
    local pc = ctx.pc
    local panel = self.panel
    if not hud.owned(panel, pc) or ctx.pawn_id ~= self.pawn then return false end
    if ue.address(panel.BoundLoadoutConatiner) ~= self.address then return false end
    -- Tool navigation does not change the native weapon, so its two-second timer would expire.
    local now = os.clock()
    if not self.refresh or now >= self.refresh then
        panel:GetOuter():GetOuter():ResetDisableWeaponChangeTimer()
        self.refresh = now + 1
    end
    local right, left
    if not self.keyboard then
        right, left = edge(self, pc, "Right"), edge(self, pc, "Left")
    end
    if self.rows then
        if not ue.valid(self.rows[1]) or ue.address(self.rows[1]:GetParent()) ~= ue.address(panel.VerticalBox_List) then
            return false
        end
        if left then
            self:weapons()
            local state = adapter.tool_snapshot(ctx)
            for _, item in ipairs(self.items) do
                if state and state.address == self.address and state.index == item.role.home
                    and state.selected == item.id then return true, item.role.key end
            end
        elseif self.delta ~= 0 then
            self:move(self.delta)
            self.delta = 0
        end
    elseif right or self.start_tools then
        self.start_tools = false
        local state = adapter.tool_snapshot(ctx)
        if not state or state.address ~= self.address or state.pawn ~= self.pawn then return false end
        for _, item in ipairs(self.items) do
            if state.items[item.role.home].id ~= item.id then return false end
        end
        self:tools(pc, state)
    else
        local row = panel.CachedSelectedWeaponListWidget
        if ue.valid(row) and self.focus ~= ue.address(row) then
            detach(self.arrow)
            self.focus, self.arrow = ue.address(row), arrow(row, "R")
        end
    end
    return true
end

local hint
function ui.hide()
    if hint then
        detach(hint.change)
        detach(hint.grapple)
    end
    hint = nil
end

local function guide_row(pc, gauge, label)
    local row = assert(widgets.blueprint(pc, asset .. "WBP_Ingame_PlayerGauge_KeyGuide"))
    local key = row.WBP_PlayerInputKeyGuideIcon_ChangeBallAiming_1
    assert(input.bind(key, "ChangeWeaponNext_GamePad"))
    key.Image_32:SetVisibility(3)
    key:SetVisibility(3)
    row.Text_KeyGuide:SetText(FText(label))
    local slot = gauge.VerticalBox_CommonKeyGuide:AddChildToVerticalBox(row)
    slot:SetPadding(gauge.WBP_Ingame_PlayerGauge_KeyGuide_SummonPal.Slot.Padding)
    row:SetVisibility(3)
    row:AnmEvent_In()
    return row
end

local function show(pc, lang, previous)
    local gauge = hud.find(pc, "WBP_Ingame_PlayerGauge_Separated_C", nil, hint and hint.gauge)
    if not gauge then return ui.hide() end
    if hint and hint.previous == previous and hint.lang == lang and ue.address(hint.gauge) == ue.address(gauge)
        and ue.valid(hint.change) and (previous or ue.valid(hint.grapple)) then return end
    ui.hide()
    hint = {gauge=gauge, lang=lang, previous=previous}
    hint.change = guide_row(pc, gauge, t(lang, previous and "previous_weapon" or "change_weapon"))
    if not previous then
        hint.grapple = guide_row(pc, gauge, t(lang, "grapple") .. " (" .. t(lang, "stick_hold") .. ")")
    end
end

local warned
function ui.hint(pc, lang, previous)
    local ok, err = pcall(show, pc, lang, previous)
    if not ok then
        ui.hide()
        if not warned then log("Gamepad guide unavailable: %s", tostring(err)) warned = true end
    end
end

return ui
