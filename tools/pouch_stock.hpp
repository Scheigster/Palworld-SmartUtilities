#pragma once
#include "pouch_native.hpp"
#include <algorithm>

namespace pouch {
constexpr uint8_t inventoryOnly = 0, baseOnly = 1, both = 2;
inline bool includesInventory(uint8_t mode) { return mode == inventoryOnly || mode == both; }
struct Amounts {
    int bag{}, child{};
    bool valid() const { return bag > 0 || child > 0; }
};
inline Amounts split(int bag, int child, int amount, bool childFirst) {
    if (bag < 0 || child < 0 || bag > INT_MAX - child || amount <= 0 || amount > bag + child) return {};
    int take = childFirst ? std::min(amount, child) : std::max(0, amount - bag);
    return {amount - take, take};
}
struct Stock {
    Object container{};
    Identity id{};
    Name type{};
    int bag{}, child{};
    bool operator==(const Stock&) const = default;
};
inline Stock readEquipped(const Session& owner, Name type) {
    auto [container, id] = equippedChild(owner);
    if (!container) return {};
    Stock stock{container, id, type};
    for (int i = 0; i < static_cast<int>(spheres.size()); ++i) {
        auto s = resolve(owner.manager, {id.local, i});
        if (!s) return {};
        if (emptySlot(s)) continue;
        int n = read<int>(s, 340);
        if (n <= 0 || read<Identity>(s, 308) != Identity{} || read<Name>(s, 300) != spheres[i]) return {};
        if (spheres[i] == type) stock.child = n;
    }
    return stock;
}
inline Stock readStock(const Session& owner, Name type) {
    if (std::find(spheres.begin(), spheres.end(), type) == spheres.end()) return {};
    auto stock = readEquipped(owner, type);
    if (!stock.container) return {};
    const int size = read<int>(owner.bag, 120);
    if (size <= 0 || size > 1024) return {};
    for (int i = 0; i < size; ++i) {
        auto s = resolve(owner.manager, {owner.bagId, i});
        if (!s) return {};
        if (emptySlot(s)) continue;
        auto nameId = read<Name>(s, 300);
        int n = read<int>(s, 340);
        if (!nameId || n <= 0 || (nameId == pouchName && read<Identity>(s, 308) == stock.id)) return {};
        if (nameId != type) continue;
        if (read<Identity>(s, 308) != Identity{} || n > INT_MAX - stock.child - stock.bag) return {};
        stock.bag += n;
    }
    return stock;
}

}
