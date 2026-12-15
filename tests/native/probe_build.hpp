#pragma once

#include "game_build.hpp"
#include <cstdio>

inline bool checkProbeBuild(int argc, wchar_t** argv) {
    if (argc == 1) return !matchesGameFile(argv[0]);
    if (argc == 2 && matchesGameFile(argv[1])) return true;
    std::fputs("Unsupported Palworld executable. No probe DLL will be built.\n", stderr);
    return false;
}
