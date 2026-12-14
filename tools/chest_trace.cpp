#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "game_build.hpp"
#include <MinHook.h>
#include <intrin.h>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cwchar>
#include <mutex>

namespace {
struct Guid { uint32_t a, b, c, d; };
struct CreateParams { int32_t slotNum; };
using CreateContainer = uint8_t (*)(void*, const CreateParams*, uint32_t, Guid*);
using TryGetContainer = bool (*)(void*, const Guid*, void**);

constexpr uintptr_t createEntry = 0x2fb8ea0;
constexpr uintptr_t lookupEntry = 0x2fc4a80;
constexpr uintptr_t createCaller = 0x3063fcd;
constexpr uintptr_t lookupCreatedCaller = 0x3064343;
constexpr uintptr_t lookupRestoredCaller = 0x307d82b;

enum class Event { None, Create, ResolveCreated, ResolveRestored };
struct Entry {
    Event event;
    uintptr_t caller;
    DWORD thread;
    uintptr_t manager;
    int32_t slots;
    uint32_t flags;
    unsigned result;
    Guid id;
    uintptr_t resolved;
};

constexpr size_t capacity = 8192;
Entry entries[capacity];
size_t entryCount{};
size_t dropped{};
std::atomic<DWORD> traceThread{};
std::mutex lifecycle;
uintptr_t gameBase{};
HMODULE traceModule{};
CreateContainer originalCreate{};
TryGetContainer originalLookup{};

bool onTraceThread() {
    const DWORD armed = traceThread.load(std::memory_order_acquire);
    return armed && armed == GetCurrentThreadId();
}

bool onGameThread() {
    auto ue = GetModuleHandleW(L"UE4SS.dll");
    if (!ue) return false;
    auto check = reinterpret_cast<bool(*)()>(
        GetProcAddress(ue, "?IsInGameThreadRaw@Unreal@RC@@YA_NXZ"));
    return check && check();
}

Event classifyLookup(uintptr_t caller) {
    if (caller == lookupCreatedCaller) return Event::ResolveCreated;
    if (caller == lookupRestoredCaller) return Event::ResolveRestored;
    return Event::None;
}

void record(const Entry& entry) {
    if (entryCount == capacity) {
        ++dropped;
        return;
    }
    entries[entryCount++] = entry;
}

__declspec(noinline) uint8_t traceCreate(void* manager, const CreateParams* params, uint32_t flags, Guid* id) {
    const auto caller = reinterpret_cast<uintptr_t>(_ReturnAddress()) - gameBase;
    if (caller != createCaller || !onTraceThread()) return originalCreate(manager, params, flags, id);
    int32_t slots = -1;
    if (params) std::memcpy(&slots, params, sizeof(slots));
    const uint8_t result = originalCreate(manager, params, flags, id);
    if (onTraceThread()) {
        Guid guid{};
        if (id) std::memcpy(&guid, id, sizeof(guid));
        record({Event::Create, caller, GetCurrentThreadId(), reinterpret_cast<uintptr_t>(manager),
                slots, flags, result, guid, 0});
    }
    return result;
}

__declspec(noinline) bool traceLookup(void* manager, const Guid* id, void** container) {
    const auto caller = reinterpret_cast<uintptr_t>(_ReturnAddress()) - gameBase;
    const Event event = classifyLookup(caller);
    if (event == Event::None || !onTraceThread()) return originalLookup(manager, id, container);
    const bool result = originalLookup(manager, id, container);
    if (onTraceThread()) {
        Guid guid{};
        if (id) std::memcpy(&guid, id, sizeof(guid));
        record({event, caller, GetCurrentThreadId(), reinterpret_cast<uintptr_t>(manager),
                -1, 0, result, guid, container ? reinterpret_cast<uintptr_t>(*container) : 0});
    }
    return result;
}

template<class Fn> bool queueHook(uintptr_t rva, const char* prefix, Fn callback, Fn& original) {
    const auto entry = reinterpret_cast<void*>(gameBase + rva);
    void* trampoline{};
    if (std::memcmp(entry, prefix, 5) != 0 ||
        MH_CreateHook(entry, reinterpret_cast<void*>(callback), &trampoline) != MH_OK) return false;
    original = reinterpret_cast<Fn>(trampoline);
    return MH_QueueEnableHook(entry) == MH_OK;
}

bool install() {
    gameBase = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    if (!supportedImage(reinterpret_cast<const unsigned char*>(gameBase)) || MH_Initialize() != MH_OK) return false;
    const bool hooked = queueHook(createEntry, "\x44\x89\x44\x24\x18", traceCreate, originalCreate)
        && queueHook(lookupEntry, "\x40\x53\x48\x83\xEC", traceLookup, originalLookup)
        && GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                             reinterpret_cast<LPCWSTR>(&install), &traceModule)
        && MH_ApplyQueued() == MH_OK;
    if (!hooked) MH_Uninitialize();
    return hooked;
}

