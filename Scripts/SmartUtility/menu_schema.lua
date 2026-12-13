local settings = require("SmartUtility.settings")
local t = require("SmartUtility.i18n").t

local live = { auto_mount = true, context_tools = true, block_in_arena = true, double_tap_ms = true,
    grapple_enabled = true, grapple_hold_ms = true, require_saddle = true, allow_hybrid_mounts = true,
    gestures = true, language = true }

local function schema(lang)
    local function tr(fr, en) return lang == "fr" and fr or en end
    local page = { schemaVersion = 1, tab = "Smart Utility", target = "SmartUtility_user",
        defaults = settings.defaults, live = false, sections = {},
        note = tr("Les touches et la progression changent au redémarrage.",
            "Restart the game to apply bindings and progression.") }
    local options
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
            opt.min, opt.max, opt.step, opt.integer = settings.bounds[path][1], settings.bounds[path][2], 25, true
        end
        table.insert(options, opt)
        return opt
    end
    section(tr("Jeu", "Gameplay"))
    add("language", tr("Langue", "Language"), "enum", { "Auto", "Français", "English" })
    add("progression", "Progression", "enum", { "Auto", tr("Tours", "Towers"), "PalSchema", tr("Libre", "Free") },
        tr("Renvoyer les Pals avant de reverrouiller leurs cases.", "Return Pals before locking their slots."))
    add("auto_mount", tr("Monter automatiquement", "Auto-mount"))
    add("allow_hybrid_mounts", tr("Rôles secondaires", "Secondary mount roles"))
    add("require_saddle", tr("Selle obligatoire", "Require saddle"))
    add("block_in_arena", tr("Bloquer en Arène", "Block in Arena"))
    section(tr("Touche principale", "Master key"))
    add("master_key", tr("Touche principale", "Master key"), "enum",
        { tr("Alt gauche", "Left Alt"), tr("Ctrl gauche", "Left Ctrl"), tr("Maj gauche", "Left Shift"), tr("Autre", "Other") })
    add("custom_master", tr("Touche pour « Autre »", "Key for Other"), "keycapture")
    add("gestures", tr("Appui bref, double et maintien", "Tap, double tap and hold"))
    add("double_tap_ms", tr("Double appui (ms)", "Double tap (ms)"), "number").dependsOn = "gestures"
    add("context_tools", tr("Outils contextuels", "Context tools")).dependsOn = "gestures"
    add("grapple_enabled", tr("Viser au maintien", "Hold to aim grapple")).dependsOn = "gestures"
    add("grapple_hold_ms", tr("Maintien (ms)", "Hold time (ms)"), "number").dependsOn = "grapple_enabled"
    local titles = {
        smart = tr("Smart Mount séparé", "Separate Smart Mount"),
        shrink = tr("Évacuer les Pals", "Evacuate Pals"),
        tool_report = tr("Diagnostic", "Diagnostic"),
        tool_prepare = tr("Ajouter les cases", "Add tool slots"),
        tool_remove = tr("Retirer les cases", "Remove tool slots"),
    }
    for i, a in ipairs(settings.actions) do
        if i == 1 then section(tr("Outils", "Tools"))
        elseif i == 5 then section(tr("Montures", "Mounts"))
        elseif i == 9 then section(tr("Maintenance", "Maintenance")) end
        local name = titles[a.id] or t(lang, a.role or a.id)
        local modes = { { "custom", tr("Indépendant", "Independent") }, { "off", tr("Désactivé", "Off") } }
        if a.role or a.old then
            table.insert(modes, 1, { "master", tr("Principale + touche", "Master + key") })
        end
        add("mode_" .. a.id, name, "enum", modes)
        add("key_" .. a.id, tr("Touche · ", "Key · ") .. name, "keychord", nil,
            (a.role or a.old) and tr("Ctrl/Alt/Maj en mode indépendant uniquement.", "Ctrl/Alt/Shift only in independent mode."))
    end
    return page
end

return { build = schema, live = live }
