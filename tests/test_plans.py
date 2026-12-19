from conftest import require_mod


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
