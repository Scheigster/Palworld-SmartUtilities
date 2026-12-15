// Manual solo trial. Only capture-specific calls can see the equipped child.
#include "pouch_native.hpp"
#include <algorithm>
#include <intrin.h>

namespace {
using namespace pouch;
using Count = int64_t(*)(Object, const Name*);
using Consume = int(*)(Object, const Name*, int);
using Recover = int(*)(Object, const Name*, int, void*);
using Request = int(*)(Object, int, Name*, bool);
Count countItems;
Consume consume;
Recover recover;
Request request;

struct Amounts {
    int bag{}, child{};
    bool valid() const { return bag > 0 || child > 0; }
};
Amounts split(int bag, int child, int amount, bool childFirst) {
    if (bag < 0 || child < 0 || bag > INT_MAX - child || amount <= 0 || amount > bag + child) return {};
    int take = childFirst ? std::min(amount, child) : std::max(0, amount - bag);
    return {amount - take, take};
}
constexpr bool countSite(uintptr_t rva) { return rva == 0x3335c8d || rva == 0x332fcff; }
constexpr bool needsAdvance(Name used, Name selected, int bag, int child) {
    return used == selected && bag == 0 && child == 0;
}

Session owner;
Object inventory;
bool active, childFirst, failed;
struct Stock {
    Object container{};
    Identity id{};
    Name type{};
    int bag{}, child{};
    bool operator==(const Stock&) const = default;
};
struct Operation {
    Stock initial{};
    bool recovery{}, counted{}, debited{};
    int amount{};
};
Operation* pending;

bool current(Object data) {
    if (!active || data != inventory || !currentThread() || owner != localSession()) return false;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    return valid(player) && read<Object>(player, 0x638) == data && valid(data);
}

Stock readStock(Name type) {
    auto entry = std::find(spheres.begin(), spheres.end(), type);
    if (entry == spheres.end() || !equipment(lookup(owner.manager, equipmentId))) return {};
    auto slot = resolve(owner.manager, {equipmentId, 0});
    if (!slot || read<int>(slot, 340) != 1 || read<Name>(slot, 300) != pouchName) return {};
    auto id = read<Identity>(slot, 308);
    Object item{};
    if (!validKey(id) || id.local == owner.bagId || id.local == equipmentId
        || !game<bool(*)(Object, Object*)>(0x2fc4af0)(slot, &item) || !valid(item)
        || read<Name>(item, 96) != pouchName || read<Identity>(item, 64) != id) return {};
    auto container = lookup(owner.manager, id.local);
    if (!marked(container, id.local)) return {};
    Stock stock{container, id, type};
    for (int i = 0; i < static_cast<int>(spheres.size()); ++i) {
        auto s = resolve(owner.manager, {id.local, i});
        if (!s) return {};
        if (emptySlot(s)) continue;
        int n = read<int>(s, 340);
        if (n <= 0 || read<Identity>(s, 308) != Identity{} || read<Name>(s, 300) != spheres[i]) return {};
        if (spheres[i] == type) stock.child = n;
    }
    const int size = read<int>(owner.bag, 120);
    if (size <= 0 || size > 1024) return {};
    for (int i = 0; i < size; ++i) {
        auto s = resolve(owner.manager, {owner.bagId, i});
        if (!s) return {};
        if (emptySlot(s)) continue;
        auto nameId = read<Name>(s, 300);
        int n = read<int>(s, 340);
        if (!nameId || n <= 0 || (nameId == pouchName && read<Identity>(s, 308) == id)) return {};
        if (nameId != type) continue;
        if (read<Identity>(s, 308) != Identity{} || n > INT_MAX - stock.child - stock.bag) return {};
        stock.bag += n;
    }
    return stock;
}

__declspec(noinline) int64_t count(Object data, const Name* type) {
    auto site = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    auto vanilla = countItems(data, type);
    if (!countSite(site) || !currentThread() || !type || !current(data)) return vanilla;
    if (site == 0x332fcff && !pending) return vanilla;
    auto stock = readStock(*type);
    if (!stock.container || stock.bag != vanilla || failed) return site == 0x332fcff ? 0 : vanilla;
    if (site == 0x332fcff) {
        if (pending->counted || stock != pending->initial) return 0;
        pending->counted = true;
    }
    return vanilla + stock.child;
}

int debit(Object data, const Name* type, int amount, bool recovery, void* context) {
    if (!pending || pending->recovery != recovery || !pending->counted || pending->debited
        || !type || failed || !current(data) || readStock(*type) != pending->initial) return 0;
    auto stock = pending->initial;
    auto parts = split(stock.bag, stock.child, amount, childFirst);
    if (!parts.valid() || amount != pending->amount) return 0;
    pending->debited = true;
    int total = 0;
    for (bool child : {childFirst, !childFirst}) {
        int n = child ? parts.child : parts.bag;
        if (!n) continue;
        if (!current(data) || readStock(*type) != stock) { failed = true; break; }
        auto source = child ? stock.container : owner.bag;
        int result{};
        if (recovery) {
            struct Item { Name name; Identity identity; } item{*type, {}};
            using Remove = uint8_t(*)(Object, const Guid*, const Item*, int, void*);
            const auto key = child ? stock.id.local : owner.bagId;
            auto status = game<Remove>(0x2fb96e0)(owner.manager, &key, &item, n, context);
            if (status < 2) result = n;
        } else {
            using Remove = int(*)(Object, const Name*, int, Object);
            result = game<Remove>(0x31a3ac0)(data, type, n, source);
        }
        (child ? stock.child : stock.bag) -= n;
        if (result != n || !current(data) || readStock(*type) != stock) { failed = true; break; }
        total += n;
    }
    return total;
}
__declspec(noinline) int ordinary(Object data, const Name* type, int amount) {
    if (_ReturnAddress() != base + 0x332fd89 || !currentThread() || !pending)
        return consume(data, type, amount);
    return debit(data, type, amount, false, nullptr);
}
__declspec(noinline) int recoverable(Object data, const Name* type, int amount, void* context) {
    if (_ReturnAddress() != base + 0x2c80094 || !currentThread() || !pending)
        return recover(data, type, amount, context);
    return debit(data, type, amount, true, context);
}
int begin(Object actor, int amount, Name* used, bool recovery) {
    if (!currentThread() || !active || !valid(actor) || read<Object>(actor, 0x140) != owner.pawn)
        return request(actor, amount, used, recovery);
    if (pending || failed || !used || amount <= 0 || !current(inventory)) return 0;
    auto selector = read<Object>(owner.pawn, 0xc00);
    if (!valid(selector)) return 0;
    auto type = read<Name>(selector, 0x170);
    if (std::find(spheres.begin(), spheres.end(), type) == spheres.end()) return request(actor, amount, used, recovery);
    auto slot = resolve(owner.manager, {equipmentId, 0});
    if (emptySlot(slot)) return request(actor, amount, used, recovery);
    auto stock = readStock(type);
    if (!stock.container || !split(stock.bag, stock.child, amount, childFirst).valid()) return 0;
    Operation op{stock, recovery, false, false, amount};
    pending = &op;
    int result = request(actor, amount, used, recovery);
    pending = nullptr;
    if (result != amount || *used != type || !op.debited || !op.counted || !current(inventory)) failed = true;
    if (!failed) {
        game<void(*)(Object)>(0x31af5d0)(inventory);
        if (stock.bag + stock.child == result && current(inventory)
            && read<Object>(owner.pawn, 0xc00) == selector && valid(selector)) {
            auto after = readStock(type);
            if (after.container == stock.container && after.id == stock.id
                && needsAdvance(type, read<Name>(selector, 0x170), after.bag, after.child))
                game<void(*)(Object)>(0x2c41b80)(selector);
        }
    }
    return failed ? 0 : result;
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x3185100, "\x48\x89\x5c\x24\x10", count, countItems)
        && hook(0x332fc30, "\x48\x89\x6c\x24\x20", begin, request)
        && hook(0x31a39d0, "\x48\x89\x5c\x24\x10", ordinary, consume)
        && hook(0x31a3d40, "\x48\x89\x5c\x24\x08", recoverable, recover)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_capture_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || active || failed) return 0;
    owner = localSession();
    if (!owner.manager || !equipment(lookup(owner.manager, equipmentId))) return 0;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    if (!valid(player)) return 0;
    inventory = read<Object>(player, 0x638);
    if (!valid(inventory)) return 0;
    childFirst = active = true;
    return 1;
}
ENTRY(su_capture_ready) { return currentThread() && !pending && !failed && current(inventory); }
ENTRY(su_capture_child_first) { if (!su_capture_ready(nullptr)) return 0; childFirst = true; return 1; }
ENTRY(su_capture_bag_first) { if (!su_capture_ready(nullptr)) return 0; childFirst = false; return 1; }
ENTRY(su_capture_stop) {
    if (!currentThread() || !active || pending) return 0;
    active = false;
    owner = {};
    inventory = nullptr;
    return 1;
}
