#pragma once
#include "pouch_stock.hpp"

namespace pouch {
struct Item { Name type; Identity identity; int count; float condition; };
struct Change { Item item; SlotId slot, other; };
static_assert(sizeof(Item) == 48 && sizeof(Change) == 88 && offsetof(Change, slot) == 48);
using Plan = uint8_t(*)(Object, const Guid*, const Array<Item>*, const Array<Stack>*, Array<Change>*, Array<uint8_t>*);

struct Expected { SlotId slot; int remaining; };
constexpr int maxCosts = 1025;

inline bool matchesPlan(Array<Change> changes, const Expected* expected, int count, Name type) {
    if (count < 1 || count > maxCosts || !expected || !type || !changes.data
        || changes.size != count || changes.capacity < count) return false;
    std::array<bool, maxCosts> seen{};
    for (int i = 0; i < count; ++i) {
        const auto& change = changes.data[i];
        int j = 0;
        while (j < count && (expected[j].slot.container != change.slot.container
            || expected[j].slot.index != change.slot.index)) ++j;
        if (j == count || seen[j] || expected[j].remaining < 0 || expected[j].remaining != change.item.count
            || change.item.identity != Identity{} || change.item.type != (change.item.count ? type : Name{})) return false;
        seen[j] = true;
    }
    return true;
}

enum class CostResult { Rejected, Uncertain, Confirmed };
template<class Apply, class Confirm> CostResult commitCosts(bool ready, Apply apply, Confirm confirm) {
    if (!ready) return CostResult::Rejected;
    apply();
    return confirm() ? CostResult::Confirmed : CostResult::Uncertain;
}

// The server first builds a change list for all source slots, then accepts that list in one call.
template<class Current> CostResult applyCosts(const Session& owner, Stock& stock, Amounts parts, Current current) {
    if (!parts.valid() || parts.bag < 0 || parts.child < 0 || parts.bag > stock.bag || parts.child > stock.child
        || !current() || readStock(owner, stock.type) != stock) return CostResult::Rejected;
    std::array<Stack, maxCosts> sources;
    std::array<Expected, maxCosts> expected;
    int count = 0;
    for (bool child : {false, true}) {
        int remaining = child ? parts.child : parts.bag;
        auto id = child ? stock.id.local : owner.bagId;
        int size = read<int>(child ? stock.container : owner.bag, 120);
        for (int i = 0; i < size && remaining > 0; ++i) {
            SlotId key{id, i};
            auto slot = resolve(owner.manager, key);
            if (!slot) return CostResult::Rejected;
            if (read<Name>(slot, 300) != stock.type) continue;
            int n = read<int>(slot, 340);
            if (n <= 0 || read<Identity>(slot, 308) != Identity{} || count >= maxCosts) return CostResult::Rejected;
            int take = std::min(n, remaining);
            expected[count] = {key, n - take};
            sources[count++] = {key, take};
            remaining -= take;
        }
        if (remaining) return CostResult::Rejected;
    }
    Array<Stack> costs{sources.data(), count, count};
    Array<Item> additions{};
    Array<Change> changes{};
    Array<uint8_t> overflow{};
    auto result = game<Plan>(0x2fc0ff0)(owner.manager, &owner.bagId, &additions, &costs, &changes, &overflow);
    bool ok = result == 0 && !overflow.size && matchesPlan(changes, expected.data(), count, stock.type)
        && current() && readStock(owner, stock.type) == stock;
    auto outcome = commitCosts(ok, [&] {
        game<void(*)(Object, Array<Change>*, bool)>(0x2fb5680)(owner.manager, &changes, true);
        stock.bag -= parts.bag;
        stock.child -= parts.child;
    }, [&] { return current() && readStock(owner, stock.type) == stock; });
    auto release = game<void(*)(void*)>(0x33f9750);
    if (changes.data) release(changes.data);
    if (overflow.data) release(overflow.data);
    return outcome;
}
}
