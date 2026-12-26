local ue = require("SLib.ue4ss_read")
local text = require("SLib.context").to_text
local classifier = require("SmartUtilities.pal_classifier")
local safe, valid = ue.safe, ue.valid
local pals = require("SLib.pals")
local sessions = require("SLib.session")
local profiles = {}
local cache

local function enum_names(path)
    local enum = StaticFindObject(path)
    if valid(enum) then
        local names = {}
        ---@cast enum SU.ProfileEnum
        enum:ForEachName(function(key, value)
            names[value] = text(key):match("::(%w+)$")
        end)
        return names
    end
end

local function glider_ids(ctx)
    if not valid(ctx.glider_comp) then
        return
    end
    local ids = {}
    local names = ctx.glider_comp:GetAllGliderPalNames()
    for i = 1, #names do
        ids[text(ue.unwrap(names[i])):lower()] = true
    end
    return next(ids) and ids or nil
end

local function data(folder, name)
    local dt = StaticFindObject("/Game/Pal/DataTable/" .. folder .. "/" .. name .. "." .. name)
    if valid(dt) then
        ---@cast dt UDataTable
        return dt
    end
end

local function read_mount(ctx, pal, row)
    local items = row.RestrictionItems
    ---@type string|false
    local saddle = false
    if #items == 1 then
        saddle = text(items[1].Key)
        if saddle == "" or saddle:lower() == "none" then
            return
        end
    elseif #items ~= 0 then
        return
    end
    cache.modes = cache.modes or enum_names("/Script/Pal.EPalMonsterMovementType")
    cache.elements = cache.elements or enum_names("/Script/Pal.EPalElementType") or {}
    local handler = StaticFindObject("/Script/Pal.Default__PalUIItemUseHandler")
    if not cache.modes or not valid(handler) or not valid(pal.handle) or not valid(ctx.pc) then
        return
    end
    local param = pal.handle:TryGetIndividualParameter()
    if not valid(param) then
        return
    end
    ---@cast handler SU.ItemUseHandler
    local static = handler:GetStaticCharacterParameterComponentForIndividual(ctx.pc, param)
    if not valid(static) then
        return
    end
    local mode = cache.modes[static.MovementType]
    for _, name in ipairs({ "DT_PalMonsterParameter", "DT_PalMonsterParameter_Common" }) do
        local dt = data("Character", name)
        local stats = dt and safe(function()
            return dt:FindRow(pal.species_id)
        end)
        if stats then
            local water = cache.elements[stats.ElementType1] == "Water" or cache.elements[stats.ElementType2] == "Water"
            return classifier.mount(mode, stats.RideSprintSpeed, stats.SwimDashSpeed, saddle, water)
        end
    end
end

local function lookup(ctx, pal, key)
    cache.gliders = cache.gliders or glider_ids(ctx)
    if cache.gliders and cache.gliders[key] then
        return { primary = "glider" }
    end
    local dt = data("PassiveSkill", "DT_PartnerSkillParameter")
    if not dt then
        return
    end
    ---@cast dt SU.PartnerSkillTable
    local row = dt:FindRow(pal.species_id)
    if row and row.bIsRideable_ForUI == true then
        return read_mount(ctx, pal, row)
    end
    if row and row.bIsRideable_ForUI == false and cache.gliders then
        return false
    end
end

-- Cache plain values only. Keep the full CharacterID, including boss and variant suffixes.
local function bind(ctx)
    if not cache or not cache.scope:same_owner(ctx) then
        local scope = sessions.capture(ctx, "box_id")
        if not scope then
            return false
        end
        cache = { scope = scope, entries = {}, cursor = 0 }
    end
    return true
end

function profiles.read(ctx, pal)
    if not bind(ctx) then
        return
    end
    local key = pal.species_id:lower()
    if cache.entries[key] == nil then
        cache.entries[key] = safe(function()
            return lookup(ctx, pal, key)
        end)
    end
    pal.profile = cache.entries[key] or nil
end

-- Loading one previously unseen character class can already take a whole frame.
function profiles.warm(ctx)
    if not bind(ctx) then
        return false
    end
    if not cache.cursor then
        return true
    end
    local box = ctx.palbox_container
    local size = valid(box) and safe(function()
        return box:Num()
    end)
    if not size then
        return false
    end
    local inspect = pals.inspect_species or pals.inspect
    local deadline = os.clock() + 0.002
    for i = cache.cursor, math.min(size, cache.cursor + 64) - 1 do
        cache.cursor = i + 1
        local _, pal = inspect(box, i)
        if pal and cache.entries[pal.species_id:lower()] == nil then
            profiles.read(ctx, pal)
        end
        if os.clock() >= deadline then
            break
        end
    end
    if cache.cursor >= size then
        cache.cursor = nil
        return true
    end
    return false
end

return profiles
