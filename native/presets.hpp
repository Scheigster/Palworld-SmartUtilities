#pragma once
#include <guiddef.h>

struct PresetFilter {
    int base;
    GUID utility[4]{};

    bool accept(int savedSlot, const GUID& instance) const {
        if (savedSlot < 0 || savedSlot >= base || instance == GUID{}) return false;
        for (const auto& id : utility) {
            if (id == instance) return false;
        }
        return true;
    }
};
