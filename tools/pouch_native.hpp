#pragma once

#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include "game_build.hpp"
#include <MinHook.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <string_view>

namespace pouch {
using Object = unsigned char*;
using Name = uint64_t;
struct Guid {
    uint32_t a, b, c, d;
    bool operator==(const Guid&) const = default;
};
struct Identity {
    Guid world, local;
    bool operator==(const Identity&) const = default;
};
struct SlotId { Guid container; int index; };
struct Stack { SlotId slot; int count; };
template<class T> struct Array { T* data; int size, capacity; };
static_assert(sizeof(Identity) == 32 && sizeof(Stack) == 24 && sizeof(Array<Name>) == 16);

constexpr bool validKey(Identity id) {
    return id.world == Guid{} && id.local != Guid{};
}

inline Object base;
inline Name pouchName;
inline std::array<Name, 10> spheres;
inline bool (*onGameThread)();
inline Object (*findFirst)(const wchar_t*);
inline DWORD ownerThread;

template<class T> T read(Object obj, size_t offset) {
    T value;
    std::memcpy(&value, obj + offset, sizeof value);
    return value;
}
template<class T> T game(size_t offset) { return reinterpret_cast<T>(base + offset); }
inline bool valid(Object obj) { return obj && !(read<uint32_t>(obj, 8) & 0x60000000); }
inline bool currentThread() {
    return ownerThread == GetCurrentThreadId() && onGameThread && onGameThread();
}
#define SU_WORLD_TEXT_INNER(x) L##x
#define SU_WORLD_WIDE(x) SU_WORLD_TEXT_INNER(x)
#define SU_STRINGIFY(x) SU_WORLD_WIDE(#x)
#define SU_WORLD_TEXT(x) SU_STRINGIFY(x)
inline bool matchesWorld(std::wstring_view path) {
    constexpr std::wstring_view world = SU_WORLD_TEXT(SU_TEST_WORLD);
    static_assert(world.size() == 32);
    if (path.ends_with(L'/')) path.remove_suffix(1);
    return path.substr(path.find_last_of(L"/\\") + 1) == world;
}
inline bool testWorld() {
    if (!currentThread()) return false;
    auto instance = findFirst(L"PalGameInstance");
    if (!valid(instance)) return false;
    const auto path = read<Array<wchar_t>>(instance, 0x798);
    return path.data && path.size > 1 && path.size <= path.capacity && path.size < 1024
        && !path.data[path.size - 1] && matchesWorld({path.data, static_cast<size_t>(path.size - 1)});
}
inline Name name(const wchar_t* text) {
    Name id{};
    game<void(*)(Name*, const wchar_t*, int)>(0x34e5700)(&id, text, 0);
    return id;
}
inline bool initialize() {
    base = reinterpret_cast<Object>(GetModuleHandleW(nullptr));
    if (!supportedImage(base)) return false;
    auto ue = GetModuleHandleW(L"UE4SS.dll");
    if (!ue) return false;
    onGameThread = reinterpret_cast<bool(*)()>(GetProcAddress(ue, "?IsInGameThreadRaw@Unreal@RC@@YA_NXZ"));
    findFirst = reinterpret_cast<Object(*)(const wchar_t*)>(
        GetProcAddress(ue, "?FindFirstOf@UObjectGlobals@Unreal@RC@@YAPEAVUObject@23@PEB_W@Z"));
    if (!findFirst || !onGameThread || !onGameThread()) return false;
    ownerThread = GetCurrentThreadId();
    pouchName = name(L"SmartUtility_SpherePouch");
    constexpr const wchar_t* labels[] = {
        L"PalSphere", L"PalSphere_Mega", L"PalSphere_Giga", L"PalSphere_Tera", L"PalSphere_Master",
        L"PalSphere_Legend", L"PalSphere_Ultimate", L"PalSphere_Exotic", L"PalSphere_Ancient_1", L"PalSphere_Ancient_2"
    };
    static_assert(std::size(labels) == spheres.size());
    for (size_t i = 0; i < spheres.size(); ++i) {
        spheres[i] = name(labels[i]);
        if (!spheres[i]) return false;
    }
    HMODULE pinned;
    return pouchName && GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
        reinterpret_cast<LPCWSTR>(&initialize), &pinned) && MH_Initialize() == MH_OK;
}
template<class Fn> bool hook(size_t rva, const char* bytes, Fn target, Fn& original) {
    return !std::memcmp(base + rva, bytes, 5)
        && MH_CreateHook(base + rva, reinterpret_cast<void*>(target), reinterpret_cast<void**>(&original)) == MH_OK
        && MH_QueueEnableHook(base + rva) == MH_OK;
}
inline Object lookup(Object manager, const Guid& id) {
    return game<Object(*)(Object, const Guid*)>(0x2faab30)(manager, &id);
}
struct Session {
    Object manager{}, controller{}, pawn{}, bag{};
    Guid bagId{};
    bool operator==(const Session&) const = default;
};
inline Session localSession() {
    if (!testWorld()) return {};
    auto manager = findFirst(L"PalItemContainerManager");
    if (!valid(manager)) return {};
    auto pc = game<Object(*)(Object)>(0x32e8ca0)(manager);
    if (!valid(pc) || read<uint8_t>(pc, 0x150) != 3 || game<Object(*)(Object)>(0x32e7ac0)(pc) != manager) return {};
    auto player = game<Object(*)(Object)>(0x2c63ee0)(pc);
    if (!valid(player)) return {};
    auto uid = game<const Guid*(*)(Object)>(0x31502a0)(pc);
    if (!uid || *uid != Guid{0, 0, 0, 1}) return {};
    auto pawn = game<Object(*)(Object)>(0x56047a0)(pc);
    auto inventory = read<Object>(player, 0x638);
    Object bag{};
    if (!valid(pawn) || !valid(inventory)
        || !game<bool(*)(Object, uint8_t, Object*)>(0x31abff0)(inventory, 0, &bag) || !valid(bag)) return {};
    auto key = read<Guid>(bag, 56);
    if (key == Guid{} || lookup(manager, key) != bag) return {};
    return {manager, pc, pawn, bag, key};
}
inline Object resolve(Object manager, const SlotId& key) {
    Object slot{};
    if (key.index < 0 || key.container == Guid{}
        || !game<bool(*)(Object, const SlotId*, Object*)>(0x2fc4d00)(manager, &key, &slot)
        || !valid(slot) || read<int>(slot, 280) != key.index || read<Guid>(slot, 284) != key.container) return nullptr;
    return slot;
}
inline bool reserved(Object child, Guid id, const Name* names, int size) {
    if (!valid(child) || read<Guid>(child, 56) != id || read<Guid>(child, 248) != Guid{}
        || read<int>(child, 120) != size || read<int>(child, 136) || read<int>(child, 152)) return false;
    const auto ids = read<Array<Name>>(child, 160);
    return ids.size == size && ids.capacity >= size && ids.data
        && !std::memcmp(ids.data, names, size * sizeof(Name));
}
inline bool marked(Object child, Guid id) {
    return reserved(child, id, spheres.data(), static_cast<int>(spheres.size()));
}
// "SUPOUCHEQUIP" plus the last word of the only accepted UID (0-0-0-1).
constexpr Guid equipmentId{0x5355504f, 0x55434845, 0x51554950, 1};

inline bool equipment(Object c) {
    return reserved(c, equipmentId, &pouchName, 1);
}
inline bool emptySlot(Object slot) {
    return valid(slot) && !read<int>(slot, 340) && !read<Name>(slot, 300) && read<Identity>(slot, 308) == Identity{};
}
struct Equipped {
    Object container{};
    Identity id{};
};
inline Equipped equippedChild(const Session& owner) {
    if (!equipment(lookup(owner.manager, equipmentId))) return {};
    auto slot = resolve(owner.manager, {equipmentId, 0});
    if (!slot || read<int>(slot, 340) != 1 || read<Name>(slot, 300) != pouchName) return {};
    auto id = read<Identity>(slot, 308);
    Object item{};
    if (!validKey(id) || id.local == owner.bagId || id.local == equipmentId
        || !game<bool(*)(Object, Object*)>(0x2fc4af0)(slot, &item) || !valid(item)
        || read<Name>(item, 96) != pouchName || read<Identity>(item, 64) != id) return {};
    auto c = lookup(owner.manager, id.local);
    return marked(c, id.local) ? Equipped{c, id} : Equipped{};
}
}
