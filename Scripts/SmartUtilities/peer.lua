local peer = {}

function peer.open(root, server)
    local function export(name)
        return assert(package.loadlib(root .. "/Scripts/SmartUtilities/Peer.dll", "su_" .. name))
    end
    local net = { poll=export("poll"), close=export("close"), count=server and 8 or 1 }
    local fresh, drop, ready = export("fresh"), export("drop"), export("ready")
    local send, verify, read, consume = export("send"), export("verify"), export("read"), export("consume")
    local select_slot, put = {}, {}
    for i=1,net.count do select_slot[i] = export("slot" .. (i-1)) end
    for i=0,15 do put[i] = export("put" .. i) end
    local function write(data)
        for i=1,#data do
            local byte = data:byte(i)
            assert(put[byte >> 4](true) and put[byte & 15](true))
        end
    end
    local function digit()
        return read(15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0)
    end
    function net:connected(i) return select_slot[i](true) end
    function net:fresh(i) return self:connected(i) and fresh(true) end
    function net:ready(i) return self:connected(i) and ready(true) end
    function net:drop(i)
        select_slot[i](true)
        drop()
    end
    function net:send(i, data, key)
        if #key ~= 32 or #data > 2048 or not self:connected(i) then return false end
        write(key)
        write(data)
        return send(true)
    end
    function net:receive(i, key)
        if not self:ready(i) or #key ~= 32 then return end
        write(key)
        if not verify(true) then return end
        local bytes = {}
        while true do
            local hi = digit()
            if not hi then break end
            bytes[#bytes+1] = string.char(hi * 16 + digit())
        end
        consume()
        return table.concat(bytes)
    end
    assert(export(server and "server" or "client")(true), "Loopback transport unavailable")
    return net
end

return peer
