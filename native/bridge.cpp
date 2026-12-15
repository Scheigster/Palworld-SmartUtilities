#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <MinHook.h>
#include <atomic>
#include <cstdint>
#include <cstring>
#include "combat.hpp"
#include "palworld_1_0_5.hpp"

namespace {
using Object = void*;
using Play = bool (*)(Object, int);
using Grant = void (*)(Object, Object, const void*, bool, bool, bool);
using Order = void (*)(Object);
Play play;
Grant grant;
Order order;
std::atomic<Protection> current{};
unsigned char* image{};

template<class T> T field(Object obj, uintptr_t offset) {
    return *reinterpret_cast<const T*>(static_cast<const unsigned char*>(obj) + offset);
}
bool valid(Object obj) {
    return obj && !(field<uint32_t>(obj, 8) & 0x60000000);
}

struct Party {
    Object holder{};
    Object active{};
    Object pawn{};
    int count{};
    bool local{};

    explicit Party(Object pc, bool resolveActive) {
        if (!valid(pc) || field<uint8_t>(pc, 0x150) != 3 || !(field<uint8_t>(pc, 0x320) & 2)) return;
        const auto isLocal = field<bool(*)(Object)>(field<Object>(pc, 0), 0x768);
        if (!isLocal(pc)) return;
        holder = reinterpret_cast<Object(*)(Object)>(image + 0x2c07390)(pc);
        if (!valid(holder) || field<Object>(holder, 0x90) != pc) return;
        auto container = field<Object>(holder, 0x218);
        if (!valid(container)) return;
        count = field<int>(container, 0x88);
        local = true;
        if (resolveActive) {
            active = reinterpret_cast<Object(*)(Object)>(image + 0x2c8fb20)(holder);
            pawn = reinterpret_cast<Object(*)(Object)>(image + 0x56047a0)(pc);
        }
    }

    int combatSize() const {
        return reinterpret_cast<int(*)(Object)>(image + 0x2a57360)(holder);
    }

    Object actor(int index) const {
        // TryGetOtomoActorBySlotIndex resolves the current handle, including reserve actors.
        return reinterpret_cast<Object(*)(Object, int)>(image + 0x2c8f8c0)(holder, index);
    }
};

bool playSkill(Object pc, int index) {
    const auto guard = current.load();
    if (guard.attacks && guard.attack(Party(pc, true), index)) return false;
    return play(pc, index);
}

void directOrder(Object holder) {
    const auto guard = current.load();
    if (guard.peaceful && valid(holder)) {
        auto pc = field<Object>(holder, 0x90);
        const Party party(pc, true);
        if (party.holder == holder && guard.directOrder(party)) return;
    }
    order(holder);
}

void grantSkills(Object component, Object source, const void* skills, bool self, bool extra, bool notify) {
    const auto guard = current.load();
    if (guard.bonuses && valid(component) && valid(source)) {
        auto recipient = field<Object>(component, 0x90);
        if (valid(recipient) && recipient != source) {
            // Resolve the recipient's trainer, so the donor may be inactive or still initializing.
            auto pc = reinterpret_cast<Object(*)(Object)>(image + 0x31523a0)(recipient);
            if (guard.bonus(Party(pc, false), source, recipient)) return;
        }
    }
    grant(component, source, skills, self, extra, notify);
}

template<class Fn> bool hook(uintptr_t rva, const char* prefix, Fn callback, Fn& original) {
    auto entry = image + rva;
    return !std::memcmp(entry, prefix, 5)
        && MH_CreateHook(entry, reinterpret_cast<void*>(callback), reinterpret_cast<void**>(&original)) == MH_OK
        && MH_QueueEnableHook(entry) == MH_OK;
}

bool install() {
    image = reinterpret_cast<unsigned char*>(GetModuleHandleW(nullptr));
    if (!supportedImage(image)) return false;
    // The UE4SS Lua state can be reloaded while native callbacks are still registered.
    HMODULE pinned;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                            reinterpret_cast<LPCWSTR>(&install), &pinned)) return false;
    if (MH_Initialize() != MH_OK) return false;
    if (hook(0x3161b10, "\x48\x89\x5c\x24\x08", playSkill, play)
        && hook(0x2c8f770, "\x48\x89\x5c\x24\x10", directOrder, order)
        && hook(0x2cbd740, "\x40\x55\x53\x56\x57", grantSkills, grant)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

// package.loadlib passes true as the sole argument. Returning one keeps that value
// on the stack without linking a second, potentially incompatible Lua runtime.
#define LUA_ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
LUA_ENTRY(su_start) {
    current.store({});
    static const bool ready = install();
    return ready ? 1 : 0;
}
LUA_ENTRY(su_combat_slot) {
    auto guard = current.load();
    ++guard.base;
    current.store(guard);
    return 0;
}
#define OPTION(name, member, value) \
    LUA_ENTRY(name) { auto guard = current.load(); guard.member = value; current.store(guard); return 0; }
OPTION(su_block_attacks, attacks, true)
OPTION(su_allow_attacks, attacks, false)
OPTION(su_force_peace, peaceful, true)
OPTION(su_allow_combat, peaceful, false)
OPTION(su_exclude_bonuses, bonuses, true)
