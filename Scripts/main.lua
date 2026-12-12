-- PalworldUtilitySlots PoC - Palworld 1.0.5 / UE4SS v4.0.0
-- Feasibility proof-of-concept for dedicated utility Pal slots:
--   - [Num1]     Read-only runtime & UClass reflection probe -> poc_report.log
--   - [Num2]     Test 1 & 2: Expand Otomo (5 -> 7) + move mount & glider/carry-weight Pals from Palbox
--   - [Num3]     Test 3a: Direct summon utility slot 5 (mount) + optional auto-mount + combat slot restore
--   - [Num4]     Test 3b: Direct summon utility slot 6 (passive/accessory) + combat slot restore
--   - [Num0]     Test 4: Safe-Shrink (evacuate slots >= 5 back to Palbox + restore 5 slots)

local config = require("config")
local logic = require("UtilitySlots.poc_logic")
local hud_toast = require("UtilitySlots.hud_toast")
local adapter = require("UtilitySlots.ue4ss_adapter")

local MOD_TAG = "[UtilitySlots PoC] "
local COLOR_INFO = logic.srgb_to_linear(64, 212, 220, 1.0)
local COLOR_OK   = logic.srgb_to_linear(92, 224, 148, 1.0)
local COLOR_WARN = logic.srgb_to_linear(248, 192, 58, 1.0)
local COLOR_ERR  = logic.srgb_to_linear(244, 88, 88, 1.0)

local is_busy = false

local function log(fmt, ...)
    local ok, msg = pcall(string.format, fmt, ...)
    print(MOD_TAG .. (ok and msg or tostring(fmt)) .. "\n")
end

local function debug_log(fmt, ...)
    if config.debug then
        log(fmt, ...)
    end
end

local function resolve_mod_dir()
    local src = debug.getinfo(1, "S").source or ""
    src = src:gsub("^@", "")
    -- Scripts/main.lua -> parent mod directory
    local scripts_dir = src:match("^(.*)[/\\][^/\\]+$") or "."
    local mod_dir = scripts_dir:match("^(.*)[/\\]Scripts$") or scripts_dir
    return mod_dir
end

local function write_report(tag, sections, overwrite)
    local timestamp = os.date("%Y-%m-%d %H:%M:%S")
    local content = logic.format_report(tag, timestamp, sections)
    local report_path = resolve_mod_dir() .. "/" .. (config.report_filename or "poc_report.log")
    local mode = overwrite and "w" or "a"
    local f, err = io.open(report_path, mode)
    if not f then
        log("Impossible d'écrire le rapport (%s): %s", report_path, tostring(err))
        return nil
    end
    f:write(content)
    f:close()
    log("Rapport écrit dans %s", report_path)
    return report_path
end

local function schedule_game_thread(delay_ms, fn)
    if type(ExecuteInGameThreadWithDelay) == "function" then
        ExecuteInGameThreadWithDelay(delay_ms, fn)
        return true
    end
    if type(ExecuteWithDelay) == "function" then
        ExecuteWithDelay(delay_ms, function()
            if type(ExecuteInGameThread) == "function" then
                ExecuteInGameThread(fn)
            else
                fn()
            end
        end)
        return true
    end
    return false
end

local function run_guarded(action_name, fn)
    if is_busy then
        debug_log("Ignored %s: another PoC action is running.", action_name)
        return
    end
    is_busy = true
    local ok, err = pcall(fn)
    if not ok then
        log("ERROR in %s: %s", action_name, tostring(err))
        hud_toast.show("UtilitySlots PoC - Erreur (" .. action_name .. ")\n" .. tostring(err), config.toast_duration_frames, COLOR_ERR)
    end
    is_busy = false
end

local function on_probe()
    run_guarded("PROBE", function()
        local res, err = adapter.run_probe(config)
        if not res then
            hud_toast.show("UtilitySlots PoC [Num1]\n" .. tostring(err), config.toast_duration_frames, COLOR_WARN)
            return
        end
        local path = write_report("PROBE", res.sections, true)
        log("PROBE: %s", res.summary)
        hud_toast.show(
            "UtilitySlots PoC [Num1 - Sonde]\n" .. res.summary .. "\nLog: " .. (path or "UE4SS.log"),
            config.toast_duration_frames,
            COLOR_INFO
        )
    end)
