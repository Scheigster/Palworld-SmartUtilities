#include <cassert>
#include <pouch_owner.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(argc == 2 && matchesGameFile(argv[1]));
    assert(!su_owner_start(nullptr));
    assert(!su_owner_begin(nullptr));
    assert(!su_owner_finish(nullptr));
    assert(!su_owner_stop(nullptr));
    assert(!su_owner_ready(nullptr));
    const Identity id{{}, {1, 2, 3, 4}};
    assert(canCreate(id, false, false));
    assert(!canCreate(id, true, false));
    assert(!canCreate(id, false, true));
    assert(!canCreate({}, false, false));
    assert(!canCreate({id.local, id.local}, false, false));
    assert(!canCreate({id.local, {}}, false, false));
    assert(!fromLoad(0x2ecfa42));
    assert(fromLoad(0x2ecfa40));
    unsigned char child[272]{};
    for (size_t i = 0; i < spheres.size(); ++i) spheres[i] = i + 1;
    auto names = spheres;
    const Array<Name> permission{names.data(), 10, 10};
    const int size = 10;
    std::memcpy(child + 56, &id.local, 16);
    std::memcpy(child + 120, &size, 4);
    std::memcpy(child + 160, &permission, sizeof permission);
    assert(marked(child, id.local));
    assert(!marked(child, {}));
    names[3] = 0;
    assert(!marked(child, id.local));
    names = spheres;
    child[248] = 1;
    assert(!marked(child, id.local));
    child[248] = 0;
    child[120] = 9;
    assert(!marked(child, id.local));
}
