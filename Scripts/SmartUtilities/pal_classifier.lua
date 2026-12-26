local classifier = {}
classifier.species = require("SLib.pals").species

-- MovementType describes locomotion. Some GroundOnly Pals are faster in water.
function classifier.mount(movement, sprint, swim_dash, saddle, water_element)
    local fly = movement == "Fly" or movement == "FlyAndLanding"
    local walk = movement == "GroundOnly" or movement == "FlyAndLanding"
    local swim = movement == "Swim" or movement == "SwimGroundDamage"
    if not (fly or walk or swim) then
        return nil
    end
    swim = swim or (type(sprint) == "number" and sprint > 0 and type(swim_dash) == "number" and swim_dash > sprint)
    return {
        primary = fly and "flying_mount" or swim and "water_mount" or "ground_mount",
        walk = walk,
        fly = fly,
        swim = swim or water_element == true,
        saddle = saddle,
    }
end

local function override(pal, cfg)
    local custom = cfg.species
    if not custom or not next(custom) then
        return
    end
    local id = classifier.species(pal)
    local function find(key)
        return custom[key] or custom[key:lower()]
    end
    return find(pal.species_id) or find(id) or find(id:match("^[^_]+") or id)
end

local flags = { ground_mount = "walk", water_mount = "swim", flying_mount = "fly" }

function classifier.accepts(pal, key, cfg)
    local custom = override(pal, cfg)
    local profile = custom and custom.primary and custom or pal.profile
    if not profile then
        return false
    end
    if profile.primary == key then
        return true
    end
    local flag = flags[key]
    return cfg.allow_hybrid_mounts == true and profile.primary ~= "glider" and flag ~= nil and profile[flag] == true
end

function classifier.saddle(pal, cfg)
    local custom = override(pal, cfg)
    if custom and (custom.primary == "glider" or custom.saddle ~= nil) then
        return custom.primary ~= "glider" and custom.saddle or nil
    end
    if pal.profile then
        return pal.profile.saddle or nil
    end
    if custom and custom.primary then
        return "SkillUnlock_" .. classifier.species(pal)
    end
end

function classifier.missing_saddle(pal, owned, cfg)
    local gear = classifier.saddle(pal, cfg)
    if gear and owned[gear] ~= true and owned[gear:lower()] ~= true then
        return gear
    end
end

function classifier.saddled(pal, owned, cfg)
    return classifier.missing_saddle(pal, owned, cfg) == nil
end

return classifier
