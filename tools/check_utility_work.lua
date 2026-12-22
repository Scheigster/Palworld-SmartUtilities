-- Run on the GameThread through the isolated live driver, once per observation.
local ctx, index = ...
assert(ctx.pc:HasAuthority() and ctx.player == "0-0-0-1", "Expected solo host")
assert(ctx.holder:GetSpawnedOtomoID() == index, "Unexpected deployed Pal")
local actor = ctx.holder:TryGetOtomoActorBySlotIndex(index)
assert(actor:IsValid(), "Missing Pal")
local parameter = actor.CharacterParameterComponent
local work = parameter:GetWork()
local action = actor:GetController().ActionsComp:GetCurrentAction_BP()
if work:IsValid() then
    error("Unexpected work reservation: " .. work:GetFullName())
end
assert(not parameter:IsAssignedFixed(), "Fixed assignment still active")
return { actor = actor:GetFName():ToString(), action = action:GetClass():GetFName():ToString() }
