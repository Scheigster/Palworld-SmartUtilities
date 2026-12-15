// Manual solo trial. Extend the temporary ingredient lookup, preserving the original base containers.
#include "pouch_native.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Collect = void(*)(Object, const Guid*, Array<Guid>*, uint8_t);
Collect collect;
Session owner;
bool active;

bool canInclude(Array<Guid> ids, Guid bag, Guid child, uint8_t mode) {
    if ((mode != 0 && mode != 2) || !ids.data || ids.size <= 0 || ids.size > 4096
        || ids.capacity < ids.size || child == Guid{} || bag == Guid{}) return false;
    int matches = 0;
    for (int i = 0; i < ids.size; ++i) {
        if (ids.data[i] == child || ids.data[i] == Guid{}) return false;
        if (ids.data[i] == bag) ++matches;
    }
    return matches == 1;
}

__declspec(noinline) void includeEquipped(Object context, const Guid* player, Array<Guid>* ids, uint8_t mode) {
    auto site = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    collect(context, player, ids, mode);
    if ((site != 0x2fa11c0 && site != 0x2fa0445) || !currentThread() || !active
        || !ids || !player || *player != Guid{0, 0, 0, 1} || mode == 1 || owner != localSession()) return;
    auto child = equippedChild(owner);
    if (!child.container || !canInclude(*ids, owner.bagId, child.id.local, mode)) return;
    for (int i = 0; i < static_cast<int>(spheres.size()); ++i) {
        auto slot = resolve(owner.manager, {child.id.local, i});
        if (!slot) return;
        if (emptySlot(slot)) continue;
        if (read<Name>(slot, 300) != spheres[i] || read<int>(slot, 340) <= 0
            || read<Identity>(slot, 308) != Identity{}) return;
    }
    int index = ids->size++;
    if (ids->size > ids->capacity) game<void(*)(Array<Guid>*, int)>(0xc006b0)(ids, index);
    ids->data[index] = child.id.local;
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x2fa0d00, "\x48\x89\x5c\x24\x20", includeEquipped, collect)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_workshop_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || active) return 0;
    owner = localSession();
    if (!owner.manager || !equipment(lookup(owner.manager, equipmentId))) return 0;
    active = true;
    return 1;
}
ENTRY(su_workshop_stop) {
    if (!currentThread() || !active) return 0;
    active = false;
    owner = {};
    return 1;
}
