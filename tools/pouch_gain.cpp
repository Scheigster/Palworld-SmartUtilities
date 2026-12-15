// Both destinations are planned before the engine applies either change.
#include "pouch_plan.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
struct Grant { Name type; int count; };
using Add = uint8_t(*)(Object, const Grant*, const Guid*, void*, void*, void*);
using CollectProduct = uint8_t(*)(Object, Object, Object, bool);
using Move = uint8_t(*)(Object, const Guid*, Array<Stack>*, Object);
Plan plan;
Add add;
CollectProduct collectProduct;
Move moveStacks;
Stack product;
Session owner;
Stock stock;
bool active, inside, seen, failed, enabled, single, listening;
int received, stored;

int sphereIndex(Name type) {
    auto it = std::find(spheres.begin(), spheres.end(), type);
    return type && it != spheres.end() ? static_cast<int>(it - spheres.begin()) : -1;
}
bool eligible(uintptr_t site, Name type, bool automatic) {
    return automatic && (site == 0x317aed2 || site == 0x30739fb) && sphereIndex(type) >= 0;
}

int portion(int count, int current, int limit, bool automatic) {
    if (!automatic || count <= 0 || current < 0 || current >= limit) return 0;
    return std::min(count, limit - current);
}
bool accepted(Array<Change> changes, Guid id, int index, Name type, int after) {
    if (changes.size != 1 || changes.capacity < 1 || !changes.data) return false;
    auto& entry = changes.data[0];
    return entry.slot.container == id && entry.slot.index == index && entry.item.type == type
        && entry.item.identity == Identity{} && entry.item.count == after;
}
bool current() {
    return owner == localSession() && readStock(owner, stock.type) == stock;
}
bool allowed(Object slot, Name type) {
    if (!valid(slot) || read<int>(slot, 360) || read<int>(slot, 376)) return false;
    auto ids = read<Array<Name>>(slot, 384);
    return ids.size == 1 && ids.capacity >= 1 && ids.data && *ids.data == type;
}
int stackLimit(Name type) {
    auto ids = findFirst(L"PalItemIDManager");
    if (!valid(ids)) return 0;
    auto data = game<Object(*)(Object, Name)>(0x32651f0)(ids, type);
    return valid(data) && read<Name>(data, 0x28) == type ? read<int>(data, 0x78) : 0;
}

bool prepare(uintptr_t site, Name type, int amount) {
    if (!listening) return !seen && type == stock.type;
    if (failed || !eligible(site, type, enabled) || amount <= 0 || owner != localSession()) return false;
    stock = readStock(owner, type);
    if (!stock.container || amount > INT_MAX - stock.bag - stock.child
        || !allowed(resolve(owner.manager, {stock.id.local, sphereIndex(type)}), type)) return false;
    seen = false;
    received = stored = 0;
    return true;
}

void refresh() {
    if (!listening || failed || !current()) return;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    if (valid(player) && valid(read<Object>(player, 0x638)))
        game<void(*)(Object)>(0x31af5d0)(read<Object>(player, 0x638));
    else failed = true;
}

bool factoryMove(uintptr_t site, Array<Stack> inputs, Stack expected) {
    if (site != 0x31975a9 || !inputs.data || inputs.size != 1 || inputs.capacity < 1
        || expected.slot.container == Guid{} || expected.slot.index != 5 || expected.count <= 0) return false;
    const auto& from = inputs.data[0];
    return from.slot.container == expected.slot.container && from.slot.index == expected.slot.index
        && from.count == expected.count;
}

__declspec(noinline) uint8_t pickup(Object player, Object actor, Object slot, bool notify) {
    if (_ReturnAddress() != base + 0x30739fb || !currentThread() || !active || inside || !valid(slot)
        || !prepare(0x30739fb, read<Name>(slot, 300), read<int>(slot, 340)))
        return collectProduct(player, actor, slot, notify);
    if (!current() || read<Identity>(slot, 308) != Identity{}) return 27;
    Stack from{{read<Guid>(slot, 284), read<int>(slot, 280)}, read<int>(slot, 340)};
    auto station = lookup(owner.manager, from.slot.container);
    if (!valid(station) || read<int>(station, 120) != 6 || read<Guid>(station, 248) == Guid{}
        || from.slot.index != 5 || from.count <= 0 || resolve(owner.manager, from.slot) != slot) return 27;
    product = from;
    inside = true;
    auto result = collectProduct(player, actor, slot, notify);
    inside = false;
    product = {};
    if (!seen || !current() || (!result && !emptySlot(resolve(owner.manager, from.slot)))) failed = true;
    if (!result) refresh();
    return result;
}

__declspec(noinline) uint8_t moveProduct(Object manager, const Guid* target, Array<Stack>* sources, Object permissions) {
    auto site = reinterpret_cast<uintptr_t>(_ReturnAddress()) - reinterpret_cast<uintptr_t>(base);
    if (!currentThread() || !inside || !product.count || !sources || !factoryMove(site, *sources, product))
        return moveStacks(manager, target, sources, permissions);
    if (seen || !current() || manager != owner.manager || !target || *target != owner.bagId) return 27;
    auto limit = stackLimit(stock.type);
    if (limit <= 0) return 15;
    auto destination = resolve(manager, {stock.id.local, sphereIndex(stock.type)});
    bool store = allowed(destination, stock.type)
        && portion(product.count, stock.child, limit, enabled) == product.count;
    seen = true;
    auto result = moveStacks(manager, store ? &stock.id.local : target, sources, permissions);
    if (!result) {
        if (store) stock.child += product.count;
        else stock.bag += product.count;
    }
    if (!current() || (result && !listening)) failed = true;
    return result;
}

