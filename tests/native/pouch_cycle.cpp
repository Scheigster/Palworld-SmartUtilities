#include <cassert>
#include <pouch_cycle.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(argc == 2 && matchesGameFile(argv[1]));
    assert(!su_cycle_start(nullptr));
    assert(!su_cycle_stop(nullptr));
    Name names[]{22, 99, 44, 11, 33};
    Array<Name> order{names, 5, 5};
    assert(distance(order, 22, 22, true) == INT_MAX);
    assert(distance(order, 22, 33, false) == 1);
    assert(distance(order, 22, 99, true) == 1);
    assert(distance(order, 22, 33, true) == 4);
    assert(distance(order, 22, 55, true) == INT_MAX);
    assert(distance(order, 0, 22, true) == 1);
    assert(distance(order, 0, 33, false) == 1);
    assert(distance(order, 22, 44, false) > distance(order, 22, 11, false));
}
