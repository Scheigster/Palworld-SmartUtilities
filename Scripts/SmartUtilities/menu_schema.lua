local settings = require("SmartUtilities.settings")
local t = require("SmartUtilities.i18n").t

local live = { mode_sphere = true, key_sphere = true, sphere_input = true,
    auto_mount = true, context_tools = true, smart_spheres = true,
    sphere_target_rate = true, sphere_min_rate = true, block_in_arena = true, double_tap_ms = true,
    block_utility_mount_attacks = true, force_utility_peaceful_order = true, block_utility_work = true,
    grapple_enabled = true, grapple_hold_ms = true, require_saddle = true, allow_hybrid_mounts = true,
    gestures = true, language = true }

local conflicts = require("SLib.shortcuts").conflicts

local function schema(lang, warnings)
    local function tr(fr, en) return lang == "fr" and fr or en end
    local page = { schemaVersion = 1, tab = "Smart Utilities", target = "SmartUtilities_user",
        defaults = settings.defaults, live = false, sections = {},
        note = tr("Les changements de sphère s’appliquent en jeu. Redémarre pour activer ou désactiver les Pals et les outils.",
            "Sphere settings apply in game. Restart to turn Utility Pals or Utility Tools on or off.") }
    local options, controls, module = nil, {}, nil
    local function section(title, owner)
        module = owner
        options = {}
        table.insert(page.sections, { title = title, options = options, collapsed = #page.sections > 0 })
    end
    local function add(path, label, kind, choices, help)
        local opt = { path = path, label = label, kind = kind or "bool", help = help, live = live[path] or false }
        if choices then
            opt.values = {}
            for i, v in ipairs(choices) do
                local value = settings.enums[path] and settings.enums[path][i] or v[1]
                opt.values[i] = { value = value, label = type(v) == "table" and v[2] or v }
            end
        end
        if settings.bounds[path] then
            opt.min, opt.max, opt.step, opt.integer = settings.bounds[path][1], settings.bounds[path][2],
                settings.bounds[path][3] or 25, true
        end
        opt.dependsOn = module
        controls[path] = opt
        table.insert(options, opt)
        return opt
    end
    section(tr("Réglages essentiels", "Essentials"))
    add("utility_pals", tr("Pals utilitaires", "Utility Pals"), "bool", nil,
        tr("Ajoute trois montures et un planeur. Clic droit dans la Palbox pour les retirer.",
            "Add three mounts and a glider. Right-click them in the Palbox to remove them."))
    add("utility_tools", tr("Outils dédiés", "Utility Tools"), "bool", nil,
        tr("Ajoute quatre cases d’outils. Clic droit dans l’inventaire pour les vider.",
            "Add four tool slots. Right-click each stored tool in the inventory to remove it."))
    add("smart_spheres", tr("Sphères intelligentes", "Smart Spheres"), "bool", nil,
        tr("Suggère une sphère quand tu vises un Pal sauvage.", "Suggest a sphere when aiming at a wild Pal."))
    add("language", tr("Langue", "Language"), "enum", { "Auto", "Français", "English" })
    add("master_key", tr("Touche principale", "Master key"), "enum",
        { tr("Alt gauche", "Left Alt"), tr("Ctrl gauche", "Left Ctrl"), tr("Maj gauche", "Left Shift"), tr("Autre", "Other") },
        tr("Appui bref pour l’outil ou la monture, double pour voler, maintien pour le grappin.", "Tap for a tool or mount, double tap to fly, hold for the grapple."))
    local custom = add("custom_master", tr("Touche pour « Autre »", "Key for Other"), "keycapture", nil,
        tr("Clique ici puis appuie sur une lettre, un chiffre ou une touche de fonction.",
            "Click here, then press a letter, number or function key."))
    custom.dependsOn, custom.dependsValue = "master_key", "custom"
    add("mode_sphere", tr("Choisir la sphère suggérée", "Select suggested sphere"), "enum",
        { tr("Touche du jeu", "Game key"), tr("Personnalisée", "Custom") },
        tr("Un premier appui choisit la suggestion. Une touche distincte laisse défiler normalement.",
            "Game key selects the suggestion first. Custom leaves normal cycling alone.")).dependsOn = "smart_spheres"
    add("key_sphere", tr("Touche personnalisée", "Custom sphere key"), "keycapture", nil,
        tr("En mode personnalisé, appuie sur une touche seule. Le tiret conserve la touche du jeu.",
            "In Custom mode, press one key. A dash keeps the game key.")).dependsOn = "smart_spheres"
    section(tr("Gestes de la touche principale", "Master key gestures"))
    add("gestures", tr("Appui bref, double et maintien", "Tap, double tap and hold"), "bool", nil,
        tr("Appui bref pour l’outil ou la monture, double pour voler, maintien pour le grappin.",
            "Tap for a tool or mount, double tap to fly, hold for the grapple."))
    add("double_tap_ms", tr("Double appui (ms)", "Double tap (ms)"), "number", nil,
        tr("Délai maximal entre les deux appuis.", "Maximum time between taps.")).dependsOn = "gestures"
    section(tr("Pals utilitaires", "Utility Pals"), "utility_pals")
    add("progression", "Progression", "enum", { tr("Tours", "Towers"), tr("Libre", "Free") },
        tr("Renvoyer les Pals avant de reverrouiller leurs cases.", "Return Pals before locking their slots."))
    add("auto_mount", tr("Monter automatiquement", "Auto-mount"), "bool", nil,
        tr("Monte sur le Pal dès son invocation.", "Ride the Pal as soon as it is summoned."))
    add("allow_hybrid_mounts", tr("Rôles secondaires", "Secondary mount roles"), "bool", nil,
        tr("Un Pal volant qui sait marcher peut aussi occuper la case Terre.",
            "A flying Pal that can walk can also use the Ground slot."))
    add("require_saddle", tr("Selle obligatoire", "Require saddle"), "bool", nil,
        tr("Exige la selle de la variante exacte du Pal.", "Require the saddle for the exact Pal variant."))
    add("block_in_arena", tr("Bloquer en Arène", "Block in Arena"), "bool", nil,
        tr("Rappelle les Pals utilitaires et bloque les raccourcis en Arène.",
            "Recall utility Pals and disable shortcuts in the Arena."))
    add("block_utility_mount_attacks", tr("Bloquer les attaques en selle", "Block mounted attacks"), "bool", nil,
        tr("Désactive les trois attaques des montures utilitaires et masque leurs raccourcis à l’écran.",
            "Disable all three attacks on utility mounts and hide their HUD prompts."))
    add("force_utility_peaceful_order", tr("Imposer l’ordre pacifique", "Force peaceful orders"), "bool", nil,
        tr("Garde le Pal utilitaire pacifique jusqu’au rappel, puis rétablit l’ordre de l’équipe.",
            "Keep the utility Pal peaceful until recalled, then restore the party order."))
    add("block_utility_work", tr("Bloquer le travail des utilitaires", "Block utility Pal work"), "bool", nil,
        tr("Empêche les Pals utilitaires de travailler dans les bases et en exploration.",
            "Prevent utility Pals from working at bases and while exploring."))
    add("exclude_utility_bonuses", tr("Exclure les bonus utilitaires", "Exclude utility bonuses"), "bool", nil,
        tr("Empêche les Pals utilitaires de renforcer le joueur et son équipe. Redémarrage requis.",
            "Prevent utility Pals from buffing the player and party. Restart required."))
    section(tr("Outils dédiés", "Utility Tools"), "utility_tools")
    add("context_tools", tr("Outils contextuels", "Context tools"), "bool", nil,
        tr("Près d’une ressource, un appui bref privilégie la hache, la pioche ou la canne.",
            "Near a resource, tapping prioritizes the axe, pickaxe or fishing rod."))
    add("grapple_enabled", tr("Viser au maintien", "Hold to aim grapple"))
    add("grapple_hold_ms", tr("Maintien (ms)", "Hold time (ms)"), "number", nil,
        tr("Durée d’appui avant de viser au grappin.", "Hold this long to aim the grapple."))
    section(tr("Sphères intelligentes", "Smart Spheres"), "smart_spheres")
    add("sphere_target_rate", tr("Taux cible (%)", "Target capture rate (%)"), "number", nil,
        tr("Choisit la sphère disponible la moins chère qui atteint au moins ce taux.",
            "Pick the cheapest available sphere reaching at least this capture rate."))
    add("sphere_min_rate", tr("Seuil minimal (%)", "Minimum rate (%)"), "number", nil,
        tr("Évite de proposer une sphère rare si même la plus forte reste sous ce seuil.",
            "Avoid suggesting a rare sphere when even the strongest stays below this floor."))
    local titles = {
        smart = tr("Smart Mount séparé", "Separate Smart Mount"),
        tool_report = tr("Diagnostic", "Diagnostic"),
    }
    local help = {
        smart = tr("Appelle la monture adaptée sans sélectionner d’outil.",
            "Call the appropriate mount without selecting a tool."),
        tool_report = tr("Affiche la ressource visée, sa distance et l’état des cases d’outils.",
            "Show the targeted resource, its distance and the status of tool slots."),
    }
    for i, a in ipairs(settings.actions) do
        if i == 1 then section(tr("Raccourcis des outils", "Tool shortcuts"), "utility_tools")
        elseif i == 5 then section(tr("Raccourcis des montures", "Mount shortcuts"), "utility_pals")
        elseif a.id == "tool_report" then section("Diagnostic", "utility_tools") end
        local name = titles[a.id] or t(lang, a.role or a.id)
        local follows_master = a.role or a.old
        local custom_label = follows_master and tr("Personnalisé", "Custom") or tr("Activé", "On")
        local modes = { { "custom", custom_label }, { "off", tr("Désactivé", "Off") } }
        if follows_master then
            table.insert(modes, 1, { "master", tr("Principale + touche", "Master + key") })
        end
        add("mode_" .. a.id, name, "enum", modes, help[a.id] or
            tr("En mode personnalisé, la touche principale n’est pas ajoutée automatiquement.",
                "Custom shortcuts do not automatically include the master key."))
        add("key_" .. a.id, tr("Touche · ", "Key · ") .. name, "keychord", nil,
            follows_master and tr("Ctrl, Alt et Maj s’ajoutent uniquement en mode personnalisé.",
                "Ctrl, Alt and Shift apply only in Custom mode.") or
            tr("Choisis une touche seule ou ajoute Ctrl, Alt ou Maj.",
                "Choose a single key or add Ctrl, Alt or Shift."))
    end
    local native_names = {
        DirectAttackOrder = tr("Ordre d’attaque directe", "Direct attack order"),
        PartnerPalInstructions = tr("Ordre au Pal", "Pal commands"),
    }
    for path, conflict in pairs(warnings or {}) do
        local opt = controls[path]
        opt.note = tr("Conflit", "Conflict")
        if conflict.peer then
            local peer = controls[conflict.peer:gsub("^key_", "mode_")]
            opt.help = tr("Raccourci déjà attribué à ", "Shortcut already assigned to ") .. peer.label
        else
            local names = {}
            for i, action in ipairs(conflict.actions) do names[i] = native_names[action] or action end
            if path == "key_sphere" and #names == 1 and names[1] == "SphereChange" then
                opt.note = nil
                opt.help = tr("Même touche que le jeu. Le premier appui choisit la suggestion.",
                    "Same as the game key. The first press selects the suggestion.")
            elseif path == "master_key" then
                opt.help = opt.help .. " · " .. table.concat(names, ", ")
            else
                opt.help = "Palworld · " .. table.concat(names, ", ")
            end
        end
    end
    return page
end

return { build = schema, live = live, conflicts = conflicts }
