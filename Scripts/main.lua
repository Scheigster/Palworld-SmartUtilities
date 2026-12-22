local root = debug.getinfo(1, "S").source:gsub("^@", ""):match("^(.*)[/\\]Scripts[/\\][^/\\]+$") or "."
package.path = root .. "/../SLib/Scripts/?.lua;" .. package.path
if not require("SmartUtilities.dependency").ready(root) then
    return
end

local shortcuts = require("SLib.shortcuts")
local sessions = require("SLib.session")
local slots = require("SmartUtilities.slot_definitions")
local manager = require("SmartUtilities.slot_manager")
local policy = require("SmartUtilities.unlock_policy")
local store = require("SmartUtilities.state_store")
local storage = require("SmartUtilities.storage")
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
local logging = require("SmartUtilities.log")
local log, trace = logging.write, logging.debug

local function state_path(session)
    if session.state_path then
        return session.state_path
    end
    local path, err = storage.migrate(root, "state_store.json")
    if not path then
        log("State journal unavailable: %s", tostring(err))
    end
    session.state_path = path
    return path
end

local loaded, config = pcall(require, "config")
if not loaded or type(config) ~= "table" then
    return log("Smart Utilities disabled. Check Scripts/config.lua: %s", tostring(config))
end
local base = config.base_party_size
if base == nil then
    base = 5
end
if math.type(base) ~= "integer" or base < 1 or base > 255 - #slots.list then
    return log("Smart Utilities disabled. Invalid base_party_size: %s", tostring(base))
end
local journal_ready, journal_error = storage.prepare(root)
if not journal_ready then
    log("Shared journal directory unavailable: %s", journal_error)
end
local cfg, poll_config, config_issue, refresh_menu = menu.open(root, config, log, adapter.culture)
logging.verbose = cfg.debug
local lang = require("SmartUtilities.locale").resolve(cfg.language)
local session, operation, pending
local epoch = 0
local input_pc, master_press, master_unavailable
local grapple
local input = require("SLib.input")
local pad = require("SmartUtilities.gamepad").open()
-- Leave the first sample to the native sphere gauge binding.
local aim_ctx, anchor, aim_skip = nil, nil, 1
local scan = {}
local sphere_ctx, mount_ctx
local context_tools = cfg.utility_tools and cfg.gestures and cfg.context_tools
local function noop() end
local sync_orders, leave_orders = noop, noop
local update_combat, combat_error, sync_mount_hud
if cfg.utility_pals then
    sync_orders, leave_orders = adapter.utility_orders(cfg, log)
    local attacks_ready
    update_combat, combat_error, attacks_ready = require("SmartUtilities.combat").open(root, cfg)
    if combat_error then
        log("Native combat filters unavailable: %s", combat_error)
    else
        log("Native combat filters ready")
    end
    sync_mount_hud = attacks_ready and require("SmartUtilities.mount_hud").install(cfg, log)
end
if cfg.utility_tools and not require("SmartUtilities.combat").enable_palette(root) then
    log("Native Pal cycling filter unavailable. Controller page switching disabled.")
    pad.no_pages = true
end

local function recall(ctx, ...)
    adapter.recall(ctx, base, ...)
    sync_orders(ctx)
end

local function refresh_bindings()
    lang = refresh_menu(adapter.native_bindings(cfg.linked, log, cfg.master))
    smart_spheres.refresh_bindings(cfg)
end

local function notify(key, ...)
    local text = i18n.message(lang, cfg.hints, key, ...)
    log("%s", text)
    if cfg.debug or key:match("^remove_") or key == "inventory_locked" then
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
        pad:reset()
        adapter.guard_orders(nil, log)
        pending = nil
        log("Action failed: %s", tostring(err))
        notify("invalid")
    end
end

local function later(ms, fn)
    local run = function()
        guarded(fn)
    end
    if type(ExecuteInGameThreadWithDelay) == "function" then
        ExecuteInGameThreadWithDelay(ms, run)
    else
        ExecuteWithDelay(ms, function()
            ExecuteInGameThread(run)
        end)
    end
end

local function cancel(possession_change, ctx)
    pad:reset()
    if grapple then
        adapter.end_grapple_aim(grapple.aim, log)
    end
    grapple = nil
    epoch, pending = epoch + 1, nil
    if
        not (possession_change and operation and operation.dismount and operation.scope:matches(ctx, operation.pawn))
    then
        set_operation(nil)
    end
    aim_ctx, anchor, aim_skip = nil, nil, 1
    scan = {}
    sphere_ctx, mount_ctx = nil, nil
    adapter.clear_resource_cache()
    tracker:reset()
    prompt.reset()
    if not possession_change then
        deployed_hud.reset()
    end
    smart_spheres.reset()
    tools.stop_watching()
    adapter.guard_orders(nil, log)
    master_press = nil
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
    if not current(ctx) then
        return "session not ready"
    end
    if adapter.menu_stashed(ctx) then
        return "party slots hidden"
    end
    if session.pals and not session.conflict and not adapter.layout_matches(ctx, base) then
        return "party layout changed"
    end
    if adapter.in_transition(ctx) then
        return "player in transition"
    end
    if cfg.block_in_arena and adapter.is_in_arena() then
        return "arena"
    end
end

local function shortcut_context_block(ctx)
    local reason = blocked(ctx)
    if reason then
        return reason
    end
    if palbox.active() then
        return "Palbox"
    end
    if inventory.active() then
        return "inventory"
    end
    if shortcuts.blocked(ctx, adapter.menu_open) then
        return "game menu or chat"
    end
end

local function shortcut_block(ctx)
    if operation or inventory_api.busy(ctx) then
        return "action pending"
    end
    return shortcut_context_block(ctx)
