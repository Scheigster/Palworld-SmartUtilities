// Manual solo trial. A child selection keeps its physical slot index and container.
#include "pouch_native.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Step = void(*)(Object);
using Container = Object(*)(Object, uint8_t);
using Search = bool(*)(Object, int*);
Step nextBall, previousBall;
Container getContainer;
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
    if (!equipment(lookup(owner.manager, equipmentId))) return {};
    auto slot = resolve(owner.manager, {equipmentId, 0});
    if (!slot || read<int>(slot, 340) != 1 || read<Name>(slot, 300) != pouchName) return {};
    auto id = read<Identity>(slot, 308);
    Object item{};
    if (!validKey(id) || id.local == owner.bagId || id.local == equipmentId
        || !game<bool(*)(Object, Object*)>(0x2fc4af0)(slot, &item) || !valid(item)
        || read<Name>(item, 96) != pouchName || read<Identity>(item, 64) != id) return {};
    auto c = lookup(owner.manager, id.local);
    return marked(c, id.local) ? Selection{c, id} : Selection{};
}
bool available(const Selection& choice) {
    auto actual = equipped();
    if (!actual.container || actual.container != choice.container || choice.id != actual.id) return false;
    auto s = resolve(owner.manager, {choice.id.local, choice.index});
    return s && read<Name>(s, 300) == choice.type && read<int>(s, 340) > 0 && read<Identity>(s, 308) == Identity{};
}

__declspec(noinline) Object source(Object object, uint8_t kind) {
    auto caller = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    auto result = getContainer(object, kind);
    if (kind || (caller != 0x2c55786 && caller != 0x2c5e042 && caller != 0x2c5e0e8 && caller != 0x2c4f589)
        || !currentThread() || !local(object) || result != owner.bag) return result;
    if (caller == 0x2c55786) {
        selected = {};
        if (!selecting.container) return result;
        if (!available(selecting)) { failed = true; return nullptr; }
        selected = selecting;
        selecting = {};
        return selected.container;
    }
    if (selected.container && selected.type == read<Name>(object, 0x170) && available(selected))
        return selected.container;
    return result;
}

void step(Object object, bool forward) {
    auto vanilla = forward ? nextBall : previousBall;
    if (!currentThread() || !local(object) || getContainer(object, 0) != owner.bag) return vanilla(object);
    if (failed || selecting.container) return;
    auto choice = equipped();
    if (!choice.container) return vanilla(object);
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
    if (hook(0x2c489e0, "\x8b\x81\xb8\x00\x00", source, getContainer)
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
    if (!valid(selector) || getContainer(selector, 0) != owner.bag || !equipped().container) return 0;
    active = true;
    return 1;
}
ENTRY(su_cycle_ready) { return currentThread() && !failed && local(selector); }
ENTRY(su_cycle_child) {
    return su_cycle_ready(nullptr) && selected.container && available(selected)
        && read<Name>(selector, 0x170) == selected.type;
}
ENTRY(su_cycle_stop) {
    if (!currentThread() || !active || selecting.container || selected.container) return 0;
    active = false;
    selector = nullptr;
    owner = {};
    return 1;
}
