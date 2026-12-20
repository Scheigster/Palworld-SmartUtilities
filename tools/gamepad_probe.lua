-- One bounded replay on the isolated desktop. No SU gameplay calls.
local new_gesture, dll, world, scenario, moving = ...
local adapter = require("SmartUtilities.ue4ss_adapter")
local session = require("SLib.session")
local hud = require("SLib.hud")
local shortcuts = require("SLib.shortcuts")
local sample = new_gesture()
local tag = FName("SU_GamepadProbe")
local keys = {y="Gamepad_FaceButton_Top", ls="Gamepad_LeftThumbstick", lb="Gamepad_LeftShoulder",
    lt="Gamepad_LeftTrigger", rb="Gamepad_RightShoulder"}
local plan = assert(({
    native = {{0,"y"}, {100,"y"}},
    tool = {{0,"y"}, {100,"y"}},
    wheel = {{0,"y"}, {1200,"y"}},
    mount = {{0,"y"}, {80,"lb"}, {160,"y"}, {230,"lb"}},
    air = {{0,"y"}, {80,"lb"}, {580,"lb"}, {640,"y"}},
    grapple = {{0,"y"}, {80,"lt"}, {160,"y"}, {470,"lt"}},
    simultaneous = {{0,"y"}, {0,"lt"}, {160,"y"}, {470,"lt"}},
    aim = {{0,"lt"}, {470,"lt"}},
    tap_ls = {{180,"ls"}, {270,"ls"}},
    hold_ls = {{180,"ls"}, {740,"ls"}},
    double_ls = {{180,"ls"}, {270,"ls"}, {420,"ls"}, {510,"ls"}},
    quick_ls = {{180,"ls"}, {180,"ls"}, {420,"ls"}, {420,"ls"}},
})[scenario])

local function event(name)
    return assert(package.loadlib(dll, name))(true) or false
end

local function wheel(pc)
    for _, widget in ipairs(FindAllOf("WBP_Ingame_WeaponChange_C") or {}) do
        if hud.owned(widget, pc) then return widget:IsActivated() end
    end
    error("Missing local weapon palette")
end

local function reserve(ctx, active)
    ctx.pawn.ShooterComponent:SetDisableChangeWeaponFlag(tag, active)
    ctx.pc:SetDisableThrowPalFlag(tag, active)
    ctx.pc:SetDisableAimInputFlag(tag, active)
    if not active then ctx.pc:SetDisableSelectingBulletFlag(tag, false) end
end

local function read(ctx)
    local frame = {wheel=wheel(ctx.pc), blocked=shortcuts.blocked(ctx, adapter.menu_open)}
    for id, name in pairs(keys) do
        frame[id] = shortcuts.held(ctx.pc, name)
        assert(frame[id] ~= nil, name)
    end
    frame.lb_ms = ctx.pc:GetInputKeyTimeDown({KeyName=FName(keys.lb)}) * 1000
    frame.tap = ctx.pc:WasInputKeyJustPressed({KeyName=FName(keys.y)})
    local stick = {KeyName=FName(keys.ls)}
    frame.ls_tap = not frame.ls and ctx.pc:WasInputKeyJustPressed(stick)
        and ctx.pc:WasInputKeyJustReleased(stick)
    frame.dash_hold = FindFirstOf("PalOptionSubsystem"):GetPadSettings().bIsDashHold
    assert(type(frame.dash_hold) == "boolean")
    return frame
end

local initial = assert(adapter.get_context())
assert(initial.world == world and initial.player == "0-0-0-1" and initial.pc:HasAuthority())
assert(event("ready") and adapter.movement(initial).riding == false)
local scope = assert(session.capture(initial, "holder_id", "box_id"))
local start = read(initial)
assert(not (start.blocked or start.wheel or start.y or start.lb or start.lt or start.rb or start.ls))
assert(not moving or (scenario:match("_ls$") and initial.pawn.CharacterMovement:IsWalking()))
local function held(ctx) return ctx.pawn.ShooterComponent:GetHasWeapon():GetFName():ToString() end
local result = {events={}, dash_hold=start.dash_hold, before=assert(adapter.selected_weapon_index(initial.pc)),
    held=held(initial), wheel=false, aim=false, swap=false, throw=false, seen={}}
assert(initial.holder:GetSpawnedOtomoID() == -1 and not initial.pawn.ShooterComponent:IsAiming())
local pressed, next_event, guarded, palette = {}, 1, false, false
local started = os.clock()
local function tick()
    local ctx = assert(adapter.get_context())
    assert(scope:matches(ctx) and event("ready"), "Session or desktop changed")
    local ms = math.floor((os.clock() - started) * 1000)
    assert(ms < 3500, "Replay timeout")
    local frame = read(ctx)
    frame.ms = ms
    assert(not frame.blocked, "Menu opened")
    for id in pairs(keys) do
        if frame[id] then result.seen[id] = true end
    end
    result.wheel = result.wheel or frame.wheel
    result.aim = result.aim or ctx.pawn.ShooterComponent:IsAiming()
    result.throw = result.throw or ctx.holder:GetSpawnedOtomoID() ~= -1
    result.after = assert(adapter.selected_weapon_index(ctx.pc))
    result.swap = result.swap or result.before ~= result.after or result.held ~= held(ctx)
    if scenario:match("_ls$") then
        if frame.ls_tap then result.seen.ls_tap = true end
        local sprint = ctx.pawn.CharacterMovement:IsSprint()
        if sprint ~= result.sprint or frame.ls ~= result.ls then
            result.sprint, result.ls = sprint, frame.ls
            table.insert(result.events, {ms=ms, sprint=sprint, ls=frame.ls})
        end
    end
    if scenario ~= "native" and scenario ~= "aim" then
        local intent = sample(frame)
        if guarded and not palette and (frame.lb or frame.lt) and not frame.wheel then
            ctx.pc:SetDisableSelectingBulletFlag(tag, true)
            palette = true
        end
        if intent then
            table.insert(result.events, {ms=ms, intent=intent})
            if intent == "reserve" then
                guarded = true
                reserve(ctx, true)
            elseif guarded and not (frame.y or frame.lb or frame.lt or frame.rb) then
                reserve(ctx, false)
                guarded = false
            end
        end
    end
    if moving then
        if ms < plan[#plan][1] + 230 then
            pressed.forward = true
            event("forward_down")
        else
            event("forward_up")
            pressed.forward = nil
        end
    end
    while plan[next_event] and ms >= plan[next_event][1] do
        local key = plan[next_event][2]
        local down = not pressed[key]
        if down and key == "lb" then assert(guarded and frame.y, "Missed Y reservation") end
        if down then pressed[key] = true end
        assert(event(key .. (down and "_down" or "_up")), "Slate rejected " .. key)
        if not down then pressed[key] = nil end
        next_event = next_event + 1
    end
    if ms >= plan[#plan][1] + 750 then
        assert(not (frame.y or frame.lb or frame.rb or frame.lt or frame.ls or guarded), "Stuck input")
        return true
    end
end

local function advance()
    local ok, done = pcall(tick)
    if not ok then
        result.error = tostring(done)
        for key in pairs(pressed) do pcall(event, key .. "_up") end
        local ctx = adapter.get_context()
        if guarded and scope:matches(ctx) then pcall(reserve, ctx, false) end
    elseif not done then
        return ExecuteInGameThreadWithDelay(16, advance)
    end
    result.finished = true
end
assert(not UEB.su_pad or UEB.su_pad.finished, "Replay already running")
UEB.su_pad = result
advance()
return true
