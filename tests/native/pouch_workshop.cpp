#include <cassert>
#include <pouch_workshop.cpp>
#include "probe_build.hpp"

int wmain(int argc, wchar_t** argv) {
    if (!checkProbeBuild(argc, argv)) return 1;
    assert(!su_workshop_start(nullptr));
    assert(!su_workshop_stop(nullptr));
    assert(!su_workshop_ready(nullptr));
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
    assert(sourceList(0x3006182));
    assert(sourceList(0x2fa11c0) && sourceList(0x2fa0445));
    assert(!sourceList(0x3006181));
    data[2] = {6};
    ids.size = 3;
    assert(insertAfterBag(ids, bag, child, both));
    assert(ids.size == 4 && data[0] == baseId && data[1] == bag && data[2] == child && data[3] == Guid{6});
    assert(!insertAfterBag(ids, bag, child, both));
    ids.size = 2;
    assert(!insertAfterBag(ids, bag, child, baseOnly));
    assert(ids.size == 2 && data[0] == baseId && data[1] == bag);
    data[2] = bag;
    assert(!canInclude({data, 3, 4}, bag, child, 2));
}