end

local function on_expand()
    run_guarded("EXPAND", function()
        local res, err = adapter.run_expand_and_populate(config)
        if not res then
            hud_toast.show("UtilitySlots PoC [Num2]\n" .. tostring(err), config.toast_duration_frames, COLOR_WARN)
            return
        end
        write_report("EXPAND", res.sections)
        log("EXPAND: %s", res.summary)
        local extra_hint = res.ok
            and "\nTeste maintenant : saut/planeur (slot 6) et Num3 (slot 5) !"
            or "\nLance Num1 puis vérifie poc_report.log."
        hud_toast.show(
            "UtilitySlots PoC [Num2 - Expand]\n" .. res.summary .. extra_hint,
            config.toast_duration_frames,
            res.ok and COLOR_OK or COLOR_WARN
        )
        if res.ok then
            schedule_game_thread(400, function()
                local lines = adapter.verify_expand_post_delay(config, res.weight_before)
                write_report("EXPAND_VERIFY_400MS", { { title = "POST-EXPAND VERIFY (400ms)", lines = lines } })
                log("EXPAND_VERIFY: %s", table.concat(lines, " | "))
            end)
        end
    end)
end

local function on_summon(slot_offset, try_mount)
    run_guarded("SUMMON", function()
        local slot_idx = (config.base_party_size or 5) + slot_offset
        local res, err = adapter.summon_utility_slot(slot_idx, config, try_mount)
        if not res then
            hud_toast.show("UtilitySlots PoC [Summon]\n" .. tostring(err), config.toast_duration_frames, COLOR_WARN)
            return
        end
        log("SUMMON: %s", res.summary)
        hud_toast.show(
            "UtilitySlots PoC\n" .. res.summary,
            config.toast_duration_frames,
            res.ok and COLOR_OK or COLOR_WARN
        )
        if res.ok then
            schedule_game_thread(350, function()
                local followup_lines = adapter.post_summon_followup(
                    slot_idx,
                    res.restore_slot,
                    res.try_mount and (config.poc_try_auto_mount == true),
                    config.restore_combat_slot == true
                )
                local sections = res.sections or {}
                sections[#sections + 1] = { title = "POST-SUMMON FOLLOWUP", lines = followup_lines }
                write_report("SUMMON_SLOT_" .. tostring(slot_idx), sections)
            end)
        else
            write_report("SUMMON_SLOT_" .. tostring(slot_idx), res.sections)
        end
    end)
end

local function schedule_delayed_shrink_finalize()
    schedule_game_thread(400, function()
        local ok_final, lines = adapter.finalize_delayed_shrink(config)
        write_report("SAFE_SHRINK_FINAL", { { title = "SAFE-SHRINK DELAYED FINALIZE (400ms)", lines = lines } })
        hud_toast.show(
            "UtilitySlots PoC [Num0 - Safe-Shrink Final]\n" .. (ok_final and "OK : retour à 5 slots propre !" or "Attention : voir poc_report.log"),
            config.toast_duration_frames,
            ok_final and COLOR_OK or COLOR_ERR
        )
    end)
end

local function on_shrink()
    run_guarded("SAFE_SHRINK", function()
        local res, err = adapter.run_safe_shrink(config)
        if not res then
            hud_toast.show("UtilitySlots PoC [Num0]\n" .. tostring(err), config.toast_duration_frames, COLOR_WARN)
            return
        end
        write_report("SAFE_SHRINK", res.sections)
        log("SAFE_SHRINK: %s", res.summary)
        hud_toast.show(
            "UtilitySlots PoC [Num0 - Safe-Shrink]\n" .. res.summary,
            config.toast_duration_frames,
            res.ok and COLOR_OK or COLOR_WARN
        )
        if res.needs_delayed_evacuate then
            schedule_game_thread(400, function()
                local ev_res, ev_err = adapter.execute_safe_shrink_evacuate(config)
                if not ev_res then
                    log("SAFE_SHRINK_EVACUATE ERROR: %s", tostring(ev_err))
                    hud_toast.show("UtilitySlots PoC [Num0]\n" .. tostring(ev_err), config.toast_duration_frames, COLOR_ERR)
                    return
                end
                write_report("SAFE_SHRINK_EVACUATE", ev_res.sections)
                log("SAFE_SHRINK_EVACUATE: %s", ev_res.summary)
                hud_toast.show(
                    "UtilitySlots PoC [Num0 - Safe-Shrink]\n" .. ev_res.summary,
                    config.toast_duration_frames,
                    ev_res.ok and COLOR_OK or COLOR_WARN
                )
                if ev_res.needs_delayed_shrink then
                    schedule_delayed_shrink_finalize()
                end
            end)
        elseif res.needs_delayed_shrink then
            schedule_delayed_shrink_finalize()
        end
    end)
end

local function resolve_key(name)
    if type(Key) ~= "table" or not name then
        return nil
    end
    return Key[string.upper(tostring(name))]
end

local function resolve_modifiers(mod_list)
    if type(ModifierKey) ~= "table" or type(mod_list) ~= "table" then
        return {}
    end
    local out = {}
    for _, name in ipairs(mod_list) do
        local m = ModifierKey[string.upper(tostring(name))]
        if m ~= nil then
            out[#out + 1] = m
        end
    end
    return out
end

local function bind_hotkey(label, key_name, mod_names, callback)
    local key_code = resolve_key(key_name)
    if not key_code then
        log("WARNING: Unknown key '%s' for %s", tostring(key_name), label)
        return
    end
    local mods = resolve_modifiers(mod_names)
    local wrapped = function()
        ExecuteInGameThread(callback)
    end
    if #mods > 0 then
        RegisterKeyBind(key_code, mods, wrapped)
    else
        RegisterKeyBind(key_code, wrapped)
    end
    log("Hotkey registered [%s]: %s%s", label, (#mods > 0) and (table.concat(mod_names, "+") .. "+") or "", tostring(key_name))
end

local function init_hud_hook_with_retry(attempt)
    if hud_toast.register_hook() then
        debug_log("HUD hook registered on attempt %d.", attempt)
        return
    end
    if attempt < 15 then
        schedule_game_thread(2000, function()
            init_hud_hook_with_retry(attempt + 1)
        end)
    end
end

local function init()
    pcall(function()
        RegisterHook("/Script/Engine.PlayerController:ClientRestart", function()
            init_hud_hook_with_retry(1)
        end)
    end)

    pcall(function()
        if type(NotifyOnNewObject) == "function" then
            NotifyOnNewObject("/Game/Pal/Blueprint/UI/BP_PalHUD_InGame.BP_PalHUD_InGame_C", function()
                ExecuteInGameThread(function()
                    init_hud_hook_with_retry(1)
                end)
            end)
        end
    end)

    init_hud_hook_with_retry(1)

    if type(RegisterKeyBind) ~= "function" then
        log("ERROR: RegisterKeyBind unavailable.")
        return
    end

    bind_hotkey("Probe", config.probe_hotkey, config.probe_modifiers, on_probe)
    bind_hotkey("Expand", config.expand_hotkey, config.expand_modifiers, on_expand)
    bind_hotkey("Safe-Shrink", config.shrink_hotkey, config.shrink_modifiers, on_shrink)
    bind_hotkey("Summon Mount (slot 5)", config.summon_mount_hotkey, config.summon_mount_modifiers, function()
        on_summon(0, true)
    end)
    bind_hotkey("Summon Passive (slot 6)", config.summon_passive_hotkey, config.summon_passive_modifiers, function()
        on_summon(1, false)
    end)

    if config.poc_apply_otomo_size_on_startup then
        local startup_hooked = adapter.install_startup_otomo_size_hook(config, debug_log)
        debug_log("Startup OtomoSlotNum hook active=%s", tostring(startup_hooked))
    end

    if config.lock_combat_cycle then
        local hooked = adapter.install_combat_cycle_guard(config, debug_log)
        debug_log("Combat cycle guard hooked=%s", tostring(hooked))
    end

    local menu_guard_hooked = adapter.install_party_menu_guard(config, debug_log)
    debug_log("Party menu guard hooked=%s", tostring(menu_guard_hooked))

    log("Loaded. Press Num1 (probe), Num2 (expand+populate), Num3/Num4 (summon), Num0 (safe-shrink).")
end

init()