__declspec(noinline) uint8_t route(Object manager, const Guid* bag, const Array<Item>* items,
        const Array<Stack>* costs, Array<Change>* changes, Array<uint8_t>* overflow) {
    if (_ReturnAddress() != base + 0x2fbca34 || !currentThread() || !inside || product.count)
        return plan(manager, bag, items, costs, changes, overflow);
    if (seen || !current() || manager != owner.manager || !bag || *bag != owner.bagId || !costs || costs->size
        || !changes || changes->size || !overflow || overflow->size || !items || items->size != 1
        || !items->data || items->capacity < 1 || items->data->type != stock.type
        || items->data->identity != Identity{} || items->data->count != received) {
        failed = true;
        return 27;
    }
    seen = true;
    int limit = stackLimit(stock.type);
    if (limit <= 0) return 15;
    int take = portion(received, stock.child, limit, enabled);
    if (single) take = std::min(take, 1);
    if (!take) return plan(manager, bag, items, costs, changes, overflow);
    int index = sphereIndex(stock.type);
    if (!allowed(resolve(manager, {stock.id.local, index}), stock.type))
        return plan(manager, bag, items, costs, changes, overflow);
    Item item = *items->data;
    item.count = take;
    Array<Item> batch{&item, 1, 1};
    auto result = plan(manager, &stock.id.local, &batch, costs, changes, overflow);
    if (result >= 2 || overflow->size || !accepted(*changes, stock.id.local, index, stock.type, stock.child + take)
        || !current()) {
        changes->size = overflow->size = 0;
        if (current()) return plan(manager, bag, items, costs, changes, overflow);
        failed = true;
        return 27;
    }
    stored = take;
    if (received == take) return result;
    item.count = received - take;
    return plan(manager, bag, &batch, costs, changes, overflow);
}

__declspec(noinline) uint8_t receive(Object manager, const Grant* grant, const Guid* target,
        void* options, void* context, void* output) {
    if (_ReturnAddress() != base + 0x317aed2 || !currentThread() || !active || inside
        || !grant || !target || *target != owner.bagId || manager != owner.manager
        || !prepare(0x317aed2, grant->type, grant->count))
        return add(manager, grant, target, options, context, output);
    if (!current() || grant->count <= 0 || (!listening && grant->count > 3)) return 27;
    inside = true;
    received = grant->count;
    auto result = add(manager, grant, target, options, context, output);
    inside = false;
    if (result == 0) {
        stock.child += stored;
        stock.bag += received - stored;
    }
    if ((!listening && result) || !seen || !current()) failed = true;
    if (!result) refresh();
    return result;
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x2fbc7c0, "\x48\x89\x5c\x24\x10", receive, add)
        && hook(0x3197690, "\x48\x83\xec\x38\x45", pickup, collectProduct)
        && hook(0x2fbaf60, "\x48\x8b\xc4\x48\x89", moveProduct, moveStacks)
        && hook(0x2fc0ff0, "\x40\x55\x53\x56\x57", route, plan)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
static bool start(bool continuous) {
    static const bool ready = install();
    if (!ready || !currentThread() || failed || active) return 0;
    owner = localSession();
    if (!owner.manager) return 0;
    if (continuous) {
        if (!equipment(lookup(owner.manager, equipmentId))) return false;
    } else {
        stock = readStock(owner, spheres[0]);
        if (!stock.container || stock.bag > 7 || stock.child > 7
            || !allowed(resolve(owner.manager, {stock.id.local, 0}), stock.type)) return false;
    }
    listening = continuous;
    active = enabled = true;
    single = seen = false;
    received = stored = 0;
    return 1;
}
ENTRY(su_gain_start) { return start(false); }
ENTRY(su_gain_listen) { return start(true); }
ENTRY(su_gain_ready) { return currentThread() && listening && active && !inside && !failed && owner == localSession(); }
ENTRY(su_gain_stop) {
    if (!currentThread() || !listening || inside) return 0;
    listening = active = false;
    owner = {};
    stock = {};
    return 1;
}
ENTRY(su_gain_enable) {
    if (!su_gain_ready(nullptr)) return 0;
    enabled = true;
    return 1;
}
ENTRY(su_gain_one_space) {
    if (!currentThread() || !active || inside || seen || listening) return 0;
    single = true;
    return 1;
}
ENTRY(su_gain_disable) {
    if (!currentThread() || !active || inside || (listening ? !su_gain_ready(nullptr) : seen)) return 0;
    enabled = false;
    return 1;
}
ENTRY(su_gain_finish) {
    if (!currentThread() || !active || inside || listening) return 0;
    active = false;
    if (failed || !seen || !current()) return 0;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    if (!valid(player) || !valid(read<Object>(player, 0x638))) return 0;
    game<void(*)(Object)>(0x31af5d0)(read<Object>(player, 0x638));
    return 1;
}
