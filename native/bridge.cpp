#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <MinHook.h>
#include <atomic>
#include <cstdint>
#include <initializer_list>
#include "combat.hpp"
#include "presets.hpp"
#include <intrin.h>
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
// Only during the GameThread call to TryFixAssignNearestWorkSelectedOtomo.
thread_local bool assigningChest{};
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

Object localHolder(Object pc) {
    if (!valid(pc) || field<uint8_t>(pc, 0x150) != 3 || !(field<uint8_t>(pc, 0x320) & 2)) return nullptr;
    const auto isLocal = field<bool(*)(Object)>(field<Object>(pc, 0), 0x768);
    if (!isLocal(pc)) return nullptr;
    auto holder = reinterpret_cast<Object(*)(Object)>(image + targets().holder)(pc);
    return valid(holder) && field<Object>(holder, 0x90) == pc ? holder : nullptr;
}

// Only borrowed, synchronous views. The game retains ownership of every FString.
template<class T> struct ArrayView {
    T* data;
    int count, capacity;
};
struct PalId {
    GUID player, instance;
    ArrayView<wchar_t> debugName;
};
static_assert(sizeof(PalId) == 0x30);

using CopySlots = void (*)(Object, ArrayView<Object>*);
using ApplyPreset = void (*)(Object, int);
using ServerPreset = void (*)(Object, const GUID*, const ArrayView<const PalId>*, Object);
CopySlots copySlots;
ApplyPreset applyPreset;
ServerPreset serverPreset;

struct PresetRequest {
    Object holder;
    int count;
    // The configuration caps the extended party at 255 physical slots.
    GUID instances[255]{};
    bool include[255]{};
};
thread_local const PresetRequest* pendingPreset{};

bool extendedParty(Object holder, int base) {
    if (base < 1 || !valid(holder) || localHolder(field<Object>(holder, 0x90)) != holder) return false;
    auto container = field<Object>(holder, 0x240);
    return valid(container) && field<int>(container, 0x88) == base + 4;
}

void copyPresetSlots(Object holder, ArrayView<Object>* slots) {
    const auto caller = _ReturnAddress();
    copySlots(holder, slots);
    const auto& t = targets();
    const int base = current.load().base;
    if (slots->count != base + 4) return;
    // The three callers iterate a temporary array of pointers, never SlotArray itself.
    if (caller == image + t.presetAdd + 0x8d || caller == image + t.presetChange + 0xd7) {
        if (extendedParty(holder, base)) slots->count = base;
    } else if (caller == image + t.presetServer + 0x1f2 && pendingPreset && pendingPreset->holder == holder) {
        slots->count = base;
    }
}

void requestPreset(Object widget, int index) {
    const auto& t = targets();
    auto holder = reinterpret_cast<Object(*)(Object)>(image + t.presetHolder)(widget);
    const int base = current.load().base;
    if (!extendedParty(holder, base)) return applyPreset(widget, index);

    auto player = reinterpret_cast<Object(*)(Object)>(image + t.presetPlayer)(widget);
    if (!valid(player)) return;
    auto save = field<Object>(player, 0x688);
    if (!valid(save)) return;
    const auto presets = field<ArrayView<unsigned char>>(save, 0x4f0);
    if (index < 0 || index >= presets.count || !presets.data) return;
    const auto pals = field<ArrayView<unsigned char>>(presets.data + 0x20 * size_t(index), 0x10);
    if (!pals.data || pals.count <= 0 || pals.count > base + 4 || pals.count > 255) return;

    PresetFilter filter{base};
    auto slots = field<ArrayView<Object>>(field<Object>(holder, 0x240), 0x80);
    if (!slots.data) return;
    for (int i = 0; i < 4; ++i) {
        auto slot = slots.data[base + i];
        if (!valid(slot)) return;
        auto handle = field<Object(*)(Object)>(field<Object>(slot, 0), 0x2b0)(slot);
        if (!handle) continue;
        if (!valid(handle)) return;
        filter.utility[i] = field<GUID>(handle, 0x58);
        if (filter.utility[i] == GUID{}) return;
    }

    PresetRequest request{holder, pals.count};
    // Vanilla compacts gaps. Use SaveParameter.SlotId.SlotIndex, not the array position.
    for (int i = 0; i < pals.count; ++i) {
        auto element = pals.data + i * 0x3c0;
        request.instances[i] = field<GUID>(element, 0x10);
        request.include[i] = filter.accept(field<int>(element, 0x198), request.instances[i]);
    }
    // Solo dispatches the server RPC synchronously on the same thread.
    auto previous = pendingPreset;
    pendingPreset = &request;
    applyPreset(widget, index);
    pendingPreset = previous;
}

void applyCombatPreset(Object component, const GUID* player, const ArrayView<const PalId>* ids, Object name) {
    const auto request = pendingPreset;
    if (!request) return serverPreset(component, player, ids, name);
    const int base = current.load().base;
    if (!ids || !ids->data || ids->count != request->count || !extendedParty(request->holder, base)) return;
    PalId combat[255];
    int count = 0;
    for (int i = 0; i < ids->count; ++i) {
        if (ids->data[i].instance != request->instances[i]) return;
        if (request->include[i]) combat[count++] = ids->data[i];
    }
    if (!count || count > base) return;
    ArrayView<const PalId> filtered{combat, count, count};
    serverPreset(component, player, &filtered, name);
}

struct Party {
    Object holder{};
    Object active{};
    Object pawn{};
    int count{};
    bool local{};

    explicit Party(Object pc, bool resolveActive, bool resolvePawn = false) {
        holder = localHolder(pc);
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
    if (localHolder(pc) != holder) return false;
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
    return guard.blockWork(Party(trainer(worker), assigningChest), worker, assigningChest);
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
        if (guard.blockWork(Party(trainer(worker), assigningChest), worker, assigningChest)) {
            return noAssignableSlot;
        }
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
    if (!(t.presets || t.attacks || t.orders || t.work || t.bonuses || t.palette)) return false;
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
LUA_ENTRY(su_start) {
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
LUA_ENTRY(su_presets) {
    const auto& t = targets();
    static const bool ready = initialized() && t.presets && install({
        {t.presetSlots, copyPresetSlots, copySlots}, {t.presetApply, requestPreset, applyPreset},
        {t.presetServer, applyCombatPreset, serverPreset}});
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
LUA_ENTRY(su_begin_chest) {
    if (assigningChest) return 0;
    assigningChest = true;
    return 1;
}
LUA_ENTRY(su_end_chest) {
    assigningChest = false;
    return 0;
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
