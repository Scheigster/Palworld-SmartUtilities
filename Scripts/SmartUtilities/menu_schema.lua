local locale = require("SmartUtilities.locale")
local game_text = require("SmartUtilities.game_text")
local settings = require("SmartUtilities.settings")
local t = require("SmartUtilities.i18n").t

local live = {
    mode_sphere = true,
    key_sphere = true,
    sphere_input = true,
    auto_mount = true,
    context_tools = true,
    smart_spheres = true,
    sphere_target_rate = true,
    block_in_arena = true,
    double_tap_ms = true,
    block_utility_mount_attacks = true,
    force_utility_peaceful_order = true,
    block_utility_work = true,
    grapple_enabled = true,
    grapple_hold_ms = true,
    require_saddle = true,
    allow_hybrid_mounts = true,
    gestures = true,
    language = true,
}

local conflicts = require("SLib.shortcuts").conflicts

local function schema(lang, warnings)
    local function tr(key, ...)
        return t(lang, key, ...)
    end
    local page = {
        schemaVersion = 1,
        tab = "Smart Utilities",
        target = "SmartUtilities_user",
        defaults = settings.defaults,
        live = false,
        sections = {},
        note = tr("menu_note"),
    }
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
            opt.min, opt.max, opt.step, opt.integer =
                settings.bounds[path][1], settings.bounds[path][2], settings.bounds[path][3] or 25, true
        end
        opt.dependsOn = module
        controls[path] = opt
        ---@cast options table[]
        table.insert(options, opt)
        return opt
    end
    section(tr("menu_essentials"))
    add("utility_pals", tr("menu_pals"), "bool", nil, tr("menu_pals_help"))
    add("utility_tools", tr("menu_tools"), "bool", nil, tr("menu_tools_help"))
    add("smart_spheres", tr("menu_spheres"), "bool", nil, tr("menu_spheres_help"))
    local languages = { tr("menu_auto") }
    for i = 2, #settings.enums.language do
        languages[i] = locale.names[settings.enums.language[i]]
    end
    add("language", tr("menu_language"), "enum", languages)
    local gestures = tr("menu_gestures_help")
    add(
        "master_key",
        tr("menu_master"),
        "enum",
        { tr("menu_left_alt"), tr("menu_left_ctrl"), tr("menu_left_shift"), tr("menu_other") },
        gestures
    )
    local custom = add(
        "custom_master",
        tr("menu_custom_master", tr("menu_other")),
        "keycapture",
        nil,
        tr("menu_custom_master_help")
    )
    custom.dependsOn, custom.dependsValue = "master_key", "custom"
    add(
        "mode_sphere",
        tr("menu_select_sphere"),
        "enum",
        { tr("menu_game_key"), tr("menu_custom") },
        tr("menu_select_sphere_help")
    ).dependsOn =
        "smart_spheres"
    add("key_sphere", tr("menu_sphere_key"), "keycapture", nil, tr("menu_sphere_key_help")).dependsOn = "smart_spheres"
    section(tr("menu_gestures"))
    add("gestures", tr("menu_gesture_types"), "bool", nil, gestures)
    add("double_tap_ms", tr("menu_double_tap"), "number", nil, tr("menu_double_tap_help")).dependsOn = "gestures"
    section(tr("menu_pals"), "utility_pals")
    add(
        "progression",
        tr("menu_progression"),
        "enum",
        { tr("menu_towers"), tr("menu_free") },
        tr("menu_progression_help")
    )
    add("auto_mount", tr("menu_auto_mount"), "bool", nil, tr("menu_auto_mount_help"))
    add("allow_hybrid_mounts", tr("menu_secondary"), "bool", nil, tr("menu_secondary_help"))
    add("require_saddle", tr("menu_saddle"), "bool", nil, tr("menu_saddle_help"))
    add("block_in_arena", tr("menu_arena"), "bool", nil, tr("menu_arena_help"))
    add("block_utility_mount_attacks", tr("menu_attacks"), "bool", nil, tr("menu_attacks_help"))
    local peaceful = tr("peaceful_order")
    add("force_utility_peaceful_order", tr("menu_peaceful", peaceful), "bool", nil, tr("menu_peaceful_help", peaceful))
    add("block_utility_work", tr("menu_work"), "bool", nil, tr("menu_work_help"))
    add("exclude_utility_bonuses", tr("menu_bonuses"), "bool", nil, tr("menu_bonuses_help"))
    section(tr("menu_tools"), "utility_tools")
    add("context_tools", tr("menu_context"), "bool", nil, tr("menu_context_help"))
    add("grapple_enabled", tr("menu_grapple"))
    add("grapple_hold_ms", tr("menu_hold"), "number", nil, tr("menu_hold_help"))
    section(tr("menu_spheres"), "smart_spheres")
    add("sphere_target_rate", tr("menu_rate"), "number", nil, tr("menu_rate_help"))
    local titles = {
        smart = tr("menu_smart"),
        tool_report = tr("tool_report"),
    }
    local help = {
        smart = tr("menu_smart_help"),
        tool_report = tr("menu_diagnostic_help"),
    }
    for i, a in ipairs(settings.actions) do
        if i == 1 then
            section(tr("menu_tool_shortcuts"), "utility_tools")
        elseif i == 5 then
            section(tr("menu_mount_shortcuts"), "utility_pals")
        elseif a.id == "tool_report" then
            section(tr("tool_report"), "utility_tools")
        end
        local name = titles[a.id] or tr(a.role or a.id)
        local custom_label = a.linked and tr("menu_custom_mode") or tr("menu_on")
        local modes = { { "custom", custom_label }, { "off", tr("menu_off") } }
        if a.linked then
            table.insert(modes, 1, { "master", tr("menu_master_mode") })
        end
        add("mode_" .. a.id, name, "enum", modes, help[a.id] or tr("menu_shortcut_help"))
        add(
            "key_" .. a.id,
            tr("menu_key") .. name,
            "keychord",
            nil,
            a.linked and tr("menu_linked_help") or tr("menu_chord_help")
        )
    end
    local actions = locale.load(lang).actions
    local native_names = {
        ChangeWeaponNext = tr("change_weapon"),
        DirectAttackOrder = tr("menu_attack_order"),
        PartnerPalInstructions = tr("menu_commands"),
    }
    for path, conflict in pairs(warnings or {}) do
        local opt = controls[path]
        opt.note = tr("menu_conflict")
        if conflict.peer then
            local peer = controls[conflict.peer:gsub("^key_", "mode_")]
            opt.help = tr("menu_assigned") .. peer.label
        else
            local names = {}
            for i, action in ipairs(conflict.actions) do
                names[i] = native_names[action]
                    or game_text.get(lang, "actions." .. action)
                    or actions[action]
                    or action
            end
            if path == "key_sphere" and #names == 1 and conflict.actions[1] == "SphereChange" then
                opt.note = nil
                opt.help = tr("menu_same_key")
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
