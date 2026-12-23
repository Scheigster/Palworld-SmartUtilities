local adapter = require("SmartUtilities.ue4ss_adapter")
local slots = require("SmartUtilities.tool_slots")
local hud = require("SLib.hud")
local widgets = require("SLib.widgets")
local layout = require("SLib.inventory_layout")
local valid, address, unwrap = widgets.valid, widgets.address, widgets.unwrap
local log = require("SmartUtilities.log").write
local repair = {}
local window = "/Game/Pal/Blueprint/UI/Repair/WBP_RepairEquipment.WBP_RepairEquipment_C"
local click =
    "/Game/Pal/Blueprint/UI/Thumbnails/Item/Base/WBP_PalItemSlotButtonBase.WBP_PalItemSlotButtonBase_C:OnClicked_Internal"
local active, pending, listening

function repair.close()
    local old = active
    active, pending = nil, nil
    if old and valid(old.panel) then
        pcall(function()
            old.panel:RemoveFromParent()
        end)
    end
end

local function build(ui, title)
    local page = ui.page
    local tree = page.WidgetTree
    local function new(kind)
        local child = assert(widgets.construct(tree, "/Script/UMG." .. kind))
        child:SetVisibility(4)
        return child
    end

    local function parent(widget)
        assert(valid(widget))
        local p = widget:GetParent()
        assert(valid(p))
        return p
    end
    local ref = parent(page.WBP_ItemSlotButton_Weapon_00)
    local weapons = parent(parent(ref))
    local column = weapons:GetParent()
    local shield = parent(parent(page.WBP_ItemSlotButton_Shield))
    assert(address(column) and address(column) == address(shield:GetParent()) and column:GetChildrenCount() == 3)
    local header = weapons:GetChildAt(0)
    assert(valid(header))
    local mark, text = header:GetChildAt(0), header:GetChildAt(1)
    assert(valid(mark) and valid(text))
    local panel, heading = new("VerticalBox"), new("HorizontalBox")
    local bar = new("Image")
    bar:SetBrush(mark.Brush)
    bar:SetColorAndOpacity(mark.ColorAndOpacity)
    bar:SetRenderOpacity(mark:GetRenderOpacity())
    heading:AddChildToHorizontalBox(bar):SetPadding(mark.Slot.Padding)
    local label =
        assert(widgets.construct(tree, "/Game/Pal/Blueprint/UI/PalTextBlock/BP_PalTextBlock.BP_PalTextBlock_C"))
    label:SetFont(text.Font)
    label:SetColorAndOpacity(text.ColorAndOpacity)
    label:SetText(FText(title))
    heading:AddChildToHorizontalBox(label):SetPadding(text.Slot.Padding)
    heading:SetVisibility(3)
    panel:AddChildToVerticalBox(heading)

    local pad = ref.Slot.Padding
    local width = ref:GetDesiredSize().X
    -- RefreshRepairable can precede Slate layout. The native slot canvas is 76 units wide.
    if width <= 0 then
        local override = ref.WidthOverride
        width = type(override) == "number" and override > 0 and override or 76
    end
    local side = math.floor(width * 0.75)
    local row
    for i, role in ipairs(slots.list) do
        if i % 2 == 1 then
            row = new("HorizontalBox")
            panel:AddChildToVerticalBox(row)
        end
        local button = assert(adapter.tool_button(ui, role.home))
        local size, scale = new("SizeBox"), new("ScaleBox")
        size:SetWidthOverride(side)
        size:SetHeightOverride(side)
        scale:SetStretch(2)
        assert(valid(scale:AddChild(button)) and valid(size:AddChild(scale)))
        row:AddChildToHorizontalBox(size):SetPadding(pad)
        ui.buttons[role.home] = button
    end
    ui.panel = panel
    column:AddChildToVerticalBox(panel):SetPadding(shield.Slot.Padding)
end

local function current(ctx, id)
    if not ctx or not id then
        return
    end
    local bench = hud.find(ctx.pc, "WBP_RepairEquipment_C", function(w)
        return address(w) == id and w:IsActivated() and layout.visible(w)
    end)
    if bench then
        local page = bench.WBP_IngameMenu_Repair
        if hud.owned(page, ctx.pc) and layout.visible(page) then
            return page
        end
    end
end

local function bound_slot(button, state, index)
    local slot = address(state.container:Get(index))
    return slot and valid(button) and address(adapter.inventory_slot(button)) == slot
end

local function on_click(param)
    local ui = active
    if not ui or not ui.token then
        return
    end
    local id = address(unwrap(param))
    for index, button in pairs(ui.buttons) do
        if id and id == address(button) then
            local before = ui.state
            ui.defer(function()
                if active ~= ui or not ui.token or ui.token ~= ui.session() then
                    return
                end
                local ctx = adapter.get_context()
                local page = current(ctx, ui.id)
                if not ctx or not page then
                    return
                end
                local state = adapter.tool_snapshot(ctx)
                if
                    state
                    and state.size == 10
                    and state.address == before.address
                    and state.id == before.id
                    and state.pawn == before.pawn
                    and address(page) == address(ui.page)
                    and state.items[index].id
                    and state.items[index].id == before.items[index].id
                    and bound_slot(button, state, index)
                then
                    page:OnClickedSlot_Internal(button)
                end
            end)
            return
        end
    end
end

local function refresh(id, token, session, defer, title)
    local ctx = adapter.get_context()
    local page = current(ctx, id)
    if not ctx or not page then
        return repair.close()
    end
    local state = adapter.tool_snapshot(ctx)
    if not state or state.size ~= 10 then
        return repair.close()
    end
    if not listening then
        RegisterHook(click, on_click)
        listening = true
    end
    local ui = active
    if not ui or address(ui.page) ~= address(page) or ui.state.address ~= state.address or ui.token ~= token then
        repair.close()
        ui = {
            id = id,
            token = token,
            session = session,
            defer = defer,
            page = page,
            pc = ctx.pc,
            state = state,
            widget_lib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary"),
            buttons = {},
        }
        active = ui
        build(ui, title())
    end
    ui.state = state
    for index, button in pairs(ui.buttons) do
        assert(bound_slot(button, state, index))
        local details = adapter.tool_details(ctx, state, index)
        page:OnUpdateItemDurability(details.max or 0, details.durability or 0, button)
    end
end

function repair.install(session, defer, title)
    local bound
    local function wake(param)
        local id, token = address(unwrap(param)), session()
        if not id or not token then
            return
        end
        local ticket = {}
        pending = ticket
        defer(function()
            if ticket == pending and token == session() then
                local ok, err = pcall(refresh, id, token, session, defer, title)
                if not ok then
                    repair.close()
                    log("Maintenance Bench unavailable: %s", tostring(err))
                end
            end
        end)
    end
    local function bind()
        if not bound then
            bound = pcall(RegisterHook, window .. ":RefreshRepairable", wake)
        end
    end
    bind()
    pcall(NotifyOnNewObject, window, bind)
    pcall(RegisterHook, "/Script/Pal.PalUserWidgetStackableUI:OnClose", function(param)
        local closing = active
        if closing and closing.id == address(unwrap(param)) then
            closing.token = nil
            defer(function()
                if active == closing then
                    repair.close()
                end
            end)
        end
    end)
end

return repair
