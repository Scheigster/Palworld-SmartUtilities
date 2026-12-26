local locale = require("SmartUtilities.locale")
local game_text = require("SmartUtilities.game_text")
local catalog = require("SLib.i18n").catalog
local english = locale.load("en")
local translators = {}
local i18n = {}

function i18n.t(culture, key, ...)
    local lang = locale.resolve(culture)
    local native = game_text.get(lang, key)
    if native then
        if key == "level" then
            return string.format("%s %d", native, ...)
        end
        return native
    end
    if not translators[lang] then
        local strings, rows = locale.load(lang), {}
        for id, fallback in pairs(english) do
            if type(fallback) == "string" then
                rows[id] = { fallback, strings[id] }
            end
        end
        -- SLib strips script and region suffixes. Select the full locale first.
        translators[lang] = catalog(rows, { "en", "local" }, "en")
    end
    return translators[lang]("local", key, ...)
end

function i18n.picker(culture, key, ...)
    local lang = locale.resolve(culture)
    if game_text.compact[lang] and game_text.compact[lang][key] then
        return string.format(locale.load(lang)[key], ...)
    end
    return i18n.t(lang, key, ...)
end

function i18n.message(lang, hints, key, ...)
    local missing = false
    local text = i18n.t(lang, key, ...):gsub("{(tool_%w+)}", function(action)
        if hints[action] then
            return hints[action]
        end
        missing = true
        return "« " .. i18n.t(lang, action) .. " »"
    end)
    if missing then
        text = text .. "\n" .. i18n.t(lang, "unbound", hints.file or "Scripts/config.lua")
    end
    return text
end

return i18n
