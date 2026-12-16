from conftest import require_mod


def _to_lua_list(lua, items):
    tbl = lua.table()
    for idx, item in enumerate(items, start=1):
        if isinstance(item, dict):
            sub = lua.table()
            for k, v in item.items():
                sub[k] = v
            tbl[idx] = sub
        else:
            tbl[idx] = item
    return tbl


def test_build_evacuation_plan_maps_utility_slots_to_free_palbox_slots(lua):
    logic = require_mod(lua, "SmartUtilities.slot_manager")
    otomo = _to_lua_list(
        lua,
        [
            {"slot_index": 0, "species_id": "Anubis", "display_name": "Anubis"},
            {"slot_index": 5, "species_id": "JetDragon", "display_name": "Jetragon"},
            {"slot_index": 6, "species_id": "Eagle", "display_name": "Galeclaw"},
        ],
    )
    occupied = lua.table()
    occupied[0] = True
    occupied[1] = True
    occupied[3] = True

    plan, missing = logic.build_evacuation_plan(otomo, occupied, 6, 5)
    assert missing == 0
    assert len(plan) == 2
    assert plan[1].from_otomo_slot == 5
    assert plan[1].to_palbox_slot == 2
    assert plan[2].from_otomo_slot == 6
    assert plan[2].to_palbox_slot == 4


def test_build_evacuation_plan_reports_missing_when_palbox_is_full(lua):
    logic = require_mod(lua, "SmartUtilities.slot_manager")
    otomo = _to_lua_list(
        lua,
        [
            {"slot_index": 5, "species_id": "JetDragon", "display_name": "Jetragon"},
            {"slot_index": 6, "species_id": "Eagle", "display_name": "Galeclaw"},
        ],
    )
    occupied = lua.table()
    occupied[0] = True
    occupied[1] = True

    plan, missing = logic.build_evacuation_plan(otomo, occupied, 3, 5)
    assert len(plan) == 0
    assert missing == 1


def test_next_combat_slot_wraps_strictly_within_base_party(lua):
    logic = require_mod(lua, "SmartUtilities.slot_manager")

    assert logic.next_combat_slot(0, 1, 5) == 1
    assert logic.next_combat_slot(4, 1, 5) == 0
    assert logic.next_combat_slot(0, -1, 5) == 4
    assert logic.next_combat_slot(6, 1, 5) == 0
    assert logic.next_combat_slot(5, -1, 5) == 4


def test_srgb_to_linear_converts_bounds_correctly(lua):
    logic = require_mod(lua, "SmartUtilities.slot_manager")
    black = logic.srgb_to_linear(0, 0, 0, 1.0)
    white = logic.srgb_to_linear(255, 255, 255, 0.5)
    assert black.R == 0.0 and black.G == 0.0 and black.B == 0.0 and black.A == 1.0
    assert abs(white.R - 1.0) < 1e-6 and abs(white.A - 0.5) < 1e-6
