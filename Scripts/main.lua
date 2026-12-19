local root = debug.getinfo(1, "S").source:gsub("^@", ""):match("^(.*)[/\\]Scripts[/\\][^/\\]+$") or "."
package.path = root .. "/../SLib/Scripts/?.lua;" .. package.path
local ok_lib, version = pcall(require, "SLib.version")
if not ok_lib or version.major ~= 1 or (version.minor or 0) < 11 then
    print("[SmartUtilities] SLib 1.11 or later (1.x) required. Install SLib alongside this mod.\n")
    return
end

local shortcuts = require("SLib.shortcuts")
local sessions = require("SLib.session")
local slots = require("SmartUtilities.slot_definitions")
local manager = require("SmartUtilities.slot_manager")
local policy = require("SmartUtilities.unlock_policy")
local store = require("SmartUtilities.state_store")
local adapter = require("SmartUtilities.ue4ss_adapter")
local hud = require("SLib.hud_toast")
local menu = require("SmartUtilities.darn_menu")
local palbox = require("SmartUtilities.palbox_ui")
local i18n = require("SmartUtilities.i18n")
local t = i18n.t
local tools = require("SmartUtilities.tools")
local hold = require("SmartUtilities.grapple_hold")
local inventory = require("SmartUtilities.inventory_ui")
local resource = require("SmartUtilities.resource_target")
local tracker = require("SmartUtilities.resource_tracker").new()
local prompt = require("SmartUtilities.resource_prompt")
local deployed_hud = require("SmartUtilities.deployed_hud")
local smart_spheres = require("SmartUtilities.smart_spheres")

local path = root .. "/state_store.json"
local logging = require("SmartUtilities.log")
local log, trace = logging.write, logging.debug

local loaded, config = pcall(require, "config")
if not loaded or type(config) ~= "table" then
    return log("Smart Utilities disabled. Check Scripts/config.lua: %s", tostring(config))
end
local base = config.base_party_size
if base == nil then base = 5 end
if math.type(base) ~= "integer" or base < 1 or base > 255 - #slots.list then
    return log("Smart Utilities disabled. Invalid base_party_size: %s", tostring(base))
end
local cfg, poll_config, config_issue, refresh_menu = menu.open(root, config, log, adapter.culture)
logging.verbose = cfg.debug
local lang = cfg.language == "fr" and "fr" or "en"
local session, operation, pending, paused, confirmation
local epoch = 0
local input_pc, master_press, master_unavailable
local grapple
-- Leave the first sample to the native sphere gauge binding.
local aim_ctx, anchor, aim_skip = nil, nil, 1
local scan = {}
local sphere_ctx, mount_ctx
local context_tools = cfg.gestures and cfg.context_tools
local sync_orders, leave_orders = adapter.utility_orders(cfg, log)
local update_combat, combat_error = require("SmartUtilities.combat").open(root, cfg)
if combat_error then log("Native combat filters unavailable: %s", combat_error)
else log("Native combat filters ready") end
local sync_mount_hud = update_combat and require("SmartUtilities.mount_hud").install(cfg, log)

local function recall(ctx, ...)
    adapter.recall(ctx, base, ...)
    sync_orders(ctx)
end

local function refresh_bindings()
    lang = refresh_menu(adapter.native_bindings(cfg.linked, log, cfg.master))
    smart_spheres.refresh_bindings()
end

local function notify(key, ...)
    local text = i18n.message(lang, cfg.hints, key, ...)
    log("%s", text)
    if cfg.debug or key == "confirm_shrink" then
        hud.show("[SmartUtilities] " .. text, cfg.toast_duration_frames)
    end
end

local inventory_api = require("SLib.inventory")
local function set_operation(ticket)
    if operation and operation.inventory and (not ticket or ticket.inventory ~= operation.inventory) then
        operation.inventory:finish()
    end
    operation = ticket
    inventory_api.set_busy(ticket ~= nil and not ticket.inventory)
end
set_operation(nil)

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

local function cancel(possession_change, ctx)
    if grapple then adapter.end_grapple_aim(grapple.aim, log) end
    grapple = nil
    epoch, pending = epoch + 1, nil
    if not (possession_change and operation and operation.dismount
        and operation.scope:matches(ctx, operation.pawn)) then set_operation(nil) end
    aim_ctx, anchor, aim_skip = nil, nil, 1
    scan = {}
    sphere_ctx, mount_ctx = nil, nil
    adapter.clear_resource_cache()
    tracker:reset()
    prompt.reset()
    if not possession_change then deployed_hud.reset() end
    smart_spheres.reset()
    tools.stop_watching()
    adapter.guard_orders(nil, log)
    master_press = nil
    confirmation = nil
    palbox.close()
    inventory.close()
