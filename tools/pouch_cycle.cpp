// Manual solo trial. A child selection keeps its physical slot index and container.
#include "pouch_native.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Step = void(*)(Object);
using Container = Object(*)(Object, uint8_t);
using Search = bool(*)(Object, int*);
Step nextBall, previousBall;
using GetSlot = Object(*)(Object, int);
GetSlot getSlot;
Session owner;
Object selector;
bool active, failed;

int distance(Array<Name> order, Name current, Name type, bool forward) {
    if (type == current || !type) return INT_MAX;
    int start = -1, end = -1;
    for (int i = 0; i < order.size; ++i) {
        if (order.data[i] == current) start = i;
        if (order.data[i] == type) end = i;
    }
    if (end < 0) return INT_MAX;
    if (start < 0) return forward ? end + 1 : order.size - end;
    return (order.size + (forward ? end - start : start - end)) % order.size;
}

struct Selection {
    Object container{};
    Identity id{};
    int index{-1};
    Name type{};
};
Selection selecting, selected;
bool local(Object object) {
    return active && object == selector && currentThread() && localSession() == owner
        && read<Object>(owner.pawn, 0xc00) == selector && valid(selector);
}
Selection equipped() {
    auto [c, id] = equippedChild(owner);
    return {c, id};
}
bool available(const Selection& choice) {
    auto actual = equipped();
    if (!actual.container || actual.container != choice.container || choice.id != actual.id) return false;
    auto s = resolve(owner.manager, {choice.id.local, choice.index});
    return s && read<Name>(s, 300) == choice.type && read<int>(s, 340) > 0 && read<Identity>(s, 308) == Identity{};
}

__declspec(noinline) Object source(Object bag, int index) {
    auto caller = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    if ((caller != 0x2c55795 && caller != 0x2c5e05b && caller != 0x2c4f5a0)
        || !currentThread() || bag != owner.bag || !local(selector)) return getSlot(bag, index);
    if (caller == 0x2c55795) {
        selected = {};
        if (!selecting.container) return getSlot(bag, index);
        if (selecting.index != index || !available(selecting)) { failed = true; return nullptr; }
        selected = selecting;
        selecting = {};
        return resolve(owner.manager, {selected.id.local, index});
    }
    if (!selected.container || selected.type != read<Name>(selector, 0x170)) return getSlot(bag, index);
    if (caller == 0x2c5e05b && read<uint8_t>(selector, 0x168) != 0) return getSlot(bag, index);
    // Both native readers explicitly tolerate a missing slot. Never reinterpret a stale index in Common.
    if (index != selected.index || !available(selected)) return nullptr;
    return resolve(owner.manager, {selected.id.local, index});
}

void step(Object object, bool forward) {
    auto vanilla = forward ? nextBall : previousBall;
    if (!currentThread() || !local(object) || game<Container>(0x2c489e0)(object, 0) != owner.bag) return vanilla(object);
    if (selecting.container) return;
    auto choice = equipped();
    if (!choice.container) {
        if (emptySlot(resolve(owner.manager, {equipmentId, 0}))) vanilla(object);
        return;
    }
    if (failed) return;
    auto settings = game<Object(*)(Object)>(0x32e5010)(object);
    if (!valid(settings)) return;
    const auto order = read<Array<Name>>(settings, 0x13c8);
    if (!order.data || order.size < 1 || order.size > 256 || order.capacity < order.size) return;
    const auto current = read<Name>(object, 0x170);
    int index = -1;
    int best = INT_MAX;
    if (game<Search>(forward ? 0x2c54af0 : 0x2c54cd0)(object, &index)) {
        if (index < 0 || index >= read<int>(owner.bag, 120)) return;
        auto slot = resolve(owner.manager, {owner.bagId, index});
        if (!slot || read<int>(slot, 340) <= 0) return;
        best = distance(order, current, read<Name>(slot, 300), forward);
        if (best == INT_MAX) return vanilla(object);
    }
    for (int i = 0; i < static_cast<int>(spheres.size()); ++i) {
        auto slot = resolve(owner.manager, {choice.id.local, i});
        if (!slot) return;
        if (emptySlot(slot)) continue;
        if (read<Name>(slot, 300) != spheres[i] || read<int>(slot, 340) <= 0
            || read<Identity>(slot, 308) != Identity{}) return;
        auto d = distance(order, current, spheres[i], forward);
        if (d < best) {
            best = d;
            choice.index = i;
            choice.type = spheres[i];
        }
    }
    if (!choice.type) return vanilla(object);
    if (!local(object) || !available(choice)) return;
    selecting = choice;
    game<void(*)(Object, int)>(0x2c55770)(object, choice.index);
    if (selecting.container || !local(object) || read<Name>(object, 0x170) != choice.type) failed = true;
    selecting = {};
}

void forwardStep(Object object) { step(object, true); }
void reverseStep(Object object) { step(object, false); }
bool install() {
    if (!initialize()) return false;
    if (hook(0x2fa9650, "\x48\x89\x5c\x24\x18", source, getSlot)
        && hook(0x2c41b80, "\x40\x53\x48\x83\xec", forwardStep, nextBall)
        && hook(0x2c41bf0, "\x40\x53\x48\x83\xec", reverseStep, previousBall)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_cycle_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || active || failed) return 0;
    owner = localSession();
    if (!owner.manager) return 0;
    selector = read<Object>(owner.pawn, 0xc00);
    if (!valid(selector) || game<Container>(0x2c489e0)(selector, 0) != owner.bag
        || !equipment(lookup(owner.manager, equipmentId))
        || (!equipped().container && !emptySlot(resolve(owner.manager, {equipmentId, 0})))) return 0;
    active = true;
    return 1;
}
ENTRY(su_cycle_ready) { return currentThread() && !failed && local(selector); }
ENTRY(su_cycle_refresh) {
    if (!su_cycle_ready(nullptr) || selecting.container) return 0;
    if (!selected.container || available(selected)) return 1;
    if (selected.type != read<Name>(selector, 0x170)) {
        selected = {};
        return 1;
    }
    const int size = read<int>(owner.bag, 120);
    if (size <= 0 || size > 1024) return 0;
    for (int i = 0; i < size; ++i) {
        auto slot = resolve(owner.manager, {owner.bagId, i});
        if (!slot) return 0;
        if (read<Name>(slot, 300) != selected.type) continue;
        if (read<int>(slot, 340) <= 0 || read<Identity>(slot, 308) != Identity{}) return 0;
        game<void(*)(Object, int)>(0x2c55770)(selector, i);
        return local(selector) && !selected.container;
    }
    step(selector, true);
    return local(selector) && !failed && (!selected.container || available(selected));
}
ENTRY(su_cycle_child) {
    return su_cycle_ready(nullptr) && selected.container && available(selected)
        && read<Name>(selector, 0x170) == selected.type;
}
ENTRY(su_cycle_stop) {
    if (!currentThread() || !active || selecting.container || (selected.container && local(selector))) return 0;
    selected = {};
    active = false;
    selector = nullptr;
    owner = {};
    return 1;
}
