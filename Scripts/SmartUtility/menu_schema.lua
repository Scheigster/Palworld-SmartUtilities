local settings = require("SmartUtility.settings")
local t = require("SmartUtility.i18n").t

local live = { auto_mount = true, context_tools = true, smart_spheres = true,
    sphere_pouch_auto_store = true, sphere_pouch_consume_first = true,
    sphere_target_rate = true, sphere_min_rate = true, block_in_arena = true, double_tap_ms = true,
    block_utility_mount_attacks = true, force_utility_peaceful_order = true,
    grapple_enabled = true, grapple_hold_ms = true, require_saddle = true, allow_hybrid_mounts = true,
    gestures = true, language = true }

local function conflicts(lang, cfg, native)
    local result, signature = {}, { lang }
    for path, key in pairs(cfg.bindings) do
        if cfg.duplicates[path] then
            result[path] = { peer = cfg.duplicates[path] }
            signature[#signature + 1] = path .. "=" .. cfg.duplicates[path]
        elseif native[key] then
            local actions = {}
            for action in pairs(native[key]) do actions[#actions + 1] = action end
            table.sort(actions)
            result[path] = { actions = actions }
            signature[#signature + 1] = path .. ":" .. table.concat(actions, ",")
        end
    end
    table.sort(signature)
    return result, table.concat(signature, "\n")
end

local function schema(lang, warnings, pouch_available)
    local function tr(fr, en) return lang == "fr" and fr or en end
    local page = { schemaVersion = 1, tab = "Smart Utility", target = "SmartUtility_user",
        defaults = settings.defaults, live = false, sections = {},
        note = tr("Touches, progression et bonus changent au redémarrage.",
            "Restart the game to apply bindings, progression and bonuses.") }
    local options, controls = nil, {}
    local function section(title)
        options = {}
        table.insert(page.sections, { title = title, options = options })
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
        controls[path] = opt
        table.insert(options, opt)
        return opt
    end
    section(tr("Jeu", "Gameplay"))
    add("language", tr("Langue", "Language"), "enum", { "Auto", "Français", "English" })
    add("progression", "Progression", "enum", { "Auto", tr("Tours", "Towers"), "PalSchema", tr("Libre", "Free") },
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
    add("exclude_utility_bonuses", tr("Exclure les bonus utilitaires", "Exclude utility bonuses"), "bool", nil,
        tr("Empêche les Pals utilitaires de renforcer le joueur et son équipe. Redémarrage requis.",
            "Prevent utility Pals from buffing the player and party. Restart required."))
    section(tr("Sphères de capture", "Capture spheres"))
    add("smart_spheres", tr("Suggestion de sphère en visée", "Contextual sphere prompt"), "bool", nil,
        tr("Affiche la sphère recommandée sur un Pal sauvage visé. Presser la touche de changement saute directement dessus.",
            "Show the recommended sphere on an aimed wild Pal. Pressing the switch key jumps directly to it."))
    add("sphere_target_rate", tr("Taux cible (%)", "Target capture rate (%)"), "number", nil,
        tr("Choisit la sphère disponible la moins chère qui atteint au moins ce taux.",
            "Pick the cheapest available sphere reaching at least this capture rate.")).dependsOn = "smart_spheres"
    add("sphere_min_rate", tr("Seuil minimal (%)", "Minimum rate (%)"), "number", nil,
        tr("Évite de proposer une sphère rare si même la plus forte reste sous ce seuil.",
            "Avoid suggesting a rare sphere when even the strongest stays below this floor.")).dependsOn = "smart_spheres"
    if pouch_available then
        add("sphere_pouch_auto_store", tr("Ranger les nouvelles sphères", "Store new spheres"), "bool", nil,
            tr("Range les sphères reçues dans la sacoche équipée. Le surplus va dans le sac.",
                "Store new spheres in the equipped pouch. Overflow goes to the bag."))
        add("sphere_pouch_consume_first", tr("Utiliser la sacoche en premier", "Use pouch first"), "bool", nil,
            tr("Pour les captures, utilise les sphères de la sacoche avant celles du sac.",
                "For captures, use spheres from the equipped pouch before those in the bag."))
    end
    section(tr("Touche principale", "Master key"))
    add("master_key", tr("Touche principale", "Master key"), "enum",
        { tr("Alt gauche", "Left Alt"), tr("Ctrl gauche", "Left Ctrl"), tr("Maj gauche", "Left Shift"), tr("Autre", "Other") },
        tr("Choisis « Autre » pour définir ta propre touche.", "Choose Other to set your own key."))
    local custom = add("custom_master", tr("Touche pour « Autre »", "Key for Other"), "keycapture", nil,
        tr("Clique ici puis appuie sur une lettre, un chiffre ou une touche de fonction.",
            "Click here, then press a letter, number or function key."))
    custom.dependsOn, custom.dependsValue = "master_key", "custom"
    add("gestures", tr("Appui bref, double et maintien", "Tap, double tap and hold"), "bool", nil,
        tr("Appui bref pour l’outil ou la monture, double pour voler, maintien pour le grappin.",
            "Tap for a tool or mount, double tap to fly, hold for the grapple."))
    add("double_tap_ms", tr("Double appui (ms)", "Double tap (ms)"), "number", nil,
        tr("Délai maximal entre les deux appuis.", "Maximum time between taps.")).dependsOn = "gestures"
    add("context_tools", tr("Outils contextuels", "Context tools"), "bool", nil,
        tr("Près d’une ressource, un appui bref privilégie la hache, la pioche ou la canne.",
            "Near a resource, tapping prioritizes the axe, pickaxe or fishing rod.")).dependsOn = "gestures"
    add("grapple_enabled", tr("Viser au maintien", "Hold to aim grapple")).dependsOn = "gestures"
    add("grapple_hold_ms", tr("Maintien (ms)", "Hold time (ms)"), "number", nil,
        tr("Durée d’appui avant de viser au grappin.", "Hold this long to aim the grapple.")).dependsOn = "grapple_enabled"
    local titles = {
        smart = tr("Smart Mount séparé", "Separate Smart Mount"),
        shrink = tr("Évacuer les outils et les Pals", "Evacuate tools and Pals"),
        tool_report = tr("Diagnostic", "Diagnostic"),
    }
    local help = {
        smart = tr("Appelle la monture adaptée sans sélectionner d’outil.",
            "Call the appropriate mount without selecting a tool."),
        shrink = tr("Range les outils et renvoie les Pals en Palbox. Relâche puis répète sous 5 s.",
            "Stow tools and return Pals to the Palbox. Release and repeat within 5 seconds."),
        tool_report = tr("Affiche la ressource visée, sa distance et l’état des cases d’outils.",
            "Show the targeted resource, its distance and the status of tool slots."),
    }
    for i, a in ipairs(settings.actions) do
        if i == 1 then section(tr("Outils", "Tools"))
        elseif i == 5 then section(tr("Montures", "Mounts"))
        elseif i == 9 then section(tr("Maintenance", "Maintenance")) end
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
            opt.help = "Palworld · " .. table.concat(names, ", ")
        end
    end
    return page
end

return { build = schema, live = live, conflicts = conflicts }
