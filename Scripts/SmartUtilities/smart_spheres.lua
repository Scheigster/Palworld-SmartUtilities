local spheres = require("SmartUtilities.sphere_selector")
local sphere_tracker = require("SLib.targets").new()
local sphere_prompt = require("SmartUtilities.sphere_prompt")

local adapter = require("SmartUtilities.ue4ss_adapter")
local logging = require("SmartUtilities.log")
local log, trace = logging.write, logging.debug
local input = require("SLib.inventory")
local shortcuts = require("SLib.shortcuts")
local smart = {}
local custom_key, key_down
local sphere_anchor, sphere_skip, sphere_jump = nil, 0, nil
local idle = false
local sphere_binding = { caption = "2", keys = { "Two", "E_AccentAigu" } }

function smart.refresh_bindings(cfg)
    sphere_binding = adapter.sphere_change_binding()
    custom_key = cfg and cfg.sphere_input
    for _, key in ipairs(sphere_binding.keys) do
        if key == custom_key then
            custom_key = nil
        end
    end
    if custom_key then
        sphere_binding.caption = shortcuts.caption(custom_key)
    end
    key_down = false
end

function smart.reset()
    idle = false
    sphere_anchor, sphere_skip, sphere_jump = nil, 0, nil
    adapter.clear_sphere_cache()
    sphere_tracker:reset()
    sphere_prompt.reset()
end

local function choose_sphere(target, inv, cfg)
    return spheres.choose(target, inv.counts, inv.current, {
        target_rate = cfg.sphere_target_rate / 100,
        bonuses = target.bonuses,
    })
end