end

local function same_owner(ctx)
    return session and session:same_owner(ctx)
end

local function current(ctx)
    return session and session:matches(ctx)
end

local function blocked(ctx)
    if not current(ctx) then return "session not ready" end
    if adapter.menu_stashed(ctx) then return "party slots hidden" end
    if not session.paused and not session.conflict and not adapter.layout_matches(ctx, base) then
        return "party layout changed"
    end
    if adapter.in_transition(ctx) then return "player in transition" end
    if cfg.block_in_arena and adapter.is_in_arena() then return "arena" end
end

local function shortcut_context_block(ctx)
    local reason = blocked(ctx)
    if reason then return reason end
    if palbox.active() then return "Palbox" end
    if inventory.active() then return "inventory" end
    if shortcuts.blocked(ctx, adapter.menu_open) then return "game menu or chat" end
end

local function shortcut_block(ctx)
    if operation or inventory_api.busy(ctx) then return "action pending" end
    return shortcut_context_block(ctx)
end

local function delayed(ms, fn, origin)
    local ticket = { inventory = origin and inventory.current(origin) and origin.session or nil }
    local function resume()
        local ctx = adapter.get_context()
        if blocked(ctx) then return notify("invalid") end
        if origin then
            if not palbox.current(origin) and not (inventory.current(origin) and inventory.live(origin)) then return end
        elseif palbox.active() or adapter.menu_open(ctx) then
            return notify("invalid")
        end
        fn(ctx)
    end
    later(ms, function()
        if operation ~= ticket then return end
        local ok, err = pcall(resume)
        -- A chained readback already owns the next ticket.
        if operation == ticket then set_operation(nil) end
        if not ok then error(err, 0) end
    end)
    set_operation(ticket)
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

local function can_retry_evacuation(ctx, action)
    return action == "shrink" and adapter.layout_matches(ctx, base)
end

