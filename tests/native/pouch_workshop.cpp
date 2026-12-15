#include <cassert>
#include <pouch_workshop.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(argc == 2 && matchesGameFile(argv[1]));
    assert(!su_workshop_start(nullptr));
    assert(!su_workshop_stop(nullptr));
    Guid bag{2}, baseId{3}, child{4};
    Guid data[4]{baseId, bag};
    Array<Guid> ids{data, 2, 4};
    assert(canInclude(ids, bag, child, 0));
    assert(!canInclude(ids, bag, child, 1));
    assert(canInclude(ids, bag, child, 2));
    assert(!canInclude(ids, bag, child, 3));
    assert(!canInclude(ids, bag, baseId, 2));
    assert(!canInclude(ids, bag, {}, 2));
    assert(!canInclude(ids, {5}, child, 2));
    assert(!canInclude({data, 2, 1}, bag, child, 2));
    data[2] = bag;
    assert(!canInclude({data, 3, 4}, bag, child, 2));
}