end

local function delayed(ms, fn, origin, refresh)
    local ticket = { inventory = origin and inventory.current(origin) and origin.session or nil }
    local function resume()
        local ctx = adapter.get_context()
        if blocked(ctx) then
            return notify("invalid")
        end
        if origin then
            if not palbox.current(origin) and not (inventory.current(origin) and inventory.live(origin)) then
                return
            end
        elseif palbox.active() or adapter.menu_open(ctx) then
            return notify("invalid")
        end
        fn(ctx)
    end
    later(ms, function()
        if operation ~= ticket then
            return
        end
        local ok, err = pcall(resume)
        -- A chained readback already owns the next ticket.
        if operation == ticket then
            set_operation(nil)
            if ok and refresh and inventory.current(origin) then
                refresh()
            end
        end
        if not ok then
            error(err, 0)
        end
    end)
    set_operation(ticket)
end

local function save_assignments(ctx, saved)
    local path = state_path(session)
    if not path or not store.save(path, ctx.world, ctx.player, base, saved) then
        session.state_path = nil
        notify("mirror")
        return false
    end
    session.saved = saved
    return true
end

local function mirror(ctx, party)
    return save_assignments(ctx, manager.assignments(cfg, party))
end

local function mutate(ctx, action, key, chosen, previous, origin)
    if operation or blocked(ctx) or not session.pals then
        return
    end
    if origin and (not palbox.current(origin) or ctx.box_id ~= origin.ctx.box_id) then
        return
    end
    if
        not cfg.utility_pals
        and action ~= "return"
        and not (action == "drop" and chosen and not chosen.stable_id and not chosen.worker_container_id)
    then
        return
    end
    local state = adapter.snapshot(ctx, action ~= "reorder")
    if not state then
        return notify("invalid")
    end
    if manager.ambiguous_party(state) then
        return notify("duplicate")
    end
    local scope = sessions.capture(ctx, "holder_id", "box_id")
    local motion = adapter.movement(ctx)
    if not scope or motion.spawned == nil or motion.riding == nil then
        return notify("failed")
    end
    local step
    if action == "drop" or action == "reorder" then
        local plan = action == "drop" and manager.drop or manager.reorder
        step = plan(cfg, state, key, chosen, previous and previous.stable_id)
        if not step then
            return
        end
    elseif action == "assign" then
        local reason
        step, reason = manager.assignment(cfg, state, key, chosen, previous and previous.stable_id)
        if not step then
            return notify(reason)
        end
    else
        local index = slots.index(key, base)
        local old = manager.find(state.party, index)
        if (old and old.stable_id) ~= (previous and previous.stable_id) then
            return notify("failed")
        end
        if not old then
            return notify("empty")
        end
        step = { party = index, outgoing = old.stable_id }
        for i = 0, state.capacity - 1 do
            if not state.occupied[i] then
                step.box = i
                break
            end
        end
        if not step.box then
            return notify("full", 1)
        end
    end

    local other = step.other_party
    local recall_combat = other and other < base and motion.spawned == other
    local function finish(fresh)
        if not scope:matches(fresh) then
            return notify("failed")
        end
        local movement = adapter.movement(fresh)
        if
            movement.spawned == nil
            or movement.spawned >= base
            or movement.riding == nil
            or movement.spawned == other
            or (recall_combat and movement.riding)
        then
            return notify("failed")
        end
        sync_orders(fresh)
        if not adapter.apply(fresh, { step }, base) then
            return notify("failed")
        end
        local after = adapter.snapshot(fresh, false)
        if not after then
            return notify("failed")
        end
        if mirror(fresh, after.party) and cfg.utility_pals then
            session.recovery = manager.recovery_needed(cfg, after, session.saved, log)
            notify("updated")
        end
    end
    if step.outgoing or other or motion.spawned >= base then
        recall(ctx, false, motion.spawned, recall_combat)
        delayed(400, finish, origin)
    else
        finish(ctx)
    end
end

local play_mount_recall, clear_mount_recall
if cfg.utility_pals then
    play_mount_recall, clear_mount_recall = adapter.mount_recall(base, later, log)
end

local function same_mounts(ctx, switch)
    local source = adapter.mount_candidate(ctx, switch.from, base)
    local target = adapter.mount_candidate(ctx, switch.to, base)
    return source
        and source.stable_id == switch.source
        and target
        and target.stable_id == switch.target
        and not target.dead
end

local function watch_mount(ticket, attempts, step)
    later(50, function()
        if operation ~= ticket then
            return
        end
        set_operation(nil)
        local fresh = adapter.get_context()
        if
            not ticket.scope:matches(fresh, ticket.pawn)
            or adapter.in_transition(fresh)
            or shortcuts.blocked(fresh, adapter.menu_open)
            or palbox.active()
            or inventory.active()
            or adapter.menu_stashed(fresh)
            or not adapter.layout_matches(fresh, base)
            or (cfg.block_in_arena and adapter.is_in_arena())
        then
            return
        end
        if ticket.switch and not same_mounts(fresh, ticket.switch) then
            return
        end
        if step(fresh, attempts) ~= "wait" then
            return
        end
        if attempts <= 1 then
            return notify("failed")
        end
        watch_mount(ticket, attempts - 1, step)
    end)
    set_operation(ticket)
end

local function mount_target(ctx, key, expected)
    local state = adapter.snapshot(ctx, false)
    if not state then
        return notify("invalid")
    end
    local pal = manager.find(state.party, slots.index(key, base))
    local reason = manager.validate(key, pal, cfg, state, true)
    if reason then
        return notify(reason)
    end
    if expected and pal.stable_id ~= expected then
        return notify("failed")
    end
    return pal.stable_id, state
