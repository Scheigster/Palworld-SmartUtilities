local json = require("SLib.json")
local pair = {}
pair.__index = pair

local version, ttl = 5, 4

-- Check the whole authority roster before offering a session to any player.
-- Even an unpaired controller may still own a container during a reconnect.
function pair.owners(contexts, world, require_inventory)
    local players, containers, objects, conflict = {}, {}, {}, {}
    local function claim(index, id, ctx)
        if not id then conflict[ctx] = true return end
        local previous = index[id]
        if previous then conflict[ctx], conflict[previous] = true, true end
        index[id] = ctx
    end
    for _, ctx in ipairs(contexts) do
        if ctx.world == world then
            claim(players, ctx.player, ctx)
            claim(containers, ctx.party_guid, ctx)
            claim(containers, ctx.box_guid, ctx)
            if require_inventory or ctx.loadout_guid or ctx.bag_guid then
                claim(containers, ctx.loadout_guid, ctx)
                claim(containers, ctx.bag_guid, ctx)
            end
            claim(objects, ctx.controller_id, ctx)
            claim(objects, ctx.holder_id, ctx)
            claim(objects, ctx.pawn_id, ctx)
            claim(objects, ctx.token, ctx)
            claim(objects, ctx.box_id, ctx)
        end
    end
    for ctx in pairs(conflict) do
        if ctx.player then players[ctx.player] = nil end
    end
    return players
end

-- A worker RPC may still arrive after the pairing socket has gone away.
-- Cover the approval lifetime and the client's 2.1 s observation window.
function pair.worker_guard()
    local until_time = {}
    return function(now, workplace, index, incoming, outgoing)
        if not workplace or math.type(index) ~= "integer" then return false end
        for key, expiry in pairs(until_time) do
            if now > expiry then until_time[key] = nil end
        end
        local slot = workplace .. "/" .. index
        if until_time[slot] or until_time[incoming] or until_time[outgoing] then return false end
        local expiry = now + ttl + 3
        until_time[slot] = expiry
        if incoming then until_time[incoming] = expiry end
        if outgoing then until_time[outgoing] = expiry end
        return true
    end
end

