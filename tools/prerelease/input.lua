-- One GameThread request encodes a position without depending on the host's Lua ABI.
return function(event, x, y)
    assert(math.type(x) == "integer" and x > 0 and x < 16384)
    assert(math.type(y) == "integer" and y >= 0 and y < 16384)
    assert(event("point_begin"))
    for shift = 27, 0, -1 do
        assert(event((((x << 14) | y) >> shift) & 1 == 1 and "point_one" or "point_zero"))
    end
    return event("point_move")
end
