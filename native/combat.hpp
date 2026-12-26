#pragma once

struct Protection {
    int base;
    bool attacks, peaceful, bonuses, work;

    bool utility(const auto& party, const void* actor, int roles) const {
        if (!actor || !party.local || base < 1 || party.count != base + 4) return false;
        for (int i = base; i < base + roles; ++i) {
            if (party.actor(i) != actor) continue;
            if (party.combatSize() != base) return false;
            // A transfer can temporarily expose the same actor at both endpoints.
            for (int j = 0; j < base; ++j) {
                if (party.actor(j) == actor) return false;
            }
            return true;
        }
        return false;
    }

    bool attack(const auto& party, int skill) const {
        return attacks && skill >= 0 && skill < 3 && party.pawn == party.active
            && utility(party, party.active, 3);
    }

    bool directOrder(const auto& party) const {
        return peaceful && utility(party, party.active, 4);
    }

    bool blockWork(const auto& party, const void* worker, bool assigningChest = false) const {
        return work && !(assigningChest && worker == party.active) && utility(party, worker, 4);
    }

    static constexpr int fieldWork = 1, campWork = 2;
    bool refreshWork(const auto& party, const void* worker, int decision) const {
        return (decision == fieldWork || decision == campWork) && worker == party.active
            && utility(party, worker, 4);
    }

    bool bonus(const auto& party, const void* source, const void* recipient) const {
        return bonuses && recipient && source != recipient && utility(party, source, 4);
    }
};
