import re

import pytest
from conftest import require_mod

LOCALES = "de en es es-MX fr id it ja ko pl pt-BR ru th tr vi zh-Hans zh-Hant".split()


@pytest.mark.parametrize(
    ("culture", "expected"),
    [
        ("zh-Hans", "zh-Hans"),
        ("zh_CN", "zh-Hans"),
        ("zh", "zh-Hans"),
        ("zh-Hant", "zh-Hant"),
        ("zh-TW", "zh-Hant"),
        ("zh_HK", "zh-Hant"),
        ("zh-MO", "zh-Hant"),
        ("zh-Hans-HK", "zh-Hans"),
        ("zh-Hant-CN", "zh-Hant"),
        ("fr-FR", "fr"),
        ("de-DE", "de"),
        ("xx", "en"),
        ("es_MX", "es-MX"),
        ("es-ES", "es"),
        ("es-419", "es-MX"),
        ("pt", "pt-BR"),
        ("pt_BR", "pt-BR"),
    ],
)
def test_auto_language_without_darn_menu(lua, tmp_path, culture, expected):
    menu = require_mod(lua, "SmartUtilities.darn_menu")
    _, _, issue, refresh = menu.open(tmp_path.as_posix(), lua.table(), print, lambda: culture)
    assert issue is None
    assert refresh() == expected


@pytest.mark.parametrize("language", LOCALES)
def test_complete_player_text_and_formats(lua, language):
    def markers(text):
        return re.findall(r"%[sd%]|\{tool_report\}|\n", text)

    english = require_mod(lua, "SmartUtilities.locales.en")
    translated = require_mod(lua, f"SmartUtilities.locales.{language}")
    i18n = require_mod(lua, "SmartUtilities.i18n")
    assert set(english) == set(translated)
    for group in ("dependency", "actions"):
        assert set(english[group]) == set(translated[group])
        for key, value in english[group].items():
            assert translated[group][key].strip() and markers(value) == markers(translated[group][key]), key
    for key, value in english.items():
        if isinstance(value, str):
            text = translated[key]
            assert text.strip() and markers(value) == markers(text), key
            args = [42 if marker == "%d" else "test" for marker in markers(text) if marker in ("%s", "%d")]
            assert i18n.t(language, key, *args) == lua.eval("string.format")(text, *args), key
    assert "Ctrl+D" in i18n.message(language, lua.table(tool_report="Ctrl+D"), "tool_recovery")
    assert "Scripts/config.lua" in i18n.message(language, lua.table(), "tool_layout")
    page = require_mod(lua, "SmartUtilities.menu_schema").build(language)
    fields = {opt.path: opt for section in page.sections.values() for opt in section.options.values()}
    assert translated.menu_other in fields["custom_master"].label
    order = fields["force_utility_peaceful_order"]
    assert translated.peaceful_order in order.label and translated.peaceful_order in order.help
    assert translated.back in lua.eval("string.format")(translated.dependency.back, translated.back)


@pytest.mark.parametrize(
    ("lang", "key", "expected"),
    [
        ("de", "box_speed", "Tempo"),
        ("es", "box_sort", "Por"),
        ("es-MX", "box_sort", "Por"),
        ("pl", "box_stamina", "Wytrz."),
        ("pl", "level", "Poz. 60"),
        ("ru", "box_stats", "Статы"),
        ("ru", "box_stamina", "Выносл."),
        ("ru", "box_glide", "Скорость"),
    ],
)
def test_picker_uses_compact_text_after_native_refresh(lua, lang, key, expected):
    lua.execute("""
        function StaticFindObject()
            return {IsValid=function() return true end, FindRow=function()
                return {TextData={ToString=function() return "Long native label" end}}
            end}
        end
    """)
    i18n = require_mod(lua, "SmartUtilities.i18n")
    require_mod(lua, "SmartUtilities.game_text").refresh(lang, lua.table())
    assert i18n.picker(lang, key, 60) == expected
    assert i18n.picker(lang, "box_name") == "Long native label"
    assert i18n.t(lang, "level", 60) == "Long native label 60"


def test_game_terms_and_locale_switching(lua):
    t = require_mod(lua, "SmartUtilities.i18n").t
    assert t("zh-CN", "sphere_ancient_1") == "烈阳帕鲁球"
    assert t("zh-TW", "sphere_ancient_1") == "烈陽帕魯球"
    assert t("ja", "sphere_exotic") == "インフィニティスフィア"
    assert t("unknown", "close") == "Close"
    assert t("ja", "unknown") == "unknown"


