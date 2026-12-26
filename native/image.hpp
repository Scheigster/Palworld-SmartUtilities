#pragma once
#include <windows.h>
#include <bcrypt.h>
#include <array>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <span>
#include <string_view>
#include <vector>

struct Signature {
    DWORD size, prefix;
    std::span<const unsigned short> displacements;
    const char* digest;
};
#include "signatures.hpp"

namespace native {
using Bytes = const unsigned char*;

inline DWORD word(Bytes p) {
    DWORD value;
    std::memcpy(&value, p, sizeof(value));
    return value;
}

struct Section {
    DWORD start{}, size{};
    bool contains(DWORD rva, size_t length) const {
        return rva >= start && length <= size && rva - start <= size - length;
    }
};

struct NameQuery {
    std::wstring_view name;
    std::vector<DWORD> slots;
};

// SEC_IMAGE_NO_EXECUTE gives the audit and DLL identical RVA semantics without
// loading imports or executing game code. Never scan a detoured live image.
class Image {
    Bytes data{};
    Bytes live{};
    Section text{}, strings{}, globals{};
    std::span<const RUNTIME_FUNCTION> functions;

    bool readable(DWORD rva, DWORD size) const {
        MEMORY_BASIC_INFORMATION region{};
        auto p = data + rva;
        return size && VirtualQuery(p, &region, sizeof(region)) && region.AllocationBase == data
            && region.State == MEM_COMMIT && !(region.Protect & (PAGE_NOACCESS | PAGE_GUARD))
            && static_cast<Bytes>(region.BaseAddress) + region.RegionSize >= p + size;
    }

    bool parse() {
        if (!readable(0, 4096)) return false;
        const auto dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(data);
        if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew < 64 || dos->e_lfanew > 2048) return false;
        const auto nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(data + dos->e_lfanew);
        auto& file = nt->FileHeader;
        auto& opt = nt->OptionalHeader;
        if (nt->Signature != IMAGE_NT_SIGNATURE || file.Machine != IMAGE_FILE_MACHINE_AMD64
            || (file.Characteristics & IMAGE_FILE_DLL) || opt.Magic != IMAGE_NT_OPTIONAL_HDR64_MAGIC
            || file.SizeOfOptionalHeader != sizeof(opt) || opt.NumberOfRvaAndSizes <= IMAGE_DIRECTORY_ENTRY_EXCEPTION
            || file.NumberOfSections > 32) return false;
        if (live) {
            // The loader may rewrite unrelated header bytes. Bind the disk map
            // to this module and compare every selected function separately.
            auto loaded = reinterpret_cast<const IMAGE_NT_HEADERS64*>(live + dos->e_lfanew);
            if (loaded->Signature != IMAGE_NT_SIGNATURE || loaded->FileHeader.TimeDateStamp != file.TimeDateStamp
                || loaded->OptionalHeader.SizeOfImage != opt.SizeOfImage) return false;
        }
        auto section = IMAGE_FIRST_SECTION(nt);
        for (unsigned i = 0; i < file.NumberOfSections; ++i, ++section) {
            Section range{section->VirtualAddress, section->Misc.VirtualSize};
            if (!Section{0, opt.SizeOfImage}.contains(range.start, range.size)) return false;
            if (!std::memcmp(section->Name, ".text", 6) && (section->Characteristics & IMAGE_SCN_MEM_EXECUTE))
                text = range;
            if (!std::memcmp(section->Name, ".rdata", 7)) strings = range;
            if (!std::memcmp(section->Name, ".data", 6)) globals = range;
        }
        auto directory = opt.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXCEPTION];
        if (!readable(text.start, text.size) || !readable(strings.start, strings.size)
            || !globals.size || !Section{0, opt.SizeOfImage}.contains(directory.VirtualAddress, directory.Size)
            || !readable(directory.VirtualAddress, directory.Size)
            || directory.Size % sizeof(RUNTIME_FUNCTION)) return false;
        functions = {reinterpret_cast<const RUNTIME_FUNCTION*>(data + directory.VirtualAddress),
                     directory.Size / sizeof(RUNTIME_FUNCTION)};
        return true;
    }

    bool matches(DWORD rva, const Signature& sig) const {
        std::array<unsigned char, 4096> body;
        if (sig.size > body.size() || word(data + rva) != sig.prefix) return false;
        std::memcpy(body.data(), data + rva, sig.size);
        for (auto pos : sig.displacements) {
            if (pos + sizeof(DWORD) > sig.size) return false;
            std::memset(body.data() + pos, 0, sizeof(DWORD));
        }
        unsigned char hash[32];
        return BCRYPT_SUCCESS(BCryptHash(BCRYPT_SHA256_ALG_HANDLE, nullptr, 0, body.data(), sig.size,
                                         hash, sizeof(hash))) && !std::memcmp(hash, sig.digest, sizeof(hash));
    }

    DWORD unchanged(DWORD rva, DWORD size) const {
        if (!live || !rva) return rva;
        std::array<unsigned char, 4096> bytes;
        return size <= bytes.size() && ReadProcessMemory(GetCurrentProcess(), live + rva, bytes.data(), size, nullptr)
            && !std::memcmp(data + rva, bytes.data(), size) ? rva : 0;
    }

