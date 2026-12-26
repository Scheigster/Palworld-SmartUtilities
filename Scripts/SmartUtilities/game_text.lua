local game_text = {}

-- Only these picker cells need a shorter form than the game's DataTable row.
game_text.compact = {
    de = { box_speed = true },
    es = { box_sort = true },
    ["es-MX"] = { box_sort = true },
    pl = { box_stamina = true, level = true },
    ru = { box_stats = true, box_stamina = true },
}

game_text.terms = {
    grapple = "ITEM_NAME_GrapplingGun_1",
    palette_tools = "COMMON_WORKSPACE_RecipeCategory_4",
    palette_weapons = "ITEM_FILTER_WEAPON",
    change_weapon = "SETTING_KEY_ChangeWeaponNext",
    multicutter = "ITEM_NAME_LaserMiningTool",
    aim_axe = "ITEM_NAME_Wood",
    glider = "COMMON_EQUIPMENT_CATEGORY_GLIDER",
    close = "INPUT_ACTION_Close",
    back = "COMMON_BACK",
    peaceful_order = "PAL_INSTRUCTION_ESCAPE",
    search = "COMMON_SEARCH",
    box_stats = "COMMON_STATUS",
    box_sort = "COMMON_SORT",
    box_speed = "COMMON_GLIDER_SPEED",
    box_stamina = "COMMON_STATUS_SP",
    menu_language = "OPTION_LANGUAGE",
    menu_attack_order = "SETTING_KEY_DirectAttackOrder",
    menu_commands = "SETTING_KEY_PartnerPalInstructions",
    menu_on = "SETTING_GRA_NVIDIA_REFLEX_ON",
    menu_off = "SETTING_GRA_NVIDIA_REFLEX_OFF",
    sphere_pal = "ITEM_NAME_PalSphere",
    sphere_mega = "ITEM_NAME_PalSphere_Mega",
    sphere_giga = "ITEM_NAME_PalSphere_Giga",
    sphere_tera = "ITEM_NAME_PalSphere_Tera",
    sphere_master = "ITEM_NAME_PalSphere_Master",
    sphere_legend = "ITEM_NAME_PalSphere_Legend",
    sphere_ultimate = "ITEM_NAME_PalSphere_Ultimate",
    sphere_exotic = "ITEM_NAME_PalSphere_Exotic",
    sphere_ancient_1 = "ITEM_NAME_PalSphere_Ancient_1",
    sphere_ancient_2 = "ITEM_NAME_PalSphere_Ancient_2",
    box_name = "PAL_BOX_SORTTYPE_NICKNAME_ASC",
    menu_other = "SETTING_HEAD_OTHER",
    level = "COMMON_LV",
    ko = "COMMON_CONDITION_NAME_Dying",
}

local function find_table(name)
    local dt = StaticFindObject("/Game/Pal/DataTable/Text/" .. name .. "." .. name)
    if dt and dt:IsValid() then
        return dt
    end
end

local function load_table(name)
    local ok, dt = pcall(find_table, name)
    if ok then
        return dt
    end
end

function game_text.usable(value)
    if not value or not value:match("%S") or value:match("^%s*%-%s*$") then
        return false
    end
    -- Several localized Palbox sort rows contain placeholders such as fr_Text.
    return not value:lower():match("^%a%a[%a%-]*[_ ]text$")
end

function game_text.label(id, value)
    if id == game_text.terms.peaceful_order and value then
        -- The command wheel puts the category and the order on separate lines.
        value = value:match("([^\r\n]+)[\r\n]*$")
    end
    if game_text.usable(value) then
        return value
    end
end

local function read(dt, id)
    local row = dt:FindRow(id)
    return game_text.label(id, row and row.TextData:ToString())
end

local function lookup(dt, id)
    if not dt then
        return
    end
    local ok, value = pcall(read, dt, id)
    if ok then
        return value
    end
end

local language, labels = nil, {}
game_text.revision = 0

function game_text.dialog_label(key)
    return lookup(load_table("DT_UI_Common_Text_Common"), game_text.terms[key])
end

-- Called on the GameThread. Keep only strings after the refresh.
function game_text.refresh(lang, actions)
    if type(StaticFindObject) ~= "function" then
        return
    end
    local ui = load_table("DT_UI_Common_Text_Common")
    local items = load_table("DT_ItemNameText_Common")
    local next_labels = {}
    local changed = language ~= lang
    local function add(key, dt, id)
        next_labels[key] = lookup(dt, id)
        if next_labels[key] ~= labels[key] then
            changed = true
        end
    end
    for key, id in pairs(game_text.terms) do
        local dt = ui
        if id:match("^ITEM_NAME_") then
            dt = items
        end
        add(key, dt, id)
    end
    for action in pairs(actions) do
        add("actions." .. action, ui, "SETTING_KEY_" .. action)
    end
    if changed then
        game_text.revision = game_text.revision + 1
    end
    language, labels = lang, next_labels
end

function game_text.get(lang, key)
    if lang == language then
        return labels[key]
    end
end

return game_text
