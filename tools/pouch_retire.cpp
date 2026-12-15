// One-shot solo lab operation after a separate whole-world evacuation audit.
#include "pouch_native.hpp"
#include <algorithm>
#include <vector>

namespace {
using namespace pouch;

int unlockIndex(Array<Name> keys, Name key) {
    if (!key || !keys.data || keys.size < 1 || keys.size > keys.capacity || keys.size > 4096) return -1;
    int found = -1;
    for (int i = 0; i < keys.size; ++i) {
        if (!keys.data[i] || std::find(keys.data, keys.data + i, keys.data[i]) != keys.data + i) return -1;
        if (keys.data[i] == key) found = i;
    }
    return found;
}

#pragma pack(push, 4)
struct Entry { Name key; int count, next, bucket; };
#pragma pack(pop)
struct Counts {
    Array<Entry> entries;
    uint32_t bits[4];
    uint32_t* external;
    int used, capacity, firstFree{-1}, freeCount;
    int head{-1};
    int* table;
    int buckets;
};
static_assert(sizeof(Entry) == 20 && sizeof(Counts) == 80 && offsetof(Counts, head) == 56);

// Build a temporary, read-only input for the game's record importer. Never splice
// the live map or remove a replicated item containing a critical section by hand.
struct Projection {
    Counts map{};
    std::vector<Entry> rows;
    std::vector<uint32_t> bits;
    std::vector<int> heads;

    bool prepare(const Counts& source, Name omit) {
        const auto [data, n, capacity] = source.entries;
        const int buckets = source.buckets;
        if (!omit || !data || n < 2 || n > 4096 || n > capacity || source.freeCount || source.firstFree != -1
            || n != source.used || n > source.capacity || buckets < 1 || buckets > 8192
            || (buckets & (buckets - 1)) || (buckets > 1 && !source.table)
            || (n > 128 && !source.external)) return false;
        const auto flags = source.external ? source.external : source.bits;
        const auto chains = source.table ? source.table : &source.head;
        int removed = -1;
        for (int i = 0; i < n; ++i) {
            if (!(flags[i / 32] & (1u << (i % 32))) || !data[i].key || data[i].count < 0) return false;
            for (int j = 0; j < i; ++j) if (data[j].key == data[i].key) return false;
            if (data[i].key == omit) removed = i;
        }
        if (removed < 0 || !data[removed].count) return false;
        rows.assign(data, data + n);
        rows.erase(rows.begin() + removed);
        heads.assign(buckets, -1);
        std::vector<bool> visited(n);
        for (int b = 0; b < buckets; ++b) {
            int* link = &heads[b];
            for (int i = chains[b]; i != -1; i = data[i].next) {
                if (i < 0 || i >= n || visited[i] || data[i].bucket != b) return false;
                visited[i] = true;
                if (i == removed) continue;
                *link = i - (i > removed);
                link = &rows[*link].next;
            }
            *link = -1;
        }
        if (std::find(visited.begin(), visited.end(), false) != visited.end()) return false;
        map = {};
        map.entries = {rows.data(), n - 1, n - 1};
        map.used = n - 1;
        map.capacity = std::max(128, ((map.used + 31) / 32) * 32);
        if (map.capacity > 128) {
            bits.assign(map.capacity / 32, 0);
            map.external = bits.data();
        }
        auto out = map.external ? map.external : map.bits;
        for (int i = 0; i < map.used; ++i) out[i / 32] |= 1u << (i % 32);
        map.buckets = buckets;
        if (buckets == 1) map.head = heads[0];
        else map.table = heads.data();
        return true;
    }
};

struct Lock {
    CRITICAL_SECTION* section;
    explicit Lock(Object ptr) : section(reinterpret_cast<CRITICAL_SECTION*>(ptr)) { EnterCriticalSection(section); }
    ~Lock() { LeaveCriticalSection(section); }
};

bool matches(Object record, const Counts& map) {
    auto replicas = read<Array<unsigned char>>(record, 0x118);
    if (!replicas.data || replicas.size != map.entries.size || replicas.size > replicas.capacity) return false;
    auto count = game<int(*)(Object, Name, int)>(0x318a360);
    for (int i = 0; i < replicas.size; ++i) {
        const auto& row = map.entries.data[i];
        if (count(record, row.key, -1) != row.count) return false;
        int hits = 0;
        for (int j = 0; j < replicas.size; ++j) {
            auto replica = replicas.data + j * 64;
            if (read<Name>(replica, 12) == row.key && read<int>(replica, 20) == row.count) ++hits;
        }
        if (hits != 1) return false;
    }
    return true;
}

bool run(bool apply) {
    static const bool ready = initialize();
    static Session armed{};
    static bool attempted{};
    if (!ready || !currentThread() || attempted) return false;
    const auto session = localSession();
    if (!session.manager || (apply && armed != session) || lookup(session.manager, equipmentId)) return false;
    auto player = game<Object(*)(Object)>(0x2c63ee0)(session.controller);
    if (!valid(player)) return false;
    auto tech = read<Object>(player, 1608);
    auto stats = read<Object>(player, 1616);
    if (!valid(tech) || !valid(stats) || read<Guid>(tech, 320) != Guid{0, 0, 0, 1}) return false;
    auto known = read<Array<Name>>(tech, 304);
    int index = unlockIndex(known, pouchName);
    auto points = read<int>(tech, 340);
    if (index < 0 || points < 0 || points == INT_MAX) return false;
    auto record = stats + 0x2f80;
    Lock replicas(record + 0x1a0);
    Lock counts(record + 0x178);
    auto source = read<Counts>(record, 0x128);
    Projection projection;
    if (!projection.prepare(source, pouchName) || !matches(record, source) || localSession() != session) return false;
    if (!apply) {
        armed = session;
        return true;
    }
    attempted = true;
    game<void(*)(Object, const Counts*)>(0x317bb30)(record, &projection.map);
    if (!matches(record, projection.map) || game<int(*)(Object, Name, int)>(0x318a360)(record, pouchName, -1) != -1
        || localSession() != session || read<int>(tech, 340) != points || read<Name*>(tech, 304) != known.data
        || read<int>(tech, 312) != known.size || known.data[index] != pouchName) return false;
    std::memmove(known.data + index, known.data + index + 1, (known.size - index - 1) * sizeof(Name));
    --known.size;
    ++points;
    std::memcpy(tech + 312, &known.size, sizeof known.size);
    std::memcpy(tech + 340, &points, sizeof points);
    return true;
}
}

extern "C" __declspec(dllexport) int su_retire_ready(void*) { return run(false); }
extern "C" __declspec(dllexport) int su_retire_apply(void*) { return run(true); }
