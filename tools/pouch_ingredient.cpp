// The server calls this debit for the player's bag before requesting any remainder from the base.
#include "pouch_plan.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Remove = int(*)(Object, const Name*, int, Object);
Remove removeItems;
struct Ingredient { Name type; int amount; };
static_assert(offsetof(Ingredient, amount) == 8);
using Consume = uint8_t(*)(Object, const Guid*, const Array<Ingredient>*, uint8_t, const Guid*);

Amounts allocation(int bag, int child, int amount, uint8_t mode) {
    if (!includesInventory(mode) || bag < 0 || child < 0 || child > INT_MAX - bag) return {};
    if (mode == both) amount = std::min(amount, bag + child);
    return split(bag, child, amount, false);
}

struct Operation {
    Session owner;
    Object inventory;
    Stock stock;
    int amount;
    uint8_t mode;
    bool seen{};
    int confirmed{};

    bool current() const {
        if (owner != localSession()) return false;
        auto player = game<Object(*)(Object)>(0x2c63ee0)(owner.controller);
        return valid(player) && valid(inventory) && read<Object>(player, 0x638) == inventory
            && readStock(owner, stock.type) == stock;
    }
};
Operation* pending;
bool failed;
Session listener;

int charge(Operation& op, Object inventory, const Name* type, int amount, Object source) {
    if (op.seen || inventory != op.inventory || source != op.owner.bag || !type
        || *type != op.stock.type || amount != op.amount || !op.current()) {
        failed = true;
        return 0;
    }
    op.seen = true;
    auto parts = allocation(op.stock.bag, op.stock.child, amount, op.mode);
    auto result = applyCosts(op.owner, op.stock, parts, [&] { return !failed && op.current(); });
    if (result != CostResult::Confirmed) failed = true;
    else op.confirmed = parts.bag + parts.child;
    // Returning zero after submission could debit the same amount again from a base chest.
    return result == CostResult::Rejected ? 0 : parts.bag + parts.child;
}

__declspec(noinline) int debit(Object inventory, const Name* type, int amount, Object source) {
    if (_ReturnAddress() != base + 0x2fb8988 || !currentThread())
        return removeItems(inventory, type, amount, source);
    if (pending) return charge(*pending, inventory, type, amount, source);
    if (!listener.manager || source != listener.bag || !type
        || std::find(spheres.begin(), spheres.end(), *type) == spheres.end())
        return removeItems(inventory, type, amount, source);
    if (failed || listener != localSession() || amount <= 0) return 0;
    if (emptySlot(resolve(listener.manager, {equipmentId, 0})))
        return removeItems(inventory, type, amount, source);
    auto stock = readStock(listener, *type);
    Operation op{listener, inventory, stock, amount, both};
    if (!stock.container || !op.current()) {
        failed = true;
        return 0;
    }
    if (!stock.child || amount <= stock.bag) return removeItems(inventory, type, amount, source);
    pending = &op;
    auto submitted = charge(op, inventory, type, amount, source);
    pending = nullptr;
    if (!failed && op.confirmed && op.current()) game<void(*)(Object)>(0x31af5d0)(inventory);
    return submitted;
}

bool install() {
    if (!initialize()) return false;
    if (hook(0x31a3ac0, "\x48\x89\x5c\x24\x08", debit, removeItems)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}

bool installed() {
    static const bool ready = install();
    return ready && currentThread() && !pending && !failed && !listener.manager;
}

bool trial(int bag, int child, int amount) {
    if (!installed()) return false;
    auto owner = localSession();
    if (!owner.manager) return false;
    const Guid playerId{0, 0, 0, 1}, noBase{};
    auto player = game<Object(*)(Object, const Guid*)>(0x318ad20)(owner.controller, &playerId);
    if (!valid(player) || player != game<Object(*)(Object)>(0x2c63ee0)(owner.controller)) return false;
    auto stock = readStock(owner, spheres[0]);
    if (!stock.container || stock.bag != bag || stock.child != child) return false;
    Operation op{owner, read<Object>(player, 0x638), stock, amount, inventoryOnly};
    if (!op.current()) return false;
    Ingredient item{stock.type, amount};
    const Array<Ingredient> items{&item, 1, 1};
    pending = &op;
    auto status = game<Consume>(0x2fb81e0)(owner.controller, &playerId, &items, op.mode, &noBase);
    pending = nullptr;
    bool ok = amount > bag + child ? status == 18 && !op.seen
        : status == 0 && op.seen && op.confirmed == amount;
    if (!ok || !op.current()) failed = true;
    if (!failed && op.confirmed) game<void(*)(Object)>(0x31af5d0)(op.inventory);
    return !failed;
}
}

#define ENTRY(name) extern "C" __declspec(dllexport) int name(void*)
ENTRY(su_ingredient_start) {
    if (!installed()) return 0;
    const auto session = localSession();
    if (!session.manager || !equipment(lookup(session.manager, equipmentId))) return 0;
    listener = session;
    return 1;
}
ENTRY(su_ingredient_ready) {
    return currentThread() && !failed && !pending && listener.manager && listener == localSession();
}
ENTRY(su_ingredient_stop) {
    if (!currentThread() || !listener.manager || pending) return 0;
    listener = {};
    return 1;
}
ENTRY(su_ingredient_reject_six) { return trial(2, 3, 6); }
ENTRY(su_ingredient_take_four) { return trial(2, 3, 4); }
ENTRY(su_ingredient_take_last) { return trial(0, 1, 1); }
