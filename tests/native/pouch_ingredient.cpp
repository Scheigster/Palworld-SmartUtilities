#include <cassert>
#include <pouch_ingredient.cpp>
#include "probe_build.hpp"

int wmain(int argc, wchar_t** argv) {
    if (!checkProbeBuild(argc, argv)) return 1;
    assert(!su_ingredient_start(nullptr) && !su_ingredient_ready(nullptr) && !su_ingredient_stop(nullptr));
    assert(allocation(2, 1, 4, both).bag == 2 && allocation(2, 1, 4, both).child == 1);
    assert(!allocation(0, 3, 1, baseOnly).valid());
    assert(!su_ingredient_reject_six(nullptr));
    assert(!su_ingredient_take_four(nullptr));
    assert(!su_ingredient_take_last(nullptr));
    int calls = 0;
    auto apply = [&] { ++calls; };
    auto rejected = commitCosts(false, apply, [] { return true; });
    assert(rejected == CostResult::Rejected && calls == 0);
    auto uncertain = commitCosts(true, apply, [] { return false; });
    assert(uncertain == CostResult::Uncertain && calls == 1);
    assert(commitCosts(true, apply, [] { return true; }) == CostResult::Confirmed && calls == 2);
    assert(!allocation(2, 3, 6, 0).valid());
    assert(!allocation(2, 3, 1, 1).valid());
    assert(!allocation(2, 3, 1, 3).valid());
    assert(!allocation(INT_MAX, 1, 1, 2).valid());
    assert(!allocation(2, -1, 1, 2).valid());
    assert(!allocation(2, 3, 0, 0).valid());
    auto mixed = allocation(2, 3, 4, 0);
    assert(mixed.bag == 2 && mixed.child == 2);
    auto last = allocation(0, 1, 1, 0);
    assert(last.bag == 0 && last.child == 1);
    auto baseRemainder = allocation(2, 3, 6, 2);
    assert(baseRemainder.bag == 2 && baseRemainder.child == 3);
    Expected expected[] = {{{{1}, 0}, 0}, {{{2}, 3}, 1}};
    Change entries[2]{};
    entries[0].slot = expected[1].slot;
    entries[0].item.type = 25;
    entries[0].item.count = 1;
    entries[1].slot = expected[0].slot;
    Array<Change> changes{entries, 2, 2};
    assert(matchesPlan(changes, expected, 2, 25));
    assert(!matchesPlan(changes, expected, 1, 25));
    assert(!matchesPlan(changes, expected, 2, 77));
    entries[1].slot = entries[0].slot;
    assert(!matchesPlan(changes, expected, 2, 25));
    entries[1].slot = expected[0].slot;
    entries[1].item.count = 1;
    assert(!matchesPlan(changes, expected, 2, 25));
    entries[1].item.count = 0;
    entries[0].item.identity.local = {1};
    assert(!matchesPlan(changes, expected, 2, 25));
}