public:
    Image(const Image&) = delete;
    Image& operator=(const Image&) = delete;
    explicit Image(const wchar_t* path, Bytes base = nullptr) : live(base) {
        auto file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, nullptr,
                                OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (file == INVALID_HANDLE_VALUE) return;
        auto mapping = CreateFileMappingW(file, nullptr, PAGE_READONLY | SEC_IMAGE_NO_EXECUTE, 0, 0, nullptr);
        CloseHandle(file);
        if (!mapping) return;
        data = static_cast<Bytes>(MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, 0));
        CloseHandle(mapping);
        if (data && !parse()) {
            UnmapViewOfFile(data);
            data = nullptr;
        }
    }
    ~Image() { if (data) UnmapViewOfFile(data); }
    explicit operator bool() const { return data != nullptr; }

    DWORD relative(DWORD rva, DWORD offset) const {
        if (!rva || !text.contains(rva, size_t(offset) + 4)) return 0;
        auto address = int64_t(rva) + offset + 4 + static_cast<int32_t>(word(data + rva + offset));
        return address >= 0 && address <= MAXDWORD ? static_cast<DWORD>(address) : MAXDWORD;
    }
    bool named(DWORD rva, std::wstring_view name) const {
        size_t length = (name.size() + 1) * sizeof(wchar_t);
        return strings.contains(rva, length) && !std::memcmp(data + rva, name.data(), length);
    }

    bool workSwitch(DWORD tick) const {
        constexpr DWORD cases[]{0x8dd, 0x904, 0x92b, 0x952, 0x9fe, 0xa4b, 0xa68};
        if (!text.contains(tick, signatures::tick.size) || relative(tick, 0x8cd) != 0 || word(data + tick + 0x8d4) != tick + 0xaf0) return false;
        for (size_t i = 0; i < std::size(cases); ++i)
            if (word(data + tick + 0xaf0 + 4*i) != tick + cases[i]) return false;
        return true;
    }

    // Static FName constructors load a literal into rdx and the destination into rcx.
    void collectNames(std::initializer_list<NameQuery*> queries) const {
        for (DWORD i = text.start; text.contains(i, 25); i += 16) {
            if (std::memcmp(data + i, "\x41\xb8\x01\0\0\0\x48\x8d\x15", 9)
                || std::memcmp(data + i + 13, "\x48\x8d\x0d", 3) || data[i+20] != 0xe9) continue;
            auto literal = relative(i, 9);
            for (auto query : queries)
                if (named(literal, query->name)) query->slots.push_back(relative(i, 16));
        }
    }

    DWORD nameSlot(const NameQuery& query, DWORD required = 0) const {
        DWORD result{};
        for (auto slot : query.slots) {
            if (required && slot != required) continue;
            if (result || !globals.contains(slot, 8)) return 0;
            result = slot;
        }
        return result;
    }

    template<class Predicate>
    DWORD find(const Signature& sig, Predicate accept) const {
        DWORD result{};
        for (auto& f : functions) {
            auto rva = f.BeginAddress;
            if (f.EndAddress - rva != sig.size || !text.contains(rva, sig.size)
                || !matches(rva, sig) || !accept(rva)) continue;
            if (result) return 0;
            result = rva;
        }
        return unchanged(result, sig.size);
    }
    DWORD find(const Signature& sig) const { return find(sig, [](DWORD) { return true; }); }

    // The two leaf accessors have no unwind records and no relocations.
    DWORD leaf(const Signature& sig) const {
        DWORD result{};
        for (DWORD i = text.start; text.contains(i, sig.size); i += 16) {
            if (!matches(i, sig)) continue;
            if (result) return 0;
            result = i;
        }
        return unchanged(result, sig.size);
    }
};
}