end

local function summon_mount(ctx, index, id, ticket)
    sync_orders(ctx, true)
    local summoned = adapter.summon(ctx, index, base)
    sync_orders(ctx, summoned)
    if not summoned then
        return notify("summon_failed")
    end
    if not ticket then
        if cfg.auto_mount then
            delayed(350, function(fresh)
                adapter.try_ride(fresh, index, id)
            end)
        end
        return
    end
    watch_mount(ticket, 30, function(fresh)
        local now = adapter.movement(fresh)
        if now.riding ~= false then
            return
        end
        if now.spawned == -1 then
            return "wait"
        end
        if now.spawned ~= index then
            return
        end
        local deployed = adapter.deployed_mount(fresh, base)
        if not deployed then
            return "wait"
        end
        if deployed.stable_id == id and cfg.auto_mount then
            return adapter.try_ride(fresh, index, id)
        end
    end)
end

local function wait_for_return(ticket, index)
    local switch = ticket.switch
    watch_mount(ticket, 60, function(fresh)
        local now = adapter.movement(fresh)
        if now.riding ~= false or (now.spawned ~= index and now.spawned ~= -1) then
            return
        end
        -- The end-of-action hook and the empty deployed slot can arrive in either order.
        if not ticket.returned or now.spawned ~= -1 then
            return "wait"
        end
        local id = mount_target(fresh, switch.to, switch.target)
        if id then
            summon_mount(fresh, slots.index(switch.to, base), id, ticket)
        end
    end)
end

local function recall_mount(ctx, movement, switch)
    local index = movement.spawned
    local function fallback(fresh)
        if switch then
            return notify("failed")
        end
        recall(fresh, true)
    end
    if not play_mount_recall or not slots.mount_at(index, base) then
        return fallback(ctx)
    end
    local function play(fresh)
        local started, gesture = play_mount_recall(fresh, index)
        if started and switch then
            if not gesture then
                notify("failed")
                return true
            end
            -- ClientRestart can arrive after the player pawn is already back in control.
            gesture.dismount, gesture.switch = movement.riding, switch
            wait_for_return(gesture, index)
        end
        return started
    end
    if not movement.riding then
        if not play(ctx) then
            fallback(ctx)
        end
        return
    end

    -- Dismount can transfer possession from the Pal to the original player pawn.
    local ticket = adapter.dismount_for_recall(ctx, index)
    if not ticket then
        return fallback(ctx)
    end
    ticket.switch = switch
    watch_mount(ticket, 30, function(fresh, attempts)
        local ready = adapter.recall_ready(fresh, ticket)
        if ready == nil or (ready and play(fresh)) then
            return
        end
        if ready and attempts == 1 then
            return fallback(fresh)
        end
        return "wait"
    end)
end

local function mount(ctx, key, switching, expected)
    local movement = adapter.movement(ctx)
    if movement.spawned == nil or movement.riding == nil then
        return notify("failed")
    end
    local index = key ~= "recall" and slots.index(key, base)
    if key == "recall" or (not switching and movement.spawned == index) then
        if expected and not adapter.same_deployed_pal(ctx, index, expected) then
            return
        end
        return recall_mount(ctx, movement)
    end
    local id, state = mount_target(ctx, key, expected)
    if not id then
        return
    end
    if movement.riding or movement.spawned >= base then
        if switching then
            return notify("failed")
        end
        local role = slots.mount_at(movement.spawned, base)
        if role then
            local source = manager.find(state.party, movement.spawned)
            if not source then
                return notify("failed")
            end
            return recall_mount(ctx, movement, {
                from = role.key,
                source = source.stable_id,
                to = key,
                target = id,
            })
        end
        recall(ctx, true)
        delayed(400, function(fresh)
            mount(fresh, key, true, id)
        end)
        return
    end
    summon_mount(ctx, index, id)
end

local function smart(ctx, double, resolved)
    local movement = adapter.movement(ctx)
    local repeat_tap = double or pending ~= nil
    pending = nil
    if movement.spawned == nil or movement.riding == nil then
        return notify("failed")
    end
    local key = manager.smart(movement, repeat_tap, base)
    if key == "recall" then
        return recall_mount(ctx, movement)
    end
    if resolved or repeat_tap then
        return mount(ctx, key)
    end
    local state = adapter.snapshot(ctx, false)
    if not state then
        return notify("invalid")
    end
    local pal = manager.find(state.party, slots.index(key, base))
    -- Even an empty or knocked-out slot must leave the second tap available for flight.
    local ticket = { id = pal and pal.stable_id, spawned = movement.spawned }
    pending = ticket
    shortcuts.defer_tap(ticket, cfg.double_tap_ms, later, function(expected)
        if pending ~= expected then
            return false
        end
        pending = nil
        return true
    end, function()
        local fresh = adapter.get_context()
        local reason = shortcut_block(fresh)
        if reason then
            return trace("Smart Mount cancelled: %s", reason)
        end
        if adapter.movement(fresh).spawned ~= ticket.spawned then
            return
        end
        if not ticket.id then
            return notify("empty")
        end
        mount(fresh, key, false, ticket.id)
    end)
end

local function select_resource(ctx, report, pressed, aim, background)
    local hit = adapter.resource_target(ctx, report, pressed, aim, tracker, background)
    if background and background.discover ~= nil then
        return
    end
    if not resource.same(anchor, hit) then
        anchor = hit and { id = hit.id, key = hit.key, role = hit.role }
    end
    if hit then
        anchor.point, anchor.distance = hit.point, hit.distance
    end
    return hit
end

