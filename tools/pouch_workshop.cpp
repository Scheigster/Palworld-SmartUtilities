// Manual solo trial. Extend the temporary ingredient lookup, preserving the original base containers.
#include "pouch_stock.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Collect = void(*)(Object, const Guid*, Array<Guid>*, uint8_t);
Collect collect;
Session owner;
bool active;

bool canInclude(Array<Guid> ids, Guid bag, Guid child, uint8_t mode) {
    if (!includesInventory(mode) || !ids.data || ids.size <= 0 || ids.size > 4096
        || ids.capacity < ids.size || child == Guid{} || bag == Guid{}) return false;
    int matches = 0;
    for (int i = 0; i < ids.size; ++i) {
        if (ids.data[i] == child || ids.data[i] == Guid{}) return false;
        if (ids.data[i] == bag) ++matches;
    }
    return matches == 1;
}

bool sourceList(uintptr_t site) {
    // The convert-item server reuses its own list for both validation and material transfer.
    return site == 0x2fa11c0 || site == 0x2fa0445 || site == 0x3006182;
}

bool insertAfterBag(Array<Guid>& ids, Guid bag, Guid child, uint8_t mode) {
    if (!canInclude(ids, bag, child, mode)) return false;
    int index = 0;
    while (ids.data[index] != bag) ++index;
    const int size = ids.size++;
    if (ids.size > ids.capacity) game<void(*)(Array<Guid>*, int)>(0xc006b0)(&ids, size);
    std::move_backward(ids.data + index + 1, ids.data + size, ids.data + ids.size);
    ids.data[index + 1] = child;
    return true;
}

__declspec(noinline) void includeEquipped(Object context, const Guid* player, Array<Guid>* ids, uint8_t mode) {
    auto site = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    collect(context, player, ids, mode);
    if (!sourceList(site) || !currentThread() || !active
        || !ids || !player || *player != Guid{0, 0, 0, 1} || !includesInventory(mode) || owner != localSession()) return;
    auto child = readEquipped(owner, {});
    if (child.container) insertAfterBag(*ids, owner.bagId, child.id.local, mode);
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
ENTRY(su_workshop_ready) { return currentThread() && active && owner == localSession(); }
