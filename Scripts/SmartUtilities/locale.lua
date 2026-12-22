-- The title-screen warning also needs this module when SLib is missing.
local locale = {
    choices = {
        "auto",
        "fr",
        "en",
        "de",
        "es",
        "es-MX",
        "id",
        "it",
        "ja",
        "ko",
        "pl",
        "pt-BR",
        "ru",
        "th",
        "tr",
        "vi",
        "zh-Hans",
        "zh-Hant",
    },
    names = {
        fr = "Français",
        en = "English",
        de = "Deutsch",
        es = "Español (España)",
        ["es-MX"] = "Español (Latinoamérica)",
        id = "Bahasa Indonesia",
        it = "Italiano",
        ja = "日本語",
        ko = "한국어",
        pl = "Polski",
        ["pt-BR"] = "Português (Brasil)",
        ru = "Русский",
        th = "ไทย",
        tr = "Türkçe",
        vi = "Tiếng Việt",
        ["zh-Hans"] = "简体中文",
        ["zh-Hant"] = "繁體中文",
    },
}

function locale.resolve(culture)
    if locale.names[culture] then
        return culture
    end
    local tag = (culture or ""):lower():gsub("_", "-")
    local lang, region = tag:match("^(%a+)%-?([%w]*)")
    if lang == "zh" then
        if region == "hant" or region == "tw" or region == "hk" or region == "mo" then
            return "zh-Hant"
        end
        return "zh-Hans"
    end
    if lang == "es" and (region == "mx" or region == "419") then
        return "es-MX"
    end
    if lang == "pt" then
        return "pt-BR"
    end
    return locale.names[lang] and lang or "en"
end

function locale.load(culture)
    return (require("SmartUtilities.locales." .. locale.resolve(culture)))
end

return locale
