#include <cassert>
#include "bridge.cpp"

int wmain(int argc, wchar_t** argv) {
    // A real Lua host or a different build must never receive the game's hooks.
    assert(!supportedImage(nullptr));
    IMAGE_DOS_HEADER invalid{};
    invalid.e_magic = IMAGE_DOS_SIGNATURE;
    invalid.e_lfanew = LONG_MAX;
    assert(!supportedImage(reinterpret_cast<const unsigned char*>(&invalid)));
    assert(!supportedImage(reinterpret_cast<const unsigned char*>(GetModuleHandleW(nullptr))));
    assert(!su_start(nullptr));
    assert(!su_palette(nullptr));
    assert(!blockCycle(nullptr));
    assert(!current.load().attacks && !current.load().bonuses);
    if (argc == 2) assert(matchesGameFile(argv[1]));
    assert(!matchesGameFile(argv[0]));
}
