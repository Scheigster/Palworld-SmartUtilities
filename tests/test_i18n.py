import re

import pytest
from conftest import require_mod

LOCALES = "de en es es-MX fr id it ja ko pl pt-BR ru th tr vi zh-Hans zh-Hant".split()


@pytest.mark.parametrize(("culture", "expected"), [
    ("zh-Hans", "zh-Hans"), ("zh_CN", "zh-Hans"), ("zh", "zh-Hans"),
    ("zh-Hant", "zh-Hant"), ("zh-TW", "zh-Hant"), ("zh_HK", "zh-Hant"),
    ("zh-MO", "zh-Hant"), ("zh-Hans-HK", "zh-Hans"), ("zh-Hant-CN", "zh-Hant"),
    ("fr-FR", "fr"), ("de-DE", "de"), ("xx", "en"), ("es_MX", "es-MX"),
    ("es-ES", "es"), ("es-419", "es-MX"), ("pt", "pt-BR"), ("pt_BR", "pt-BR"),
])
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


def test_game_terms_and_locale_switching(lua):
    t = require_mod(lua, "SmartUtilities.i18n").t
    assert t("zh-CN", "sphere_ancient_1") == "烈阳帕鲁球"
    assert t("zh-TW", "sphere_ancient_1") == "烈陽帕魯球"
    assert t("ja", "sphere_exotic") == "インフィニティスフィア"
    assert t("unknown", "close") == "Close"
    assert t("ja", "unknown") == "unknown"


def test_menu_republishes_for_live_overrides_and_automatic_changes(lua, tmp_path):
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
    profile = tmp_path / "shared/SmartUtilities_user.lua"
    culture = "zh-CN"
    menu = require_mod(lua, "SmartUtilities.darn_menu")
    cfg, poll, issue, refresh = menu.open(root.as_posix(), lua.table(), print, lambda: culture)
    assert issue is None and lua.globals().published is None

    def fields():
        return {opt.path: opt for section in lua.globals().published.sections.values()
                for opt in section.options.values()}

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