local function mutate(ctx, action, key, chosen, previous, origin)
    if operation or blocked(ctx) or (session.paused and not can_retry_evacuation(ctx, action)) then return end
    if origin and (not palbox.current(origin) or ctx.box_id ~= origin.ctx.box_id) then return end
    local shrink = action == "shrink"
    if shrink and inventory_api.resize_blocked(ctx) then return notify("inventory_locked") end
    local state = adapter.snapshot(ctx, action ~= "reorder")
    if not state then return notify("invalid") end
    if manager.ambiguous_party(state) then return notify("duplicate") end
    local scope = sessions.capture(ctx, "holder_id", "box_id")
    local motion = adapter.movement(ctx)
    if not scope or motion.spawned == nil or motion.riding == nil then return notify("failed") end
    local steps, loadout = {}, nil
    if shrink then
        local plan, missing = manager.build_evacuation_plan(state.party, state.occupied, state.capacity, base)
        if missing > 0 then return notify("full", missing) end
        for _, move in ipairs(plan) do
            steps[#steps + 1] = { party = move.from_otomo_slot, box = move.to_palbox_slot, outgoing = move.stable_id }
        end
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

    local other = steps[1] and steps[1].other_party
    local recall_combat = other and other < base and motion.spawned == other
    local function finish(fresh)
        if not scope:matches(fresh) then return notify("failed") end
        if shrink and inventory_api.resize_blocked(fresh) then return notify("inventory_locked") end
        if shrink and not tools.ready_for_shrink(root, fresh, adapter, loadout) then return notify("tool_layout") end
        local movement = adapter.movement(fresh)
        if movement.spawned == nil or movement.spawned >= base or movement.riding == nil
            or movement.spawned == other or ((shrink or recall_combat) and movement.riding) then
            return notify("failed")
        end
        sync_orders(fresh)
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
            session.recovery = manager.recovery_needed(cfg, after, session.saved, log)
            notify("updated")
        end
    end
    if shrink then
        local function after_tools(fresh, previous_loadout)
            session.tools_removed = true
            loadout = { address = previous_loadout.address, id = previous_loadout.id }
            if not scope:matches(fresh) or not tools.ready_for_shrink(root, fresh, adapter, loadout) then
                return notify("failed")
            end
            local latest = adapter.snapshot(fresh, true)
            if not latest or manager.ambiguous_party(latest) then return notify("failed") end
            local plan, missing = manager.build_evacuation_plan(latest.party, latest.occupied, latest.capacity, base)
            if missing > 0 then return notify("full", missing) end
            if #plan ~= #steps then return notify("failed") end
            for i, move in ipairs(plan) do
                if steps[i].party ~= move.from_otomo_slot or steps[i].outgoing ~= move.stable_id then
                    return notify("failed")
                end
                steps[i].box = move.to_palbox_slot
            end
            local now = adapter.movement(fresh)
            if now.spawned == nil or now.riding == nil then return notify("failed") end
            if #steps > 0 and not session.paused then mirror(fresh, latest.party) end
            recall(fresh, true, now.spawned)
            delayed(400, finish)
        end
        local function check_transfer(ms, fn)
            delayed(ms, function(fresh)
                if not scope:matches(fresh) then return notify("failed") end
                fn(fresh)
            end)
        end
        tools.run("tool_evacuate", ctx, root, adapter, notify, log, check_transfer, { done = after_tools })
    elseif steps[1].outgoing or steps[1].other_party or motion.spawned >= base then
        recall(ctx, false, motion.spawned, recall_combat)
        delayed(400, finish, origin)
    else
        finish(ctx)
    end
end

local play_mount_recall, clear_mount_recall = adapter.mount_recall(base, later, log)

local function same_mounts(ctx, switch)
    local source = adapter.mount_candidate(ctx, switch.from, base)
    local target = adapter.mount_candidate(ctx, switch.to, base)
    return source and source.stable_id == switch.source and target and target.stable_id == switch.target
        and not target.dead
end

local function watch_mount(ticket, attempts, step)
    later(50, function()
        if operation ~= ticket then return end
        set_operation(nil)
        local fresh = adapter.get_context()
        if not ticket.scope:matches(fresh, ticket.pawn) or adapter.in_transition(fresh)
            or shortcuts.blocked(fresh, adapter.menu_open) or palbox.active() or inventory.active()
            or adapter.menu_stashed(fresh) or not adapter.layout_matches(fresh, base)
            or (cfg.block_in_arena and adapter.is_in_arena()) then return end
        if ticket.switch and not same_mounts(fresh, ticket.switch) then return end
        if step(fresh, attempts) ~= "wait" then return end
        if attempts <= 1 then return notify("failed") end
        watch_mount(ticket, attempts - 1, step)
    end)
    set_operation(ticket)
end

local function mount_target(ctx, key, expected)
    local state = adapter.snapshot(ctx, false)
    if not state then return notify("invalid") end
    local pal = manager.find(state.party, slots.index(key, base))
    local reason = manager.validate(key, pal, cfg, state, true)
    if reason then return notify(reason) end
    if expected and pal.stable_id ~= expected then return notify("failed") end
    return pal.stable_id, state
end

local function summon_mount(ctx, index, id, ticket)
    sync_orders(ctx, true)
    local summoned = adapter.summon(ctx, index, base)
    sync_orders(ctx, summoned)
    if not summoned then return notify("summon_failed") end
    if not ticket then
        if cfg.auto_mount then delayed(350, function(fresh) adapter.try_ride(fresh, index, id) end) end
        return
    end
    watch_mount(ticket, 30, function(fresh)
        local now = adapter.movement(fresh)
        if now.riding ~= false then return end
        if now.spawned == -1 then return "wait" end
        if now.spawned ~= index then return end
        local deployed = adapter.deployed_mount(fresh, base)
        if not deployed then return "wait" end
        if deployed.stable_id == id and cfg.auto_mount then return adapter.try_ride(fresh, index, id) end
    end)
end

local function wait_for_return(ticket, index)
    local switch = ticket.switch
    watch_mount(ticket, 60, function(fresh)
        local now = adapter.movement(fresh)
        if now.riding ~= false or (now.spawned ~= index and now.spawned ~= -1) then return end
        -- The end-of-action hook and the empty deployed slot can arrive in either order.
        if not ticket.returned or now.spawned ~= -1 then return "wait" end
        local id = mount_target(fresh, switch.to, switch.target)
        if id then summon_mount(fresh, slots.index(switch.to, base), id, ticket) end
    end)
end

local function recall_mount(ctx, movement, switch)
    local index = movement.spawned
    local function fallback(fresh)
        if switch then return notify("failed") end
        recall(fresh, true)
    end
    if not play_mount_recall or not slots.mount_at(index, base) then return fallback(ctx) end
    local function play(fresh)
        local started, gesture = play_mount_recall(fresh, index)
        if started and switch then
            if not gesture then notify("failed") return true end
            -- ClientRestart can arrive after the player pawn is already back in control.
            gesture.dismount, gesture.switch = movement.riding, switch
            wait_for_return(gesture, index)
        end
        return started
    end
    if not movement.riding then
        if not play(ctx) then fallback(ctx) end
        return
    end

    -- Dismount can transfer possession from the Pal to the original player pawn.
    local ticket = adapter.dismount_for_recall(ctx, index)
    if not ticket then return fallback(ctx) end
    ticket.switch = switch
    watch_mount(ticket, 30, function(fresh, attempts)
        local ready = adapter.recall_ready(fresh, ticket)
        if ready == nil or (ready and play(fresh)) then return end
        if ready and attempts == 1 then return fallback(fresh) end
        return "wait"
    end)
end

local function mount(ctx, key, switching, expected)
    local movement = adapter.movement(ctx)
    if movement.spawned == nil or movement.riding == nil then return notify("failed") end
    local index = key ~= "recall" and slots.index(key, base)
    if key == "recall" or (not switching and movement.spawned == index) then
        if expected and not adapter.same_deployed_pal(ctx, index, expected) then return end
        return recall_mount(ctx, movement)
    end
    local id, state = mount_target(ctx, key, expected)
    if not id then return end
    if movement.riding or movement.spawned >= base then
        if switching then return notify("failed") end
        local role = slots.mount_at(movement.spawned, base)
        if role then
            local source = manager.find(state.party, movement.spawned)
            if not source then return notify("failed") end
            return recall_mount(ctx, movement, {
                from = role.key, source = source.stable_id, to = key, target = id,
            })
        end
        recall(ctx, true)
        delayed(400, function(fresh) mount(fresh, key, true, id) end)
        return
    end
    summon_mount(ctx, index, id)
end

local function smart(ctx, double)
    local movement = adapter.movement(ctx)
    local repeat_tap = double or pending ~= nil
    pending = nil
    if movement.spawned == nil or movement.riding == nil then return notify("failed") end
    local key = manager.smart(movement, repeat_tap, base)
    if key == "recall" then return recall_mount(ctx, movement) end
    if repeat_tap then return mount(ctx, key) end
    local state = adapter.snapshot(ctx, false)
    if not state then return notify("invalid") end
    local pal = manager.find(state.party, slots.index(key, base))
    -- Even an empty or knocked-out slot must leave the second tap available for flight.
    local ticket = { id = pal and pal.stable_id, spawned = movement.spawned }
    pending = ticket
    shortcuts.defer_tap(ticket, cfg.double_tap_ms, later, function(expected)
        if pending ~= expected then return false end
        pending = nil
        return true
    end, function()
        local fresh = adapter.get_context()
        local reason = shortcut_block(fresh)
        if reason then return trace("Smart Mount cancelled: %s", reason) end
        if adapter.movement(fresh).spawned ~= ticket.spawned then return end
        if not ticket.id then return notify("empty") end
        mount(fresh, key, false, ticket.id)
    end)
end

local function select_resource(ctx, report, pressed, aim, background)
    local hit = adapter.resource_target(ctx, report, pressed, aim, tracker, background)
    if background and background.discover ~= nil then return end
    if not resource.same(anchor, hit) then
        anchor = hit and { id = hit.id, key = hit.key, role = hit.role }
    end
    if hit then anchor.point, anchor.distance = hit.point, hit.distance end
    return hit
end

local function context_target(ctx, pressed)
    local target = select_resource(ctx, nil, pressed)
    if not target then return end
    local _, reason = tools.can_draw(adapter.tool_snapshot(ctx), target.role)
    if reason == "aim_held" then return end
    return target
end

local function handle(action, press)
    if action ~= "shrink" then confirmation = nil end
    local ctx = adapter.get_context()
    local reason = shortcut_block(ctx)
    if reason then confirmation = nil return trace("Shortcut %s ignored: %s", action, reason) end
    if session.paused and not can_retry_evacuation(ctx, action) then return notify("paused") end
    if session.conflict then return notify("conflict") end
    if action == "smart" and press and context_tools then
        local target = context_target(ctx, press.target)
        if press.target and not resource.same(press.target, target) then return end
        if target then
            pending = nil
            if target.actionable == false then return end
            return tools.run("tool_" .. target.role, ctx, root, adapter, notify, log, delayed,
                { draw_only = true, capability = target.role })
        end
    end
    if action == "smart" then return smart(ctx, press and press.double) end
    pending = nil
    if action:match("^tool_") then
        local report
        if action == "tool_report" then
            adapter.report_combat(ctx, base, log)
            smart_spheres.report(ctx, cfg)
            report = { lang = lang, aim = {}, caption = cfg.caption }
            if context_tools then
                report.target = select_resource(ctx, log, nil, report.aim)
            else
                report.aim.reason = "aim_disabled"
            end
            refresh_bindings()
        end
        tools.run(action, ctx, root, adapter, notify, log, delayed, report)
    elseif action == "shrink" then
        if inventory_api.resize_blocked(ctx) then return notify("inventory_locked") end
        if not confirmation or confirmation.box ~= ctx.box_id then
            confirmation = { box = ctx.box_id }
            return notify("confirm_shrink", cfg.hints.shrink)
        end
        if not confirmation.ready then return end
        confirmation = nil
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
    refresh_bindings()
    local record = store.load(path, ctx.world, ctx.player)
    local size, combat = adapter.party_size(ctx), adapter.combat_size(ctx)
    if size == 0 or not ctx.token or not ctx.pawn_id or not combat or combat <= 0 then return end
    if not ctx.controller_id or not ctx.holder_id then return end
    session = sessions.capture(ctx, "holder_id")
    if not session then return end
    session.saved = record and record.slots or {}
    if (record and record.evacuated)
        or (paused and paused.token == ctx.token and paused.world == ctx.world and paused.player == ctx.player) then
        session.paused = true
        if not adapter.keep_evacuated(ctx, base) then notify("recovery") end
        return
    end
    paused = nil
    if combat_error and (cfg.block_utility_mount_attacks or cfg.exclude_utility_bonuses
        or cfg.force_utility_peaceful_order or cfg.block_utility_work) then
        notify("combat_unavailable")
        combat_error = nil
    end
    if config_issue then notify("settings_error", config_issue) end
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
    session.recovery = manager.recovery_needed(cfg, state, session.saved, log)
    if session.recovery then return notify("recovery") end
    if not record then return notify("mirror") end
    if state.arena and cfg.block_in_arena then return end
    local plan, issue = manager.restore(cfg, state, session.saved)
    if issue then
        log("Recovery: restore failed (%s)", issue)
        session.recovery = true
        return notify("recovery")
    end
    if #plan > 0 then
        if not adapter.apply(ctx, plan, base, false) then return notify("failed") end
        local after = adapter.snapshot(ctx, false)
        if not after or not mirror(ctx, after.party) then return end
        notify("restored")
    elseif cfg.progression == "milestones" and not state.towers then
        notify("no_progress")
    end
end

local function submit_palbox(...)
    mutate(adapter.get_context(), ...)
end

local function submit_tool(ui, action, choice)
    local ctx = adapter.get_context()
    if operation or blocked(ctx) or session.paused or not inventory.current(ui) or not adapter.inventory_input(ctx) then return end
    if not ui.session:begin() then return end
    pending = nil
    local ok, err = pcall(tools.run, action, ctx, root, adapter, notify, log,
        function(ms, fn) delayed(ms, fn, ui) end, choice)
    if not operation or operation.inventory ~= ui.session then ui.session:finish() end
    if not ok then error(err, 0) end
end

local tick
local function refresh_inventory()
    guarded(tick)
end

local function show_inventory(ctx, page)
    return inventory.poll(ctx, root, lang, cfg.hints, submit_tool, operation ~= nil, refresh_inventory, page)
end

tick = function()
    local ctx = adapter.get_context()
    if sync_mount_hud then sync_mount_hud(ctx) end
    aim_ctx, sphere_ctx, mount_ctx = nil, nil, nil
    input_pc = ctx and ctx.pc
    if not ctx then
        if session then cancel() session = nil end
        return
    end
    if not adapter.recover_tools(ctx, log) then return end
    if not adapter.recover_menu(ctx, base, log) then
        if palbox.team_active() and current(ctx) and not session.paused and not session.conflict then
            inventory.close()
            palbox.poll(ctx, cfg, lang, nil, operation ~= nil)
        end
        return
    end
    if not current(ctx) then
        cancel(true, ctx)
        session = nil
        if adapter.in_transition(ctx) or adapter.menu_open(ctx) then return end
        initialize(ctx)
    end
    if not session or session.conflict or session.paused then return end
    session.box_id = ctx.box_id
    if not adapter.layout_matches(ctx, base) then
        leave_orders()
        cancel()
        session.conflict = true
        return notify("conflict")
    end
    local inactive = adapter.in_transition(ctx) or (cfg.block_in_arena and adapter.is_in_arena())
    if inactive then
        if not session.inactive then
            cancel()
            recall(ctx, false)
        end
        session.inactive = true
        return
    end
    if session.inactive ~= false or session.retry_tools then
        local expand = cfg.enable_tool_slots and not session.tools_removed
        session.retry_tools = operation ~= nil or adapter.menu_open(ctx)
            or not tools.resume(root, ctx, adapter, expand, notify)
    end
    session.inactive = false
    sync_orders(ctx)
    if session.check_recovery then
        local state = adapter.snapshot(ctx, false)
        if state then
            session.recovery = manager.recovery_needed(cfg, state, session.saved, log)
            session.check_recovery = nil
            if session.recovery then notify("recovery") end
        end
    end
    if context_tools then aim_ctx = ctx end
    if cfg.smart_spheres then sphere_ctx = ctx end
    mount_ctx = ctx
    local other_menu = palbox.active() or adapter.menu_stashed(ctx)
    local menu_open = other_menu or adapter.inventory_input(ctx)
    if session.menu_open and not menu_open then refresh_bindings() end
    session.menu_open = menu_open
    if other_menu or not menu_open then
        inventory.close()
    else
        show_inventory(ctx)
    end
    if inventory.active() then
        pending = nil
    elseif palbox.active() then
        pending = nil
        palbox.poll(ctx, cfg, lang, submit_palbox, operation ~= nil, session.recovery)
    elseif not operation then
        unlocks(adapter.progression(ctx, cfg.progression))
    end
end

local function defer_view(fn, after_setup)
    require("SLib.inventory_view").defer(function() guarded(fn) end, after_setup)
end

local function menu_session()
    if session and not session.conflict and not session.paused and not session.inactive then
        return epoch .. "/" .. tostring(session.box_id)
    end
end

local function mount_inventory(page, after_setup)
    if palbox.active() then return end
    local ctx = adapter.get_context()
    if blocked(ctx) or ctx.box_id ~= session.box_id then return end
    if not after_setup and not adapter.inventory_input(ctx) then return "pending" end
    local result = show_inventory(ctx, page)
    if inventory.active() then session.menu_open, pending = true, nil end
    return result
end

local function wake_palbox(box)
    local generation = menu_session()
    if not generation then return end
    inventory.cancel_mount()
    local function mount(retry)
        if generation ~= menu_session() or not palbox.opening(box) then return end
        local ctx = adapter.get_context()
        if blocked(ctx) or ctx.box_id ~= session.box_id then return end
        inventory.close()
        palbox.poll(ctx, cfg, lang, submit_palbox, operation ~= nil, session.recovery)
        if not retry and palbox.opening(box) then later(75, function() mount(true) end) end
        if palbox.active() then session.menu_open, pending = true, nil end
    end
    defer_view(mount, not EngineTickAvailable)
end

local poll_generation, samples_since_poll = 0, 0
local function start_polling(immediate)
    poll_generation = poll_generation + 1
    samples_since_poll = 0
    local generation = poll_generation
    local function poll()
        if generation ~= poll_generation then return end
        samples_since_poll = 0
        guarded(function()
            if not operation and not master_press and not grapple then
                local changed, issue, locale = poll_config()
                if issue then notify("settings_error", issue) end
                if changed then
                    palbox.invalidate()
                    if update_combat then update_combat() end
                    config_issue = nil
                    lang, context_tools = locale, cfg.gestures and cfg.context_tools
                    if session then session.check_recovery = true end
                    pending, anchor, aim_ctx, aim_skip = nil, nil, nil, 1
                    scan = {}
                    sphere_ctx = nil
                    tracker:reset()
                    prompt.reset()
                    smart_spheres.reset()
                end
            end
            if operation or not inventory.idle() then tick() end
        end)
        later(inventory.active() and 150 or palbox.active() and 300 or 900, poll)
    end
    if immediate then poll() else later(900, poll) end
end

local function sample_prompt()
    local ctx = aim_ctx
    if not ctx or not session or session.paused or operation or grapple or inventory.active() or palbox.active() then
        anchor, aim_skip = nil, 1
        scan.pose, scan.discover, scan.idle = nil, nil, nil
        tracker:reset()
        return prompt.hide()
    end
    -- Reproject every input sample independently of the slower world scan.
    local busy = false
    if scan.discover ~= nil then
        local fresh = adapter.get_context()
        if not shortcut_block(fresh) and fresh.box_id == ctx.box_id then
            adapter.refresh_fishing(fresh, scan.discover)
        end
        scan.discover, busy = nil, true
    elseif aim_skip == 0 then
        if adapter.cursor_menu_open(ctx) then
            anchor, aim_skip = nil, 8
            tracker:reset()
            return prompt.hide()
        end
        select_resource(ctx, nil, nil, nil, scan)
        busy = true
        if scan.discover == nil then
            aim_skip = scan.idle and 12 or 8
            if anchor then anchor.refresh = (anchor.refresh or 1) - 1 end
        end
    else
        aim_skip = aim_skip - 1
        if anchor and anchor.refresh == 0 then
            local fresh = adapter.get_context()
            local state = not shortcut_block(fresh) and fresh.box_id == ctx.box_id and adapter.tool_snapshot(fresh)
            local ready, _, resolved = tools.can_draw(state, anchor.role)
            anchor.ready = ready
            anchor.draw_kind = resolved and resolved.kind
            anchor.refresh, busy = 3, true
        end
    end
    if anchor and anchor.ready then prompt.show(ctx.pc, anchor, lang, log, cfg.caption) else prompt.hide() end
    return busy
end

local function begin_grapple(press)
    if master_press ~= press or not press.allowed or press.used or press.physical or grapple then return end
    local down, chord = adapter.master_input(input_pc, cfg.master, cfg.linked, true)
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
    return true
end

local function sample_grapple()
    local state = grapple
    if not state or operation then return end
    if state.cancelled and not state.aim then
        state.skip = (state.skip + 1) % 8
        if state.skip ~= 0 then return end
    end
    local released = state.press ~= master_press or not state.press.allowed or state.override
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
            trace("Grapple aim started: borrowed=%s module=%s", tostring(state.borrowed == true), tostring(aim.module ~= nil))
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

-- Observe the master key on the game thread
-- and wait for release so a held key or another shortcut cannot repeat a summon.
local function sample_master(physical)
    local down, chord = adapter.master_input(input_pc, cfg.master, cfg.linked, master_press ~= nil)
    if not down or chord == true then adapter.guard_orders(nil, log) end
    if down == nil then
        if input_pc and not master_unavailable then
            log("Master key input unavailable on the current controller. Retrying.")
            master_unavailable = true
        end
        master_press = nil
        return
    end
    master_unavailable = false
    -- Windows reports the top row by virtual key even on layouts where
    -- Unreal does not deliver One/Two/etc. Keep the same master-key guard.
    if master_press and master_press.physical then
        physical, master_press.physical = master_press.physical, nil
    end
    if physical and chord ~= true and (down or master_press) then chord = physical end
    if down and not master_press then
        local ctx = adapter.get_context()
        local reason = shortcut_context_block(ctx)
        master_press = { allowed = not reason and not session.paused and not session.conflict
            and not operation and not grapple }
        if context_tools and master_press.allowed and not chord then
            master_press.target = context_target(ctx)
            if master_press.target then pending = nil end
        end
        if cfg.gestures and master_press.allowed and not chord then
            shortcuts.arm(master_press, pending, cfg.grapple_hold_ms, later, begin_grapple)
            pending = nil
        end
        -- Even a repeated chord during a transfer must not open the wheel.
        if not reason and chord ~= true then adapter.guard_orders(input_pc, log) end
        if reason and not chord then trace("Master key ignored: %s", reason) end
    end
    local press = master_press
    if not press then return end
    if chord then
        pending, press.used = nil, true
        if chord == true then press.allowed = false end
        if press.allowed and press.chord ~= chord then
            trace("Master shortcut: %s (%s)", chord, physical and "UE4SS" or "Unreal")
            if slots.by_key[chord] then
                if not grapple then handle(chord) end
            elseif grapple and grapple.press == press then grapple.override = chord
            else handle("tool_" .. chord) end
        end
    end
    press.chord = chord
    if not down then
        master_press = nil
        if shortcuts.release(press) and cfg.gestures then handle("smart", press) end
    end
end

local function bind_master()
    local registered = {}
    for action, name in pairs(cfg.linked) do
        local key = Key[cfg.physical[action]]
        if key and not registered[key] then
            local function on_key()
                -- A release sample can run before the queued game-thread callback.
                -- Give that sample the same event, consumed exactly once.
                local press, ticket = master_press, epoch
                if press then press.physical = action end
                ExecuteInGameThread(function()
                    if epoch ~= ticket or (press and press ~= master_press) then return end
                    guarded(function()
                        if not press then sample_master(action)
                        elseif press.physical then sample_master() end
                    end)
                end)
            end
            local ok, err = shortcuts.bind({ cfg.physical[action], cfg.modifier }, on_key)
            if ok then registered[key] = true
            else log("Cannot bind %s+%s: %s", cfg.caption, name, tostring(err)) end
        end
    end
    local function sample_spheres(visibility_only, defer_search)
        local available = session and not session.paused and not session.conflict
            and not operation and not grapple and not inventory.active() and not palbox.active()
        smart_spheres.sample(available and sphere_ctx, cfg, lang, shortcut_block, visibility_only, defer_search)
    end
    adapter.on_sphere_gauges_updated(function()
        guarded(function() sample_spheres(true) end)
    end)
    local function sample()
        guarded(function()
            -- A world transition can discard a delayed callback while the game-thread loop survives.
            samples_since_poll = samples_since_poll + 1
            if samples_since_poll >= 180 then
                log("Session poll missing for 180 samples. Restarting polling.")
                start_polling(true)
            end
            if confirmation then
                local ctx = adapter.get_context()
                local ticket = confirmation
                if shortcut_block(ctx) or ctx.box_id ~= ticket.box then
                    confirmation = nil
                elseif not ticket.ready and adapter.held(ctx.pc, cfg.confirm_key) == false then
                    ticket.ready = true
                    later(5000, function() if confirmation == ticket then confirmation = nil end end)
                end
            end
            inventory.sample(input_pc)
            palbox.sample()
            sample_master()
            sample_grapple()
            local scanning = context_tools and sample_prompt()
            sample_spheres(false, scanning)
            if not grapple and not operation and not inventory.active() and tools.selection_changed(input_pc, adapter) then
                local ctx = adapter.get_context()
                if not shortcut_block(ctx) and not session.paused and not session.conflict then
                    tools.run("tool_auto_stow", ctx, root, adapter, notify, log, delayed)
                end
            end
            deployed_hud.sample(mount_ctx, cfg)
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
    local callback = function()
        local ticket = epoch
        if master_press then master_press.used = true end
        ExecuteInGameThread(function()
            if ticket ~= epoch then return end
            guarded(function()
                if not master_press and adapter.held(input_pc, cfg.master) then sample_master() end
                if master_press then master_press.used = true end
                handle(action)
            end)
        end)
    end
    local ok, err = shortcuts.bind(spec, callback)
    if not ok then log("Cannot bind %s: %s", action, tostring(err)) end
end

local debug_log = cfg.debug and log or nil
if not adapter.install_startup_otomo_size_hook(cfg, debug_log) then
    log("Party size unavailable at startup. Do not load a save with extended slots.")
end
local menu_ok = adapter.install_party_menu_guard(cfg, debug_log, log, later, function(status, ctx)
    if not current(ctx) or session.paused or session.conflict then return end
    palbox.open_team(status)
    tick()
end, palbox.close_team, function()
    session, input_pc = nil, nil
    cancel()
    if clear_mount_recall then clear_mount_recall() end
    if sync_mount_hud then sync_mount_hud(nil) end
    leave_orders()
end)
if not menu_ok then log("Party menu hooks unavailable. Avoid opening the party menu.") end
if not adapter.install_combat_cycle_guard(cfg, debug_log) then
    log("Combat cycle hooks incomplete. Utility Pals may enter combat rotation.")
end
inventory.watch(menu_session, mount_inventory, defer_view)
palbox.install(wake_palbox)
for action, spec in pairs(cfg.hotkeys) do bind(action, spec) end
bind_master()
if Key.ESCAPE then
    -- Clear only the Lua gesture. The menu may consume Escape before the controller sees it.
    local ok, err = pcall(RegisterKeyBind, Key.ESCAPE, function()
        confirmation = nil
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
local restart_ok, restart_err = pcall(RegisterHook, "/Script/Engine.PlayerController:ClientRestart", function(controller)
    if controller and not adapter.local_controller(controller) then return end
    local ticket = epoch
    ExecuteInGameThread(function()
        if epoch ~= ticket then return end
        local ctx = adapter.get_context()
        cancel(true, ctx)
        if same_owner(ctx) and not session.paused and not session.conflict and not session.inactive
            and adapter.mount_transition(ctx, session.pawn, base) then
            mount_ctx = ctx
            session.pawn, input_pc = ctx.pawn_id, ctx.pc
        else
            session, input_pc = nil, nil
        end
        start_polling()
    end)
end)
if not restart_ok then log("ClientRestart hook unavailable: %s", tostring(restart_err)) end
start_polling()
log("Loaded %d utility slots.", #slots.list)
