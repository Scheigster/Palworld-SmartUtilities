// Isolated AddItem trial. Both destinations are planned before the engine applies either change.
#include "pouch_stock.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
struct Item { Name type; Identity identity; int count; float condition; };
struct Change { Item item; SlotId slot, other; };
struct Grant { Name type; int count; };
static_assert(sizeof(Item) == 48 && sizeof(Change) == 88 && offsetof(Change, slot) == 48);
using Plan = uint8_t(*)(Object, const Guid*, const Array<Item>*, const Array<Stack>*, Array<Change>*, Array<uint8_t>*);
using Add = uint8_t(*)(Object, const Grant*, const Guid*, void*, void*, void*);
Plan plan;
Add add;
Session owner;
Stock stock;
bool active, inside, seen, failed, enabled, single;
int received, stored;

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

__declspec(noinline) uint8_t route(Object manager, const Guid* bag, const Array<Item>* items,
        const Array<Stack>* costs, Array<Change>* changes, Array<uint8_t>* overflow) {
    if (_ReturnAddress() != base + 0x2fbca34 || !currentThread() || !inside)
        return plan(manager, bag, items, costs, changes, overflow);
    if (seen || !current() || manager != owner.manager || !bag || *bag != owner.bagId || !costs || costs->size
        || !changes || changes->size || !overflow || overflow->size || !items || items->size != 1
        || !items->data || items->capacity < 1 || items->data->type != stock.type
        || items->data->identity != Identity{} || items->data->count != received) {
        failed = true;
        return 27;
    }
    seen = true;
    auto ids = findFirst(L"PalItemIDManager");
    if (!valid(ids)) return 15;
    auto data = game<Object(*)(Object, Name)>(0x32651f0)(ids, stock.type);
    if (!valid(data) || read<Name>(data, 0x28) != stock.type) return 15;
    int take = portion(received, stock.child, read<int>(data, 0x78), enabled);
    if (single) take = std::min(take, 1);
    if (!take) return plan(manager, bag, items, costs, changes, overflow);
    int index = static_cast<int>(std::find(spheres.begin(), spheres.end(), stock.type) - spheres.begin());
    if (!allowed(resolve(manager, {stock.id.local, index}), stock.type)) return 26;
    Item item = *items->data;
    item.count = take;
    Array<Item> batch{&item, 1, 1};
    auto result = plan(manager, &stock.id.local, &batch, costs, changes, overflow);
    if (result >= 2 || overflow->size || !accepted(*changes, stock.id.local, index, stock.type, stock.child + take)
        || !current()) {
        changes->size = overflow->size = 0;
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
    if (_ReturnAddress() != base + 0x317aed2 || !currentThread() || !active || inside || seen
        || !grant || grant->type != stock.type || !target || *target != owner.bagId || manager != owner.manager)
        return add(manager, grant, target, options, context, output);
    if (!current() || grant->count <= 0 || grant->count > 3) return 27;
    inside = true;
    received = grant->count;
    auto result = add(manager, grant, target, options, context, output);
    inside = false;
    if (result == 0) {
        stock.child += stored;
        stock.bag += received - stored;
    }
    if (!seen || !current()) failed = true;
    return result;
}
bool install() {
    if (!initialize()) return false;
    if (hook(0x2fbc7c0, "\x48\x89\x5c\x24\x10", receive, add)
        && hook(0x2fc0ff0, "\x40\x55\x53\x56\x57", route, plan)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_gain_start) {
    static const bool ready = install();
    if (!ready || !currentThread() || failed || active) return 0;
    owner = localSession();
    if (!owner.manager) return 0;
    stock = readStock(owner, spheres[0]);
    if (!stock.container || stock.bag > 7 || stock.child > 7) return 0;
    active = enabled = true;
    single = seen = false;
    received = stored = 0;
    return 1;
}
ENTRY(su_gain_one_space) {
    if (!currentThread() || !active || inside || seen) return 0;
    single = true;
    return 1;
}
ENTRY(su_gain_disable) {
    if (!currentThread() || !active || inside || seen) return 0;
    enabled = false;
    return 1;
}
ENTRY(su_gain_finish) {
    if (!currentThread() || !active || inside) return 0;
    active = false;
    if (failed || !seen || !current()) return 0;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
    if (!valid(player) || !valid(read<Object>(player, 0x638))) return 0;
    game<void(*)(Object)>(0x31af5d0)(read<Object>(player, 0x638));
    return 1;
}
