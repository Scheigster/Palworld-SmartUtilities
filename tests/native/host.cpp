#include <cassert>
#include "bridge.cpp"

int wmain(int argc, wchar_t** argv) {
    // A real Lua host or a different build must never receive the game's hooks.
    assert(!supportedImage());
    assert(!su_start(nullptr));
    assert(!current.load().attacks && !current.load().bonuses);
    if (argc == 2) assert(matchesGameFile(argv[1]));
    assert(!matchesGameFile(argv[0]));
}
