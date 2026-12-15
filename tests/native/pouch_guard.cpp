#include <cassert>
#include <pouch_guard.cpp>
#include "probe_build.hpp"

int wmain(int argc, wchar_t** argv) {
    if (!checkProbeBuild(argc, argv)) return 1;
    assert(!su_guard_start(nullptr));
    assert(!su_guard_stop(nullptr));
    assert(!su_guard_ready(nullptr));
    assert(!matchesWorld(L""));
    assert(matchesWorld(SU_WORLD_TEXT(SU_TEST_WORLD)));
    assert(matchesWorld(L"SaveGames/" SU_WORLD_TEXT(SU_TEST_WORLD) L"/"));
    assert(!matchesWorld(L"x" SU_WORLD_TEXT(SU_TEST_WORLD)));
    assert(!matchesWorld(SU_WORLD_TEXT(SU_TEST_WORLD) L"/Other"));
    const Guid key{1, 2, 3, 4};
    const Identity id{{}, key};
    assert(validKey(id));
    assert(!validKey({key, key}));
    assert(!validKey({{}, {}}));
    assert(!validKey({key, {}}));

    assert(checkSlot(0, 0, {}) == State::Empty);
    assert(checkSlot(1, 0, {}) == State::Invalid);
    assert(checkSlot(0, 1, {}) == State::Invalid);
    assert(checkSlot(0, 0, id) == State::Invalid);
    assert(checkSlot(1, -1, {}) == State::Invalid);
    assert(checkSlot(1, 3, {}) == State::Occupied);
    assert(checkSlot(1, 1, id) == State::Occupied);

    assert(!canRemove(State::Occupied, 1, true));
    assert(!canRemove(State::Invalid, 1, true));
    assert(!canRemove(State::Empty, 2, true));
    assert(!canRemove(State::Empty, 1, false));
    assert(canRemove(State::Empty, 1, true));
    assert(!confirmed(1, State::Empty, State::Empty));
    assert(!confirmed(0, State::Invalid, State::Empty));
    assert(!confirmed(0, State::Occupied, State::Empty));
    assert(!confirmed(0, State::Empty, State::Occupied));
    assert(!confirmed(0, State::Empty, State::Invalid));
    assert(confirmed(0, State::Empty, State::Empty));
}
