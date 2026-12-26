#include "combat.hpp"
#include <cassert>
#include "presets.hpp"

struct Party {
    bool local = true;
    int count = 9, combatCount = 5;
    int combatSize() const { return combatCount; }
    const void* actors[12]{};
    const void* active = nullptr;
    const void* pawn = nullptr;
    const void* actor(int index) const { return actors[index]; }
};

int main() {
    PresetFilter preset{5};
    preset.utility[0].Data1 = 7;
    preset.utility[3].Data1 = 9;
    GUID id{1};
    assert(preset.accept(0, id));
    assert(preset.accept(4, id));
    assert(!preset.accept(5, id));
    assert(!preset.accept(8, id));
    assert(!preset.accept(-1, id));
    id.Data1 = 7;
    assert(!preset.accept(1, id));
    id.Data1 = 9;
    assert(!preset.accept(3, id));
    assert(!preset.accept(1, {}));

    int mount{}, combat{}, player{}, glider{};
    Party party;
    party.actors[2] = &combat;
    party.actors[5] = party.pawn = party.active = &mount;
    party.actors[8] = &glider;
    Protection guard{5, true, true, true, true};
    assert(guard.blockWork(party, &mount));
    assert(!guard.blockWork(party, &mount, true));
    assert(guard.blockWork(party, &glider, true));
    assert(guard.blockWork(party, &mount));
    assert(guard.refreshWork(party, &mount, 1));
    assert(guard.refreshWork(party, &mount, 2));
    assert(!guard.refreshWork(party, &mount, 0));
    assert(!guard.refreshWork(party, &mount, 3));
    assert(!guard.refreshWork(party, &glider, 2));
    assert(!guard.blockWork(party, &combat));
    assert(!guard.blockWork(party, &player));
    assert(!guard.blockWork(party, nullptr));
    party.active = &glider;
    assert(guard.blockWork(party, &glider));
    party.active = &mount;
    guard.work = false;
    assert(!guard.blockWork(party, &mount));
    assert(guard.refreshWork(party, &mount, 2));
    guard.work = true;
    for (int i = 0; i < 3; ++i) assert(guard.attack(party, i));
    assert(!guard.attack(party, 3));
    assert(guard.directOrder(party));
    assert(guard.bonus(party, &mount, &combat));
    assert(guard.bonus(party, &glider, &player));
    assert(!guard.bonus(party, &mount, &mount));
    assert(!guard.bonus(party, &combat, &player));
    assert(!guard.bonus(party, nullptr, &player));

    party.pawn = &player;
    assert(!guard.attack(party, 1));
    assert(guard.directOrder(party));
    party.active = party.pawn = &combat;
    assert(!guard.refreshWork(party, &combat, 2));
    assert(!guard.attack(party, 2) && !guard.directOrder(party));
    party.actors[5] = &combat;
    party.actors[2] = &mount;
    assert(guard.bonus(party, &combat, &player));
    assert(!guard.bonus(party, &mount, &player));
    party.local = false;
    assert(!guard.blockWork(party, &combat));
    assert(!guard.attack(party, 0) && !guard.directOrder(party));
    assert(!guard.bonus(party, &combat, &player));
    party.local = true;
    party.actors[3] = &combat;
    assert(!guard.blockWork(party, &combat));
    assert(!guard.attack(party, 0) && !guard.bonus(party, &combat, &player));
    party.actors[3] = nullptr;
    party.count = 10;
    assert(!guard.blockWork(party, &combat));
    assert(!guard.attack(party, 0) && !guard.bonus(party, &combat, &player));
    party.actors[5] = nullptr;
    party.actors[6] = &combat;
    guard.base = 6;
    assert(!guard.attack(party, 0) && !guard.bonus(party, &combat, &player));
    party.combatCount = 6;
    assert(guard.attack(party, 0) && guard.bonus(party, &combat, &player));
    guard.attacks = guard.peaceful = guard.bonuses = false;
    assert(!guard.attack(party, 0) && !guard.directOrder(party));
    assert(!guard.bonus(party, &combat, &player));
}
