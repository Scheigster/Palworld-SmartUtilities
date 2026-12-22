-- The title-screen warning must work even when SLib cannot load.
local function valid(obj)
    return obj and obj:IsValid()
end

return function(pc, body)
    local utility = StaticFindObject("/Script/Pal.Default__PalUtility")
    local class = StaticFindObject("/Script/Pal.PalDialogParameterDialog")
    if not valid(utility) or not valid(class) then
        return
    end
    ---@cast utility SU.PalUtility
    local hud = utility:GetHUDService(pc)
    if not valid(hud) then
        return
    end
    ---@cast class UClass
    local param = StaticConstructObject(class, hud)
    if not valid(param) then
        return
    end
    -- Native Yes/No dialog, negative by default, centered message.
    ---@cast param SU.DialogParameter
    param:SetParameters(FText(body), 1, true, 1)
    utility:DialogWithParameter(pc, param)
    return param
end
