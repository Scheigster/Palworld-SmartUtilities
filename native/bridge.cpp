#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <MinHook.h>
#include <atomic>
#include <cstdint>
#include <cstring>
#include "combat.hpp"
#include "input_name.hpp"
#include "palworld_1_1.hpp"

namespace {
using Object = void*;
using Play = bool (*)(Object, int);
using Grant = void (*)(Object, Object, const void*, bool, bool, bool);
using Order = void (*)(Object);
using Reserve = uint8_t (*)(Object, Object, const void*, const void*);
using FixedAssign = void (*)(Object, Object, bool*);
using Tick = void (*)(Object, float);
Play play;
Grant grant;
Order order;
Order increment, decrement;
uint64_t paletteKey{};
std::atomic_bool paletteEnabled{};
Order fieldWork, campWork;
Reserve reserve;
FixedAssign fixedAssign;
Tick tick;
std::atomic_bool refreshPending{};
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
        holder = reinterpret_cast<Object(*)(Object)>(image + 0x2c38ed0)(pc);
        if (!valid(holder) || field<Object>(holder, 0x90) != pc) return;
        auto container = field<Object>(holder, 0x240);
        if (!valid(container)) return;
        count = field<int>(container, 0x88);
        local = true;
        if (resolveActive) {
            active = reinterpret_cast<Object(*)(Object)>(image + 0x2cf0260)(holder);
            pawn = reinterpret_cast<Object(*)(Object)>(image + 0x56f1950)(pc);
        }
    }

    int combatSize() const {
        return reinterpret_cast<int(*)(Object)>(image + 0x2a702e0)(holder);
    }

    Object actor(int index) const {
        // TryGetOtomoActorBySlotIndex resolves the current handle, including reserve actors.
        return reinterpret_cast<Object(*)(Object, int)>(image + 0x2cf0130)(holder, index);
    }
};

bool playSkill(Object pc, int index) {
    const auto guard = current.load();
    if (guard.attacks && guard.attack(Party(pc, true), index)) return false;
    return play(pc, index);
}

bool blockCycle(Object holder) {
    if (!paletteEnabled.load() || !valid(holder)) return false;
    auto pc = field<Object>(holder, 0x90);
    const Party party(pc, false);
    if (!party.local || party.holder != holder) return false;
    // Same PlayerInput and FKey layout as APlayerController::IsInputKeyDown.
    // Read the current frame here, even when Y and a direction arrived together.
    auto input = field<Object>(pc, 0x408);
    uint64_t key[3]{paletteKey, 0, 0};
    using IsPressed = bool (*)(Object, uint64_t*);
    return valid(input) && reinterpret_cast<IsPressed>(image + 0x5960340)(input, key);
}

void nextPal(Object holder) { if (!blockCycle(holder)) increment(holder); }
void previousPal(Object holder) { if (!blockCycle(holder)) decrement(holder); }

void directOrder(Object holder) {
    const auto guard = current.load();
    if (guard.peaceful && valid(holder)) {
        auto pc = field<Object>(holder, 0x90);
        const Party party(pc, true);
        if (party.holder == holder && guard.directOrder(party)) return;
    }
    order(holder);
}

Object actionPawn(Object action) {
    if (!valid(action)) return nullptr;
    return reinterpret_cast<Object(*)(Object)>(image + 0x2d55d30)(action);
}

Object trainer(Object actor) {
    if (!valid(actor)) return nullptr;
    return reinterpret_cast<Object(*)(Object)>(image + 0x31feb10)(actor);
}

bool preventWork(Object action) {
    const auto guard = current.load();
    if (!guard.work) return false;
    auto worker = actionPawn(action);
    return guard.blockWork(Party(trainer(worker), false), worker);
}

void follow(Object action) {
    reinterpret_cast<Order>(image + 0x28292d0)(action);
}

void chooseFieldAction(Object action) { (preventWork(action) ? follow : fieldWork)(action); }
void chooseCampAction(Object action) { (preventWork(action) ? follow : campWork)(action); }