local function context_target(ctx, pressed, state)
    local target = select_resource(ctx, nil, pressed)
    if not target then
        return
    end
    local ready, reason = tools.can_draw(state or adapter.tool_snapshot(ctx), target.role)
    if reason == "aim_held" then
        return
    end
    return target, ready
end

local function handle(action, press, ctx)
    ctx = ctx or adapter.get_context()
    local reason = shortcut_block(ctx)
    if reason then
        local report = action == "tool_grapple" and log or trace
        return report("Shortcut %s ignored: %s", action, reason)
    end
    if session.conflict then
        return notify("conflict")
    end
    if (action == "smart" or action == "context_tool") and press and context_tools then
        local target = context_target(ctx, press.target)
        if press.target and not resource.same(press.target, target) then
            return
        end
        if target then
            pending = nil
            if target.actionable == false then
                return
            end
            return tools.run(
                "tool_" .. target.role,
                ctx,
                root,
                adapter,
                notify,
                log,
                delayed,
                { draw_only = true, capability = target.role }
            )
        end
    end
    if action == "smart" then
        if cfg.utility_pals then
            return smart(ctx, press and press.double)
        end
        return
    end
    pending = nil
    if action:match("^tool_") then
        local report
        if action == "tool_report" then
            if cfg.utility_pals then
                adapter.report_combat(ctx, base, log)
            end
            if cfg.smart_spheres then
                smart_spheres.report(ctx, cfg)
            end
            report = { lang = lang, aim = {}, caption = cfg.caption }
            if context_tools then
                report.target = select_resource(ctx, log, nil, report.aim)
            else
                report.aim.reason = "aim_disabled"
            end
            refresh_bindings()
        end
        tools.run(action, ctx, root, adapter, notify, log, delayed, report)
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
    if #changed > 0 then
        notify("unlocked", table.concat(changed, ", "))
    end
end

