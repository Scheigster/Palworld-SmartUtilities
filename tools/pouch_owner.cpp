// Manual ownership experiment for an isolated solo world. No file I/O or saved mapping.
#include "pouch_native.hpp"
#include <intrin.h>
#include <utility>

namespace {
using namespace pouch;
using Init = void(*)(Object, const Identity*, Object);
using Serialize = void(*)(Object, void*);
using FinishWork = void(*)(Object, Object);
Init init;
Serialize serialize;
FinishWork finishWork;
Object definition;
Session pending;
int destination = -1;
Identity observed;
std::array<Identity, 2> restored;
size_t count;
std::atomic<bool> enabled{}, failed{};
bool expectEquipment;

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

bool childIdentity(Identity id) {
    return validKey(id) && id.local != equipmentId;
}
bool produced(Object slot, Identity id) {
    return childIdentity(id) && valid(slot) && read<Name>(slot, 300) == pouchName
        && read<int>(slot, 340) == 1 && read<Identity>(slot, 308) == id;
}
bool fromLoad(uintptr_t caller) { return caller == 0x2ecfa40; }
bool matches(Object instance) {
    return valid(instance) && read<Object>(instance, 0) == base + 0x7436618
        && read<Name>(instance, 96) == pouchName;
}
bool createContainer(Object manager, Guid key, Array<Name> names) {
    if (!valid(manager) || manager != findFirst(L"PalItemContainerManager")) return false;
    auto save = findFirst(L"PalSaveGameManager");
    if (!valid(save) || lookup(manager, key) || game<bool(*)(Object, int)>(0x3212be0)(save, 2)) return false;
    auto table = read<Object>(manager, 0x78);
    if (!table || read<Object>(table, 0x30) != base + 0x2faf700) return false;
    Params params{};
    if (game<Params*(*)(Params*)>(0x2979e90)(&params) != &params || params.count || params.others
        || params.initial.data || params.typeA.data || params.typeB.data || params.names.data) return false;
    // The native registry copies permission entries and BelongInfo before returning.
    params.names = names;
    Spec spec{key, names.size, {}};
    Object child{};
    using Register = void(*)(Object, const Spec*, const void*, const void*, Object*);
    game<Register>(0x2faf700)(manager + 0x78, &spec, &params.belongVtable, &params.typeA, &child);
    return (key == equipmentId ? equipment(child) : marked(child, key)) && lookup(manager, key) == child;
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

bool mayProduce(bool blocked, bool busy, int requested, int remaining, Guid player) {
    return !blocked && !busy && requested == 1 && remaining == 1 && player == Guid{0, 0, 0, 1};
}

void onFinishWork(Object model, Object work) {
    if (!enabled.load() || !currentThread() || !valid(model) || read<Name>(model, 0x290) != pouchName
        || !testWorld()) return finishWork(model, work);
    auto reject = [] { failed.store(true); };
    if (!mayProduce(failed.load(), pending.manager != nullptr, read<int>(model, 0x298),
        read<int>(model, 0x29c), read<Guid>(model, 0x2bc))) return reject();
    auto session = localSession();
    if (!session.manager || game<Object(*)(Object)>(0x32e7ac0)(model) != session.manager) return reject();
    auto output = game<Object(*)(Object)>(0x300dd50);
    auto slot = output(model);
    if (!emptySlot(slot)) return reject();
    SlotId key{read<Guid>(slot, 284), read<int>(slot, 280)};
    auto station = lookup(session.manager, key.container);
    if (key.index != 5 || !valid(station) || read<int>(station, 120) != 6
        || read<Guid>(station, 248) == Guid{} || resolve(session.manager, key) != slot)
        return reject();
    pending = session;
    observed = {};
    finishWork(model, work);
    pending = {};
    const auto id = std::exchange(observed, Identity{});
    Object item{};
    if (failed.load() || localSession() != session || !valid(model) || output(model) != slot
        || lookup(session.manager, key.container) != station || resolve(session.manager, key) != slot
        || !produced(slot, id) || !game<bool(*)(Object, Object*)>(0x2fc4af0)(slot, &item)
        || !matches(item) || read<Identity>(item, 64) != id
        || !createContainer(session.manager, id.local, {spheres.data(), 10, 10})) failed.store(true);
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
    if (!testWorld() || !childIdentity(id) || count >= restored.size() || (count && restored[0] == id)
        || !valid(save) || !game<bool(*)(Object, int)>(0x3212be0)(save, 2)) {
        failed.store(true);
        return;
    }
    // Load ordering is controlled by the engine. Check the registry again once the player is present.
    if (!count) game<void(*)(Object, const Guid*)>(0x321cd90)(save, &equipmentId);
    restored[count++] = id;
    game<void(*)(Object, const Guid*)>(0x321cd90)(save, &id.local);
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x2ee2480, "\x0f\x10\x02\x0f\x10", onInit, init)
        && hook(0x3012d70, "\x48\x89\x5c\x24\x18", onFinishWork, finishWork)
        && hook(0x2eefed0, "\x4c\x8b\xdc\x49\x89", onSerialize, serialize)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
static int start(bool resume) {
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
    expectEquipment = resume;
    enabled.store(true);
    return 1;
}
ENTRY(su_owner_start) { return start(false); }
ENTRY(su_owner_resume_equipment) { return start(true); }
ENTRY(su_owner_ready) {
    if (!currentThread() || !enabled.load() || failed.load()) return 0;
    const auto session = localSession();
    if (!session.manager) return 0;
    auto c = lookup(session.manager, equipmentId);
    if (!expectEquipment && c) return 0;
    if (expectEquipment) {
        if (!equipment(c)) return 0;
        auto slot = resolve(session.manager, {equipmentId, 0});
        if (!emptySlot(slot)) {
            if (!slot || read<int>(slot, 340) != 1 || read<Name>(slot, 300) != pouchName) return 0;
            auto id = read<Identity>(slot, 308);
            Object item{};
            if (!childIdentity(id) || !marked(lookup(session.manager, id.local), id.local)
                || !game<bool(*)(Object, Object*)>(0x2fc4af0)(slot, &item) || !matches(item)
                || read<Identity>(item, 64) != id) return 0;
        }
    }
    for (size_t i = 0; i < count; ++i) {
        const auto key = restored[i].local;
        if (!marked(lookup(session.manager, key), key)) return 0;
    }
    count = 0;
    restored = {};
    return 1;
}
ENTRY(su_owner_available) {
    return currentThread() && expectEquipment && su_owner_ready(nullptr);
}
ENTRY(su_owner_stop) {
    if (!currentThread() || pending.manager || findFirst(L"PalItemContainerManager")) return 0;
    definition = nullptr;
    return enabled.exchange(false);
}
ENTRY(su_owner_create_equipment) {
    if (!su_owner_ready(nullptr) || pending.manager) return 0;
    auto session = localSession();
    if (expectEquipment || !session.manager || !createContainer(session.manager, equipmentId, {&pouchName, 1, 1})) return 0;
    expectEquipment = true;
    return emptySlot(resolve(session.manager, {equipmentId, 0}));
}
ENTRY(su_owner_remove_equipment) {
    if (!su_owner_ready(nullptr) || pending.manager) return 0;
    auto session = localSession();
    if (!session.manager || !equipment(lookup(session.manager, equipmentId))) return 0;
    auto slot = resolve(session.manager, {equipmentId, 0});
    if (!emptySlot(slot) || localSession() != session) return 0;
    game<void(*)(Object, const Guid*)>(0x2fbcbf0)(session.manager, &equipmentId);
    if (lookup(session.manager, equipmentId)) return 0;
    expectEquipment = false;
    return 1;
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
        if (!emptySlot(s)) return 0;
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
    if (!produced(s, id)
        || !createContainer(session.manager, id.local, {spheres.data(), 10, 10})) {
        failed.store(true);
        return 0;
    }
    return 1;
}
