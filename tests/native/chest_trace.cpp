#include <cassert>
#include <fstream>
#include <string>
#include <chest_trace.cpp>

int wmain(int argc, wchar_t** argv) {
    assert(!supportedImage(nullptr));
    IMAGE_DOS_HEADER invalid{};
    invalid.e_magic = IMAGE_DOS_SIGNATURE;
    invalid.e_lfanew = LONG_MAX;
    assert(!supportedImage(reinterpret_cast<const unsigned char*>(&invalid)));
    assert(!supportedImage(reinterpret_cast<const unsigned char*>(GetModuleHandleW(nullptr))));
    assert(!matchesGameFile(argv[0]));
    if (argc == 2) assert(matchesGameFile(argv[1]));

    assert(su_trace_start(nullptr) == 0);
    assert(su_trace_stop(nullptr) == 0);
    assert(traceThread.load() == 0);

    constexpr Guid witness{1, 2, 0xab, 0xffffffff};
    const DWORD thread = GetCurrentThreadId();
    traceThread.store(thread);
    assert(shouldTrace(createCaller, createCaller));
    assert(!shouldTrace(createCaller + 1, createCaller));
    assert(classifyLookup(lookupCreatedCaller) == Event::ResolveCreated);
    assert(classifyLookup(lookupRestoredCaller) == Event::ResolveRestored);
    assert(classifyLookup(0) == Event::None);
    record({Event::Create, createCaller, thread, 0x222, 8, 0x0100, 0, witness, 0});
    for (size_t i = 1; i <= capacity; ++i) {
        record({Event::ResolveRestored, lookupRestoredCaller, thread, 0x222, -1, 0, 1, witness, 0x123});
    }
    assert(entryCount == capacity && dropped == 1);
    traceThread.store(0);
    assert(!shouldTrace(createCaller, createCaller));
    wchar_t path[32768]{};
    assert(flushTrace(GetModuleHandleW(nullptr), thread, path));
    std::ifstream log(path);
    std::string line;
    assert(std::getline(log, line) && line.find("\"dropped\":1") != std::string::npos);
    assert(std::getline(log, line) && line.find("\"event\":\"create\"") != std::string::npos);
    assert(line.find("\"id\":\"0000000100000002000000ABFFFFFFFF\"") != std::string::npos);
    assert(std::getline(log, line) && line.find("\"event\":\"resolve_restored\"") != std::string::npos);
    assert(line.find("\"resolved\":\"0x123\"") != std::string::npos);
    log.close();
    assert(DeleteFileW(path));
}
