local action, expected = ...
assert(not next(UEB.streams()) and #(FindAllOf("PalItemContainerManager") or {}) == 0)
local function valid(o)
    return o and o:IsValid()
end
local function visible(cls)
    local found
    for _, w in ipairs(FindAllOf(cls) or {}) do
        if valid(w) and w:IsVisible() then
            assert(not found)
            found = w
        end
    end
    return found
end
local function text_of(obj)
    if not valid(obj) then
        return nil
    end
    local ok, t = pcall(function()
        return obj:GetText():ToString()
    end)
    if ok then
        return t
    end
    return nil
end
local function read_dialog()
    local d = visible("WBP_PalDialog_C")
    if not d then
        return { visible = false }
    end
    local p = d.WBP_CommonPopupWindow
    local msg = nil
    if valid(d.Parameter) then
        local ok, m = pcall(function()
            return d.Parameter.Message:ToString()
        end)
        if ok then
            msg = m
        end
    end
    local left, right = nil, nil
    if valid(p) then
        if valid(p.WBP_CommonButton_L) then
            left = text_of(p.WBP_CommonButton_L.Text_Main) or text_of(p.WBP_CommonButton_L.BP_PalTextBlock_C_0)
        end
        if valid(p.WBP_CommonButton_R) then
            right = text_of(p.WBP_CommonButton_R.Text_Main) or text_of(p.WBP_CommonButton_R.BP_PalTextBlock_C_0)
        end
        if not left and valid(p.Text_Left) then
            left = text_of(p.Text_Left)
        end
        if not right and valid(p.Text_Right) then
            right = text_of(p.Text_Right)
        end
        if not left then
            local ok, lb = pcall(function()
                return p.WBP_CommonButton:GetText()
            end)
            if ok and lb then
                left = lb:ToString()
            end
        end
    end
    return {
        visible = true,
        addr = d:GetAddress(),
        loading = visible("WBP_LoadingScreen_C") ~= nil or visible("WBP_LoadingScreen_Transition_C") ~= nil,
        message = msg,
        left = left,
        right = right,
    }
end

assert(visible("WBP_TitleMenu_C"))
if expected then
    assert(read_dialog().addr == expected, "Dialog changed")
end
if action == "inspect" then
    return read_dialog()
elseif action == "click_left" then
    local info = read_dialog()
    local d = visible("WBP_PalDialog_C")
    if not d then
        return { ok = false, reason = "no_dialog" }
    end
    d:BndEvt__WBP_PalDialog_WBP_CommonPopupWindow_K2Node_ComponentBoundEvent_2_OnClickedLeftButton__DelegateSignature()
    return { ok = true, before = info }
elseif action == "click_right" then
    local info = read_dialog()
    local d = visible("WBP_PalDialog_C")
    if not d then
        return { ok = false, reason = "no_dialog" }
    end
    d:BndEvt__WBP_PalDialog_WBP_CommonPopupWindow_K2Node_ComponentBoundEvent_3_OnClickedRightButton__DelegateSignature()
    return { ok = true, before = info }
elseif action == "back" then
    local info = read_dialog()
    local d = visible("WBP_PalDialog_C")
    if not d then
        return { ok = false, reason = "no_dialog" }
    end
    d:OnCancelAction()
    return { ok = true, before = info }
elseif action == "open_quit" then
    local m = visible("WBP_TitleMenu_C")
    if not m then
        return { ok = false, reason = "no_title" }
    end
    local found = nil
    m:GetClass():ForEachFunction(function(fn)
        local name = fn:GetFName():ToString()
        if name:find("ExitGame", 1, true) and name:find("OnClicked", 1, true) then
            found = name
        end
    end)
    if found then
        m[found](m)
        return { ok = true, via = found }
    end
    local btn = m.WBP_Title_MenuButton_ExitGame
    if valid(btn) then
        btn:GetClass():ForEachFunction(function(fn)
            local name = fn:GetFName():ToString()
            if name:find("Clicked", 1, true) and not name:find("Un", 1, true) then
                found = name
            end
        end)
        if found then
            btn[found](btn)
            return { ok = true, via = "btn:" .. found }
        end
    end
    return { ok = false, reason = "no_quit_fn" }
end
return { ok = false, reason = "unknown_action" }
