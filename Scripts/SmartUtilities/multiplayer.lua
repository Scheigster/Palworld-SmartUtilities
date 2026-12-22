local journal = require("SLib.journal")
local pair = {}
pair.__index = pair

local version, ttl = 3, 4

-- A proposal only asks the server to inspect its own slots. The game still
-- authenticates and performs every move through its native RPC.
function pair.new(config, role)
    assert(role == "client" or role == "server")
    assert(type(config.world) == "string" and #config.world == 32 and config.world:match("^%x+$"))
    assert(type(config.player) == "string" and config.player:match("^%-?%d+%-%-?%d+%-%-?%d+%-%-?%d+$"))
    assert(type(config.directory) == "string" and config.directory ~= "")
    assert(config.world ~= string.rep("0", 32) and config.player ~= "0-0-0-0")
    assert(config.retire == nil or type(config.retire) == "boolean")
    assert(config.progression == nil or config.progression == "free" or config.progression == "milestones")
    local prefix = config.directory .. "/v" .. version .. "-" .. config.world .. "-" .. config.player
    return setmetatable({ config = config, role = role, sequence = 0,
        server = prefix .. "-server.json", client = prefix .. "-client.json" }, pair)
end

local function valid(data)
    return type(data) == "table" and data.version == version and math.type(data.time) == "integer"
        and type(data.session) == "string" and type(data.party_guid) == "string"
        and type(data.box_guid) == "string"
end

local function same(a, b)
    return a and b and a.world == b.world and a.player == b.player
        and a.party_guid == b.party_guid and a.box_guid == b.box_guid
end

local function read(path, config, now)
    local ok, data = pcall(journal.read, path)
    if ok and valid(data) and data.world == config.world and data.player == config.player
        and data.retire == (config.retire == true) and data.progression == (config.progression or "milestones")
        and now >= data.time and now - data.time <= ttl then return data end
end

local function write(self, ctx, now, session, ready, client, answer)
    local data = { retire = self.config.retire == true, progression = self.config.progression or "milestones",
        world = ctx.world, player = ctx.player, party_guid = ctx.party_guid,
        box_guid = ctx.box_guid, session = session, time = now, version = version, ready = ready }
    data.client, data.answer, data.proposal = client, answer, self.proposal
    return journal.save(self[self.role], data, valid)
end

local function identify(self, ctx, now, session)
    local owner = table.concat({ctx.controller_id, ctx.token, ctx.box_id, session}, "/")
    if self.owner ~= owner or now < self.last or now - self.last > ttl then
        self.sequence = self.sequence + 1
        self.owner = owner
        self.session = table.concat({now, math.random(0, 0x7fffffff), self.sequence}, "/")
        self.proposal, self.answer = nil, nil
    end
    self.last = now
end

function pair:announce(ctx, now, validate)
    if self.role ~= "server" or ctx.world ~= self.config.world or ctx.player ~= self.config.player then return false end
    identify(self, ctx, now, "server")
    local ack = read(self.client, self.config, now)
    local ready = same(ack, ctx) and ack.session == self.session and type(ack.client) == "string" or false
    local answer
    if ready and validate and type(ack.proposal) == "table" and math.type(ack.proposal.id) == "integer"
        and math.type(ack.proposal.time) == "integer" and ack.proposal.time <= ack.time
        and now - ack.proposal.time <= ttl then
        answer = { id = ack.proposal.id, allowed = validate(ack.proposal) == true }
    end
    return write(self, ctx, now, self.session, ready, ready and ack.client or nil, answer) and ready
end

function pair:offer(now)
    if self.role == "client" then return read(self.server, self.config, now) end
end

function pair:accept(ctx, offer, now)
    if self.role ~= "client" or not valid(offer) or not same(ctx, offer)
        or offer.world ~= self.config.world or offer.player ~= self.config.player
        or now < offer.time or now - offer.time > ttl then return false end
    identify(self, ctx, now, offer.session)
    if self.proposal and now - self.proposal.time > ttl then self.proposal = nil end
    local ready = write(self, ctx, now, offer.session, true, self.session)
        and offer.ready == true and offer.client == self.session
    self.answer = ready and self.proposal and offer.answer or nil
    return ready
end

function pair:request(step)
    if self.role ~= "client" or not self.session then return end
    self.sequence = self.sequence + 1
    self.answer = nil
    self.proposal = { id = self.sequence, time = self.last, party = step.party, other_party = step.other_party,
        box = step.box, worker = step.worker, home = step.home, other = step.other,
        loadout = step.loadout, bag = step.bag, incoming = step.incoming, outgoing = step.outgoing }
    return self.sequence
end

function pair:result(id)
    if type(self.answer) == "table" and self.answer.id == id then
        self.proposal = nil
        return self.answer.allowed == true
    end
end

return pair
