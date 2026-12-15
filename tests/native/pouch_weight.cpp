#include <cassert>
#include <pouch_weight.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(argc == 2 && matchesGameFile(argv[1]));
    assert(!su_weight_start(nullptr));
    assert(!su_weight_refresh(nullptr));
    assert(!su_weight_stop(nullptr));
    Guid keys[9]{{1}, {2}, {3}, {4}, {5}, {6}};
    Array<Guid> native{keys, 6, 9};
    Extras extra{};
    assert(extra.add(native, equipmentId));
    assert(extra.add(native, {7}));
    assert(!extra.add(native, {7}));
    assert(!extra.add(native, {1}));
    assert(!extra.add(native, {}));
    assert(extra.add(native, {8}));
    assert(!extra.add(native, {9}));
    extra.append(native);
    assert(native.size == 9 && keys[6] == equipmentId && keys[7].a == 7 && keys[8].a == 8);
}
