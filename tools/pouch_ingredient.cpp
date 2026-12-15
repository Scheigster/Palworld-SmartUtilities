// One synchronous server request per trial. Arm the workshop collector for the same call.
#include "pouch_stock.hpp"
#include <intrin.h>

namespace {
using namespace pouch;
using Remove = int(*)(Object, const Name*, int, Object);
Remove removeItems;
struct Ingredient { Name type; int amount; };
static_assert(offsetof(Ingredient, amount) == 8);
using Consume = uint8_t(*)(Object, const Guid*, const Array<Ingredient>*, uint8_t, const Guid*);

Amounts allocation(int bag, int child, int amount, uint8_t mode) {
    if ((mode != 0 && mode != 2) || bag < 0 || child < 0 || child > INT_MAX - bag) return {};
    if (mode == 2) amount = std::min(amount, bag + child);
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

__declspec(noinline) int debit(Object inventory, const Name* type, int amount, Object source) {
    if (_ReturnAddress() != base + 0x2fb8988 || !currentThread() || !pending)
        return removeItems(inventory, type, amount, source);
    auto& op = *pending;
    if (op.seen || inventory != op.inventory || source != op.owner.bag || !type
        || *type != op.stock.type || amount != op.amount || !op.current()) {
        failed = true;
        return 0;
    }
    op.seen = true;
    auto parts = allocation(op.stock.bag, op.stock.child, amount, op.mode);
    for (bool child : {false, true}) {
        int n = child ? parts.child : parts.bag;
        if (!n) continue;
        if (failed || !op.current()) { failed = true; break; }
        int result = removeItems(inventory, type, n, child ? op.stock.container : source);
        (child ? op.stock.child : op.stock.bag) -= n;
        if (result != n || !op.current()) { failed = true; break; }
        op.confirmed += n;
    }
    return op.confirmed;
}

bool install() {
    if (!initialize()) return false;
    if (hook(0x31a3ac0, "\x48\x89\x5c\x24\x08", debit, removeItems)
        && MH_ApplyQueued() == MH_OK) return true;
    MH_Uninitialize();
    return false;
}

bool trial(int bag, int child, int amount) {
    static const bool ready = install();
    if (!ready || !currentThread() || pending || failed) return false;
    auto owner = localSession();
    if (!owner.manager) return false;
    const Guid playerId{0, 0, 0, 1}, noBase{};
    auto player = game<Object(*)(Object, const Guid*)>(0x318ad20)(owner.controller, &playerId);
    if (!valid(player) || player != game<Object(*)(Object)>(0x2c63ee0)(owner.controller)) return false;
    auto stock = readStock(owner, spheres[0]);
    if (!stock.container || stock.bag != bag || stock.child != child) return false;
    Operation op{owner, read<Object>(player, 0x638), stock, amount, 0};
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
ENTRY(su_ingredient_reject_six) { return trial(2, 3, 6); }
ENTRY(su_ingredient_take_four) { return trial(2, 3, 4); }
ENTRY(su_ingredient_take_last) { return trial(0, 1, 1); }