-- A proposal only asks the server to inspect its own slots. The game still
-- authenticates and performs every move through its native RPC.
function pair.new(config, role, channel)
    assert(role == "client" or role == "server")
    assert(type(config.world) == "string" and #config.world == 32 and config.world:match("^%x+$"))
    assert(type(config.player) == "string" and config.player:match("^%-?%d+%-%-?%d+%-%-?%d+%-%-?%d+$"))
    assert(channel)
    assert(config.world ~= string.rep("0", 32) and config.player ~= "0-0-0-0")
    assert(config.retire == nil or type(config.retire) == "boolean")
    assert(config.progression == nil or config.progression == "free" or config.progression == "milestones")
    return setmetatable({config=config, role=role, channel=channel, sequence=0}, pair)
end

function pair.policy(cfg)
    local flags = {}
    for _, name in ipairs({"utility_pals","utility_tools","require_saddle","allow_hybrid_mounts",
        "block_in_arena","block_utility_mount_attacks","force_utility_peaceful_order",
        "exclude_utility_bonuses","block_utility_work"}) do
        flags[#flags+1] = cfg[name] and "1" or "0"
    end
    return table.concat(flags)
end

function pair.profiles(config)
    assert(config.role=="client" or config.role=="server" or config.role=="host")
    local profiles, keys, count = {}, {}, 0
    local players = config.players
    if not players then players = {[config.player]=config.key} end
    for player,key in pairs(players) do
        assert(type(key)=="string" and #key==32 and key:match("^%x+$") and not keys[key])
        local profile = {player=player, key=key, world=config.world, retire=config.retire,
            progression=config.progression, policy=config.policy}
        pair.new(profile, "server", {})
        profiles[player], keys[key], count = profile, true, count+1
    end
    assert(count > 0 and count <= 8)
    if config.role ~= "server" then assert(profiles[config.player]) end
    if config.role == "client" then assert(count == 1) end
    return profiles
end

-- Authenticate the socket before decoding any peer-controlled JSON. A new
-- socket always gets a new channel, even when Windows reuses its slot.
function pair.network(net, profiles, server)
    local network = {channels={}}
    local sockets = {}
    local function attach(i, profile)
        local channel = {player=profile.player, key=profile.key}
        function channel:send(data)
            if sockets[i] ~= self then return false end
            return net:send(i,json.encode(data),self.key)
        end
        network.channels[profile.player], sockets[i] = channel, channel
        return channel
    end
    local function disconnect(i)
        local channel = sockets[i]
        if channel then
            channel.closed, channel.data = true, nil
            network.channels[channel.player], sockets[i] = nil, nil
        end
    end
    local function poll(i)
        if not net:connected(i) then return disconnect(i) end
        if net:fresh(i) then
            disconnect(i)
            if not server then
                local _, profile = next(profiles)
                assert(net:send(i,"SU5",profile.key))
                attach(i, profile)
            end
        end
        local channel = sockets[i]
        if not channel and net:ready(i) then
            assert(server)
            for player, profile in pairs(profiles) do
                if net:receive(i,profile.key) == "SU5" then
                    assert(not network.channels[player])
                    channel = attach(i, profile)
                    break
                end
            end
            assert(channel)
        end
        if channel then
            for _=1,4 do
                if not net:ready(i) then break end
                channel.data = json.decode(assert(net:receive(i,channel.key)))
            end
        end
    end
    function network:poll()
        net:poll()
        for i=1,net.count do
            if not pcall(poll,i) then
                disconnect(i)
                net:drop(i)
            end
        end
    end
    return network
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

local function read(data, config, now)
    if valid(data) and data.policy == config.policy and data.world == config.world and data.player == config.player
        and data.retire == (config.retire == true) and data.progression == (config.progression or "milestones")
        and now >= data.time and now - data.time <= ttl then return data end
end

local function write(self, ctx, now, session, ready, client, answer)
    local data = { policy = self.config.policy, retire = self.config.retire == true, progression = self.config.progression or "milestones",
        world = ctx.world, player = ctx.player, party_guid = ctx.party_guid,
        box_guid = ctx.box_guid, session = session, time = now, version = version, ready = ready }
    if self.role == "client" then data.hand = self.hand end
    if self.role == "server" and ready then data.weapon = self.weapon end
    data.client, data.answer, data.proposal = client, answer, self.proposal
    return self.channel:send(data)
end

local function identify(self, ctx, now, session)
    local owner = table.concat({ctx.controller_id, ctx.token, ctx.box_id, ctx.holder_id or 0,
        ctx.party_guid, ctx.box_guid, ctx.loadout_guid or "", ctx.bag_guid or "", session}, "/")
    if self.owner ~= owner or now < self.last or now - self.last > ttl then
        self.sequence = self.sequence + 1
        self.owner = owner
        self.session = table.concat({now, math.random(0, 0x7fffffff), self.sequence}, "/")
        self.proposal, self.answer, self.decision, self.stow = nil, nil, nil, nil
        self.weapon, self.recovery_until = nil, nil
    end
    self.last = now
end

function pair:announce(ctx, now, validate)
    if self.role ~= "server" or ctx.world ~= self.config.world or ctx.player ~= self.config.player then return false end
    identify(self, ctx, now, "server")
    local ack = read(self.channel.data, self.config, now)
    local ready = same(ack, ctx) and ack.session == self.session and type(ack.client) == "string" or false
    local answer
    if ready and validate and type(ack.proposal) == "table" and math.type(ack.proposal.id) == "integer"
        and math.type(ack.proposal.time) == "integer" and ack.proposal.time <= ack.time
        and now - ack.proposal.time <= ttl then
        local id = ack.proposal.id
        if not self.decision or self.decision.client ~= ack.client or id > self.decision.id then
            self.decision = {id=id, client=ack.client, allowed=false}
            self.decision.allowed = validate(ack.proposal) == true
        end
        if id == self.decision.id then answer = self.decision end
    end
    self.hand = ready and ack.hand or nil
    return write(self, ctx, now, self.session, ready, ready and ack.client or nil, answer) and ready
end

function pair:offer(now)
    if self.role == "client" then return read(self.channel.data, self.config, now) end
end

function pair:stowed(loadout, index, tool)
    if not self.ready or self.role ~= "client" then return end
    self.sequence = self.sequence + 1
    self.stow = {id=self.sequence, loadout=loadout, index=index, tool=tool, time=self.last}
end

function pair:accept(ctx, offer, now, empty)
    local was_ready = self.ready
    self.ready, self.hand, self.answer, self.weapon = false, nil, nil, nil
    if self.role ~= "client" or not read(offer, self.config, now) or not same(ctx, offer) then
        self.owner, self.proposal, self.stow = nil, nil, nil
        return false
    end
    identify(self, ctx, now, offer.session)
    if self.proposal and now - self.proposal.time > ttl then self.proposal = nil end
    local stow = self.stow
    if stow and empty and empty.index == stow.index and empty.loadout == stow.loadout
        and now >= stow.time and now - stow.time <= 1 then
        self.hand = stow
    else
        self.stow = nil
    end
    local ready = write(self, ctx, now, offer.session, true, self.session)
        and offer.ready == true and offer.client == self.session
    self.ready = ready
    if ready then self.weapon = offer.weapon end
    if was_ready and not ready then
        self.proposal, self.stow = nil, nil
    end
    self.answer = ready and self.proposal and offer.answer or nil
    return ready
end

function pair:request(step)
    if self.role ~= "client" or self.channel.closed or not self.ready or self.proposal then return end
    self.sequence = self.sequence + 1
    self.answer = nil
    self.proposal = { id = self.sequence, time = self.last, party = step.party, other_party = step.other_party,
        box = step.box, worker = step.worker, workplace = step.workplace, home = step.home, other = step.other,
        loadout = step.loadout, bag = step.bag, incoming = step.incoming, outgoing = step.outgoing }
    return self.sequence
end

function pair:result(id, now)
    if self.channel.closed then
        self.ready, self.answer, self.proposal = false, nil, nil
        return false
    end
    if self.ready and self.proposal and self.proposal.id == id
        and type(self.answer) == "table" and self.answer.id == id and self.answer.client == self.session then
        now = now or self.last
        local allowed = self.answer.allowed == true and now >= self.last and now - self.proposal.time <= ttl
        self.proposal, self.answer = nil, nil
        return allowed
    end
end

return pair