const char* eventName(Event event) {
    switch (event) {
        case Event::Create: return "create";
        case Event::ResolveCreated: return "resolve_created";
        case Event::ResolveRestored: return "resolve_restored";
        default: return "unknown";
    }
}

bool writeLine(HANDLE file, const char* line, int size) {
    DWORD written{};
    return size > 0 && size < 512 && WriteFile(file, line, static_cast<DWORD>(size), &written, nullptr)
        && written == static_cast<DWORD>(size);
}

bool flushTrace(HMODULE module, DWORD thread, wchar_t (&path)[32768]) {
    const DWORD size = GetModuleFileNameW(module, path, static_cast<DWORD>(std::size(path)));
    if (size == 0 || size >= std::size(path)) return false;
    wchar_t* name = std::wcsrchr(path, L'\\');
    if (!name) return false;
    ++name;
    FILETIME now{};
    GetSystemTimePreciseAsFileTime(&now);
    const auto ticks = (static_cast<unsigned long long>(now.dwHighDateTime) << 32) | now.dwLowDateTime;
    if (swprintf_s(name, std::size(path) - (name - path), L"chest-trace-%lu-%llu.jsonl",
                   GetCurrentProcessId(), ticks) < 0) return false;

    const HANDLE file = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_NEW,
                                    FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;
    char line[512];
    bool ok = writeLine(file, line, std::snprintf(line, sizeof(line),
        "{\"event\":\"session\",\"thread\":%lu,\"entries\":%zu,\"dropped\":%zu}\n", thread, entryCount, dropped));
    for (size_t i = 0; ok && i < entryCount; ++i) {
        const auto& e = entries[i];
        ok = writeLine(file, line, std::snprintf(line, sizeof(line),
            "{\"event\":\"%s\",\"seq\":%zu,\"thread\":%lu,\"caller\":\"0x%llX\",\"manager\":\"0x%llX\","
            "\"slots\":%d,\"flags\":%u,\"result\":%u,\"id\":\"%08X%08X%08X%08X\",\"resolved\":\"0x%llX\"}\n",
            eventName(e.event), i + 1, e.thread, static_cast<unsigned long long>(e.caller),
            static_cast<unsigned long long>(e.manager), e.slots, e.flags, e.result,
            e.id.a, e.id.b, e.id.c, e.id.d, static_cast<unsigned long long>(e.resolved)));
    }
    ok = ok && FlushFileBuffers(file);
    CloseHandle(file);
    if (!ok) DeleteFileW(path);
    return ok;
}
}

// package.loadlib(true) supplies the sole Lua argument, returned unchanged on success.
extern "C" __declspec(dllexport) int su_trace_start(void*) {
    const std::lock_guard lock(lifecycle);
    if (traceThread.load() || !onGameThread()) return 0;
    static const bool ready = install();
    if (!ready) return 0;
    entryCount = dropped = 0;
    traceThread.store(GetCurrentThreadId(), std::memory_order_release);
    return 1;
}

extern "C" __declspec(dllexport) int su_trace_stop(void*) {
    const std::lock_guard lock(lifecycle);
    const DWORD thread = GetCurrentThreadId();
    if (traceThread.load() != thread) return 0;
    traceThread.store(0, std::memory_order_release);
    wchar_t path[32768]{};
    return flushTrace(traceModule, thread, path) ? 1 : 0;
}
