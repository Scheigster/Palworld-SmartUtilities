local classifier = {}
local profiles = {}

local function register(primary, ids, walk, swim, fly)
    for id in ids:gmatch("%S+") do
        profiles[id] = { primary = primary, walk = walk, swim = swim, fly = fly }
    end
end

-- Palbox entries generally have no live actor. Keep exact variant exceptions ahead of family defaults.
register("glider", "Eagle FlyingManta NegativeOctopus WindChimes")
register(
    "ground_mount",
    [[
    Boar Alpaca Garm Deer Kirin FlameBuffalo NaughtyCat MopKing PurpleSpider KingAlpaca FlowerDinosaur
    Serpent_Ground FengyunDeeper GrassMammoth FeatherOstrich FireKirin ThunderDog IceDeer GrassPanda
    SakuraSaurus Manticore TropicalOstrich Plesiosaur GhostBeast MushroomDragon WeaselDragon_Fire
    ElecPanda GuardianDog WhiteAlienDragon VolcanicMonster LazyDragon_Electric Yeti KingBahamut
    GrassGolem SumoDog GoldenHorse WhiteDeer IceSeal_Ground AmaterasuWolf NightBlueHorse BlueThunderHorse
    Umihebi_Fire WhiteShieldDragon SaintCentaur BlackCentaur VolcanoDragon_Ice LegendDeer
    SnowTigerBeastman CubeTurtle_Neutral DomeArmorDragon
]],
    true
)
register("ground_mount", "WeaselDragon IceSeal SakuraSaurus_Water LazyDragon LotusDragon", true, true)
register("water_mount", "Serpent BlueDragon GhostAnglerfish Umihebi PoseidonOrca KingSunfish", false, true)
register("water_mount", "IceNarwhal", true, true)
register(
    "flying_mount",
    [[
    HawkBird FairyDragon BirdDragon HadesBird ThunderBird RedArmorBird SkyDragon BlackMetalDragon
    Suzaku MoonQueen Horus ThunderFluffyBird DarkMechaDragon GhostDragon JetDragon ThiefBird
]],
    false,
    false,
    true
)
register("flying_mount", "BlackGriffon IceHorse", true, false, true)
register("flying_mount", "KingWhale FairyDragon_Water Suzaku_Water BlueSkyDragon", false, true, true)

classifier.species = require("SLib.pals").species

local function identity(pal, cfg)
    local id = classifier.species(pal)
    local family = id:match("^[^_]+") or id
    local custom = cfg.species or {}
    return id, custom[id] or profiles[id] or custom[family] or profiles[family] or profiles[pal.family] or {}
end

function classifier.accepts(pal, key, cfg)
    local _, profile = identity(pal, cfg)
    local primary = profile.primary
    if not primary and pal.ride_marker then
        primary = pal.fly and "flying_mount" or pal.swim and "water_mount" or "ground_mount"
    end
    if primary == key then
        return true
    end
    if not primary or primary == "glider" or not cfg.allow_hybrid_mounts then
        return false
    end
    local flag = ({ ground_mount = "walk", water_mount = "swim", flying_mount = "fly" })[key]
    return flag ~= nil and (profile[flag] == true or pal[flag] == true)
end

function classifier.saddle(pal, cfg)
    local id, profile = identity(pal, cfg)
    if profile.primary == "glider" or profile.saddle == false then
        return nil
    end
    return profile.saddle or pal.saddle or ("SkillUnlock_" .. id)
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
