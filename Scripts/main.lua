-- Preserved PoC configurations have no production bindings or progression settings.
local cfg = {}
for key, value in pairs(require("SmartUtility.defaults")) do cfg[key] = value end
for key, value in pairs(require("config")) do cfg[key] = value end
if cfg.debug_unlock_all then cfg.progression = "free" end

local slots = require("SmartUtility.slot_definitions")
local manager = require("SmartUtility.slot_manager")
local policy = require("SmartUtility.unlock_policy")
local store = require("SmartUtility.state_store")
local adapter = require("SmartUtility.ue4ss_adapter")
local hud = require("SmartUtility.hud_toast")
local window = require("SmartUtility.utility_ui")
local palbox = require("SmartUtility.palbox_ui")
local t = require("SmartUtility.i18n").t
local tools = require("SmartUtility.tools")
local hold = require("SmartUtility.grapple_hold")
local inventory = require("SmartUtility.inventory_ui")
local resource = require("SmartUtility.resource_target")
local tracker = require("SmartUtility.resource_tracker").new()
local prompt = require("SmartUtility.resource_prompt")

local root = debug.getinfo(1, "S").source:gsub("^@", ""):match("^(.*)[/\\]Scripts[/\\][^/\\]+$") or "."
local path = root .. "/state_store.json"
local base = assert(math.tointeger(cfg.base_party_size))
assert(base > 0, "Invalid base_party_size")
local lang = "en"
local session, operation, pending, paused
local epoch = 0
local input_pc, alt_pressed, alt_unavailable
local grapple
local smart_alt = cfg.hotkeys.smart and cfg.hotkeys.smart[1] == "LEFT_ALT" and #cfg.hotkeys.smart == 1
local hold_ms = smart_alt and math.tointeger(cfg.grapple_hold_ms)
local context_tools = smart_alt and cfg.context_tools
local aim_ctx, anchor, aim_skip = nil, nil, 0

local function log(fmt, ...)
    print("[SmartUtility] " .. fmt:format(...) .. "\n")
end

local function notify(key, ...)
    local message = t(lang, key, ...)
    log("%s", message)
    hud.show(t(lang, "title") .. "\n" .. message, cfg.toast_duration_frames)
end

local function guarded(fn)
    local ok, err = pcall(fn)
    if not ok then
        adapter.guard_orders(nil, log)
        pending = nil
        log("Action failed: %s", tostring(err))
        notify("invalid")
    end
end

local function later(ms, fn)
    local run = function() guarded(fn) end
    if type(ExecuteInGameThreadWithDelay) == "function" then
        ExecuteInGameThreadWithDelay(ms, run)
    else
        ExecuteWithDelay(ms, function() ExecuteInGameThread(run) end)
    end
end

local function cancel()
    if grapple then adapter.end_grapple_aim(grapple.aim, log) end
    grapple = nil
    epoch, pending, operation = epoch + 1, nil, nil
    aim_ctx, anchor, aim_skip = nil, nil, 0
    tracker:reset()
    prompt.reset()
    tools.stop_watching()
    adapter.guard_orders(nil, log)
    alt_pressed = nil
    window.close()
    palbox.close()
    inventory.close()
end

local function current(ctx)
    return session and ctx and ctx.token == session.token and ctx.pawn_id == session.pawn
        and ctx.player == session.player and ctx.world == session.world
end

local function blocked(ctx)
    if not current(ctx) then return "session not ready" end
    if adapter.menu_stashed(ctx) then return "party slots hidden" end
    if adapter.in_transition(ctx) then return "player in transition" end
    if cfg.block_in_arena and adapter.is_in_arena() then return "arena" end
end

local function shortcut_context_block(ctx)
    local reason = blocked(ctx)
    if reason then return reason end
    if window.is_open() then return "utility menu" end
    if palbox.active() then return "Palbox" end
    if inventory.active() then return "inventory" end
    if adapter.menu_open(ctx) then return "game menu or chat" end
end

local function shortcut_block(ctx)
    if operation then return "action pending" end
    return shortcut_context_block(ctx)
end

local function delayed(ms, fn, origin)
    local ticket = {}
    local function resume()
        local ctx = adapter.get_context()
        if blocked(ctx) then return notify("invalid") end
        if origin then
            if not palbox.current(origin) and not inventory.current(origin) then return end
        elseif palbox.active() or adapter.menu_open(ctx) then
            return notify("invalid")
        end
        fn(ctx)
    end
    later(ms, function()
        if operation ~= ticket then return end
        local ok, err = pcall(resume)
        -- A chained readback already owns the next ticket.
        if operation == ticket then operation = nil end
        if not ok then error(err, 0) end
    end)
    operation = ticket
