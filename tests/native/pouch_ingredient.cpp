#include <cassert>
#include <pouch_ingredient.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(argc == 2 && matchesGameFile(argv[1]));
    assert(!su_ingredient_reject_six(nullptr));
    assert(!su_ingredient_take_four(nullptr));
    assert(!su_ingredient_take_last(nullptr));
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
}
