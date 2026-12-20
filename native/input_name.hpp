#pragma once
#include <windows.h>
#include <bit>
#include <cstdint>

inline uint64_t inputName(const wchar_t* keyName) {
    using FindName = void (*)(void*, const wchar_t*, int, void*);
    auto module = GetModuleHandleW(L"UE4SS.dll");
    if (!module) return 0;
    auto findName = std::bit_cast<FindName>(GetProcAddress(
        module, "??0FName@Unreal@RC@@QEAA@PEB_WW4EFindName@12@PEAX@Z"));
    if (!findName) return 0;
    uint64_t name[2]{};
    findName(name, keyName, 0, nullptr);
    return name[0];
}