end

local function mirror(ctx, party, evacuated)
    local saved = manager.assignments(cfg, party)
    if not store.save(path, ctx.world, ctx.player, base, saved, evacuated) then
        notify("mirror")
        return false
    end
    session.saved = saved
    return true
end

local function mutate(ctx, action, key, chosen, previous, origin)
    if operation or blocked(ctx) or session.paused then return end
    if origin and (not palbox.current(origin) or ctx.box_id ~= origin.ctx.box_id) then return end
    local state = adapter.snapshot(ctx, action ~= "reorder")
    if not state then return notify("invalid") end
    local shrink = action == "shrink"
    if shrink and not tools.ready_for_shrink(root, ctx, adapter) then return notify("tool_first") end
    local box_id = ctx.box_id
    local motion = adapter.movement(ctx)
    if not box_id or motion.spawned == nil or motion.riding == nil then return notify("failed") end
    local steps = {}
    if shrink then
        local plan, missing = manager.build_evacuation_plan(state.party, state.occupied, state.capacity, base)
        if missing > 0 then return notify("full", missing) end
        for _, move in ipairs(plan) do
            steps[#steps + 1] = { party = move.from_otomo_slot, box = move.to_palbox_slot, outgoing = move.stable_id }
        end
        if #steps > 0 then mirror(ctx, state.party) end
    elseif action == "drop" or action == "reorder" then
        local plan = action == "drop" and manager.drop or manager.reorder
        steps[1] = plan(cfg, state, key, chosen, previous and previous.stable_id)
        if not steps[1] then return end
    elseif action == "assign" then
        local step, reason = manager.assignment(cfg, state, key, chosen, previous and previous.stable_id)
        if not step then return notify(reason) end
        steps[1] = step
    else
        local index = slots.index(key, base)
        local old = manager.find(state.party, index)
        if (old and old.stable_id) ~= (previous and previous.stable_id) then return notify("failed") end
        local step = { party = index, outgoing = old and old.stable_id }
        if not old then return notify("empty") end
        for i = 0, state.capacity - 1 do
            if not state.occupied[i] then step.box = i break end
        end
        if not step.box then return notify("full", 1) end
        steps[1] = step
    end

    local function finish(fresh)
        if fresh.box_id ~= box_id then return notify("failed") end
        if shrink and not tools.ready_for_shrink(root, fresh, adapter) then return notify("tool_first") end
        local movement = adapter.movement(fresh)
        if movement.spawned == nil or movement.spawned >= base or movement.riding == nil
            or (shrink and movement.riding) then return notify("failed") end
        if not adapter.apply(fresh, steps, base, shrink) then return notify("failed") end
        if shrink then
            paused = { token = fresh.token, world = fresh.world, player = fresh.player }
            session.paused = true
            if not mirror(fresh, state.party, true) then return notify("safe_no_mirror") end
            return notify("safe")
        end
        local after = adapter.snapshot(fresh, false)
        if not after then return notify("failed") end
        if mirror(fresh, after.party) then
            session.recovery = manager.recovery_needed(cfg, after, session.saved)
            notify("updated")
        end
    end
    if shrink or steps[1].outgoing or steps[1].other_party or motion.spawned >= base then
        adapter.recall(ctx, base, shrink, motion.spawned)
        delayed(400, finish, origin)
    else
        finish(ctx)
    end
end

local function mount(ctx, key, switching, expected)
    local movement = adapter.movement(ctx)
    if movement.spawned == nil or movement.riding == nil then return notify("failed") end
    if key == "recall" then
        adapter.recall(ctx, base, true)
        return
    end
    local index = slots.index(key, base)
    if not switching and movement.spawned == index then
        adapter.recall(ctx, base, true)
        return
    end
    local state = adapter.snapshot(ctx, false)
    if not state then return notify("invalid") end
    local pal = manager.find(state.party, index)
    local reason = manager.validate(key, pal, cfg, state, true)
    if reason then return notify(reason) end
    if expected and pal.stable_id ~= expected then return notify("failed") end
    if movement.riding or movement.spawned >= base then
        if switching then return notify("failed") end
        adapter.recall(ctx, base, true)
        delayed(400, function(fresh) mount(fresh, key, true, pal.stable_id) end)
        return
    end
    if not adapter.summon(ctx, index, base) then return notify("summon_failed") end
    if cfg.auto_mount then
        delayed(350, function(fresh) adapter.try_ride(fresh, index, pal.stable_id) end)
    end
end

local function smart(ctx, double)
    local state = adapter.snapshot(ctx, false)
    if not state then return notify("invalid") end
    local key = manager.smart(adapter.movement(ctx), manager.find(state.party, slots.index("ground_mount", base)), double or pending ~= nil)
    pending = nil
    if key ~= "ground_mount" then return mount(ctx, key) end
    -- Wait only on the ground, so the first press cannot mount and consume the second as a dismount.
    local ticket = {}
    pending = ticket
    later(cfg.double_tap_ms, function()
        if pending ~= ticket then return end
        pending = nil
        local fresh = adapter.get_context()
        local reason = shortcut_block(fresh)
        if reason then return log("Smart Mount cancelled: %s", reason) end
        mount(fresh, key)
    end)
end

local function select_resource(ctx, report, pressed, aim)
    local hit = adapter.resource_target(ctx, report, pressed, aim, tracker)
    if not resource.same(anchor, hit) then
        anchor = hit and { id = hit.id, key = hit.key, role = hit.role }
    end
    if hit then anchor.point, anchor.distance = hit.point, hit.distance end
    return hit
end

local function handle(action, press)
    if window.is_open() then
        if action == "menu" then window.close() end
        return
    end
    local ctx = adapter.get_context()
    local reason = shortcut_block(ctx)
    if reason then return log("Shortcut %s ignored: %s", action, reason) end
    if session.paused then return notify("paused") end
    if session.conflict then return notify("conflict") end
    if action == "smart" and press and context_tools then
        local target = select_resource(ctx, nil, press.target)
        if press.target and not resource.same(press.target, target) then return end
        if target then
            pending = nil
            if target.actionable == false then return end
            return tools.run("tool_" .. target.role, ctx, root, adapter, notify, log, delayed, { draw_only = true })
        end
    end
    if action == "smart" then return smart(ctx, press and press.double) end
    pending = nil
    if action:match("^tool_") then
        local report
        if action == "tool_report" then
            report = { lang = lang, aim = {} }
            if context_tools then
                report.target = select_resource(ctx, log, nil, report.aim)
            else
                report.aim.reason = "aim_disabled"
            end
            if adapter.key_conflicts(cfg.tool_keys, log) then
                report.warning = "\n" .. t(lang, "tool_conflicts")
            end
        end
        tools.run(action, ctx, root, adapter, notify, log, delayed, report)
    elseif action == "menu" then
        local state = adapter.snapshot(ctx, true)
        if not state then return notify("invalid") end
        local opened = window.open(ctx, cfg, state, lang, session.recovery, function(...)
            local fresh = adapter.get_context()
            if not blocked(fresh) then mutate(fresh, ...) end
        end)
        if not opened then notify("invalid") end
    elseif action == "shrink" then
        mutate(ctx, action)
    elseif slots.by_key[action] and slots.by_key[action].mount then
        mount(ctx, action)
    end
end

local function unlocks(state)
    local result, changed = {}, {}
    for _, role in ipairs(slots.list) do
        result[role.key] = policy.unlocked(role, cfg.progression, state)
        if session.unlocked and not session.unlocked[role.key] and result[role.key] then
            changed[#changed + 1] = t(lang, role.key)
        end
    end
    session.unlocked = result
    if #changed > 0 then notify("unlocked", table.concat(changed, ", ")) end
end

local function initialize(ctx)
    local lang_code = cfg.language == "auto" and adapter.culture() or cfg.language
    lang = lang_code:lower():sub(1, 2) == "fr" and "fr" or "en"
    local record = store.load(path, ctx.world, ctx.player)
    local size, combat = adapter.party_size(ctx), adapter.combat_size(ctx)
    if size == 0 or not ctx.token or not ctx.pawn_id then return end
    if paused and paused.token == ctx.token and (not ctx.world or not ctx.player) then return end
    session = { token = ctx.token, pawn = ctx.pawn_id, world = ctx.world, player = ctx.player,
        saved = record and record.slots or {} }
    if paused and paused.token == ctx.token and paused.world == ctx.world and paused.player == ctx.player then
        session.paused = true
        return
    end
    paused = nil
    adapter.key_conflicts(cfg.tool_keys, log)
    if size < base or manager.layout_conflict(base, combat, size, record) then
        session.conflict = true
        notify("conflict")
        return
    end
    if not adapter.expand(ctx, base + #slots.list) then
        session = nil
        return
    end
    local state = adapter.snapshot(ctx, next(session.saved) ~= nil)
    if not state then session = nil return end
    unlocks(state)
    session.recovery = manager.recovery_needed(cfg, state, session.saved)
    if session.recovery then return notify("recovery") end
    if not record then return notify("mirror") end
    if state.arena and cfg.block_in_arena then return end
    local plan, issue = manager.restore(cfg, state, session.saved)
    if issue then
        session.recovery = true
        return notify("recovery")
    end
    if #plan > 0 then
        if not adapter.apply(ctx, plan, base, false) then return notify("failed") end
        local after = adapter.snapshot(ctx, false)
        if not after or not mirror(ctx, after.party) then return end
        notify("restored")
    elseif cfg.progression == "auto" and not state.pack and not state.towers then
        notify("no_progress")
    end
end

local function submit_palbox(...)
    mutate(adapter.get_context(), ...)
end

local function submit_tool(ui, action, choice)
    local ctx = adapter.get_context()
    if operation or blocked(ctx) or session.paused or not inventory.current(ui) or not adapter.inventory_input(ctx) then return end
    pending = nil
    tools.run(action, ctx, root, adapter, notify, log, function(ms, fn) delayed(ms, fn, ui) end, choice)
end

local function tick()
    local ctx = adapter.get_context()
    aim_ctx = nil
    input_pc = ctx and ctx.pc
    if not ctx then
        if session then cancel() session = nil end
        return
    end
    if not adapter.recover_menu(ctx, base, log) then
        if palbox.team_active() and current(ctx) and not session.paused and not session.conflict then
            inventory.close()
            palbox.poll(ctx, cfg, lang, nil, operation ~= nil)
        end
        return
    end
    if not current(ctx) then
        cancel()
        session = nil
        if adapter.in_transition(ctx) or adapter.menu_open(ctx) then return end
        initialize(ctx)
    end
    if not session or session.conflict or session.paused then return end
    local inactive = adapter.in_transition(ctx) or (cfg.block_in_arena and adapter.is_in_arena())
    if inactive then
        if not session.inactive then
            cancel()
            adapter.recall(ctx, base, false)
        end
        session.inactive = true
        return
    end
    if session.inactive ~= false or session.retry_tools then
        session.retry_tools = not tools.resume(root, ctx, adapter)
    end
    session.inactive = false
    if context_tools then aim_ctx = ctx end
    if window.is_open() or palbox.active() or adapter.menu_stashed(ctx) or not adapter.inventory_input(ctx) then
        inventory.close()
    else
        inventory.poll(ctx, root, lang, cfg.tool_keys, submit_tool, operation ~= nil, function() guarded(tick) end)
    end
    if inventory.active() then
        pending = nil
    elseif window.is_open() then
        window.poll()
    elseif palbox.active() then
        pending = nil
        palbox.poll(ctx, cfg, lang, submit_palbox, operation ~= nil)
    elseif not operation then
        unlocks(adapter.progression(ctx))
    end
end

local poll_generation = 0
local function start_polling()
    poll_generation = poll_generation + 1
    local generation = poll_generation
    local function poll()
        if generation ~= poll_generation then return end
        guarded(function()
            if operation or not inventory.idle() then tick() end
        end)
        later((window.is_open() or inventory.active()) and 150 or palbox.active() and 300 or 900, poll)
    end
    later(900, poll)
end

local function sample_prompt()
    local ctx = aim_ctx
    if not ctx or not session or session.paused or operation or grapple or window.is_open() or inventory.active() or palbox.active() then
        anchor, aim_skip = nil, 0
        tracker:reset()
        return prompt.hide()
    end
    -- Reproject every input sample independently of the slower world scan.
    if aim_skip == 0 then
        local hit = select_resource(ctx)
        aim_skip = hit and hit.role == "rod" and 4 or 8
        if anchor and (anchor.refresh or 0) == 0 then
            anchor.ready = not shortcut_block(ctx) and resource.can_draw(adapter.tool_snapshot(ctx), anchor.role)
            anchor.refresh = 2
        elseif anchor then
            anchor.refresh = anchor.refresh - 1
        end
    else
        aim_skip = aim_skip - 1
    end
    if anchor and anchor.ready then prompt.show(ctx.pc, anchor, lang, log) else prompt.hide() end
end

local function begin_grapple(press)
    if alt_pressed ~= press or not press.allowed or press.used or press.physical or grapple then return end
    local down, chord = adapter.left_alt(input_pc, cfg.tool_keys, true)
    if not down or chord then return end
    local ctx = adapter.get_context()
    if shortcut_block(ctx) or session.paused or session.conflict then
        press.used = true
        return
    end
    local state = hold.plan(adapter.tool_snapshot(ctx), adapter.movement(ctx))
    if not state then return end
    pending, press.used, state.press = nil, true, press
    if state.borrowed then
        tools.run("tool_grapple", ctx, root, adapter, notify, log, delayed, { draw_only = true, grapple = state })
        if not operation then return end
    end
    grapple = state
end

local function sample_grapple()
    local state = grapple
    if not state or operation then return end
    if state.cancelled and not state.aim then
        state.skip = (state.skip + 1) % 8
        if state.skip ~= 0 then return end
    end
    local released = state.press ~= alt_pressed or not state.press.allowed or state.override
    if state.aim then
        local left, active = adapter.grapple_activity(state.aim, input_pc)
        if hold.update(state, left, active, later) then return end
        if not adapter.same_grapple(state.aim, input_pc) then
            state.override, state.cancelled = nil, true
        end
        released = released or state.fired or state.cancelled
        if not released then
            state.skip = (state.skip + 1) % 8
            if state.skip ~= 0 then return end
        end
    end
    local ctx = adapter.get_context()
    local reason = shortcut_context_block(ctx)
    if reason or session.paused or session.conflict then
        adapter.end_grapple_aim(state.aim, log)
        state.aim, state.cancelled, state.skip, state.override = nil, true, 0, nil
        return
    end
    if not released and not state.cancelled and state.ready and adapter.movement(ctx).riding == false then
        if state.aim then return end
        local aim, issue = adapter.start_grapple_aim(ctx, state.id)
        if aim then
            state.aim, state.skip = aim, 0
            log("Grapple aim started: borrowed=%s module=%s", tostring(state.borrowed == true), tostring(aim.module ~= nil))
            return
        end
        log("Grapple aim unavailable: %s", tostring(issue))
    end
    adapter.end_grapple_aim(state.aim, log)
    grapple = nil
    if state.override and state.ready then
        if state.borrowed and state.override == "grapple" then return end
        handle("tool_" .. state.override)
        if operation then return end
    end
    if state.borrowed then
        tools.run("tool_return_grapple", ctx, root, adapter, notify, log, delayed, { grapple = state })
    end
end

-- UE4SS normally treats Alt as a modifier. Observe LeftAlt on the game thread
-- and wait for release so a held key or another shortcut cannot repeat a summon.
local function sample_alt(physical)
    local down, chord = adapter.left_alt(input_pc, cfg.tool_keys, alt_pressed ~= nil)
    if not down or chord == true then adapter.guard_orders(nil, log) end
    if down == nil then
        if input_pc and not alt_unavailable then
            log("Left Alt input unavailable on the current controller. Retrying.")
            alt_unavailable = true
        end
        alt_pressed = nil
        return
    end
    alt_unavailable = false
    -- Windows reports the top row by virtual key even on layouts where
    -- Unreal does not deliver One/Two/etc. Keep the same LeftAlt guard.
    if alt_pressed and alt_pressed.physical then
        physical, alt_pressed.physical = alt_pressed.physical, nil
    end
    if physical and chord ~= true and (down or alt_pressed) then chord = physical end
    if down and not alt_pressed then
        local ctx = adapter.get_context()
        local reason = shortcut_context_block(ctx)
        alt_pressed = { allowed = not reason and not operation and not grapple }
        if context_tools and alt_pressed.allowed and not chord then
            alt_pressed.target = select_resource(ctx)
            if alt_pressed.target then pending = nil end
        end
        if hold_ms and hold_ms > 0 and alt_pressed.allowed and not chord then
            local press = alt_pressed
            press.double, pending = pending ~= nil, nil
            later(hold_ms, function() begin_grapple(press) end)
        end
        -- Even a repeated chord during a transfer must not open the wheel.
        if not reason and chord ~= true then adapter.guard_orders(input_pc, log) end
        if reason and not chord then log("Left Alt ignored: %s", reason) end
    end
    local press = alt_pressed
    if not press then return end
    if chord then
        pending, press.used = nil, true
        if chord == true then press.allowed = false end
        if press.allowed and press.chord ~= chord then
            log("Tool shortcut: %s (%s)", chord, physical and "UE4SS" or "Unreal")
            if grapple and grapple.press == press then grapple.override = chord
            else handle("tool_" .. chord) end
        end
    end
    press.chord = chord
    if not down then
        alt_pressed = nil
        if press.allowed and not press.used and smart_alt then handle("smart", press) end
    end
end

local function bind_alt()
    local registered = {}
    for _, role in ipairs(require("SmartUtility.tool_slots").list) do
        local name = cfg.tool_keys[role.key]
        local key = type(name) == "string" and Key[name:upper()]
        if key and not registered[key] then
            local ok, err = pcall(RegisterKeyBind, key, { ModifierKey.ALT }, function()
                -- A release sample can run before the queued game-thread callback.
                -- Give that sample the same event, consumed exactly once.
                local press, ticket = alt_pressed, epoch
                if press then press.physical = role.key end
                ExecuteInGameThread(function()
                    if epoch ~= ticket or (press and press ~= alt_pressed) then return end
                    guarded(function()
                        if not press then sample_alt(role.key)
                        elseif press.physical then sample_alt() end
                    end)
                end)
            end)
            if ok then registered[key] = true
            else log("Cannot bind Alt+%s: %s", name, tostring(err)) end
        end
    end
    local function sample()
        guarded(function()
            inventory.sample(input_pc)
            palbox.sample()
            sample_alt()
            sample_grapple()
            if context_tools then sample_prompt() end
            if not grapple and not operation and not inventory.active() and tools.selection_changed(input_pc, adapter) then
                local ctx = adapter.get_context()
                if not shortcut_block(ctx) and not session.paused and not session.conflict then
                    tools.run("tool_auto_stow", ctx, root, adapter, notify, log, delayed)
                end
            end
        end)
    end
    if type(LoopInGameThreadWithDelay) == "function" then
        LoopInGameThreadWithDelay(16, sample)
    else
        local function repeat_sample()
            sample()
            later(16, repeat_sample)
        end
        later(16, repeat_sample)
    end
end

local function bind(action, spec)
    if spec == false then return end
    if action == "smart" and smart_alt then return end
    local key = Key[spec[1]]
    if not key then return log("Invalid key for %s", action) end
    local mods = {}
    for i = 2, #spec do
        if not ModifierKey[spec[i]] then return log("Invalid modifier for %s", action) end
        mods[#mods + 1] = ModifierKey[spec[i]]
    end
    local callback = function()
        ExecuteInGameThread(function() guarded(function() handle(action) end) end)
    end
    if #mods > 0 then RegisterKeyBind(key, mods, callback) else RegisterKeyBind(key, callback) end
end

local debug_log = cfg.debug and log or nil
adapter.install_startup_otomo_size_hook(cfg, debug_log)
adapter.install_party_menu_guard(cfg, debug_log, log, later, function(status, ctx)
    if not current(ctx) or session.paused or session.conflict then return end
    palbox.open_team(status)
    tick()
end, palbox.close_team)
adapter.install_combat_cycle_guard(cfg, debug_log)
palbox.install(function() later(75, tick) end)
for action, spec in pairs(cfg.hotkeys) do bind(action, spec) end
bind_alt()
if Key.ESCAPE then
    -- Clear only the Lua gesture. The menu may consume Escape before the controller sees it.
    local ok, err = pcall(RegisterKeyBind, Key.ESCAPE, function()
        inventory.cancel_drag()
        palbox.cancel_drag()
    end)
    if not ok then log("Inventory Escape binding unavailable: %s", tostring(err)) end
end
if Key.RIGHT_MOUSE_BUTTON then
    local ok, err = pcall(RegisterKeyBind, Key.RIGHT_MOUSE_BUTTON, function()
        palbox.cancel_drag()
        local page = inventory.active_page()
        if page then ExecuteInGameThread(function() guarded(function() inventory.right_click(page, "UE4SS") end) end) end
    end)
    if not ok then log("Inventory right click unavailable: %s", tostring(err)) end
end
bind("tool_report", { "F6" })
bind("tool_prepare", { "F6", "CONTROL" })
bind("tool_remove", { "F5", "CONTROL" })
pcall(function()
    RegisterHook("/Script/Engine.PlayerController:ClientRestart", function()
        ExecuteInGameThread(function()
            cancel()
            session, input_pc = nil, nil
            start_polling()
            hud.register_hook()
        end)
    end)
end)
start_polling()
log("Loaded %d utility slots.", #slots.list)