local function initialize(ctx)
    refresh_bindings()
    local size, combat = adapter.party_size(ctx), adapter.combat_size(ctx)
    if size == 0 or not ctx.token or not ctx.pawn_id or not combat or combat <= 0 then
        return
    end
    if not ctx.controller_id or not ctx.holder_id then
        return
    end
    session = sessions.capture(ctx, "holder_id")
    if not session then
        return
    end
    ---@cast session SU.Session
    local path = state_path(session)
    local record, can_rebuild
    if path then
        record, can_rebuild = store.load_with_status(path, ctx.world, ctx.player)
    end
    if config_issue then
        notify("settings_error", config_issue)
    end
    session.saved = record and record.slots or {}
    local expanded = size == base + #slots.list and combat == base
    session.pals = cfg.utility_pals or expanded
    if not cfg.utility_pals then
        if size == base and combat == base and next(session.saved) and record.base == base then
            local state = adapter.snapshot(ctx, false)
            if not state or state.size ~= base or not mirror(ctx, state.party) then
                notify("remove_failed")
            end
        end
        return
    end
    if
        combat_error
        and (
            cfg.block_utility_mount_attacks
            or cfg.exclude_utility_bonuses
            or cfg.force_utility_peaceful_order
            or cfg.block_utility_work
        )
    then
        notify("combat_unavailable")
        combat_error = nil
    end
    if size < base or manager.layout_conflict(base, combat, size, record) then
        session.conflict = true
        notify("conflict")
        return
    end
    if not adapter.expand(ctx, base + #slots.list) then
        session = nil
        return
    end
    local rebuild = can_rebuild and expanded
    local state = adapter.snapshot(ctx, rebuild or next(session.saved) ~= nil)
    if not state then
        session = nil
        return
    end
    unlocks(state)
    local candidate
    if rebuild and state.size == size and state.box_complete and not manager.ambiguous_party(state) then
        candidate = manager.assignments(cfg, state.party)
    end
    session.recovery = manager.recovery_needed(cfg, state, candidate or session.saved, log)
    if session.recovery then
        return notify("recovery")
    end
    if not record then
        return notify("mirror")
    end
    if candidate and next(candidate) then
        if not save_assignments(ctx, candidate) then
            session.recovery = true
            return
        end
        log("Rebuilt missing Pal journal from verified utility slots")
        return
    end
    if state.arena and cfg.block_in_arena then
        return
    end
    local plan, issue = manager.restore(cfg, state, session.saved)
    if issue then
        log("Recovery: restore failed (%s)", issue)
        session.recovery = true
        return notify("recovery")
    end
    if #plan > 0 then
        if not adapter.apply(ctx, plan, base) then
            return notify("failed")
        end
        local after = adapter.snapshot(ctx, false)
        if not after or not mirror(ctx, after.party) then
            return
        end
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
    if operation or blocked(ctx) or not inventory.current(ui) or not adapter.inventory_input(ctx) then
        return
    end
    if not cfg.utility_tools and (not choice or choice.source or not choice.expected) then
        return
    end
    if not ui.session:begin() then
        return
    end
    ui.busy = true
    pending = nil
    local ok, err = pcall(tools.run, action, ctx, root, adapter, notify, log, function(ms, fn)
        delayed(ms, fn, ui, choice.quick and ui.refresh)
    end, choice)
    if not operation or operation.inventory ~= ui.session then
        ui.session:finish()
        ui.busy = operation ~= nil
    end
    if not ok then
        error(err, 0)
    end
end

local function retire_slots(ctx)
    if
        operation
        or adapter.menu_open(ctx)
        or adapter.inventory_input(ctx)
        or inventory.active()
        or palbox.active()
        or inventory_api.busy(ctx)
    then
        return
    end
    local problem
    if not cfg.utility_pals and session.pals then
        local state = adapter.snapshot(ctx, false)
        if not state or state.size ~= base + #slots.list then
            problem = "remove_failed"
        elseif not next(manager.assignments(cfg, state.party)) then
            local motion = adapter.movement(ctx)
            if
                not motion.spawned
                or motion.spawned >= base
                or not mirror(ctx, {})
                or not adapter.remove_empty_party_slots(ctx, base)
            then
                problem = "remove_failed"
            else
                session.pals = false
            end
        end
    end
    if not cfg.utility_tools and session.tools_pending ~= false then
        local pending_tools, issue = tools.disable(root, ctx, adapter)
        session.tools_pending = pending_tools
        problem = issue or problem
    end
    local pals = not cfg.utility_pals and session.pals
    local tools_pending = session.tools_pending
    local message = problem
        or (pals and (tools_pending and "remove_both" or "remove_pals"))
        or (tools_pending and "remove_tools")
    if message and message ~= session.notice then
        notify(message)
    end
    session.notice = message
end

local tick
local function refresh_inventory()
    guarded(tick)
end

local function show_inventory(ctx, page)
    if not cfg.utility_tools and not session.tools_pending then
        return
    end
    return inventory.poll(
        ctx,
        root,
        lang,
        cfg.hints,
        submit_tool,
        operation ~= nil,
        refresh_inventory,
        page,
        not cfg.utility_tools
    )
end

tick = function()
    local ctx = adapter.get_context()
    if sync_mount_hud then
        sync_mount_hud(ctx)
    end
    aim_ctx, sphere_ctx, mount_ctx = nil, nil, nil
    input_pc = ctx and ctx.pc
    if not ctx then
        if session then
            cancel()
            session = nil
        end
        return
    end
    if not adapter.recover_tools(ctx, log) then
        return
    end
    if not adapter.recover_menu(ctx, base, log) then
        if palbox.team_active() and current(ctx) and not session.conflict then
            inventory.close()
            palbox.poll(ctx, cfg, lang, nil, operation ~= nil)
        end
        return
    end
    if not current(ctx) then
        cancel(true, ctx)
        session = nil
        if adapter.in_transition(ctx) or adapter.menu_open(ctx) then
            return
        end
        initialize(ctx)
    end
    if not session or session.conflict then
        return
    end
    session.box_id = ctx.box_id
    if session.pals and not adapter.layout_matches(ctx, base) then
        leave_orders()
        cancel()
        session.conflict = true
        return notify("conflict")
    end
    local inactive = adapter.in_transition(ctx) or (cfg.block_in_arena and adapter.is_in_arena())
    if inactive then
        if not session.inactive then
            cancel()
            if session.pals then
                recall(ctx, false)
            end
        end
        session.inactive = true
        return
    end
    if cfg.utility_tools and (session.inactive ~= false or session.retry_tools) then
        session.retry_tools = operation ~= nil or adapter.menu_open(ctx) or not tools.resume(root, ctx, adapter, notify)
    end
    session.inactive = false
    if (not cfg.utility_pals and session.pals) or (not cfg.utility_tools and session.tools_pending ~= false) then
        retire_slots(ctx)
    end
    sync_orders(ctx)
    if cfg.utility_pals and session.check_recovery then
        local state = adapter.snapshot(ctx, false)
        if state then
            session.recovery = manager.recovery_needed(cfg, state, session.saved, log)
            session.check_recovery = nil
            if session.recovery then
                notify("recovery")
            end
        end
    end
    if context_tools then
        aim_ctx = ctx
    end
    if cfg.smart_spheres then
        sphere_ctx = ctx
    end
    if cfg.utility_pals then
        mount_ctx = ctx
    end
    local other_menu = palbox.active() or adapter.menu_stashed(ctx)
    local menu_open = other_menu or adapter.inventory_input(ctx)
    if session.menu_open and not menu_open then
        refresh_bindings()
    end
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
    elseif cfg.utility_pals and not operation then
        unlocks(adapter.progression(ctx, cfg.progression))
    end
end

local function defer_view(fn, after_setup)
    require("SLib.inventory_view").defer(function()
        guarded(fn)
    end, after_setup)
end

local function menu_session()
    if session and not session.conflict and not session.inactive then
        return epoch .. "/" .. tostring(session.box_id)
    end
end

local function mount_inventory(page, after_setup)
    if palbox.active() then
        return
    end
    local ctx = adapter.get_context()
    if blocked(ctx) or ctx.box_id ~= session.box_id then
        return
    end
    if not after_setup and not adapter.inventory_input(ctx) then
        return "pending"
    end
    local result = show_inventory(ctx, page)
    if inventory.active() then
        session.menu_open, pending = true, nil
    end
    return result
end

local function wake_palbox(box)
    if not session or not session.pals then
        return palbox.close()
    end
    local generation = menu_session()
    if not generation then
        return
    end
    inventory.cancel_mount()
    local function mount_palbox(retry)
        if generation ~= menu_session() or not palbox.opening(box) then
            return
        end
        local ctx = adapter.get_context()
        if blocked(ctx) or ctx.box_id ~= session.box_id then
            return
        end
        inventory.close()
        palbox.poll(ctx, cfg, lang, submit_palbox, operation ~= nil, session.recovery)
        if not retry and palbox.opening(box) then
            later(75, function()
                mount_palbox(true)
            end)
        end
        if palbox.active() then
            session.menu_open, pending = true, nil
        end
    end
    defer_view(mount_palbox, not EngineTickAvailable)
end

local poll_generation, samples_since_poll = 0, 0
local function start_polling(immediate)
    poll_generation = poll_generation + 1
    samples_since_poll = 0
    local generation = poll_generation
    local function poll()
        if generation ~= poll_generation then
            return
        end
        samples_since_poll = 0
        guarded(function()
            if not operation and not master_press and not grapple then
                local changed, issue, locale = poll_config()
                if issue then
                    notify("settings_error", issue)
                end
                if changed then
                    palbox.invalidate()
                    if update_combat then
                        update_combat()
                    end
                    config_issue = nil
                    lang, context_tools = locale, cfg.utility_tools and cfg.gestures and cfg.context_tools
                    if session then
                        session.check_recovery = true
                    end
                    pending, anchor, aim_ctx, aim_skip = nil, nil, nil, 1
                    scan = {}
                    sphere_ctx = nil
                    tracker:reset()
                    prompt.reset()
                    smart_spheres.reset()
                    smart_spheres.refresh_bindings(cfg)
                end
            end
            if operation or not inventory.idle() then
                tick()
            end
        end)
        later(inventory.active() and 150 or palbox.active() and 300 or 900, poll)
    end
    if immediate then
        poll()
    else
        later(900, poll)
    end
end

local function sample_prompt()
    local ctx = aim_ctx
    if not ctx or not session or operation or grapple or pad.wheel or inventory.active() or palbox.active() then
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
            if anchor then
                anchor.refresh = (anchor.refresh or 1) - 1
            end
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
    if anchor and anchor.ready then
        prompt.show(ctx.pc, anchor, lang, log, cfg.caption, pad.controller)
    else
        prompt.hide()
    end
    return busy
end

local function begin_grapple(press, ctx)
    if not press.allowed or grapple then
        return
    end
    if not press.gamepad then
        if master_press ~= press or press.used or press.physical then
            return
        end
        local down, chord = adapter.master_input(input_pc, cfg.master, cfg.linked, true)
        if not down or chord then
            return
        end
    end
    ctx = ctx or adapter.get_context()
    local reason = shortcut_block(ctx)
    local trigger = press.gamepad and "Gamepad_LeftTrigger+Gamepad_FaceButton_Top" or cfg.master
    if reason or session.conflict then
        press.used = true
        return log("Grapple hold ignored: input=%s reason=%s", trigger, reason or "session conflict")
    end
    local snapshot = adapter.tool_snapshot(ctx)
    local state, issue = hold.plan(snapshot, adapter.movement(ctx), press.gamepad)
    if not press.gamepad and (issue == "missing" or (state and state.ready)) then
        local preview = pad:preview_hold(ctx, snapshot)
        if not state then
            return preview
        end
    end
    if not state then
        return
    end
    if state.rod_aim and not adapter.stop_rod_aim(ctx, state.previous) then
        return
    end
    state.input = trigger
    local fire_key = press.gamepad and "Gamepad_RightTrigger" or "LeftMouseButton"
    log(
        "Grapple hold: input=%s right_mouse=%s %s=%s borrowed=%s",
        trigger,
        tostring(adapter.held(ctx.pc, "RightMouseButton")),
        fire_key,
        tostring(adapter.held(ctx.pc, fire_key)),
        tostring(state.borrowed == true)
    )
    pending, press.used, state.press = nil, true, press
    if state.borrowed then
        tools.run("tool_grapple", ctx, root, adapter, notify, log, delayed, { draw_only = true, grapple = state })
        if not operation then
            log("Grapple draw unavailable: input=%s", state.input)
            return
        end
    end
    grapple = state
    return true
end

local function sample_grapple()
    local state = grapple
    if not state or operation then
        return
    end
    if state.cancelled and not state.aim then
        state.skip = (state.skip + 1) % 8
        if state.skip ~= 0 then
            return
        end
    end
    local released = (not state.press.gamepad and state.press ~= master_press)
        or not state.press.allowed
        or state.override
        or state.keep
        or state.press.restore
    if state.aim then
        local left, active = adapter.grapple_activity(state.aim, input_pc, state.press.gamepad)
        if hold.update(state, left, active, later) then
            return
        end
        if not adapter.same_grapple(state.aim, input_pc) then
            state.override, state.cancelled = nil, true
        end
        released = released or state.fired or state.cancelled
        if not released then
            state.skip = (state.skip + 1) % 8
            if state.skip ~= 0 then
                return
            end
        end
    end
    local ctx = adapter.get_context()
    local reason = shortcut_context_block(ctx)
    if reason or session.conflict then
        adapter.end_grapple_aim(state.aim, log)
        if not state.cancelled then
            log("Grapple aim cancelled: input=%s reason=%s", state.input, reason or "session conflict")
        end
        state.aim, state.cancelled, state.skip, state.override = nil, true, 0, nil
        return
    end
    if not released and not state.cancelled and state.ready and adapter.movement(ctx).riding == false then
        if state.aim then
            return
        end
        local aim, issue = adapter.start_grapple_aim(ctx, state.id, state.press.gamepad or state.borrowed)
        if aim then
            state.aim, state.skip = aim, 0
            log(
                "Grapple aim: input=%s requested=%s aiming=%s owned=%s module=%s",
                state.input,
                tostring(aim.requested),
                tostring(aim.already_aiming),
                tostring(aim.owned == true),
                tostring(aim.module ~= nil)
            )
            return
        end
        log("Grapple aim unavailable: input=%s reason=%s", state.input, tostring(issue))
    end
    adapter.end_grapple_aim(state.aim, log)
    grapple = nil
    if state.keep and state.ready and not state.cancelled then
        return
    end
    if state.override and state.ready then
        if state.borrowed and state.override == "grapple" then
            return
        end
        handle("tool_" .. state.override)
        if operation then
            return
        end
    end
    if state.borrowed then
        tools.run("tool_return_grapple", ctx, root, adapter, notify, log, delayed, { grapple = state })
    end
end

local function master_tool(press, role, ctx)
    if grapple and grapple.press == press then
        grapple.override = role
    elseif not grapple then
        handle("tool_" .. role, nil, ctx)
    end
end

-- Observe the master key on the game thread
-- and wait for release so a held key or another shortcut cannot repeat a summon.
local function sample_master(physical)
    local down, chord = adapter.master_input(input_pc, cfg.master, cfg.linked, master_press ~= nil)
    if not down or chord == true then
        adapter.guard_orders(nil, log)
    end
    if down == nil then
        pad:stop_scroll()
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
    if physical and chord ~= true and (down or master_press) then
        chord = physical
    end
    if down and not master_press then
        local ctx = adapter.get_context()
        local reason = shortcut_context_block(ctx)
        local blocked_by = reason
            or (session.conflict and "session conflict")
            or (operation and "action pending")
            or (grapple and "grapple active")
        master_press = { allowed = not blocked_by, blocked_by = blocked_by }
        local state
        if cfg.utility_tools and master_press.allowed and chord ~= true then
            state = adapter.tool_snapshot(ctx)
            pad:start_scroll(ctx, state, cfg.master)
        end
        if context_tools and master_press.allowed and not chord then
            master_press.target = context_target(ctx, nil, state)
            if master_press.target then
                pending = nil
            end
        end
        if cfg.gestures and master_press.allowed and not chord then
            shortcuts.arm(master_press, pending, cfg.utility_tools and cfg.grapple_hold_ms, later, begin_grapple)
            pending = nil
        end
        -- Even a repeated chord during a transfer must not open the wheel.
        if not reason and chord ~= true then
            adapter.guard_orders(input_pc, log)
        end
        if reason and not chord then
            trace("Master key ignored: %s", reason)
        end
    end
    local press = master_press
    if not press then
        return
    end
    if pad.scroll and pad.scroll.delta ~= 0 and not chord and press.allowed then
        pending, press.used = nil, true
        if not operation then
            local ctx = adapter.get_context()
            if not shortcut_block(ctx) and not session.conflict then
                local choice, same = pad:scroll_choice(ctx)
                if choice then
                    master_tool(press, choice, ctx)
                elseif same and grapple and grapple.press == press then
                    grapple.keep = true
                end
            else
                pad:stop_scroll()
            end
        end
    end
    if not down or chord == true then
        pad:stop_scroll()
    end
    if chord then
        pending, press.used = nil, true
        if chord == true then
            press.allowed, press.blocked_by = false, "reserved key"
        end
        if
            press.chord ~= chord
            and cfg.utility_tools
            and (chord == "grapple" or grapple or (chord == true and cfg.grapple_hold_ms))
        then
            local key = chord == true and adapter.master_blocking_key(input_pc, cfg.master)
                or (physical and cfg.physical[chord] or cfg.linked[chord])
            log(
                "Grapple shortcut: %s+%s action=%s source=%s status=%s",
                cfg.master,
                key,
                chord == true and "reserved" or chord,
                chord ~= true and physical and "UE4SS" or "Unreal",
                press.blocked_by or "accepted"
            )
        end
        if press.allowed and press.chord ~= chord then
            trace("Master shortcut: %s (%s)", chord, physical and "UE4SS" or "Unreal")
            if slots.by_key[chord] then
                if not grapple then
                    handle(chord)
                end
            else
                master_tool(press, chord)
            end
        end
    end
    press.chord = chord
    if not down then
        master_press = nil
        if shortcuts.release(press) and cfg.gestures then
            handle("smart", press)
        end
    end
end

local function pad_context()
    if not session or session.conflict or session.inactive or master_press or grapple then
        return
    end
    local ctx = adapter.get_context()
    if not shortcut_block(ctx) then
        return ctx
    end
end

local function pad_target(ctx, state)
    if not context_tools or not anchor or not anchor.ready then
        return
    end
    local hit, ready = context_target(ctx, anchor, state)
    if ready and resource.same(anchor, hit) and hit.actionable ~= false then
        return hit
    end
end

local function sample_pad()
    if operation and pad.press and pad.press.stowing and shortcuts.held(input_pc, "Gamepad_FaceButton_Top") then
        return
    end
    local action, press = pad:sample(input_pc, cfg, pad_context, pad_target, lang)
    if not action then
        return
    end
    if action == "previous" then
        if grapple and grapple.press == press and grapple.borrowed and not grapple.fired and not grapple.launch then
            press.restore = grapple.previous
        end
        return
    end
    local ctx = pad_context()
    if not ctx then
        return
    end
    if action == "resume" then
        pad:release()
        pad.y_ready = true
        pad.restored_pc = ctx.pc
        pad.restored_aim = adapter.start_grapple_aim(ctx, press.restore, true)
        return
    end
    pending = nil
    if action == "tool" then
        return handle("context_tool", press, ctx)
    end
    if action:match("^tool_") then
        return handle(action, nil, ctx)
    end
    if action == "grapple" then
        pad.restored_aim, pad.restored_pc = nil, nil
        if not begin_grapple(press, ctx) then
            pad:reset()
        end
        return
    end
    smart(ctx, action == "air", true)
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
                if press then
                    press.physical = action
                end
                ExecuteInGameThread(function()
                    if epoch ~= ticket or (press and press ~= master_press) then
                        return
                    end
                    guarded(function()
                        if not press then
                            sample_master(action)
                        elseif press.physical then
                            sample_master()
                        end
                    end)
                end)
            end
            local ok, err = shortcuts.bind({ cfg.physical[action], cfg.modifier }, on_key)
            if ok then
                registered[key] = true
            else
                log("Cannot bind %s+%s: %s", cfg.caption, name, tostring(err))
            end
        end
    end
    local function sample_spheres(visibility_only, defer_search)
        local available = session
            and not session.conflict
            and not operation
            and not grapple
            and not inventory.active()
            and not palbox.active()
        smart_spheres.sample(
            available and sphere_ctx,
            cfg,
            lang,
            shortcut_block,
            visibility_only,
            defer_search,
            pad.controller
        )
    end
    adapter.on_sphere_gauges_updated(function()
        guarded(function()
            sample_spheres(true)
        end)
    end)
    local function sample()
        guarded(function()
            -- A world transition can discard a delayed callback while the game-thread loop survives.
            samples_since_poll = samples_since_poll + 1
            if samples_since_poll >= 180 then
                log("Session poll missing for 180 samples. Restarting polling.")
                start_polling(true)
            end
            inventory.sample(input_pc)
            palbox.sample(tick)
            if cfg.utility_pals or cfg.utility_tools then
                sample_master()
            end
            pad.controller = input.gamepad(input_pc)
            if input_pc then
                sample_pad()
            end
            if cfg.utility_tools then
                sample_grapple()
            end
            if input_pc then
                pad:guide(input_pc, cfg, pad_context, grapple, lang)
            end
            local scanning = context_tools and sample_prompt()
            sample_spheres(false, scanning)
            if
                cfg.utility_tools
                and not grapple
                and not operation
                and not inventory.active()
                and tools.selection_changed(input_pc, adapter)
            then
                local ctx = adapter.get_context()
                if not shortcut_block(ctx) and not session.conflict then
                    tools.run("tool_auto_stow", ctx, root, adapter, notify, log, delayed)
                end
            end
            deployed_hud.sample(mount_ctx, cfg, pad.controller, lang)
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
    if spec == false then
        return
    end
    local callback = function()
        local ticket = epoch
        if master_press then
            master_press.used = true
        end
        ExecuteInGameThread(function()
            if ticket ~= epoch then
                return
            end
            guarded(function()
                if not master_press and adapter.held(input_pc, cfg.master) then
                    sample_master()
                end
                if master_press then
                    master_press.used = true
                end
                if action == "tool_grapple" then
                    log(
                        "Grapple shortcut: %s action=grapple source=UE4SS",
                        shortcuts.signature(spec[1], { table.unpack(spec, 2) })
                    )
                end
                handle(action)
            end)
        end)
    end
    local ok, err = shortcuts.bind(spec, callback)
    if not ok then
        log("Cannot bind %s: %s", action, tostring(err))
    end
end

local debug_log = cfg.debug and log or nil
if cfg.utility_pals and not adapter.install_startup_otomo_size_hook(cfg, debug_log) then
    log("Party size unavailable at startup. Do not load a save with extended slots.")
end
local menu_ok = adapter.install_party_menu_guard(
    cfg,
    debug_log,
    log,
    later,
    function(status, ctx)
        if not current(ctx) or not session.pals or session.conflict then
            return
        end
        palbox.open_team(status)
        tick()
    end,
    palbox.close_team,
    function()
        session, input_pc = nil, nil
        cancel()
        if clear_mount_recall then
            clear_mount_recall()
        end
        if sync_mount_hud then
            sync_mount_hud(nil)
        end
        leave_orders()
    end
)
if not menu_ok then
    log("Party menu hooks unavailable. Avoid opening the party menu.")
end
if not adapter.install_combat_cycle_guard(cfg, debug_log) then
    log("Combat cycle hooks incomplete. Utility Pals may enter combat rotation.")
end
inventory.watch(menu_session, mount_inventory, defer_view)
palbox.install(wake_palbox)
for action, spec in pairs(cfg.hotkeys) do
    bind(action, spec)
end
bind_master()
if Key.ESCAPE then
    -- The menu may consume Escape before the controller sees it.
    local ok, err = pcall(RegisterKeyBind, Key.ESCAPE, function()
        inventory.cancel_drag()
        palbox.cancel_drag()
    end)
    if not ok then
        log("Inventory Escape binding unavailable: %s", tostring(err))
    end
end
if Key.RIGHT_MOUSE_BUTTON then
    local ok, err = pcall(RegisterKeyBind, Key.RIGHT_MOUSE_BUTTON, function()
        palbox.cancel_drag()
        local page = inventory.active_page()
        if page then
            ExecuteInGameThread(function()
                guarded(function()
                    inventory.right_click(page, "UE4SS")
                end)
            end)
        end
    end)
    if not ok then
        log("Inventory right click unavailable: %s", tostring(err))
    end
end
local restart_ok, restart_err = pcall(
    RegisterHook,
    "/Script/Engine.PlayerController:ClientRestart",
    function(controller)
        if controller and not adapter.local_controller(controller) then
            return
        end
        local ticket = epoch
        ExecuteInGameThread(function()
            if epoch ~= ticket then
                return
            end
            local ctx = adapter.get_context()
            cancel(true, ctx)
            if
                cfg.utility_pals
                and same_owner(ctx)
                and not session.conflict
                and not session.inactive
                and adapter.mount_transition(ctx, session.pawn, base)
            then
                mount_ctx = ctx
                session.pawn, input_pc = ctx.pawn_id, ctx.pc
            else
                session, input_pc = nil, nil
            end
            start_polling()
        end)
    end
)
if not restart_ok then
    log("ClientRestart hook unavailable: %s", tostring(restart_err))
end
start_polling()
log(
    "Utility Pals=%s Utility Tools=%s Smart Spheres=%s",
    tostring(cfg.utility_pals),
    tostring(cfg.utility_tools),
    tostring(cfg.smart_spheres)
)