void tickOtomo(Object action, float delta) {
    // The game only dispatches a new child when its decision changes. Replay a
    // pending work decision once on Apply, even if the Pal stays in the same base.
    if (refreshPending.load()) {
        auto worker = actionPawn(action);
        const Party party(trainer(worker), true);
        if (party.local && worker && worker == party.active && refreshPending.exchange(false)) {
            const auto guard = current.load();
            const auto decision = field<uint8_t>(action, 0x48);
            if (guard.refreshWork(party, worker, decision)) {
                auto work = decision == Protection::fieldWork ? fieldWork : campWork;
                (guard.work ? follow : work)(action);
            }
        }
    }
    tick(action, delta);
}

uint8_t reserveWork(Object manager, Object handle, const void* slot, const void* options) {
    // The base can reserve a worker independently of the Pal's current AI action.
    const auto guard = current.load();
    if (guard.work && valid(handle)) {
        auto worker = reinterpret_cast<Object(*)(Object)>(image + 0x301e3c0)(handle);
        constexpr uint8_t noAssignableSlot = 5;
        if (guard.blockWork(Party(trainer(worker), false), worker)) return noAssignableSlot;
    }
    return reserve(manager, handle, slot, options);
}

void assignWork(Object action, Object target, bool* assigned) {
    // Fixed assignment also reserves a target after dispatching the work action.
    if (preventWork(action)) {
        *assigned = false;
        return;
    }
    fixedAssign(action, target, assigned);
}

void grantSkills(Object component, Object source, const void* skills, bool self, bool extra, bool notify) {
    const auto guard = current.load();
    if (guard.bonuses && valid(component) && valid(source)) {
        auto recipient = field<Object>(component, 0x90);
        if (valid(recipient) && recipient != source) {
            // Resolve the recipient's trainer, so the donor may be inactive or still initializing.
            auto pc = trainer(recipient);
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

bool initialize() {
    image = reinterpret_cast<unsigned char*>(GetModuleHandleW(nullptr));
    if (!supportedImage(image)) return false;
    // The UE4SS Lua state can be reloaded while native callbacks are still registered.
    HMODULE pinned;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                            reinterpret_cast<LPCWSTR>(&initialize), &pinned)) return false;
    return MH_Initialize() == MH_OK;
}

bool initialized() {
    static const bool ready = initialize();
    return ready;
}

bool installPalette() {
    if (!initialized()) return false;
    paletteKey = inputName(L"Gamepad_FaceButton_Top");
    return paletteKey
        && hook(0x2cdb760, "\x40\x53\x48\x83\xec", nextPal, increment)
        && hook(0x2ccf720, "\x40\x53\x48\x83\xec", previousPal, decrement)
        && MH_ApplyQueued() == MH_OK;
}

bool install() {
    if (!initialized()) return false;
    if (hook(0x320f8c0, "\x48\x89\x5c\x24\x08", playSkill, play)
        && hook(0x2ceffe0, "\x48\x89\x5c\x24\x10", directOrder, order)
        && hook(0x2cec550, "\x40\x55\x53\x56\x57", grantSkills, grant)
        && hook(0x2829310, "\x48\x89\x5c\x24\x08", chooseFieldAction, fieldWork)
        && hook(0x2829210, "\x48\x89\x5c\x24\x08", chooseCampAction, campWork)
        && hook(0x342c9c0, "\x48\x89\x5c\x24\x08", reserveWork, reserve)
        && hook(0x2d61c70, "\x48\x8b\xc4\x48\x89", assignWork, fixedAssign)
        && hook(0x2d5ca70, "\x48\x8b\xc4\x48\x89", tickOtomo, tick)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

// combat.lua calls start(true). Returning one reuses that argument as the success
// result without linking a second, potentially incompatible Lua runtime.
#define LUA_ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
LUA_ENTRY(su_start) {
    current.store({});
    paletteEnabled.store(false);
    refreshPending.store(false);
    static const bool ready = install();
    return ready ? 1 : 0;
}
LUA_ENTRY(su_palette) {
    static const bool ready = installPalette();
    paletteEnabled.store(ready);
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
OPTION(su_block_work, work, true)
OPTION(su_allow_work, work, false)
LUA_ENTRY(su_refresh_work) {
    refreshPending.store(true);
    return 0;
}
OPTION(su_exclude_bonuses, bonuses, true)