function smart.report(ctx, cfg)
    log(
        "Smart spheres: enabled=%s key=%s raw_keys=[%s] target=%d%%",
        tostring(cfg.smart_spheres),
        tostring(sphere_binding.caption),
        table.concat(sphere_binding.keys, ","),
        cfg.sphere_target_rate
    )
    local inv = adapter.sphere_inventory(ctx, true)
    if not inv then
        return log("Smart spheres: loadout or inventory unavailable")
    end
    local parts = {}
    for _, id in ipairs(inv.owned) do
        parts[#parts + 1] = id .. "x" .. tostring(inv.counts[id])
    end
    log("Smart spheres: current=%s owned=[%s]", tostring(inv.current), table.concat(parts, ", "))
    local target = adapter.sphere_target(ctx, log)
    if not target then
        return
    end
    local pick, why = choose_sphere(target, inv, cfg)
    if pick then
        log(
            "Smart spheres: recommended=%s rate=%.1f%% exact=%s below_target=%s already=%s",
            pick.id,
            pick.rate * 100,
            tostring(pick.exact),
            tostring(pick.below_target),
            tostring(pick.already_selected)
        )
    else
        log("Smart spheres: no suggestion (%s)", tostring(why))
    end
end

local function step_sphere_jump(blocked)
    local jump = sphere_jump
    if not jump then
        return
    end
    local ctx = adapter.get_context()
    if not ctx or blocked(ctx) or ctx.token ~= jump.token or ctx.pawn_id ~= jump.pawn then
        sphere_jump = nil
        return
    end
    local inv = adapter.sphere_inventory(ctx)
    if not inv or inv.loadout_id ~= jump.loadout_id or not inv.counts[jump.target_id] then
        sphere_jump = nil
        return
    end
    if inv.current == jump.target_id then
        trace("Smart sphere reached %s in %d step(s)", jump.target_id, jump.attempts)
        if sphere_anchor then
            sphere_anchor.last_ball = inv.current
            if sphere_anchor.choice then
                sphere_anchor.choice.already_selected = true
            end
        end
        sphere_jump, sphere_skip = nil, 0
        return
    end
    if jump.attempts >= jump.max_attempts then
        trace("Smart sphere jump aborted after %d step(s)", jump.attempts)
        sphere_jump = nil
        return
    end
    local dir = spheres.plan_cycle(inv.owned, inv.current, jump.target_id)
    if not dir or not adapter.step_sphere(inv.loadout, dir) then
        sphere_jump = nil
        return
    end
    jump.attempts = jump.attempts + 1
end

local function handle_switch(ctx, cur_ball, blocked)
    local cur = sphere_anchor
    if not cur or not cur.choice or not cur.target then
        return
    end
    local prev_ball = cur.last_ball
    cur.last_ball = cur_ball
    local inv = adapter.sphere_inventory(ctx, true)
    sphere_skip = 0
    -- Only intercept deliberate player switches, not exhausting the last sphere of a stack.
    if not inv or inv.loadout_id ~= cur.loadout_id or (inv.counts[prev_ball] or 0) <= 0 then
        return
    end
    local now = os.clock()
    if not custom_key and (cur.choice.already_selected or sphere_tracker:is_suppressed(cur.target.id, now)) then
        sphere_tracker:suppress(cur.target.id, now)
    elseif cur.visible and not cur.choice.already_selected then
        sphere_jump = {
            target_id = cur.choice.id,
            token = ctx.token,
            pawn = ctx.pawn_id,
            loadout_id = inv.loadout_id,
            attempts = 0,
            max_attempts = math.max(3, #inv.owned + 1),
        }
        step_sphere_jump(blocked)
    end
end

local modifiers = { "LeftAlt", "RightAlt", "LeftControl", "RightControl", "LeftShift", "RightShift" }

local function pressed_alone(pc)
    local down = input.pressed(pc, custom_key)
    local pressed = down and not key_down
    key_down = down
    if not pressed then
        return false
    end
    for _, key in ipairs(modifiers) do
        if input.pressed(pc, key) then
            return false
        end
    end
    return true
end

function smart.sample(ctx, cfg, lang, blocked, visibility_only, defer_search, controller)
    -- The HUD callback may display a new suggestion, never advance the loadout.
    if not cfg.smart_spheres or not ctx then
        idle = false
        sphere_anchor, sphere_skip, sphere_jump = nil, 0, nil
        sphere_tracker:reset()
        return sphere_prompt.hide()
    end
    local pressed = custom_key and not visibility_only and pressed_alone(ctx.pc)
    if sphere_jump and not visibility_only then
        step_sphere_jump(blocked)
    end
    -- Never defer a live binding, a native HUD update or a manual switch.
    if defer_search and idle then
        return
    end
    -- Check the native binding on every sample. Reuse the expensive Pal and
    -- inventory reads only while the same nameplate remains visible.
    local previous = (visibility_only or sphere_skip > 0) and sphere_anchor and sphere_anchor.target
    local target = adapter.sphere_target(ctx, nil, previous)
    idle = not target and not sphere_anchor
    if not target or adapter.cursor_menu_open(ctx) then
        sphere_anchor, sphere_skip = nil, 0
        sphere_tracker:update(os.clock(), nil)
        return sphere_prompt.hide()
    end
    if visibility_only and target == previous then
        return
    end
    if target ~= previous then
        sphere_skip = 0
    end
    if sphere_anchor and sphere_anchor.target.id ~= target.id then
        sphere_anchor = nil
    end
    -- Native sphere cycling can bypass ProcessEvent.
    if not visibility_only and not sphere_jump and sphere_anchor and sphere_anchor.last_ball then
        local cur_ball = adapter.current_sphere(ctx)
        if cur_ball and custom_key and cur_ball ~= sphere_anchor.last_ball then
            sphere_skip = 0
        elseif cur_ball and (pressed or (not custom_key and cur_ball ~= sphere_anchor.last_ball)) then
            if blocked(ctx) then
                sphere_anchor, sphere_skip = nil, 0
                return sphere_prompt.hide()
            end
            if not custom_key or sphere_anchor.visible then
                handle_switch(ctx, cur_ball, blocked)
            end
            if sphere_jump then
                return
            end
        end
    end
    if sphere_skip == 0 then
        local inv = not blocked(ctx) and adapter.sphere_inventory(ctx)
        if not inv or #inv.owned == 0 then
            sphere_anchor, sphere_skip = { target = target }, 10
            return sphere_prompt.hide()
        end
        local now = os.clock()
        target = sphere_tracker:update(now, target)
        local choice = choose_sphere(target, inv, cfg)
        if choice then
            choice.manual = sphere_tracker:is_suppressed(target.id, now)
        end
        sphere_anchor = {
            target = target,
            choice = choice,
            loadout_id = inv.loadout_id,
            last_ball = inv.current,
            visible = choice ~= nil,
        }
        sphere_skip = 10
    else
        sphere_skip = sphere_skip - 1
    end
    if sphere_anchor and sphere_anchor.visible then
        sphere_anchor.visible = sphere_prompt.show(
            sphere_anchor.target,
            sphere_anchor.choice,
            lang,
            log,
            sphere_binding.caption,
            adapter.sphere_texture,
            controller and not custom_key
        )
    else
        sphere_prompt.hide()
    end
end

return smart
