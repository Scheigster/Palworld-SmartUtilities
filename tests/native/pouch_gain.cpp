#include <cassert>
#include <pouch_gain.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(argc == 2 && matchesGameFile(argv[1]));
    assert(!su_gain_start(nullptr) && !su_gain_finish(nullptr));
    assert(portion(3, 0, 3, true) == 3);
    assert(portion(3, 2, 3, true) == 1);
    assert(portion(3, 3, 3, true) == 0);
    assert(portion(3, 0, 3, false) == 0);
    assert(portion(3, -1, 3, true) == 0);
    assert(portion(-1, 1, 3, true) == 0);
    assert(portion(INT_MAX, INT_MAX-1, INT_MAX, true) == 1);
    assert(portion(3, 2, 1, true) == 0);
    Change entry{};
    entry.slot = {{1}, 0};
    entry.item.type = 55;
    entry.item.count = 3;
    Array<Change> changes{&entry, 1, 1};
    assert(accepted(changes, {1}, 0, 55, 3));
    assert(!accepted(changes, {1}, 1, 55, 3));
    assert(!accepted(changes, {2}, 0, 55, 3));
    assert(!accepted(changes, {1}, 0, 55, 1));
    assert(!accepted(changes, {1}, 0, 77, 3));
    entry.item.identity.local = {1};
    assert(!accepted(changes, {1}, 0, 55, 3));
    Stack source{{{3}, 5}, 3};
    Array<Stack> inputs{&source, 1, 1};
    assert(factoryMove(0x31975a9, inputs, source));
    assert(!factoryMove(0x31975a8, inputs, source));
    assert(!factoryMove(0x31975a9, {&source, 2, 2}, source));
    assert(!factoryMove(0x31975a9, {nullptr, 1, 1}, source));
    assert(!factoryMove(0x31975a9, inputs, {{{4}, 5}, 3}));
    assert(!factoryMove(0x31975a9, inputs, {{{3}, 4}, 3}));
    assert(!factoryMove(0x31975a9, inputs, {{{3}, 5}, 2}));
    source.slot.index = 4;
    assert(!factoryMove(0x31975a9, inputs, source));
}
