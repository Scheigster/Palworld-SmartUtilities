local adapter = require("SmartUtility.ue4ss_adapter")
local inventory = require("SmartUtility.pouch_inventory")
local input = require("SmartUtility.pouch_input")
local session = {}
session.__index = session

local modules = { "guard", "weight", "cycle", "capture", "ingredient", "workshop", "gain" }

local function identity(ctx)
    if adapter.pouch_solo(ctx) then
        return table.concat({ctx.world, ctx.player, ctx.token, ctx.controller_id, ctx.pawn_id, ctx.box_id}, ":")
    end
end

function session.new(call, cfg, publish, report)
    return setmetatable({ call = call, cfg = cfg, publish = publish, report = report, started = {} }, session)
end

function session:close(keep_guard)
    if self.ui then self.ui:close() end
    self.ui, self.key, self.auto, self.first = nil, nil, nil, nil
    adapter.set_sphere_stock_reader(nil)
    self.publish(false)
    for i = #self.started, 1, -1 do
        local module = self.started[i]
        if keep_guard and module == "guard" then break end
        local ok, stopped = pcall(self.call, module, "stop")
        if not ok or not stopped then
            self.failed = true
            self.report("Cannot stop " .. module)
        else
            table.remove(self.started, i)
        end
    end
end

function session:fail(reason)
    self.failed = true
    self:close(true)
    self.report(tostring(reason))
end

local function check(self, module, action)
    assert(self.call(module, action), module .. "." .. action)
end

local function ready(self, ctx)
    if self.failed or not self.key or self.key ~= identity(ctx) or not self.call("owner", "ready") then return end
    for _, module in ipairs(modules) do
        if not self.call(module, "ready") then return end
    end
    return self.key
end

local function settings(self)
    local ui = self.ui
    if ui and ui:busy() then return end
    local auto, first = self.cfg.sphere_pouch_auto_store, self.cfg.sphere_pouch_consume_first
    if self.first ~= first then check(self, "capture", first and "child_first" or "bag_first") end
    if self.auto ~= auto then check(self, "gain", auto and "enable" or "disable") end
    self.first, self.auto = first, auto
end

local function refresh(self, allowed)
    local equipped = inventory.configure(adapter, allowed)
    check(self, "weight", "refresh")
    check(self, "cycle", "refresh")
    adapter.set_sphere_stock_reader(equipped and inventory.stock_reader(adapter, allowed) or nil)
end

local function start(self, key)
    self.key = key
    for _, module in ipairs(modules) do
        check(self, module, module == "gain" and "listen" or "start")
        self.started[#self.started + 1] = module
    end
    local function allowed(ctx) return ready(self, ctx) end
    local function changed(_, err)
        if err then return self:fail(err) end
        local ok, reason = pcall(refresh, self, allowed)
        if not ok then self:fail(reason) end
    end
    settings(self)
    refresh(self, allowed)
    self.ui = input.solo(allowed, changed)
    self.publish(true)
end

function session:sync(ctx)
    if self.failed then
        if not ctx and #self.started > 0 then self:close() end
        return
    end
    local key = identity(ctx)
    if self.key and self.key ~= key then self:close() end
    if not key or self.failed then return end
    local ok, reason = pcall(function()
        if not self.key then
            if self.call("owner", "available") then start(self, key) end
        else
            assert(ready(self, ctx), "Pouch session changed")
            settings(self)
        end
    end)
    if not ok then return self:fail(reason) end
    return self.ui
end

-- The distribution contains no lab DLLs. Only a pre-armed owner can authorize a session.
function session.open(root, cfg, publish, report)
    local path = root .. "/PouchLab/"
    local file = io.open(path .. "owner.dll", "rb")
    if not file then return end
    file:close()
    local exports = {}
    local function call(module, action)
        local name = "su_" .. module .. "_" .. action
        if not exports[name] then exports[name] = assert(package.loadlib(path .. module .. ".dll", name)) end
        return exports[name](true) == true
    end
    return session.new(call, cfg, publish, report)
end

return session
