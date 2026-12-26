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
    for action, delta in pairs({ NextWeapon = 1, PrevWeapon = -1 }) do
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
    if not state or not state.direct or state.size ~= 10 then
        return
    end
    local self = setmetatable({ address = state.address, pawn = state.pawn, items = {}, index = 1 }, page)
    for _, role in ipairs(slots.list) do
        local item = state.items[role.home]
        if item and item.id and slots.accepts(role.key, item.name) then
            self.items[#self.items + 1] = { role = role, id = item.id }
            if state.index == role.home then
                self.index, self.start_tools = #self.items, true
            end
        end
    end
    if #self.items > 0 then
        return self
    end
end

local function shifted_index(self, delta)
    return (self.index - 1 + delta) % #self.items + 1
end

local function position(self)
    return (self.cursor - 1 + self.delta) % (#self.weapons_list + #self.items) + 1
end

function page:choice(state, delta)
    if self.cursor then
        if
            not state
            or not state.direct
            or state.address ~= self.address
            or state.pawn ~= self.pawn
            or state.index ~= self.origin
        then
            return
        end
        local pos = position(self)
        local weapon = self.weapons_list[pos]
        if weapon then
            local item = state.items[weapon.slot]
            if weapon.slot ~= self.origin and item and item.id == weapon.id then
                return nil, false, weapon.slot
            end
            return
        end
        delta = pos - #self.weapons_list - self.index
    end
    local item = self.items[shifted_index(self, delta or self.delta or 0)]
    local home = item.role.home
    if
        state
        and state.direct
        and state.address == self.address
        and state.pawn == self.pawn
        and state.items[home]
        and state.items[home].id == item.id
    then
        if state.index == home then
            return nil, true
        end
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
    if ue.valid(widget) then
        pcall(function()
            widget:RemoveFromParent()
        end)
    end
end

local function fit_label(row)
    local text = row.Text_WeaponName
    local width = text:GetParent().WidthOverride
    row:ForceLayoutPrepass()
    if width <= 0 or text:GetDesiredSize().X <= width then
        return
    end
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
    if not path:find("DirectionalUD") then
        return
    end
    local texture = StaticFindObject((path:gsub("DirectionalUD", "Directional" .. direction)))
    if not ue.valid(texture) then
        return
    end
    local image = widgets.construct(row.WidgetTree, "/Script/UMG.Image")
    local wrap = widgets.construct(row.WidgetTree, "/Script/UMG.SizeBox")
    if not image or not wrap or not ue.valid(image) or not ue.valid(wrap) then
        return
    end
    wrap:SetWidthOverride(size.WidthOverride)
    wrap:SetHeightOverride(size.HeightOverride)
    image:SetBrushFromTexture(texture, false)
    wrap:AddChild(image)
    wrap:SetVisibility(3)
    local slot = size:GetParent():AddChildToOverlay(wrap)
    if not ue.valid(slot) then
        return
    end
    slot:SetPadding(size.Slot.Padding)
    slot:SetHorizontalAlignment(size.Slot.HorizontalAlignment)
    slot:SetVerticalAlignment(size.Slot.VerticalAlignment)
    return wrap
end

-- One non-selectable row sits between the native weapons and appended tools.
local function set_destination(self, tools_open)
    if not self.strip then
        return
    end
    self.label:SetText(FText(t(self.lang, tools_open and "palette_weapons" or "palette_tools")))
    self.chevrons:SetRenderTransformAngle(tools_open and -90 or 90)
end

-- The weapon list and the separated gauge share the bottom-right viewport anchor.
local function clear_sphere_guide(self)
    if self.shifted then
        return
    end
    local gauge = hud.find(self.panel:GetOwningPlayer(), "WBP_Ingame_PlayerGauge_Separated_C")
    if not ue.valid(gauge) or not gauge:IsVisible() then
        return
    end
    local guide = gauge.VerticalBox_CommonKeyGuide
    local throw = gauge.WBP_Ingame_PlayerGauge_KeyGuide_ThrowSphere
    if not ue.valid(guide) or not guide:IsVisible() or not ue.valid(throw) or not throw:IsVisible() then
        return
    end
    local anchor = guide:GetParent()
    local panel = self.panel
    if not ue.valid(anchor) then
        return
    end
    local bounds = anchor.Slot:GetOffsets()
    local guide_bottom = bounds.Top - bounds.Bottom + guide.Slot:GetOffsets().Top
    local top = guide_bottom - throw:GetDesiredSize().Y
    local position = panel.RenderTransform.Translation
    local bottom = panel.Slot:GetOffsets().Top + position.Y
    if bottom > top and bottom < guide_bottom + panel:GetDesiredSize().Y then
        local original = { X = position.X, Y = position.Y }
        panel:SetRenderTranslation({ X = position.X, Y = position.Y + top - bottom - 4 })
        self.shifted = original
    end
end

local function add_transition(self, row)
    local tree = self.panel.WidgetTree
    row:ForceLayoutPrepass()
    local size = row:GetDesiredSize()
    local height = size.Y * 0.65
    local root = row.WidgetTree.RootWidget
    local vertical, horizontal
    for i = 0, root:GetChildrenCount() - 1 do
        local child = root:GetChildAt(i)
        local name = child:GetFName():ToString()
        if name == "Image_Bar_3" then
            vertical = child
        end
        if name == "Image" then
            horizontal = child
        end
    end
    if not vertical or not horizontal or height <= 0 then
        return
    end
    -- Both native separators are anchored to the right of the weapon row.
    local bar = vertical.Slot:GetOffsets()
    local width = horizontal.Slot:GetOffsets().Right
    local left, divider = size.X - width, size.X + bar.Left
    local strip = assert(widgets.construct(tree, "/Script/UMG.SizeBox"))
    strip:SetWidthOverride(size.X)
    strip:SetHeightOverride(height)
    strip:SetVisibility(3)
    local canvas = assert(widgets.construct(tree, "/Script/UMG.CanvasPanel"))
    strip:AddChild(canvas)
    local function separator(source, x, y, w, h)
        local line = assert(widgets.construct(tree, "/Script/UMG.Image"))
        line:SetBrush(source.Brush)
        line:SetColorAndOpacity(source.ColorAndOpacity)
        assert(widgets.add(canvas, line, x, y, w, h))
    end
    local inset = bar.Top * height / size.Y
    separator(vertical, divider, inset, bar.Right, height - 2 * inset)
    separator(horizontal, left, height - 1, width, 1)
    local tint = vertical.ColorAndOpacity
    local label = assert(widgets.text(tree, "", 12, tint, true))
    label:SetFont(row.Text_WeaponName.Font)
    label:SetJustification(1)
    local chevrons = assert(widgets.text(tree, "\u{bb}", 20, tint, true))
    chevrons:SetJustification(1)
    assert(widgets.add(canvas, label, left, (height - 23) / 2, divider - left, height))
    assert(widgets.add(canvas, chevrons, (divider + size.X - height) / 2, 0, height, height))
    self.strip, self.label, self.chevrons = strip, label, chevrons
    set_destination(self, false)
    self.panel.VerticalBox_List:AddChild(strip)
    pcall(clear_sphere_guide, self)
end

function page:weapons()
    if active == self and not self.cursor then
        active = nil
    end
    if not self.rows then
        return
    end
    for _, row in ipairs(self.rows) do
        detach(row)
    end
    for _, saved in ipairs(self.hidden) do
        if ue.valid(saved.row) then
            pcall(function()
                saved.row:SetVisibility(saved.visibility)
            end)
        end
    end
    self.rows, self.hidden = nil, nil
    set_destination(self, false)
end

function page:close()
    if active == self then
        active = nil
    end
    detach(self.strip)
    self.strip = nil
    self:weapons()
    detach(self.arrow)
    self.arrow = nil
    local shifted = self.shifted
    self.shifted = nil
    if shifted and ue.valid(self.panel) then
        pcall(function()
            self.panel:SetRenderTranslation(shifted)
        end)
    end
end

local function wheel_icon(row)
    local path = "/Game/Pal/Texture/UI/KeyGuide/mouse/T_MenuKeyGuide_MouseWheelAxis"
    local texture = StaticFindObject(path .. ".T_MenuKeyGuide_MouseWheelAxis")
    local key = row.WBP_PlayerInputKeyGuideIcon_4
    if not ue.valid(texture) then
        key:SetVisibility(1)
        return
    end
    key.Image_32:SetBrushFromTexture(texture, false)
    key.Image_32:SetVisibility(3)
    key:SetVisibility(3)
end

function page:tools(pc, state, keyboard)
    local panel = self.panel
    local box = panel.VerticalBox_List
    self.rows, self.hidden = {}, {}
    for i = 0, (self.weapons_list and #self.weapons_list or box:GetChildrenCount()) - 1 do
        local row = box:GetChildAt(i)
        self.hidden[#self.hidden + 1] = { row = row, visibility = row:GetVisibility() }
        row:SetVisibility(1)
    end
    set_destination(self, true)
    for i, item in ipairs(self.items) do
        local row = assert(widgets.blueprint(pc, asset .. "WBP_Ingame_WeaponChangeList"))
        self.rows[i] = row
        box:AddChild(row)
        row:SetWeaponSlot(state.container:Get(item.role.home))
        fit_label(row)
        if keyboard then
            wheel_icon(row)
        elseif not self.cursor then
            arrow(row, "L")
        end
    end
    self.rows[self.index]:AnmEvent_Focus()
    pcall(clear_sphere_guide, self)
    if not keyboard and not self.cursor then
        self:listen()
    end
end

local function edge(self, pc, key)
    local down = shortcuts.held(pc, "Gamepad_DPad_" .. key)
    local pressed = down and not self[key]
    self[key] = down
    return pressed
end

function page:bound(pc)
    return hud.owned(self.panel, pc) and ue.address(self.panel.BoundLoadoutConatiner) == self.address
end

function page:tool_state(ctx, adapter)
    local state = adapter.tool_snapshot(ctx)
    if not state or state.address ~= self.address or state.pawn ~= self.pawn then
        return false
    end
    for _, item in ipairs(self.items) do
        if state.items[item.role.home].id ~= item.id then
            return false
        end
    end
    return state
end

local function ammo_visible(widget)
    return ue.valid(widget:GetParent()) and widget:IsVisible()
end

function page:start_vertical(state)
    local box = self.panel.VerticalBox_List
    local weapons = {}
    local cursor
    for slot = 0, state.unlocked - 1 do
        local item = state.items[slot]
        if item.id then
            local row = box:GetChildAt(#weapons)
            if not ue.valid(row) then
                return false
            end
            weapons[#weapons + 1] = { slot = slot, id = item.id, row = row }
            if slot == state.index then
                cursor = #weapons
            end
        end
    end
    if
        not cursor
        or #weapons ~= box:GetChildrenCount()
        or ue.address(weapons[cursor].row) ~= ue.address(self.panel.CachedSelectedWeaponListWidget)
    then
        return false
    end
    self.weapons_list, self.cursor, self.origin = weapons, cursor, state.index
    self:listen()
    local ok, err = pcall(add_transition, self, weapons[cursor].row)
    if not ok then
        detach(self.strip)
        self.strip = nil
        log("Palette indicator unavailable: %s", tostring(err))
    end
    return true
end

function page:vertical(ctx, adapter)
    if self.delta == 0 then
        return true
    end
    local pos = position(self)
    local previous, weapon = self.weapons_list[self.cursor], self.weapons_list[pos]
    self.delta, self.cursor = 0, pos
    local box = self.panel.VerticalBox_List
    local function attached(entry)
        return ue.valid(entry.row) and ue.address(entry.row:GetParent()) == ue.address(box)
    end
    if (previous and not attached(previous)) or (weapon and not attached(weapon)) then
        return false
    end
    if previous then
        previous.row:AnmEvent_Unfocus()
    end
    if weapon then
        self:weapons()
        weapon.row:AnmEvent_Focus()
    elseif self.rows then
        self:move(pos - #self.weapons_list - self.index)
    else
        local state = self:tool_state(ctx, adapter)
        if not state then
            return false
        end
        self.index = pos - #self.weapons_list
        self:tools(ctx.pc, state)
    end
    return true
end

function page:sample(ctx, adapter)
    local pc = ctx.pc
    local panel = self.panel
    if ctx.pawn_id ~= self.pawn or not self:bound(pc) then
        return false
    end
    -- Tool navigation does not change the native weapon, so its two-second timer would expire.
    local now = os.clock()
    if not self.refresh or now >= self.refresh then
        panel:GetOuter():GetOuter():ResetDisableWeaponChangeTimer()
        self.refresh = now + 1
    end
    if self.rows then
        if not ue.valid(self.rows[1]) or ue.address(self.rows[1]:GetParent()) ~= ue.address(panel.VerticalBox_List) then
            return false
        end
    end
    -- IsSelectingBullet also covers weapons with no ammunition picker.
    if not self.checked_ammo then
        self.checked_ammo = true
        self.ammo = hud.find(pc, "WBP_BulletChange_C", ammo_visible)
        if self.ammo then
            local state = adapter.tool_snapshot(ctx)
            if
                not state
                or state.address ~= self.address
                or state.pawn ~= self.pawn
                or not self:start_vertical(state)
            then
                return false
            end
        end
    end
    if self.cursor then
        if not hud.owned(self.ammo, pc) or not ammo_visible(self.ammo) then
            return false
        end
        return self:vertical(ctx, adapter)
    end
    local right, left = edge(self, pc, "Right"), edge(self, pc, "Left")
    if self.rows then
        if left then
            self:weapons()
            local state = adapter.tool_snapshot(ctx)
            for _, item in ipairs(self.items) do
                if
                    state
                    and state.address == self.address
                    and state.index == item.role.home
                    and state.selected == item.id
                then
                    return true, item.role.key
                end
            end
        elseif self.delta ~= 0 then
            self:move(self.delta)
            self.delta = 0
        end
    elseif right or self.start_tools then
        self.start_tools = false
        local state = self:tool_state(ctx, adapter)
        if not state then
            return false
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
    if not gauge then
        return ui.hide()
    end
    if
        hint
        and hint.previous == previous
        and hint.lang == lang
        and ue.address(hint.gauge) == ue.address(gauge)
        and ue.valid(hint.change)
        and (previous or ue.valid(hint.grapple))
    then
        return
    end
    ui.hide()
    hint = { gauge = gauge, lang = lang, previous = previous }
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
        if not warned then
            log("Gamepad guide unavailable: %s", tostring(err))
            warned = true
        end
    end
end

return ui
