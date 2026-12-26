local adapter = require("SmartUtilities.ue4ss_adapter")
local log = require("SmartUtilities.log").write
local prompt = require("SmartUtilities.resource_prompt")
local resource = require("SmartUtilities.resource_target")
local cone_cosine = {}
for _, angle in ipairs({ 60, 75, 90, 105, 120, 135 }) do
    cone_cosine[angle] = math.cos(math.rad(angle))
end

local function new(tools)
    local suggestion = {}

    local moving_skip, idle_skip, menu_skip = 8, 12, 8
    -- Scans between two reads of the loadout for the same resource.
    local loadout_scans = 3
    -- Neighbours compete in degrees away from the camera. Trunks are tall, so height counts less.
    local pitch_weight = 0.25
    local degrees_per_cm = 0.02
    local switch_degrees = 4

    local tracker = require("SLib.targets").new({
        same = resource.same,
        grace = 0.4,
        delay = 0.2,
        challenge = function(current, best)
            return current.distance > resource.reach_cm or best.score > current.score + switch_degrees
        end,
    })
    -- Leave the first sample to the native sphere gauge binding.
    local current, skip = nil, 1
    local weapon
    local pose, idle
    -- A pending fishing discovery. The value tells whether to include salvage barrels.
    local discover

    local function pause(samples)
        current, skip = nil, samples
        tracker:reset()
    end

    function suggestion.reset()
        pause(1)
        pose, idle, discover = nil, nil, nil
        adapter.clear_resource_cache()
        prompt.reset()
    end

    local function facing(view, point)
        local x, y = point.X - view.player.X, point.Y - view.player.Y
        local length = math.sqrt(x * x + y * y)
        if length < 1 then
            return 1
        end
        if not view.forward_x then
            local yaw = math.rad(view.yaw)
            view.forward_x, view.forward_y = math.cos(yaw), math.sin(yaw)
        end
        return (x * view.forward_x + y * view.forward_y) / length
    end

    local function off_camera(camera, rotation, point)
        local x, y, z = point.X - camera.X, point.Y - camera.Y, point.Z - camera.Z
        local yaw = math.deg(math.atan(y, x)) - rotation.Yaw
        local pitch = math.deg(math.atan(z, math.sqrt(x * x + y * y))) - rotation.Pitch
        yaw, pitch = (yaw + 180) % 360 - 180, (pitch + 180) % 360 - 180
        return math.abs(yaw) + pitch_weight * math.abs(pitch)
    end

    -- The body decides which resources qualify, so turning away leaves the key to the mount.
    -- The camera only ranks the ones that do.
    local function rate(item, view, same, distance)
        distance = distance or resource.distance(view.player, item.point)
        local half_angle = distance <= 200 and 120 or distance <= 350 and 90 or 60
        if same then
            half_angle = half_angle + 15
        end
        if
            distance > (same and resource.retain_cm or resource.reach_cm)
            or facing(view, item.point) + 1e-6 < cone_cosine[half_angle]
        then
            return
        end
        return {
            id = item.id,
            key = item.key,
            role = item.role,
            point = item.point,
            kind = item.kind,
            distance = distance,
            score = -off_camera(view.camera, view.rotation, item.point) - degrees_per_cm * distance,
            actionable = distance <= resource.reach_cm,
        }
    end

    local function nearby(ctx, view, report, aim)
        local items, invalid, incomplete = adapter.nearby_resources(view, report)
        view.forward_x, view.forward_y = nil, nil
        local candidates, visible, blocked, count = {}, 0, 0, #items
        for _, item in ipairs(items) do
            local rating = rate(item, view, resource.same(tracker.current, item), item.scan_distance)
            if not rating and not report then
                invalid[item.id] = "outside_cone"
                goto continue
            end
            local sight, hit_component = adapter.resource_sight(view, item)
            local status = sight
            if sight == "no_contact" or sight == "hidden" then
                count = count - 1
                invalid[item.id] = sight
            elseif sight == "blocked" then
                blocked = blocked + 1
                invalid[item.id] = sight
            elseif adapter.resource_on_screen(ctx, view, item.point) then
                status = "visible"
                visible = visible + 1
                if rating then
                    candidates[#candidates + 1] = rating
                else
                    invalid[item.id] = "outside_cone"
                end
            else
                status = "offscreen"
            end
            if report then
                report(
                    "Nearby candidate: id=%s kind=%s distance=%.0f cm score=%s status=%s trace=%s actor=%s component=%s",
                    tostring(item.key or item.id),
                    item.kind,
                    rating and rating.distance or resource.distance(view.player, item.point),
                    rating and string.format("%.1f", rating.score) or "-",
                    status,
                    sight,
                    item.actor_class or "-",
                    hit_component or "-"
                )
            end
            ::continue::
        end
        local now = os.clock()
        local target = tracker:select(now, candidates, invalid, function(item)
            -- Only a missing target retained during the grace period still has its previous score.
            if item == tracker.current then
                return rate(item, view, true)
            end
            return item
        end)
        if report then
            report(
                "Nearby resources: count=%d visible=%d selected=%s actionable=%s incomplete=%s",
                count,
                visible,
                tostring(target and (target.key or target.id)),
                tostring(target and target.actionable),
                tostring(incomplete)
            )
        end
        if aim then
            aim.count = count
            if target then
                aim.kind, aim.distance, aim.age = target.kind, target.distance, now - target.since
            elseif count > 0 and visible == 0 then
                aim.reason = blocked == count and "aim_blocked" or "aim_offscreen"
            end
        end
        return target, not incomplete or #items > 0
    end

    local function scan(ctx, report, aim, background)
        local view = adapter.resource_view(ctx)
        if not view then
            return
        end
        if not view.on_foot then
            tracker:reset()
            if not view.riding then
                if aim then
                    aim.reason = "aim_on_foot"
                end
                return
            end
        end
        if background then
            local player, rotation = view.player, view.rotation
            idle = pose
                and pose.x == player.X
                and pose.y == player.Y
                and pose.z == player.Z
                and pose.pitch == rotation.Pitch
                and pose.yaw == rotation.Yaw
            pose = { x = player.X, y = player.Y, z = player.Z, pitch = rotation.Pitch, yaw = rotation.Yaw }
        end
        local scanned = false
        if view.on_foot then
            local ok, target, complete = pcall(nearby, ctx, view, report, aim)
            if ok then
                if target then
                    return target
                end
                scanned = complete
            elseif report then
                report("Nearby scan unavailable: %s", tostring(target))
            end
        end
        -- Only fishing, diagnostics and the direct fallback still need the camera ray.
        local ray = adapter.camera_ray(ctx, view, report)
        local land_fallback = view.on_foot and not scanned
        if ray.contact and (land_fallback or (report and aim and not aim.reason)) then
            local direct = adapter.ray_resource(view, ray, report, aim)
            if land_fallback and direct then
                return direct
            end
            if direct and aim then
                aim.reason = "aim_none"
            end
        end
        local fishing, missing = adapter.fishing_target(ctx, view, ray, report, background)
        if view.riding and not fishing and aim and aim.kind ~= "water" then
            aim.kind, aim.reason = nil, "tool_riding"
        end
        return fishing, missing
    end

    local function select(ctx, report, aim, background)
        local ok, target, missing = pcall(scan, ctx, report, aim, background)
        if not ok then
            if aim then
                aim.kind, aim.reason = nil, "aim_failed"
            end
            if report then
                report("Tool aim failed: %s", tostring(target))
            end
            target, missing = nil, nil
        end
        if missing ~= nil then
            discover = missing
            return
        end
        if not resource.same(current, target) then
            current = target and { id = target.id, key = target.key, role = target.role }
        end
        if target then
            current.point, current.distance = target.point, target.distance
        end
        return target
    end

    local function refreshed(ctx, blocked)
        local fresh = adapter.get_context()
        return fresh and not blocked(fresh) and fresh.box_id == ctx.box_id and fresh
    end

    -- Pass no context to pause. Returns true when this sample already paid for a world read.
    function suggestion.sample(ctx, cfg, lang, blocked, controller)
        if not ctx then
            pause(1)
            pose, idle, discover = nil, nil, nil
            return prompt.hide()
        end
        if current then
            -- The loadout read waits for a tick without a world scan. The selector alone is cheap.
            local index = adapter.selected_weapon_index(ctx.pc)
            if index ~= weapon then
                weapon, current.refresh = index, 0
            end
        end
        local busy = false
        if discover ~= nil then
            local fresh = refreshed(ctx, blocked)
            if fresh then
                adapter.refresh_fishing(fresh, discover)
            end
            discover, busy = nil, true
        elseif skip == 0 then
            if adapter.cursor_menu_open(ctx) then
                pause(menu_skip)
                return prompt.hide()
            end
            select(ctx, nil, nil, true)
            busy = true
            if discover == nil then
                skip = idle and idle_skip or moving_skip
                if current then
                    current.refresh = (current.refresh or 1) - 1
                end
            end
        else
            skip = skip - 1
            if current and current.refresh and current.refresh <= 0 then
                local fresh = refreshed(ctx, blocked)
                local ready, reason, resolved = tools.can_draw(fresh and adapter.tool_snapshot(fresh), current.role)
                current.ready = ready
                current.draw_kind = resolved and resolved.kind
                current.refresh, busy = reason == "aim_wait" and 1 or loadout_scans, true
            end
        end
        -- Reproject every input sample independently of the slower world scan.
        if current and current.ready then
            prompt.show(ctx.pc, current, lang, log, cfg.caption, controller)
        else
            prompt.hide()
        end
        return busy
    end

    -- Reads the world again. Returns nothing while the matching tool is already in hand.
    function suggestion.target(ctx, state, pressed)
        -- A fishing target can leave the actor list before its cached UObject becomes invalid.
        if pressed and pressed.role == "rod" then
            adapter.clear_resource_cache()
        end
        local target = select(ctx)
        if not target then
            return
        end
        local ready, reason = tools.can_draw(state or adapter.tool_snapshot(ctx), target.role)
        if reason == "aim_held" then
            return
        end
        return target, ready
    end

    -- The controller only reserves its button for a suggestion the player can see.
    function suggestion.offered(ctx, state)
        if not current or not current.ready then
            return
        end
        local target, ready = suggestion.target(ctx, state, current)
        if ready and target and target.actionable ~= false then
            return target
        end
    end

    -- Returns the role to draw, then whether the press belongs to the suggestion.
    -- A target lost or changed since the press consumes it without drawing.
    function suggestion.release(ctx, pressed)
        local target = suggestion.target(ctx, nil, pressed)
        if pressed and not resource.same(pressed, target) then
            return nil, true
        end
        if target then
            return target.actionable ~= false and target.role or nil, true
        end
        return nil, false
    end

    function suggestion.report(ctx)
        local aim = {}
        return select(ctx, log, aim), aim
    end

    return suggestion
end
return { new = new }
