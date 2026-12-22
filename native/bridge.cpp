#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <MinHook.h>
#include <atomic>
#include <cstdint>
#include <initializer_list>
#include "combat.hpp"
#include "input_name.hpp"
#include "resolve.hpp"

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

native::Targets resolve() {
    wchar_t path[32768];
    const auto length = GetModuleFileNameW(nullptr, path, static_cast<DWORD>(std::size(path)));
    if (!length || length >= std::size(path)) path[0] = 0;
    return native::Targets(native::Image(path, image));
}

const native::Targets& targets() {
    static const auto result = resolve();
    return result;
}

template<class T> T field(Object obj, uintptr_t offset) {
    return *reinterpret_cast<const T*>(static_cast<const unsigned char*>(obj) + offset);
}
bool valid(Object obj) {
    return obj && !(field<uint32_t>(obj, 8) & 0x60000000);
}

struct Owners {
    struct Entry { uintptr_t controller, holder, container; };
    Entry entries[8]{};
    unsigned count{};
    ULONGLONG until{};

    bool add(uintptr_t pc, uintptr_t holder, uintptr_t container) {
        if (!pc || !holder || !container || count >= std::size(entries)) return false;
        for (unsigned i=0; i<count; ++i) {
            const auto& e = entries[i];
            if (e.controller == pc || e.holder == holder || e.container == container) return false;
        }
        entries[count++] = {pc, holder, container};
        return true;
    }

    bool permits(uintptr_t pc, uintptr_t holder, uintptr_t container, ULONGLONG now) const {
        if (now >= until) return false;
        for (unsigned i=0; i<count; ++i) {
            const auto& e = entries[i];
            if (e.controller == pc && e.holder == holder && e.container == container) return true;
        }
        return false;
    }
};

// Only compare addresses supplied by the GameThread. Never dereference them.
// Publish a complete replacement so disconnects and map changes revoke access.
SRWLOCK ownerLock = SRWLOCK_INIT;
Owners owners, pending;
uintptr_t addressParts[3]{};
unsigned digits{};
std::atomic_bool networked{};
bool paired(Object pc, Object holder) {
    auto container = field<uintptr_t>(holder, 0x240);
    AcquireSRWLockShared(&ownerLock);
    bool allowed = owners.permits(reinterpret_cast<uintptr_t>(pc), reinterpret_cast<uintptr_t>(holder),
                                  container, GetTickCount64());
    ReleaseSRWLockShared(&ownerLock);
    return allowed;
}

Object playerHolder(Object pc, bool allowRemote = false) {
    if (!valid(pc) || field<uint8_t>(pc, 0x150) != 3 || !(field<uint8_t>(pc, 0x320) & 2)) return nullptr;
    const auto isLocal = field<bool(*)(Object)>(field<Object>(pc, 0), 0x768);
    const bool local = isLocal(pc);
    if (!local && !(allowRemote && networked.load())) return nullptr;
    auto holder = reinterpret_cast<Object(*)(Object)>(image + targets().holder)(pc);
    if (!valid(holder) || field<Object>(holder, 0x90) != pc) return nullptr;
    return !networked.load() || paired(pc, holder) ? holder : nullptr;
}

struct Party {
    Object holder{};
    Object active{};
    Object pawn{};
    int count{};
    bool local{};

    explicit Party(Object pc, bool resolveActive, bool resolvePawn = false) {
        holder = playerHolder(pc, true);
        if (!holder) return;
        auto container = field<Object>(holder, 0x240);
        if (!valid(container)) return;
        count = field<int>(container, 0x88);
        local = true;
        if (resolveActive) {
            active = reinterpret_cast<Object(*)(Object)>(image + targets().active)(holder);
            if (resolvePawn) pawn = reinterpret_cast<Object(*)(Object)>(image + targets().pawn)(pc);
        }
    }

    int combatSize() const {
        return reinterpret_cast<int(*)(Object)>(image + targets().size)(holder);
    }

    Object actor(int index) const {
        // TryGetOtomoActorBySlotIndex resolves the current handle, including reserve actors.
        return reinterpret_cast<Object(*)(Object, int)>(image + targets().actor)(holder, index);
    }
};

bool playSkill(Object pc, int index) {
    const auto guard = current.load();
    if (guard.attacks && guard.attack(Party(pc, true, true), index)) return false;
    return play(pc, index);
}

bool blockCycle(Object holder) {
    if (!paletteEnabled.load() || !valid(holder)) return false;
    auto pc = field<Object>(holder, 0x90);
    if (playerHolder(pc) != holder) return false;
    // Same PlayerInput and FKey layout as APlayerController::IsInputKeyDown.
    // Read the current frame here, even when Y and a direction arrived together.
    auto input = field<Object>(pc, 0x408);
    uint64_t key[3]{paletteKey, 0, 0};
    using IsPressed = bool (*)(Object, uint64_t*);
    return valid(input) && reinterpret_cast<IsPressed>(image + targets().pressed)(input, key);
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
    return reinterpret_cast<Object(*)(Object)>(image + targets().worker)(action);
}

