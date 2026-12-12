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


def test_classify_species_identifies_roles_and_strips_boss_prefix(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")

    assert logic.classify_species("Eagle") == "glider"
    assert logic.classify_species("BOSS_Eagle") == "glider"
    assert logic.classify_species("WindChimes_Ice") == "glider"
    assert logic.classify_species("FlyingManta") == "glider"
    assert logic.classify_species("NegativeOctopus") == "glider"

    assert logic.classify_species("PinkCat") == "carry_weight"
    assert logic.classify_species("Mutant") == "carry_weight"
    assert logic.classify_species("KingAlpaca_Ice") == "carry_weight"
    assert logic.classify_species("Yeti_Grass") == "carry_weight"

    assert logic.classify_species("DreamDemon") == "follower"
    assert logic.classify_species("FlowerRabbit") == "follower"
    assert logic.classify_species("RaijinDaughter") == "follower"

    assert logic.classify_species("JetDragon") == "flying_mount"
    assert logic.classify_species("Horus") == "flying_mount"
    assert logic.classify_species("HawkBird") == "flying_mount"
    assert logic.classify_species("BOSS_BlackGriffon") == "flying_mount"

    assert logic.classify_species("Serpent") == "water_mount"
    assert logic.classify_species("BlueDragon") == "water_mount"
    assert logic.classify_species("Umihebi") == "water_mount"

    assert logic.classify_species("Garm") == "ground_mount"
    assert logic.classify_species("FengyunDeeper") == "ground_mount"
    assert logic.classify_species("ThunderDog") == "ground_mount"

    assert logic.classify_species("ChickenPal") == "other"
    assert logic.classify_species("") == "other"
    assert logic.classify_species(None) == "other"


def test_pick_poc_candidates_prefers_flying_mount_and_glider(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    palbox = _to_lua_list(
        lua,
        [
            {"slot_index": 0, "species_id": "ChickenPal", "display_name": "Chikipi", "level": 5},
            {"slot_index": 3, "species_id": "Garm", "display_name": "Direhowl", "level": 18},
            {"slot_index": 7, "species_id": "PinkCat", "display_name": "Cattiva", "level": 12},
            {"slot_index": 11, "species_id": "JetDragon", "display_name": "Jetragon", "level": 55},
            {"slot_index": 14, "species_id": "Eagle", "display_name": "Galeclaw", "level": 30},
        ],
    )

    mount, passive = logic.pick_poc_candidates(palbox, None)
    assert mount.slot_index == 11
    assert mount.species_id == "JetDragon"
    assert passive.slot_index == 14
    assert passive.species_id == "Eagle"

    mount2, passive2 = logic.pick_poc_candidates(palbox, lua.table(prefer_carry_weight=True))
    assert mount2.slot_index == 11
    assert passive2.slot_index == 7
    assert passive2.species_id == "PinkCat"


def test_pick_poc_candidates_prefers_follower_when_requested(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    palbox = _to_lua_list(
        lua,
        [
            {"slot_index": 1, "species_id": "JetDragon", "display_name": "Jetragon", "level": 55},
            {"slot_index": 2, "species_id": "Eagle", "display_name": "Galeclaw", "level": 40},
            {"slot_index": 3, "species_id": "Yeti", "display_name": "Wumpo", "level": 45},
            {"slot_index": 4, "species_id": "DreamDemon", "display_name": "Daedream", "level": 15},
            {"slot_index": 5, "species_id": "RaijinDaughter", "display_name": "Dazzi", "level": 28},
        ],
    )

    mount, passive = logic.pick_poc_candidates(palbox, lua.table(prefer_follower=True))
    assert mount.slot_index == 1
    assert passive.slot_index == 5
    assert passive.species_id == "RaijinDaughter"

    # prefer_follower takes precedence over prefer_carry_weight
    _, passive2 = logic.pick_poc_candidates(
        palbox, lua.table(prefer_follower=True, prefer_carry_weight=True)
    )
    assert passive2.slot_index == 5
    assert passive2.species_id == "RaijinDaughter"


def test_pick_poc_candidates_prefers_eagle_over_higher_level_gliders(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    palbox = _to_lua_list(
        lua,
        [
            {"slot_index": 1, "species_id": "BirdDragon_Ice", "display_name": "Vanwyrm Cryst", "level": 42},
            {"slot_index": 2, "species_id": "NegativeOctopus", "display_name": "Killamari", "level": 57},
            {"slot_index": 3, "species_id": "Eagle", "display_name": "Galeclaw", "level": 20},
            {"slot_index": 4, "species_id": "Yeti", "display_name": "Wumpo", "level": 45},
        ],
    )

    mount, passive = logic.pick_poc_candidates(palbox, None)
    assert mount.slot_index == 1
    assert passive.slot_index == 3
    assert passive.species_id == "Eagle"

    _, carry = logic.pick_poc_candidates(palbox, lua.table(prefer_carry_weight=True))
    assert carry.slot_index == 4
    assert carry.species_id == "Yeti"


def test_pick_poc_candidates_falls_back_to_other_glider_without_eagle(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    palbox = _to_lua_list(
        lua,
        [
            {"slot_index": 1, "species_id": "BirdDragon_Ice", "display_name": "Vanwyrm Cryst", "level": 42},
            {"slot_index": 2, "species_id": "NegativeOctopus", "display_name": "Killamari", "level": 57},
            {"slot_index": 4, "species_id": "Yeti", "display_name": "Wumpo", "level": 45},
        ],
    )

    _, passive = logic.pick_poc_candidates(palbox, None)
    assert passive.slot_index == 2
    assert passive.species_id == "NegativeOctopus"


def test_plan_utility_recall_detects_riding_and_utility_slots_even_when_selected_is_zero(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    otomo = _to_lua_list(
        lua,
        [
            {"slot_index": 0, "species_id": "BirdDragon", "display_name": "Vanwyrm", "has_actor": True},
            {"slot_index": 5, "species_id": "BirdDragon_Ice", "display_name": "Vanwyrm Cryst", "has_actor": True},
            {"slot_index": 6, "species_id": "Eagle", "display_name": "Galeclaw", "has_actor": False},
        ],
    )

    plan = logic.plan_utility_recall(otomo, 5, 0, 5, True)
    assert plan.should_dismount is True
    assert plan.needs_delay is True
    assert plan.reset_selected_slot is False
    assert len(plan.slots_to_inactivate) == 1
    assert plan.slots_to_inactivate[1] == 5

    # Even when not riding and selected=0, an active utility actor still needs recall + delay
    plan2 = logic.plan_utility_recall(otomo, 5, 0, -1, False)
    assert plan2.should_dismount is False
    assert plan2.needs_delay is True
    assert len(plan2.slots_to_inactivate) == 1
    assert plan2.slots_to_inactivate[1] == 5

    # When no utility slot has an actor, not riding, and selected < base -> no delay needed
    otomo_clean = _to_lua_list(
        lua,
        [
            {"slot_index": 0, "species_id": "BirdDragon", "display_name": "Vanwyrm", "has_actor": True},
            {"slot_index": 5, "species_id": "BirdDragon_Ice", "display_name": "Vanwyrm Cryst", "has_actor": False},
        ],
    )
    plan3 = logic.plan_utility_recall(otomo_clean, 5, 0, -1, False)
    assert plan3.should_dismount is False
    assert plan3.needs_delay is False
    assert len(plan3.slots_to_inactivate) == 0


def test_pick_poc_candidates_respects_overrides_and_never_duplicates_slot(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    palbox = _to_lua_list(
        lua,
        [
            {"slot_index": 2, "species_id": "Garm", "display_name": "Direhowl", "level": 20},
            {"slot_index": 4, "species_id": "PinkCat", "display_name": "Cattiva", "level": 10},
            {"slot_index": 8, "species_id": "JetDragon", "display_name": "Jetragon", "level": 50},
        ],
    )
    opts = lua.table(preferred_mount="Garm", preferred_passive="PinkCat")

    mount, passive = logic.pick_poc_candidates(palbox, opts)
    assert mount.slot_index == 2
    assert passive.slot_index == 4

    single = _to_lua_list(
        lua,
        [{"slot_index": 0, "species_id": "Eagle", "display_name": "Galeclaw", "level": 20}],
    )
    m2, p2 = logic.pick_poc_candidates(single, None)
    assert m2 is not None
    assert p2 is None


def test_pick_poc_candidates_falls_back_to_any_available_pals(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    palbox = _to_lua_list(
        lua,
        [
            {"slot_index": 1, "species_id": "ChickenPal", "display_name": "Chikipi", "level": 3},
            {"slot_index": 5, "species_id": "SheepBall", "display_name": "Lamball", "level": 4},
        ],
    )
    mount, passive = logic.pick_poc_candidates(palbox, None)
    assert mount.slot_index == 5
    assert passive.slot_index == 1


def test_build_evacuation_plan_maps_utility_slots_to_free_palbox_slots(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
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
    logic = require_mod(lua, "UtilitySlots.poc_logic")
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
    assert len(plan) == 1
    assert plan[1].to_palbox_slot == 2
    assert missing == 1


def test_next_combat_slot_wraps_strictly_within_base_party(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")

    assert logic.next_combat_slot(0, 1, 5) == 1
    assert logic.next_combat_slot(4, 1, 5) == 0
    assert logic.next_combat_slot(0, -1, 5) == 4
    assert logic.next_combat_slot(6, 1, 5) == 0
    assert logic.next_combat_slot(5, -1, 5) == 4


def test_format_report_contains_all_sections(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    sections = _to_lua_list(
        lua,
        [
            {"title": "RUNTIME", "lines": _to_lua_list(lua, ["OtomoNum=5", "MaxWeight=1000"])},
            {"title": "CLASS: PalOtomoHolderComponentBase", "lines": _to_lua_list(lua, ["fn GetMaxOtomoNum()"])},
        ],
    )
    text = logic.format_report("PROBE", "2026-12-12 00:30:00", sections)
    assert "PalworldUtilitySlots PoC Report [PROBE]" in text
    assert "2026-12-12 00:30:00" in text
    assert "=== RUNTIME ===" in text
    assert "OtomoNum=5" in text
    assert "=== CLASS: PalOtomoHolderComponentBase ===" in text
    assert "fn GetMaxOtomoNum()" in text


def test_srgb_to_linear_converts_bounds_correctly(lua):
    logic = require_mod(lua, "UtilitySlots.poc_logic")
    black = logic.srgb_to_linear(0, 0, 0, 1.0)
    white = logic.srgb_to_linear(255, 255, 255, 0.5)
    assert black.R == 0.0 and black.G == 0.0 and black.B == 0.0 and black.A == 1.0
    assert abs(white.R - 1.0) < 1e-6 and abs(white.A - 0.5) < 1e-6
