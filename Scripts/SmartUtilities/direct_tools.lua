local slots = require("SmartUtilities.tool_slots")
local function new(adapter, notify, fail)
    local direct = {}
    local active
    local selection_delays = { 40, 60, 150, 250, 250 }

    function direct.clear()
        active = nil
    end

    function direct.current()
        return active
    end

    local function native_return(s)
        if s.index >= 0 and s.index < s.unlocked then
            return { index = s.index, id = s.selected }
        end
        if active and active.address == s.address and active.id == s.selected then
            return active.previous
        end
        -- A new session may start without a selected index. Palworld represents
        -- bare hands by selecting an empty unlocked slot and ignores index -1.
        for i = 0, s.unlocked - 1 do
            if not s.items[i].id then
                return { index = i }
            end
        end
        if s.index >= 6 then
            return { index = 0, id = s.items[0].id }
        end
    end

    local function watch(s, index, previous)
        active =
            { address = s.address, unlocked = s.unlocked, index = index, id = s.items[index].id, previous = previous }
    end

    function direct.resume(s, rec)
        local role = slots.list[s.index - 5]
        local item = s.items[s.index]
        if
            not role
            or not item
            or not item.id
            or s.selected ~= item.id
            or rec.slots[tostring(s.index)] ~= item.id
            or not slots.accepts(role.key, item.name)
        then
            return
        end
        local previous = rec.return_to
        if not previous or previous.index >= s.unlocked or s.items[previous.index].id ~= previous.id then
            previous = native_return(s)
        end
        if not adapter.tool_actor_ready(s, s.index) then
            local ok, err = adapter.prepare_tool(s, s.index)
            if not ok then
                return false, err
            end
        end
        watch(s, s.index, previous)
        return true
    end

    local function matches(s, index, id)
        return s.index == index
            and s.items[index].id == id
            and s.selected == id
            and s.held == id
            and (id ~= nil or slots.unarmed(s))
    end

    function direct.sample(pc)
        if not active or not pc then
            return
        end
        local index = adapter.selected_weapon_index(pc)
        if not index or index == active.index then
            return
        end
        local previous = active
        direct.clear()
        -- Scrolling from an extra index can land on another extra slot, even
        -- though the native cycle normally wraps inside the unlocked range.
        if index < previous.unlocked or index >= 10 then
            return
        end
        local ctx = adapter.get_context()
        local s = ctx and adapter.tool_snapshot(ctx)
        if
            not s
            or not s.direct
            or s.address ~= previous.address
            or s.index ~= index
            or s.unlocked ~= previous.unlocked
            or slots.activity_blocked(s, "tool_auto_stow")
            or adapter.menu_open(ctx)
        then
            return
        end
        adapter.select_direct(s, index > previous.index and 0 or s.unlocked - 1)
    end

    function direct.select(s, target, confirm, done, remember)
        local previous = native_return(s)
        if not previous then
            return notify("tool_no_previous")
        end
        if not target or target < 0 then
            target = previous.id and slots.native(s, previous.id) or previous.index
            if s.items[target].id ~= previous.id then
                return notify("tool_no_previous")
            end
        end
        local expected = s.items[target].id
        local function unchanged(now)
            return now.index == s.index
                and now.selected == s.selected
                and now.held == s.held
                and (s.selected or slots.unarmed(now))
                and now.items[target].id == expected
        end
        local function choose(now)
            if not unchanged(now) then
                return notify("tool_recovery")
            end
            if target >= 6 and remember and not remember(previous) then
                return fail("Cannot save tool return slot")
            end
            local ok, err = adapter.select_direct(now, target)
            if not ok then
                return fail(err)
            end
            direct.clear()
            if target >= 6 then
                watch(s, target, previous)
            end
            return confirm(
                function(after)
                    return matches(after, target, expected)
                end,
                done,
                function(after)
                    if
                        target >= 6
                        and after.index == target
                        and after.selected == expected
                        and not after.held
                        and after.items[previous.index].id == previous.id
                    then
                        local restored, issue = adapter.select_direct(after, previous.index)
                        if not restored then
                            return fail(issue)
                        end
                        direct.clear()
                    end
                    return fail("Tool hand not confirmed")
                end,
                selection_delays
            )
        end
        if target < 6 or adapter.tool_actor_ready(s, target) then
            return choose(s)
        end
        local ok, err = adapter.prepare_tool(s, target)
        if not ok then
            return fail(err)
        end
        return confirm(
            function(after)
                return unchanged(after) and adapter.tool_actor_ready(after, target)
            end,
            choose,
            function()
                fail("Tool actor not ready")
            end,
            selection_delays
        )
    end

    return direct
end
return { new = new }
