// Isolated A/B trial. Expand only the temporary array built by the native weight calculation.
#include "pouch_native.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Enumerate = void(*)(Object, Array<Guid>*);
using Resolve = Object(*)(Object, const Guid*);
Enumerate enumerate;
Resolve resolveInventory;
Session owner;
Object inventory;
bool active, observed, failed;

struct Extras {
    std::array<Guid, 3> ids{};
    size_t size{};

    bool contains(Guid id) const {
        for (size_t i = 0; i < size; ++i) if (ids[i] == id) return true;
        return false;
    }

    bool add(const Array<Guid>& native, Guid id) {
        if (id == Guid{} || size == ids.size()) return false;
        for (int i = 0; i < native.size; ++i) if (native.data[i] == id) return false;
        if (contains(id)) return false;
        ids[size++] = id;
        return true;
    }

    void append(Array<Guid>& native) const {
        for (size_t i = 0; i < size; ++i) {
            const int index = native.size++;
            if (native.size > native.capacity) {
                game<void(*)(Array<Guid>*, int)>(0xc006b0)(&native, index);
            }
            native.data[index] = ids[i];
        }
    }
};
Extras carried;

bool currentInventory() {
    if (!active || owner != localSession()) return false;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    return valid(player) && read<Object>(player, 0x638) == inventory && valid(inventory);
}

bool collect(const Array<Guid>& native, Extras& extra) {
    if (!native.data || native.size != 6 || native.capacity < 6 || native.data[2] != owner.bagId
        || !equipment(lookup(owner.manager, equipmentId)) || !extra.add(native, equipmentId)) return false;
    for (Guid parent : {owner.bagId, equipmentId}) {
        auto container = lookup(owner.manager, parent);
        if (!valid(container)) return false;
        const int size = read<int>(container, 120);
        if (size <= 0 || size > 1024) return false;
        for (int i = 0; i < size; ++i) {
            auto slot = resolve(owner.manager, {parent, i});
            if (!slot) return false;
            const Name type = read<Name>(slot, 300);
            const auto id = read<Identity>(slot, 308);
            const int count = read<int>(slot, 340);
            if (!type && !count && id == Identity{}) continue;
            if (!type || count <= 0) return false;
            if (type != pouchName) {
                if (parent == equipmentId) return false;
                continue;
            }
            Object dynamic{};
            if (count != 1 || !validKey(id) || !extra.add(native, id.local)
                || !marked(lookup(owner.manager, id.local), id.local)
                || !game<bool(*)(Object, Object*)>(0x2fc4af0)(slot, &dynamic) || !valid(dynamic)
                || read<Identity>(dynamic, 64) != id || read<Name>(dynamic, 96) != pouchName) return false;
        }
    }
    return true;
}

__declspec(noinline) void extend(Object info, Array<Guid>* out) {
    const bool weight = _ReturnAddress() == base + 0x317fbc9;
    enumerate(info, out);
    if (!weight || !currentThread() || !active || info != inventory + 0x100) return;
    carried = {};
    Extras extra{};
    if (!out || !currentInventory() || !collect(*out, extra)) {
        failed = true;
        return;
    }
    extra.append(*out);
    carried = extra;
    observed = true;
}

__declspec(noinline) Object resolveForWeight(Object helper, const Guid* id) {
    auto caller = _ReturnAddress();
    auto result = resolveInventory(helper, id);
    if (result || caller != base + 0x317fc4f || !currentThread() || !active || !id
        || !carried.contains(*id) || !currentInventory() || helper != read<Object>(inventory, 0x190))
        return result;
    auto container = lookup(owner.manager, *id);
    if (*id == equipmentId ? equipment(container) : marked(container, *id)) return container;
    failed = true;
    return nullptr;
}

bool install() {
    if (!initialize()) return false;
    if (hook(0x318ae50, "\x48\x89\x5c\x24\x08", extend, enumerate)
        && hook(0x2faac90, "\x48\x8b\x41\x38\x4c", resolveForWeight, resolveInventory)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_weight_refresh) {
    if (!currentThread() || !currentInventory()) return 0;
    observed = failed = false;
    game<void(*)(Object)>(0x31af5d0)(inventory);
    return observed && !failed;
}
ENTRY(su_weight_ready) { return currentThread() && !failed && currentInventory(); }
ENTRY(su_weight_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || active) return 0;
    owner = localSession();
    if (!owner.manager) return 0;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    if (!valid(player)) return 0;
    inventory = read<Object>(player, 0x638);
    if (!valid(inventory)) return 0;
    active = true;
    return 1;
}
ENTRY(su_weight_stop) {
    if (!currentThread() || !active) return 0;
    active = false;
    owner = {};
    inventory = nullptr;
    return 1;
}
