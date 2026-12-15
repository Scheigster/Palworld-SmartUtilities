// Manual solo trial. Only capture-specific calls can see the equipped child.
#include "pouch_plan.hpp"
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

constexpr uintptr_t validationSite = 0x332fcff;
constexpr bool countSite(uintptr_t rva) { return rva == 0x3335c8d || rva == validationSite; }
constexpr bool needsAdvance(Name used, Name selected, int bag, int child) {
    return used == selected && bag == 0 && child == 0;
}
constexpr int confirmedCapture(CostResult result, int amount) {
    return result == CostResult::Confirmed ? amount : 0;
}

Session owner;
Object inventory;
bool active, childFirst, failed;
struct Operation {
    Stock initial{};
    bool recovery{}, counted{}, debited{};
    int amount{}, submitted{};
};
Operation* pending;

bool current(Object data) {
    if (!active || data != inventory || !currentThread() || owner != localSession()) return false;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    return valid(player) && read<Object>(player, 0x638) == data && valid(data);
}

__declspec(noinline) int64_t count(Object data, const Name* type) {
    auto site = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    auto vanilla = countItems(data, type);
    if (!countSite(site) || !currentThread() || !type || !current(data)) return vanilla;
    if (site == validationSite && !pending) return vanilla;
    auto stock = readStock(owner, *type);
    if (!stock.container || stock.bag != vanilla || failed) return site == validationSite ? 0 : vanilla;
    if (site == validationSite) {
        if (pending->counted || stock != pending->initial) return 0;
        pending->counted = true;
    }
    return vanilla + stock.child;
}

int debit(Object data, const Name* type, int amount, bool recovery, void* context) {
    if (!pending || pending->recovery != recovery || !pending->counted || pending->debited
        || !type || failed || !current(data) || readStock(owner, *type) != pending->initial) return 0;
    auto stock = pending->initial;
    auto parts = split(stock.bag, stock.child, amount, childFirst);
    if (!parts.valid() || amount != pending->amount) return 0;
    pending->debited = true;
    if (parts.bag && parts.child) {
        if (recovery) return 0;
        auto result = applyCosts(owner, stock, parts, [&] { return current(data); });
        if (result != CostResult::Confirmed) failed = true;
        pending->submitted = confirmedCapture(result, amount);
        return pending->submitted;
    }
    for (bool child : {childFirst, !childFirst}) {
        int n = child ? parts.child : parts.bag;
        if (!n) continue;
        if (!current(data) || readStock(owner, *type) != stock) { failed = true; break; }
        auto source = child ? stock.container : owner.bag;
        int result{};
        if (recovery) {
            struct RecoveryItem { Name name; Identity identity; } item{*type, {}};
            using Remove = uint8_t(*)(Object, const Guid*, const RecoveryItem*, int, void*);
            const auto key = child ? stock.id.local : owner.bagId;
            auto status = game<Remove>(0x2fb96e0)(owner.manager, &key, &item, n, context);
            if (status < 2) result = n;
        } else {
            using Remove = int(*)(Object, const Name*, int, Object);
            result = game<Remove>(0x31a3ac0)(data, type, n, source);
        }
        (child ? stock.child : stock.bag) -= n;
        if (result != n || !current(data) || readStock(owner, *type) != stock) { failed = true; break; }
        pending->submitted += result;
    }
    return pending->submitted;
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
    if (pending || !used || amount <= 0 || !current(inventory)) return 0;
    auto selector = read<Object>(owner.pawn, 0xc00);
    if (!valid(selector)) return 0;
    auto type = read<Name>(selector, 0x170);
    if (std::find(spheres.begin(), spheres.end(), type) == spheres.end()) return request(actor, amount, used, recovery);
    auto slot = resolve(owner.manager, {equipmentId, 0});
    if (emptySlot(slot)) return request(actor, amount, used, recovery);
    if (failed) return 0;
    auto stock = readStock(owner, type);
    if (!stock.container || !split(stock.bag, stock.child, amount, childFirst).valid()) return 0;
    Operation op{stock, recovery, false, false, amount};
    pending = &op;
    int result = request(actor, amount, used, recovery);
    pending = nullptr;
    if (result != amount || op.submitted != amount || *used != type || !op.debited || !op.counted
        || !current(inventory)) failed = true;
    if (!failed) {
        game<void(*)(Object)>(0x31af5d0)(inventory);
        if (stock.bag + stock.child == result && current(inventory)
            && read<Object>(owner.pawn, 0xc00) == selector && valid(selector)) {
            auto after = readStock(owner, type);
            if (after.container == stock.container && after.id == stock.id
                && needsAdvance(type, read<Name>(selector, 0x170), after.bag, after.child))
                game<void(*)(Object)>(0x2c41b80)(selector);
        }
    }
    return failed ? 0 : op.submitted;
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