def test_game_thread_refresh_uses_native_labels_only_in_the_game_language(lua, tmp_path):
    lua.execute("""
        function StaticFindObject(path)
            local name = path:match("^/Game/Pal/DataTable/Text/(%w[%w_]+)%.%1$")
            local rows = ({
                DT_UI_Common_Text_Common = { COMMON_SEARCH = "Search 100%", COMMON_LV = "Level",
                    COMMON_CONDITION_NAME_Dying = "Incapacitated", COMMON_CHARACTERISTIC = "Passive Skills" },
                DT_ItemNameText_Common = { ITEM_NAME_PalSphere = "New Pal Sphere" },
            })[name]
            if not rows then return end
            return { IsValid = function() return true end, FindRow = function(_, id)
                if rows[id] then return {TextData={ToString=function() return rows[id] end}} end
            end }
        end
    """)
    t = require_mod(lua, "SmartUtilities.i18n").t
    menu = require_mod(lua, "SmartUtilities.darn_menu")
    _, _, _, refresh = menu.open(tmp_path.as_posix(), lua.table(), print, lambda: "en-US")
    assert t("en", "search") == "Search"
    refresh()
    assert t("en", "search") == "Search 100%"
    assert t("en", "box_passives") == "Passives"
    assert t("en", "level", 20) == "Level 20"
    assert t("en", "ko") == "Incapacitated"
    assert t("en", "sphere_pal") == "New Pal Sphere"
    assert t("fr", "search") == require_mod(lua, "SmartUtilities.locales.fr").search
    assert t("en", "close") == "Close"


@pytest.fixture
def menu_profile(tmp_path):
    root = tmp_path / "SmartUtilities"
    root.mkdir()
    scripts = tmp_path / "DarnMenu/Scripts"
    scripts.mkdir(parents=True)
    (scripts / "writers.lua").write_text("""
        return {
            readState = function() return {status="missing"} end,
            write = function(_, value)
                if value.sections then published = value end
                return true
            end,
        }
    """)
    (tmp_path / "shared").mkdir()
    return root, tmp_path / "shared/SmartUtilities_user.lua"


def test_native_shortcuts_and_manual_language_follow_table_availability(lua, menu_profile):
    root, profile = menu_profile
    profile.write_text('return { language = "en" }')
    lua.execute("""
        function StaticFindObject(path)
            if not ready then error("tables not loaded") end
            return { IsValid = function() return true end, FindRow = function(_, id)
                if id == "COMMON_SEARCH" then error("unreadable") end
                local text = ({ SETTING_KEY_Jump = "New jump", OPTION_LANGUAGE = "New language",
                    SETTING_HEAD_OTHER = "Other keys", PAL_INSTRUCTION_ESCAPE = "[Command]\\r\\nCease fire",
                    SETTING_KEY_RidingSkill1 = "-", PAL_BOX_SORTTYPE_NICKNAME_ASC = "en_Text" })[id]
                return text and {TextData={ToString=function() return text end}}
            end }
        end
    """)
    culture = "en-US"
    menu = require_mod(lua, "SmartUtilities.darn_menu")
    _, _, _, refresh = menu.open(root.as_posix(), lua.table(), print, lambda: culture)

    def fields():
        return {
            opt.path: opt for section in lua.globals().published.sections.values() for opt in section.options.values()
        }

    refresh(lua.eval("{One={Jump=true,RidingSkill1=true}}"))
    assert fields()["language"].label == "Language"
    lua.globals().ready = True
    refresh()
    assert fields()["language"].label == "New language"
    assert "Other keys" in fields()["custom_master"].label
    order = fields()["force_utility_peaceful_order"]
    assert "Cease fire" in order.label and "Cease fire" in order.help
    assert "[Command]" not in order.label
    assert "New jump" in fields()["key_ground_mount"].help
    assert "Pal skill 1" in fields()["key_ground_mount"].help
    t = require_mod(lua, "SmartUtilities.i18n").t
    assert t("en", "box_name") == "Name"
    assert t("en", "search") == "Search"
    culture = "fr-FR"
    refresh()
    assert fields()["language"].label == "Language"
    assert "New jump" not in fields()["key_ground_mount"].help
    assert "Cease fire" not in fields()["force_utility_peaceful_order"].label


def test_menu_republishes_for_live_overrides_and_automatic_changes(lua, menu_profile):
    root, profile = menu_profile
    culture = "zh-CN"
    menu = require_mod(lua, "SmartUtilities.darn_menu")
    cfg, poll, issue, refresh = menu.open(root.as_posix(), lua.table(), print, lambda: culture)
    assert issue is None and lua.globals().published is None

    def fields():
        return {
            opt.path: opt for section in lua.globals().published.sections.values() for opt in section.options.values()
        }

    assert refresh(lua.eval("{One={Jump=true},Two={SphereChange=true}}")) == "zh-Hans"
    assert fields()["language"].label == "语言"
    assert "跳跃" in fields()["key_ground_mount"].help
    assert "切换帕鲁球" in fields()["key_water_mount"].help
    choices = fields()["language"]["values"]
    assert {v.value for v in choices.values() if v.label} == {"auto", *LOCALES}
    culture = "zh-TW"
    assert refresh() == "zh-Hant"
    assert fields()["language"].label == "語言"
    for language in [*LOCALES, "auto"]:
        profile.write_text(f'return {{ language = "{language}" }}')
        expected = language if language != "auto" else "zh-Hant"
        assert poll() == (True, None, expected)
        assert cfg.language == language
        assert fields()["language"].label == require_mod(lua, f"SmartUtilities.locales.{expected}").menu_language
