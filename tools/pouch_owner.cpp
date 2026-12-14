// Manual ownership experiment for an isolated solo world. No file I/O or saved mapping.
#include "pouch_native.hpp"
#include <intrin.h>
#include <utility>

namespace {
using namespace pouch;
using Init = void(*)(Object, const Identity*, Object);
using Serialize = void(*)(Object, void*);
Init init;
Serialize serialize;
Object definition;
Session pending;
int destination = -1;
Identity observed;
std::array<Identity, 2> restored;
size_t count;
std::atomic<bool> enabled{}, failed{};

struct Params {
    int count, pad;
    Array<uint8_t> typeA, typeB;
    Array<Name> names;
    void* belongVtable;
    Guid group;
    bool others;
    Array<void*> initial;
};
struct Spec { Guid id; int size; uint8_t flags[4]; };
static_assert(offsetof(Params, belongVtable) == 0x38 && offsetof(Params, initial) == 0x58);
static_assert(sizeof(Params) == 0x68 && sizeof(Spec) == 24);

bool canCreate(Identity id, bool occupied, bool loading) {
    return validKey(id) && !occupied && !loading;
}
bool fromLoad(uintptr_t caller) { return caller == 0x2ecfa40; }
bool matches(Object instance) {
    return valid(instance) && read<Object>(instance, 0) == base + 0x7436618
        && read<Name>(instance, 96) == pouchName;
}
bool createChild(Object manager, Identity id) {
    if (!validKey(id) || !valid(manager) || manager != findFirst(L"PalItemContainerManager")) return false;
    auto save = findFirst(L"PalSaveGameManager");
    if (!valid(save) || !canCreate(id, lookup(manager, id.local) != nullptr,
        game<bool(*)(Object, int)>(0x3212be0)(save, 2))) return false;
    auto table = read<Object>(manager, 0x78);
    if (!table || read<Object>(table, 0x30) != base + 0x2faf700) return false;
    Params params{};
    if (game<Params*(*)(Params*)>(0x2979e90)(&params) != &params || params.count || params.others
        || params.initial.data || params.typeA.data || params.typeB.data || params.names.data) return false;
    // The native registry copies permission entries and BelongInfo before returning.
    params.names = {spheres.data(), 10, 10};
    Spec spec{id.local, 10, {}};
    Object child{};
    using Register = void(*)(Object, const Spec*, const void*, const void*, Object*);
    game<Register>(0x2faf700)(manager + 0x78, &spec, &params.belongVtable, &params.typeA, &child);
    return marked(child, id.local) && lookup(manager, id.local) == child;
}
void onInit(Object obj, const Identity* id, Object data) {
    init(obj, id, data);
    if (!enabled.load() || !currentThread() || data != definition || !pending.manager || failed.load()) return;
    if (observed != Identity{} || !id || !matches(obj) || *id != read<Identity>(obj, 64) || !validKey(*id)) {
        failed.store(true);
        return;
    }
    observed = *id;
}

__declspec(noinline) void onSerialize(Object obj, void* archive) {
    const auto caller = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    serialize(obj, archive);
    // Autosave calls the same serializer on workers. Only the load call site can publish a reference.
    if (!fromLoad(caller) || !enabled.load() || failed.load()) return;
    if (!currentThread()) {
        failed.store(true);
        return;
    }
    if (!matches(obj)) return;
    const auto id = read<Identity>(obj, 64);
    Object save = findFirst(L"PalSaveGameManager");
    if (!testWorld() || !validKey(id) || count >= restored.size() || (count && restored[0] == id)
        || !valid(save) || !game<bool(*)(Object, int)>(0x3212be0)(save, 2)) {
        failed.store(true);
        return;
    }
    // Load ordering is controlled by the engine. Check the registry again once the player is present.
    restored[count++] = id;
    game<void(*)(Object, const Guid*)>(0x321cd90)(save, &id.local);
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x2ee2480, "\x0f\x10\x02\x0f\x10", onInit, init)
        && hook(0x2eefed0, "\x4c\x8b\xdc\x49\x89", onSerialize, serialize)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_owner_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || enabled.load() || findFirst(L"PalItemContainerManager")) return 0;
    auto ids = findFirst(L"PalItemIDManager");
    if (!valid(ids)) return 0;
    definition = game<Object(*)(Object, Name)>(0x32651f0)(ids, pouchName);
    if (!valid(definition) || read<Name>(definition, 0x28) != pouchName
        || !read<Object>(definition, 0x80) || read<int>(definition, 0x78) != 1) return 0;
    count = 0;
    restored = {};
    failed.store(false);
    enabled.store(true);
    return 1;
}
ENTRY(su_owner_ready) {
    if (!currentThread() || !enabled.load() || failed.load()) return 0;
    const auto session = localSession();
    if (!session.manager) return 0;
    for (size_t i = 0; i < count; ++i) {
        const auto key = restored[i].local;
        if (!marked(lookup(session.manager, key), key)) return 0;
    }
    count = 0;
    restored = {};
    return 1;
}
ENTRY(su_owner_stop) {
    if (!currentThread() || pending.manager || findFirst(L"PalItemContainerManager")) return 0;
    definition = nullptr;
    return enabled.exchange(false);
}
ENTRY(su_owner_begin) {
    if (!su_owner_ready(nullptr) || pending.manager) return 0;
    const auto session = localSession();
    if (!session.manager) return 0;
    const int size = read<int>(session.bag, 120);
    if (size <= 0 || size > 1024) return 0;
    for (int i = 0; i < size; ++i) {
        Object s = resolve(session.manager, {session.bagId, i});
        if (!s) return 0;
        if (read<int>(s, 340) > 0 && read<Name>(s, 300)) continue;
        if (read<int>(s, 340) || read<Name>(s, 300) || read<Identity>(s, 308) != Identity{}) return 0;
        pending = session;
        destination = i;
        observed = {};
        return 1;
    }
    return 0;
}
ENTRY(su_owner_finish) {
    if (!currentThread() || !pending.manager) return 0;
    const auto session = std::exchange(pending, Session{});
    const int index = std::exchange(destination, -1);
    const auto id = std::exchange(observed, Identity{});
    if (!validKey(id) || failed.load() || localSession() != session) return 0;
    Object s = resolve(session.manager, {session.bagId, index});
    if (!s || read<Name>(s, 300) != pouchName || read<int>(s, 340) != 1
        || read<Identity>(s, 308) != id || !createChild(session.manager, id)) {
        failed.store(true);
        return 0;
    }
    return 1;
}
