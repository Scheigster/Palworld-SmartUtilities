local adapter = require("SmartUtilities.ue4ss_adapter")
local function observe_party(ctx)
    local snapshot = assert(adapter.snapshot(ctx, false), "Unreadable party")
    assert(snapshot.size == 9 and #snapshot.party == 9, "Expected nine party slots")
    local ids = {}
    for i, pal in ipairs(snapshot.party) do
        assert(pal.slot_index == i - 1, "Unexpected party slot")
        ids[i] = assert(pal.stable_id)
    end
    return { party = ids }
end
return { observe_party = observe_party, get_context = adapter.get_context, menu_open = adapter.menu_open }
