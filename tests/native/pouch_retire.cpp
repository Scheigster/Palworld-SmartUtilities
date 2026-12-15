#include <cassert>
#include <pouch_retire.cpp>
#include "probe_build.hpp"

int wmain(int argc, wchar_t** argv) {
    if (!checkProbeBuild(argc, argv)) return 1;
    assert(!su_retire_ready(nullptr) && !su_retire_apply(nullptr));
    Name keys[]{1, 2, 3};
    assert(unlockIndex({keys, 3, 3}, 2) == 1);
    assert(unlockIndex({keys, 3, 2}, 2) == -1);
    assert(unlockIndex({keys, 3, 3}, 4) == -1);
    keys[2] = 2;
    assert(unlockIndex({keys, 3, 3}, 2) == -1);
    Counts source{};
    Entry entries[]{{1, 3, -1, 0}, {2, 2, 0, 0}, {3, 4, 1, 0}};
    source.entries = {entries, 3, 3};
    source.bits[0] = 7;
    source.used = 3;
    source.capacity = 128;
    source.head = 2;
    source.buckets = 1;
    Projection plan{};
    assert(plan.prepare(source, 2));
    assert(plan.map.entries.size == 2 && plan.map.entries.data[1].key == 3);
    assert(plan.map.entries.data[1].next == 0 && plan.map.head == 1 && plan.map.bits[0] == 3);
    assert(source.entries.size == 3 && entries[2].next == 1);
    assert(plan.prepare(source, 1) && plan.map.entries.data[0].next == -1);
    assert(plan.prepare(source, 3) && plan.map.head == 1);
    assert(!plan.prepare(source, 4));
    entries[1].key = 1;
    assert(!plan.prepare(source, 1));
    entries[1].key = 2;
    entries[1].next = 2;
    assert(!plan.prepare(source, 2));
    entries[1].next = 0;
    source.bits[0] = 5;
    assert(!plan.prepare(source, 2));
    source.bits[0] = 7;
    source.freeCount = 1;
    assert(!plan.prepare(source, 2));
}
