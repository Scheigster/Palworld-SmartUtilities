#include <cassert>
#include <vector>
#include "bridge.cpp"

namespace {
__declspec(noinline) void first(Object value) { static_cast<int*>(value)[0] += 10; }
__declspec(noinline) void second(Object value) { static_cast<int*>(value)[0] += 20; }
__declspec(noinline) void third(Object value) { static_cast<int*>(value)[0] += 30; }
void replacement(Object value) { static_cast<int*>(value)[0] += 1; }

DWORD rva(Order fn) {
    return static_cast<DWORD>(reinterpret_cast<unsigned char*>(fn) - image);
}

void conflict() {
    Order a{}, b{}, c{}, existing{};
    assert(MH_Initialize() == MH_OK);
    assert(install({{rva(third), replacement, c}}));
    assert(install({{rva(second), replacement, existing}}));
    assert(!install({{rva(first), replacement, a}, {rva(second), replacement, b}}));
    int value{};
    first(&value);
    second(&value);
    third(&value);
    assert(value == 12);
    assert(install({{rva(first), replacement, a}}));
    assert(MH_Uninitialize() == MH_OK);
}

void liveConflicts(const wchar_t* path) {
    // Simulate other mods changing code in a private, non-executable view.
    auto file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, nullptr,
                            OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    assert(file != INVALID_HANDLE_VALUE);
    auto map = CreateFileMappingW(file, nullptr, PAGE_READONLY | SEC_IMAGE_NO_EXECUTE, 0, 0, nullptr);
    CloseHandle(file);
    assert(map);
    auto source = static_cast<native::Bytes>(MapViewOfFile(map, FILE_MAP_READ, 0, 0, 0));
    CloseHandle(map);
    assert(source);
    auto dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(source);
    auto nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(source + dos->e_lfanew);
    std::vector<unsigned char> copy(nt->OptionalHeader.SizeOfImage);
    std::memcpy(copy.data(), source, 4096);
    auto section = IMAGE_FIRST_SECTION(nt);
    for (unsigned i = 0; i < nt->FileHeader.NumberOfSections; ++i, ++section) {
        if (std::memcmp(section->Name, ".text", 6)) continue;
        auto rva = section->VirtualAddress;
        std::memcpy(copy.data() + rva, source + rva, section->Misc.VirtualSize);
    }
    UnmapViewOfFile(source);
    native::Image disk(path, copy.data());
    native::Targets t(disk);
    assert(t.presets && t.palette && t.attacks && t.orders && t.bonuses && t.work);
    auto conflictAt = [&](DWORD rva) {
        copy[rva] ^= 1;
        native::Targets result(disk);
        copy[rva] ^= 1;
        return result;
    };
    auto combat = conflictAt(t.actor);
    assert(combat.palette && !combat.attacks && !combat.orders && !combat.bonuses && !combat.work);
    auto attack = conflictAt(t.pawn);
    assert(attack.palette && !attack.attacks && attack.orders && attack.bonuses && attack.work);
    auto cycle = conflictAt(t.previous);
    assert(!cycle.palette && cycle.attacks && cycle.orders && cycle.bonuses && cycle.work);
    auto preset = conflictAt(t.presetServer + 0x1ee);
    assert(!preset.presets && preset.work && preset.attacks);
    auto work = conflictAt(t.tick + 0xaf4);
    assert(work.palette && work.attacks && work.orders && work.bonuses && !work.work);
}
}

int wmain(int argc, wchar_t** argv) {
    assert(!native::Image(L""));
    assert(!su_start(nullptr));
    assert(!su_attacks(nullptr) && !su_orders(nullptr) && !su_work(nullptr) && !su_bonuses(nullptr));
    assert(!su_palette(nullptr) && !su_presets(nullptr));
    assert(!blockCycle(nullptr));
    assert(su_begin_chest(nullptr) && assigningChest);
    assert(!su_begin_chest(nullptr));
    su_end_chest(nullptr);
    assert(!assigningChest);
    assert(!current.load().attacks && !current.load().bonuses);
    conflict();
    if (argc == 2) {
        liveConflicts(argv[1]);
        native::Image game(argv[1]);
        assert(game);
        // Same normalized code for several RPCs. No unqualified match is safe.
        assert(!game.find(signatures::cycle));
        assert(!game.find(signatures::event));
        assert(!game.find(signatures::holder));
        native::NameQuery follow{L"SetOtomoFollowAction"}, missing{L"SmartUtilitiesMissingName"};
        game.collectNames({&follow, &missing});
        assert(!game.nameSlot(missing));
        assert(!game.nameSlot(follow));
        auto target = game.relative(game.find(signatures::tick), 0x8fb);
        auto required = game.relative(target, 0x13);
        assert(required && game.nameSlot(follow, required) == required);
        // Ignore unrelated slots before checking bounds, but never deduplicate registrations.
        follow.slots = {MAXDWORD, required};
        assert(game.nameSlot(follow, required) == required);
        assert(!game.nameSlot(follow, MAXDWORD));
        follow.slots.push_back(required);
        assert(!game.nameSlot(follow, required));
    }
}