Object trainer(Object actor) {
    if (!valid(actor)) return nullptr;
    return reinterpret_cast<Object(*)(Object)>(image + targets().trainer)(actor);
}

bool preventWork(Object action) {
    const auto guard = current.load();
    if (!guard.work) return false;
    auto worker = actionPawn(action);
    return guard.blockWork(Party(trainer(worker), false), worker);
}

void follow(Object action) {
    reinterpret_cast<Order>(image + targets().follow)(action);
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
        auto worker = reinterpret_cast<Object(*)(Object)>(image + targets().handle)(handle);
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

struct Hook {
    void* entry;
    void* callback;
    void** original;

    template<class Fn> Hook(DWORD rva, Fn replacement, Fn& trampoline)
        : entry(image + rva), callback(reinterpret_cast<void*>(replacement)),
          original(reinterpret_cast<void**>(&trampoline)) {}
};

bool install(std::initializer_list<Hook> hooks) {
    for (auto& h : hooks) {
        if (MH_CreateHook(h.entry, h.callback, h.original) != MH_OK) {
            for (auto& created : hooks) {
                if (&created == &h) break;
                MH_RemoveHook(created.entry);
            }
            return false;
        }
    }
    // Never queue a failed group for activation by a subsequent feature.
    // Keep published trampolines alive for callbacks already in flight.
    for (auto& h : hooks) {
        if (MH_EnableHook(h.entry) != MH_OK) {
            for (auto& enabled : hooks) {
                if (&enabled == &h) break;
                MH_DisableHook(enabled.entry);
            }
            return false;
        }
    }
    return true;
}

bool initialize() {
    image = reinterpret_cast<unsigned char*>(GetModuleHandleW(nullptr));
    const auto& t = targets();
    if (!(t.attacks || t.orders || t.work || t.bonuses || t.palette)) return false;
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

}

// Returning one reuses the caller's true argument without linking another Lua runtime.
#define LUA_ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
LUA_ENTRY(su_begin_owners) {
    pending = {};
    digits = 0;
    return 0;
}
#define DIGIT(n) LUA_ENTRY(su_address##n) { \
    if (digits >= 48) return 0; \
    auto& part = addressParts[digits++ / 16]; \
    part = (part << 4) | n; \
    return 1; \
}
DIGIT(0) DIGIT(1) DIGIT(2) DIGIT(3) DIGIT(4) DIGIT(5) DIGIT(6) DIGIT(7)
DIGIT(8) DIGIT(9) DIGIT(10) DIGIT(11) DIGIT(12) DIGIT(13) DIGIT(14) DIGIT(15)
LUA_ENTRY(su_owner) {
    if (digits != 48) return 0;
    digits = 0;
    return pending.add(addressParts[0], addressParts[1], addressParts[2]);
}
LUA_ENTRY(su_publish_owners) {
    pending.until = GetTickCount64() + 1200;
    AcquireSRWLockExclusive(&ownerLock);
    owners = pending;
    ReleaseSRWLockExclusive(&ownerLock);
    networked.store(true);
    return 0;
}
LUA_ENTRY(su_start) {
    networked.store(false);
    current.store({});
    paletteEnabled.store(false);
    refreshPending.store(false);
    return initialized() ? 1 : 0;
}
LUA_ENTRY(su_palette) {
    if (!initialized() || !targets().palette) return 0;
    static const bool ready = [] {
        paletteKey = inputName(L"Gamepad_FaceButton_Top");
        return paletteKey && install({{targets().next, nextPal, increment},
                                      {targets().previous, previousPal, decrement}});
    }();
    paletteEnabled.store(ready);
    return ready ? 1 : 0;
}
LUA_ENTRY(su_attacks) {
    static const bool ready = initialized() && targets().attacks && install({{targets().play, playSkill, play}});
    return ready ? 1 : 0;
}
LUA_ENTRY(su_orders) {
    static const bool ready = initialized() && targets().orders && install({{targets().order, directOrder, order}});
    return ready ? 1 : 0;
}
LUA_ENTRY(su_bonuses) {
    static const bool ready = initialized() && targets().bonuses && install({{targets().grant, grantSkills, grant}});
    return ready ? 1 : 0;
}
LUA_ENTRY(su_work) {
    static const bool ready = initialized() && targets().work && install({
        {targets().field, chooseFieldAction, fieldWork}, {targets().camp, chooseCampAction, campWork},
        {targets().reserve, reserveWork, reserve}, {targets().assign, assignWork, fixedAssign},
        {targets().tick, tickOtomo, tick}});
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
