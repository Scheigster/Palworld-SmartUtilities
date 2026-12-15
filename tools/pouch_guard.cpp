// Manual lab only. Enable around a verified solo trial, then disarm before returning to the title.
#include "pouch_native.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
enum class State { Invalid, Empty, Occupied };
constexpr uint8_t restricted = 29; // EPalItemOperationResult::FailedRestrictedOperation
using Dispose = uint8_t(*)(Object, const Stack*, Object);
using Sell = void(*)(Object, const Guid*, const Array<Stack>*);
Dispose dispose;
Sell sell;
std::atomic<Object> active{};
Session session;
bool refusedSale, refusedDisposal, removed, incomplete;

State checkSlot(Name type, int count, Identity id) {
    if (!type && !count && id == Identity{}) return State::Empty;
    return type && count > 0 ? State::Occupied : State::Invalid;
}
State state(Object slot) {
    if (!valid(slot)) return State::Invalid;
    return checkSlot(read<Name>(slot, 300), read<int>(slot, 340), read<Identity>(slot, 308));
}
bool canRemove(State content, int quantity, bool explicitDisposal) {
    return content == State::Empty && quantity == 1 && explicitDisposal;
}
bool confirmed(uint8_t result, State source, State content) {
    return !result && source == State::Empty && content == State::Empty;
}

State inspect(Object manager, Object child, Guid key) {
    if (!marked(child, key)) return State::Invalid;
    State result = State::Empty;
    for (int i = 0; i < 10; ++i) {
        const auto item = state(resolve(manager, {key, i}));
        if (item == State::Invalid) return item;
        if (item == State::Occupied) result = item;
    }
    return result;
}

__declspec(noinline) uint8_t guardDispose(Object manager, const Stack* stack, Object permissions) {
    if (manager != active.load() || !currentThread()) return dispose(manager, stack, permissions);
    refusedDisposal = removed = false;
    if (!stack || incomplete || session != localSession()) return restricted;
    const auto request = *stack;
    auto source = resolve(manager, request.slot);
    if (!source) return restricted;
    if (read<Name>(source, 300) != pouchName) return dispose(manager, stack, permissions);
    if (request.slot.container != session.bagId) return restricted;
    const auto id = read<Identity>(source, 308);
    Object dynamic{};
    if (!validKey(id) || id.local == request.slot.container || read<int>(source, 340) != 1
        || !game<bool(*)(Object, Object*)>(0x2fc4af0)(source, &dynamic) || !valid(dynamic)
        || read<Object>(dynamic, 0) != base + 0x7436618 || read<Identity>(dynamic, 64) != id
        || read<Name>(dynamic, 96) != pouchName) return restricted;
    auto child = lookup(manager, id.local);
    auto content = inspect(manager, child, id.local);
    const bool direct = _ReturnAddress() == base + 0x2c805fb;
    if (!canRemove(content, request.count, direct)) {
        refusedDisposal = direct && content == State::Occupied;
        return restricted;
    }
    const auto owner = session;
    const auto result = dispose(manager, stack, permissions);
    if (result) return result;
    if (manager == active.load() && localSession() == owner && lookup(manager, id.local) == child
        && resolve(manager, request.slot) == source && confirmed(result, state(source), inspect(manager, child, id.local))) {
        game<void(*)(Object, const Guid*)>(0x2fbcbf0)(manager, &id.local);
        removed = lookup(manager, id.local) == nullptr;
    }
    // The native debit already happened. Report an incomplete operation and prevent another attempt.
    incomplete = !removed;
    return incomplete ? restricted : result;
}

// Reject the entire offer before the native per-slot debit loop can accept a partial sale.
void guardSell(Object component, const Guid* shop, const Array<Stack>* offer) {
    auto manager = active.load();
    if (!manager || !currentThread() || game<Object(*)(Object)>(0x32e7ac0)(component) != manager) {
        return sell(component, shop, offer);
    }
    refusedSale = false;
    if (session != localSession() || incomplete || !offer || offer->size < 0
        || offer->size > offer->capacity || (offer->size && !offer->data)) return;
    for (int i = 0; i < offer->size; ++i) {
        Object source = resolve(manager, offer->data[i].slot);
        if (!source) return;
        if (read<Name>(source, 300) == pouchName) {
            refusedSale = true;
            return;
        }
    }
    sell(component, shop, offer);
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x2fb98f0, "\x48\x89\x5c\x24\x08", guardDispose, dispose)
        && hook(0x2c88080, "\x4c\x89\x44\x24\x18", guardSell, sell)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_guard_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || active.load()) return 0;
    session = localSession();
    if (!session.manager || incomplete) return 0;
    refusedSale = refusedDisposal = removed = false;
    active.store(session.manager);
    return 1;
}
ENTRY(su_guard_stop) {
    if (!currentThread() || !active.exchange(nullptr)) return 0;
    session = {};
    return !incomplete;
}
ENTRY(su_guard_refused_sale) { return currentThread() && refusedSale; }
ENTRY(su_guard_ready) {
    return currentThread() && active.load() && !incomplete && session == localSession();
}
ENTRY(su_guard_refused_disposal) { return currentThread() && refusedDisposal; }
ENTRY(su_guard_removed) { return currentThread() && removed; }
